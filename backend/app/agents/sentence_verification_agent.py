# app/agents/sentence_verification_agent.py
from langsmith import traceable

import asyncio
import json
import logging
import re
import os
import math
from pathlib import Path
from typing import List, Dict, Any, Tuple
from collections import defaultdict, Counter
import datetime

from langchain_core.prompts import ChatPromptTemplate
from langchain_core.output_parsers.json import JsonOutputParser
from langchain_core.exceptions import OutputParserException
from langchain_core.runnables import Runnable
from pydantic import BaseModel, Field

from app.state import AgentState
from app.config import PROCESSED_MD_DIR
from app.models import model_manager
from app.prompts.agents.sentence_verification import SENTENCE_VERIFICATION_PROMPT
from langchain_core.messages import AIMessage

from app.utils.name_matching_utils import find_best_nltk_match
from app.tools.filename_tools import _generate_paper_filename

logger = logging.getLogger(__name__)

# Pydantic model for LLM output structure
class CitationAnalysis(BaseModel):
    relevant_quotes_reference: List[str] = Field(description="Relevant quotes from the reference paper that support the analysis. Must maintain the original language of the referenced paper.")
    relevant_quotes_citation: str = Field(description="The specific part of the citation sentence that is being analyzed. Must maintain the original language of the citation.")
    summary: str = Field(description="A brief summary of the referenced paper's main contributions and findings. Must be written in the user's requested language ({USER_LANGUAGE}).")
    intent_category: str = Field(description="Intent category assessment (Background information, Method, Result comparison). Must be written in English.")
    intent_reasoning: str = Field(description="Specific reasoning for the intent category assessment. Must be written in the user's requested language ({USER_LANGUAGE}).")
    validity_assessment: str = Field(description="Assessed validity category (Fully substantiated, Partially substantiated, Unsubstantiated). Must be written in English.")
    validity_reasoning: str = Field(description="Specific reasoning for the validity assessment. Must be written in the user's requested language ({USER_LANGUAGE}).")
    importance_assessment: int = Field(description="Assessed importance level as an integer from 1 to 5. Must be a number, not text. (1: Very Low, 2: Low, 3: Medium, 4: High, 5: Very High)")
    importance_reasoning: str = Field(description="Specific reasoning for the importance assessment. Must be written in the user's requested language ({USER_LANGUAGE}).")
    evidence: str = Field(description="The single most direct quote from the reference paper supporting the intent category assessment. Must maintain the original language of the referenced paper.")

def _clean_citation_text(text: str) -> str:
    """Replaces citation markers with a [CITATION] placeholder."""
    cleaned = re.sub(r'\[.*?\]\(#.*?\)', ' [CITATION]', text)
    cleaned = re.sub(r'\[\d+\]', ' [CITATION]', cleaned)
    return ' '.join(cleaned.split())

async def _process_single_pair(
    citation_obj: Dict, ref_id: str, ref_entry: Dict, ref_content: str, chain: Runnable, language: str = "English", user_evaluation_criteria: str = "", paper_name: str = ""
) -> Dict[str, Any]:
    """Analyze a single (citation, reference) pair using LLM with user-specific evaluation criteria."""
    result_base = {
        "citation": citation_obj.get("text"),
        "section": citation_obj.get("section"),
        "ref_id": ref_id,
        "ref_title": ref_entry.get("title", "Unknown Title"),
        "authors": ref_entry.get("authors", ["Unknown Author"]),
        "span_id": ref_entry.get("span_id", ""),
        "processed": False,
        "error": None,
        "raw_analysis": None
    }
    try:
        cleaned_citation_text = _clean_citation_text(citation_obj.get("text", ""))
        filtered_ref_entry = {k: v for k, v in ref_entry.items() if k in ["title", "authors", "year", "span_id"]}

        llm_input = {
            "CLEANED_CITATION_SENTENCE": cleaned_citation_text,
            "REFERENCE_PAPER": ref_content,
            "REFERENCE_TITLE": filtered_ref_entry.get("title", "Unknown Title"),
            "REFERENCE_AUTHORS": ", ".join(filtered_ref_entry.get("authors", [])),
            "USER_LANGUAGE": language,
            "USER_EVALUATION_CRITERIA": user_evaluation_criteria,
        }
        
        parsed_output = await chain.ainvoke(llm_input, config={
            "metadata": {
                "paper_name": paper_name,
                "ref_id": ref_id,
                "ref_title": filtered_ref_entry.get("title"),
                "agent": "SentenceVerificationAgent"
            },
            "tags": ["verification", "sentence-level"]
        })
        
        # Resolve 'dict' object has no attribute 'dict' error
        # Handle both cases where the parser returns a Pydantic model object or a pure dictionary.
        update_data = {}
        if isinstance(parsed_output, BaseModel): # If it is a Pydantic model object
            # Pydantic v2 uses .model_dump(), v1 uses .dict()
            if hasattr(parsed_output, 'model_dump'):
                update_data = parsed_output.model_dump()
            else:
                update_data = parsed_output.dict()
        elif isinstance(parsed_output, dict): # If it is already a dictionary
            update_data = parsed_output
        else:
            # Handle unexpected types with an error
            raise TypeError(f"Parser returned an unexpected type: {type(parsed_output)}")
        
        result_base.update(update_data)
        result_base["raw_analysis"] = update_data # Save the full analysis result
        # Resolve error end

        result_base["processed"] = True
        return result_base

    except OutputParserException as e:
        logger.error(f"JSON parsing error (ref {ref_id}): {e}")
        result_base["error"] = f"LLM output parsing error: {e}"
        result_base["raw_analysis"] = {"unparseable_output": str(e.llm_output)}
        return result_base
    except Exception as e:
        logger.error(f"Exception during LLM processing (ref {ref_id}): {e}", exc_info=True)
        result_base["error"] = f"LLM processing exception: {str(e)}"
        return result_base

async def _run_verification_in_batches(tasks: List, batch_size: int, delay_seconds: float) -> List[Dict]:
    """Execute asyncio tasks in controlled batches with delays between batches."""
    all_results = []
    num_batches = math.ceil(len(tasks) / batch_size)
    logger.info(f"Starting batch processing: {len(tasks)} tasks total, {num_batches} batches (batch size: {batch_size}, delay between batches: {delay_seconds}s)")

    for i in range(num_batches):
        start_index = i * batch_size
        end_index = start_index + batch_size
        batch_tasks = tasks[start_index:end_index]
        
        logger.info(f"Executing batch {i+1}/{num_batches}... ({len(batch_tasks)} tasks)")
        
        batch_results = await asyncio.gather(*tasks, return_exceptions=True)
        
        for result in batch_results:
            if isinstance(result, Exception):
                logger.error(f"Unhandled exception occurred during async task execution: {result}")
            else:
                all_results.append(result)

        if i < num_batches - 1:
            logger.info(f"Batch {i+1} completed. Waiting {delay_seconds}s for next API rate limit reset.")
            await asyncio.sleep(delay_seconds)

    logger.info("All batch processing completed.")
    return all_results

@traceable(name="Sentence Verification Agent", tags=["agent"])
def sentence_verification_agent_node(
    state: AgentState, 
    language: str = "English", 
    user_prompt: str | None = None,
    model_name: str = "standard"
) -> dict:
    """
    ## SentenceVerificationAgent: Core brain for final report generation
    
    This is the final analysis agent that comprehensively analyzes all data prepared in 
    stages 1 and 2, examines whether each citation in the original paper appropriately 
    cites the reference through multi-dimensional LLM analysis, and generates detailed 
    markdown reports with the results.
    
    Args:
        state: Current agent state
        language: Language for writing summaries and classification reasoning (default: "English")
        user_prompt: Custom user-provided prompt for evaluation criteria.
        model_name: The name of the model to use for analysis (default: "standard").
    """
    paper_name = state.get("current_paper_name")
    if not paper_name:
        return {"messages": [AIMessage(content="Error: Paper name for report generation is not specified.")]}

    # Set default user evaluation criteria if not provided
    if not user_prompt:
        user_prompt = """As a strict paper reviewer focused on citation verification:
- Prioritize HIGH importance (4-5) for citations with validity issues (Unsubstantiated or Partially substantiated) as these represent potential citation errors that need attention.
- Assign MEDIUM-HIGH importance (3-4) for Method-related citations as they are crucial for reproducibility and verification.
- Assign LOWER importance (1-2) for simple Background information citations unless they contain validity issues.
- Result comparison citations should be MEDIUM importance (3) unless they have validity problems.
- Always flag any citation that doesn't properly support its statement as HIGH importance regardless of category."""

    logger.info(f"Starting sentence-level verification for '{paper_name}' with user evaluation criteria.")
    paper_dir = PROCESSED_MD_DIR / paper_name
    citations_json_path = paper_dir / f"{paper_name}_citations.json"

    if not citations_json_path.is_file():
        return {"messages": [AIMessage(content=f"Error: Required file '{citations_json_path.name}' for report generation not found.")]}

    try:
        citation_data = json.loads(citations_json_path.read_text(encoding="utf-8"))
        citations = citation_data.get("citations", [])
        
        logger.info("Starting to load reference paper content (.md) files for analysis...")
        ref_contents = {}
        existing_dirs = [d.name for d in PROCESSED_MD_DIR.iterdir() if d.is_dir()]
        
        for citation_obj in citations:
            for ref_id, ref_entry in citation_obj.get("refs", {}).items():
                if not isinstance(ref_entry, dict) or ref_id in ref_contents: continue
                clean_query_name = _generate_paper_filename(ref_entry)
                canonical_dir_name = find_best_nltk_match(clean_query_name, existing_dirs, threshold=0.85)
                if canonical_dir_name:
                    ref_md_path = PROCESSED_MD_DIR / canonical_dir_name / f"{canonical_dir_name}.md"
                    if ref_md_path.is_file():
                        ref_contents[ref_id] = ref_md_path.read_text(encoding="utf-8")
                    else:
                        logger.warning(f"Reference content file not found (ID: {ref_id}): No file at '{ref_md_path}' path.")
                else:
                    logger.warning(f"Reference directory matching failed (ID: {ref_id}): Could not find directory corresponding to '{clean_query_name}'.")

        parser = JsonOutputParser(pydantic_object=CitationAnalysis)
        prompt = ChatPromptTemplate.from_template(SENTENCE_VERIFICATION_PROMPT).partial(
            format_instructions=parser.get_format_instructions()
        )
        model = model_manager.get_model("standard", override_model_name=model_name)
        chain = prompt | model | parser

        tasks = [
            _process_single_pair(c, ref_id, r, ref_contents[ref_id], chain, language, user_prompt, paper_name=paper_name)
            for c in citations
            for ref_id, r in c.get("refs", {}).items()
            if ref_id in ref_contents
        ]
        
        if not tasks:
            return {"messages": [AIMessage(content="No valid (citation, reference) pairs to analyze.")]}

        batch_size = 5
        delay_seconds = 10 

        try:
            loop = asyncio.get_running_loop()
        except RuntimeError:
            loop = asyncio.new_event_loop()
            asyncio.set_event_loop(loop)
        
        results = loop.run_until_complete(
            _run_verification_in_batches(tasks, batch_size, delay_seconds)
        )
        
        # Add metadata at the beginning of the results
        processed_results = {
            "metadata": {
                "paper_name": paper_name,
                "analysis_language": language,
                "user_evaluation_criteria": user_prompt,
                "analysis_timestamp": datetime.datetime.now().isoformat()
            },
            "results": results
        }
        
        # Use results directory
        results_dir = paper_dir / "results"
        results_dir.mkdir(parents=True, exist_ok=True)
        
        processed_path = results_dir / "citations.json"
        processed_path.write_text(json.dumps(processed_results, indent=2, ensure_ascii=False), encoding="utf-8")
        
        # Update state
        state['processed_citations'] = processed_results
        
        success_count = sum(1 for r in results if r.get("processed"))
        final_message = f"Citation verification completed for '{paper_name}'. Successfully analyzed {success_count} out of {len(results)} pairs."
        state['messages'].append(AIMessage(content=final_message))
        
        return state

    except Exception as e:
        error_msg = f"Error occurred during citation verification for '{paper_name}': {e}"
        logger.error(error_msg, exc_info=True)
        state['messages'].append(AIMessage(content=error_msg))
        return state