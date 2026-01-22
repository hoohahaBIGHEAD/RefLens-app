# app/agents/reference_verification_agent.py
from langsmith import traceable

import json
import logging
from pathlib import Path
from typing import Dict, List, Any
from collections import defaultdict
import datetime
import asyncio
import math

from langchain_core.messages import AIMessage
from langchain_core.prompts import ChatPromptTemplate
from langchain_core.output_parsers.json import JsonOutputParser
from langchain_core.runnables import Runnable
from pydantic import BaseModel, Field

from app.state import AgentState
from app.config import DATA_DIR, REFERENCE_ANALYSIS_CONFIG
from app.models import model_manager
from app.prompts.agents.reference_verification import REFERENCE_ANALYSIS_PROMPT
from app.utils.name_matching_utils import find_best_nltk_match

logger = logging.getLogger(__name__)

# Use data/paper directory instead of processed_md
PAPER_DIR = DATA_DIR / "paper"

class ReferenceAnalysis(BaseModel):
    """Comprehensive analysis results for a referenced paper"""
    
    background_priority_score: int = Field(
        description="Reading priority score for Background Information understanding (1-5). Must be a number, not text. (1: Very Low, 2: Low, 3: Medium, 4: High, 5: Very High)", 
        ge=1, le=5
    )
    
    background_priority_reasoning: str = Field(
        description="Detailed reasoning for the background information reading priority score. Must be written in the user's requested language ({USER_LANGUAGE})."
    )
    
    method_priority_score: int = Field(
        description="Reading priority score for Method understanding (1-5). Must be a number, not text. (1: Very Low, 2: Low, 3: Medium, 4: High, 5: Very High)", 
        ge=1, le=5
    )
    
    method_priority_reasoning: str = Field(
        description="Detailed reasoning for the method reading priority score. Must be written in the user's requested language ({USER_LANGUAGE})."
    )
    
    result_comparison_priority_score: int = Field(
        description="Reading priority score for Result Comparison understanding (1-5). Must be a number, not text. (1: Very Low, 2: Low, 3: Medium, 4: High, 5: Very High)", 
        ge=1, le=5
    )
    
    result_comparison_priority_reasoning: str = Field(
        description="Detailed reasoning for the result comparison reading priority score. Must be written in the user's requested language ({USER_LANGUAGE})."
    )
    
    user_specific_guidance: str = Field(
        description="Customized reading guide tailored to user level. Must be written in the user's requested language ({USER_LANGUAGE})."
    )
    
    key_sections_to_read: List[str] = Field(
        description="Key sections of the paper that should be read with priority. Must be written in the user's requested language ({USER_LANGUAGE})."
    )
    
    potential_issues: List[str] = Field(
        description="Identified potential issues. Must be written in the user's requested language ({USER_LANGUAGE})."
    )

async def _find_paper_directory(paper_name: str) -> Path:
    """
    Find the actual paper directory using name matching algorithm.
    
    Args:
        paper_name: Name of the paper to find
        
    Returns:
        Path to the paper directory if found, None otherwise
    """
    if not PAPER_DIR.exists():
        logger.error(f"Paper directory does not exist: {PAPER_DIR}")
        return None
    
    # Get all existing paper directories
    existing_dirs = [d.name for d in PAPER_DIR.iterdir() if d.is_dir()]
    
    if not existing_dirs:
        logger.warning(f"No paper directories found in {PAPER_DIR}")
        return None
    
    # Try exact match first
    exact_match = PAPER_DIR / paper_name
    if exact_match.exists():
        return exact_match
    
    # Use name matching algorithm in a separate thread to avoid blocking
    def _run_name_matching():
        return find_best_nltk_match(paper_name, existing_dirs, threshold=0.7)
    
    best_match = await asyncio.to_thread(_run_name_matching)
    
    if best_match:
        matched_path = PAPER_DIR / best_match
        logger.info(f"Found paper directory using name matching: '{paper_name}' -> '{best_match}'")
        return matched_path
    else:
        logger.warning(f"No matching paper directory found for: '{paper_name}'")
        return None

def _organize_citations_by_reference(processed_citations: Dict) -> Dict[str, List[Dict]]:
    """
    Reorganize citations by referenced paper from processed_citations.json file.
    
    Returns:
        Dict[str, List[Dict]]: Citation information grouped by referenced paper
        - key: "ref_title" (paper title)
        - value: List of all citation information for that paper
    """
    citations_by_reference = defaultdict(list)
    
    for result in processed_citations.get("results", []):
        # Skip if not processed or if the core analysis 'intent' information is missing.
        if not result.get("processed") or "intent_category" not in result:
            continue
            
        # Generate referenced paper identifier (title only)
        ref_key = result['ref_title']
        
        # Use .get() to use default values even if a key is missing, avoiding errors.
        citation_info = {
            "citation": result.get("citation", ""),
            "section": result.get("section", ""),
            "ref_id": result.get("ref_id", ""),
            "ref_title": result.get("ref_title", ""),
            "authors": result.get("authors", []),
            "span_id": result.get("span_id", ""),
            "intent_category": result.get("intent_category", "N/A"),
            "intent_reasoning": result.get("intent_reasoning", ""),
            "validity_assessment": result.get("validity_assessment", "N/A"),
            "validity_reasoning": result.get("validity_reasoning", ""),
            "importance_assessment": result.get("importance_assessment", 0),
            "importance_reasoning": result.get("importance_reasoning", ""),
            "evidence": result.get("evidence", ""),
            "summary": result.get("summary", {})
        }
        
        citations_by_reference[ref_key].append(citation_info)
    
    return dict(citations_by_reference)

def _format_citation_analysis_results(citations: List[Dict]) -> str:
    """Format citation analysis results in a form that LLM can easily understand"""
    
    if not citations:
        return "No citations found."
    
    # Organize by section
    sections = defaultdict(list)
    for citation in citations:
        sections[citation["section"]].append(citation)
    
    formatted_results = []
    formatted_results.append(f"Total Citations: {len(citations)}")
    formatted_results.append(f"Sections: {', '.join(sections.keys())}")
    formatted_results.append("")
    
    # Detailed information for each section
    for section, section_citations in sections.items():
        formatted_results.append(f"=== {section} ===")
        
        for i, citation in enumerate(section_citations, 1):
            formatted_results.append(f"Citation {i}:")
            formatted_results.append(f"  Text: \"{citation['citation']}\"")
            formatted_results.append(f"  Intent: {citation['intent_category']}")
            formatted_results.append(f"  Validity: {citation['validity_assessment']}")
            formatted_results.append(f"  Importance: {citation['importance_assessment']}/5")
            formatted_results.append(f"  Evidence: \"{citation['evidence']}\"")
            formatted_results.append(f"  Reasoning: {citation['intent_reasoning']}")
            formatted_results.append("")
    
    # Overall statistics
    intent_counts = defaultdict(int)
    validity_counts = defaultdict(int)
    importance_scores = []
    
    for citation in citations:
        intent_counts[citation["intent_category"]] += 1
        validity_counts[citation["validity_assessment"]] += 1
        importance_scores.append(citation["importance_assessment"])
    
    formatted_results.append("=== SUMMARY STATISTICS ===")
    formatted_results.append(f"Intent Distribution: {dict(intent_counts)}")
    formatted_results.append(f"Validity Distribution: {dict(validity_counts)}")
    formatted_results.append(f"Average Importance: {sum(importance_scores)/len(importance_scores):.2f}")
    
    return "\n".join(formatted_results)

async def _read_file_async(file_path: Path) -> str:
    """Read file asynchronously."""
    def _read_file_sync():
        return file_path.read_text(encoding="utf-8")
    
    return await asyncio.to_thread(_read_file_sync)

async def _write_file_async(file_path: Path, content: str) -> None:
    """Write file asynchronously."""
    def _write_file_sync():
        return file_path.write_text(content, encoding="utf-8")
    
    await asyncio.to_thread(_write_file_sync)

async def _analyze_single_reference(
    ref_title: str,
    ref_content: str,
    citations: List[Dict],
    chain: Runnable,
    authors: List[str],
    config: Dict[str, Any],
    language: str = "English",
    paper_name: str = ""
) -> Dict[str, Any]:
    """Perform comprehensive analysis for a single referenced paper."""
    
    try:
        formatted_citation_results = _format_citation_analysis_results(citations)
        
        llm_input = {
            "USER_LEVEL": config.get("user_level", "Expert"),
            "TARGET_AUDIENCE": config.get("target_audience", "Reviewer"),
            "ANALYSIS_FOCUS": config.get("analysis_focus", "Comprehensive"),
            "EVALUATION_CRITERIA": config.get("evaluation_criteria", ""),
            "REFERENCE_TITLE": ref_title,
            "REFERENCE_AUTHORS": ", ".join(authors),
            "REFERENCE_CONTENT": ref_content[:8000],  # Length limit for token constraints
            "CITATION_ANALYSIS_RESULTS": formatted_citation_results,
            "ANALYSIS_LANGUAGE": language
        }
        
        parsed_output = await chain.ainvoke(llm_input, config={
            "metadata": {
                "paper_name": paper_name,
                "ref_title": ref_title,
                "agent": "ReferenceVerificationAgent"
            },
            "tags": ["verification", "reference-level"]
        })
        
        if isinstance(parsed_output, BaseModel):
            if hasattr(parsed_output, 'model_dump'):
                return parsed_output.model_dump()
            return parsed_output.dict()
        elif isinstance(parsed_output, dict):
            return parsed_output
        else:
            raise TypeError(f"Unexpected output type from LLM: {type(parsed_output)}")
            
    except Exception as e:
        logger.error(f"Error analyzing reference '{ref_title}': {e}")
        return {
            "error": str(e),
            "ref_title": ref_title,
            "reading_priority_score": 5,
            "user_specific_guidance": "Analysis error occurred." if language == "English" else "An analysis error occurred."
        }

async def _run_analysis_in_batches(tasks: List, batch_size: int, delay_seconds: float) -> List[Dict]:
    """Execute asyncio tasks in controlled batches with delays between batches."""
    all_results = []
    num_batches = math.ceil(len(tasks) / batch_size)
    logger.info(f"Starting batch processing: {len(tasks)} reference analysis tasks total, {num_batches} batches (batch size: {batch_size}, delay between batches: {delay_seconds}s)")

    for i in range(num_batches):
        start_index = i * batch_size
        end_index = start_index + batch_size
        batch_tasks = tasks[start_index:end_index]
        
        logger.info(f"Executing batch {i+1}/{num_batches}... ({len(batch_tasks)} reference analysis tasks)")
        
        batch_results = await asyncio.gather(*batch_tasks, return_exceptions=True)
        
        for result in batch_results:
            if isinstance(result, Exception):
                logger.error(f"Unhandled exception occurred during async reference analysis: {result}")
            else:
                all_results.append(result)

        if i < num_batches - 1:
            logger.info(f"Batch {i+1} completed. Waiting {delay_seconds}s for next API rate limit reset.")
            await asyncio.sleep(delay_seconds)

    logger.info("All reference analysis batch processing completed.")
    return all_results

async def _analyze_single_reference_with_error_handling(
    ref_title: str,
    ref_content: str,
    citations: List[Dict],
    chain: Runnable,
    authors: List[str],
    config: Dict[str, Any],
    language: str = "English",
    paper_name: str = ""
) -> Dict[str, Any]:
    """Wrapper for _analyze_single_reference with comprehensive error handling for batch processing."""
    
    try:
        result = await _analyze_single_reference(
            ref_title=ref_title,
            ref_content=ref_content,
            citations=citations,
            chain=chain,
            authors=authors,
            config=config,
            language=language,
            paper_name=paper_name
        )
        # Add ref_title to result for tracking
        result["ref_title"] = ref_title
        return result
        
    except Exception as e:
        logger.error(f"Error analyzing reference '{ref_title}': {e}")
        return {
            "error": str(e),
            "ref_title": ref_title,
            "reading_priority_score": 5,
            "user_specific_guidance": "Analysis error occurred." if language == "English" else "An analysis error occurred."
        }

@traceable(name="Reference Verification Agent", tags=["agent"])
async def reference_verification_agent_node(
    state: AgentState, 
    language: str = "English",
    user_level: str | None = None,
    analysis_focus: str | None = None,
    target_audience: str | None = None,
    user_prompt: str | None = None,
    model_name: str = "standard"
) -> dict:
    """
    ## ReferenceVerificationAgent: Comprehensive analysis by referenced paper with parallel processing
    
    Performs comprehensive analysis using LLM for each referenced paper and
    provides customized reading guides tailored to user level.
    Uses parallel processing similar to sentence verification agent for improved performance.
    
    Args:
        state: Current agent state
        language: Language for writing analysis (default: "English")
        user_level: The user's expertise level (e.g., 'Beginner', 'Expert').
        analysis_focus: The primary focus of the analysis (e.g., 'Methodology').
        target_audience: The intended audience for the report (e.g., 'Reviewer').
        user_prompt: Custom user-provided prompt for evaluation criteria.
        model_name: The name of the model to use for analysis (default: "standard").
    """
    paper_name = state.get("current_paper_name")
    if not paper_name:
        error_msg = "Error: Paper name not specified."
        logger.error(error_msg)
        state['messages'].append(AIMessage(content=error_msg))
        return state

    processed_citations = state.get("processed_citations")
    if not processed_citations:
        error_msg = "Error: Processed citations not found in state."
        logger.error(error_msg)
        state['messages'].append(AIMessage(content=error_msg))
        return state

    # --- Configuration handling ---
    # Use values from the frontend if they exist, otherwise use defaults.
    config = {
        "user_level": user_level or REFERENCE_ANALYSIS_CONFIG.get("user_level", "Expert"),
        "target_audience": target_audience or REFERENCE_ANALYSIS_CONFIG.get("target_audience", "Reviewer"),
        "analysis_focus": analysis_focus or REFERENCE_ANALYSIS_CONFIG.get("analysis_focus", "Comprehensive"),
        "evaluation_criteria": user_prompt or REFERENCE_ANALYSIS_CONFIG.get("evaluation_criteria", "")
    }
    logger.info(f"Reference analysis starting with config: {config} and model '{model_name}'")


    try:
        # Organize citations by referenced paper
        citations_by_reference = _organize_citations_by_reference(processed_citations)
        
        if not citations_by_reference:
            state['messages'].append(AIMessage(content="No valid citations found to analyze."))
            return state
        
        logger.info(f"Starting to load reference paper content for {len(citations_by_reference)} referenced papers...")
        
        # Load referenced paper content in parallel
        async def load_reference_content(ref_title: str, authors: List[str]) -> tuple:
            """Load content for a single referenced paper"""
            ref_paper_dir = await _find_paper_directory(ref_title)
            if ref_paper_dir:
                ref_md_path = ref_paper_dir / f"{ref_paper_dir.name}.md"
                if ref_md_path.is_file():
                    ref_content = await _read_file_async(ref_md_path)
                    logger.info(f"Successfully loaded content for referenced paper: {ref_title}")
                    return ref_title, {
                        "content": ref_content,
                        "authors": authors
                    }
                else:
                    logger.warning(f"Markdown file not found for referenced paper: {ref_title}")
            else:
                logger.warning(f"Directory not found for referenced paper: {ref_title}")
            return ref_title, None
        
        # Create tasks for loading reference contents
        content_loading_tasks = []
        for result in processed_citations.get("results", []):
            # Skip if not processed or if the core analysis 'intent' information is missing.
            if not result.get("processed") or "intent_category" not in result:
                continue
            ref_title = result.get('ref_title')
            if ref_title and ref_title not in [task[0] for task in content_loading_tasks]:
                content_loading_tasks.append((ref_title, result.get("authors", [])))
        
        # Load all reference contents in parallel
        content_results = await asyncio.gather(*[
            load_reference_content(ref_title, authors) 
            for ref_title, authors in content_loading_tasks
        ])
        
        # Organize loaded contents
        reference_contents = {}
        for ref_title, content_data in content_results:
            if content_data is not None:
                reference_contents[ref_title] = content_data

        # Set up LLM chain
        parser = JsonOutputParser(pydantic_object=ReferenceAnalysis)
        prompt = ChatPromptTemplate.from_template(REFERENCE_ANALYSIS_PROMPT).partial(
            FORMAT_INSTRUCTIONS=parser.get_format_instructions()
        )
        model = model_manager.get_model("standard", override_model_name=model_name)
        chain = prompt | model | parser

        # Create analysis tasks for parallel processing
        analysis_tasks = []
        for ref_title, citations in citations_by_reference.items():
            if ref_title not in reference_contents:
                logger.warning(f"Content not found for reference: {ref_title}")
                continue
                
            task = _analyze_single_reference_with_error_handling(
                ref_title=ref_title,
                ref_content=reference_contents[ref_title]["content"],
                citations=citations,
                chain=chain,
                authors=reference_contents[ref_title]["authors"],
                config=config,
                language=language,
                paper_name=paper_name
            )
            analysis_tasks.append(task)

        if not analysis_tasks:
            state['messages'].append(AIMessage(content="No valid references found for analysis."))
            return state

        # Execute analysis in batches with controlled delays
        # Execute analysis in batches with controlled delays
        # [MODIFIED] Relaxed limits as per user request
        batch_size = 50
        delay_seconds = 0
        
        logger.info(f"Starting parallel reference analysis for {len(analysis_tasks)} papers...")
        analysis_results = await _run_analysis_in_batches(analysis_tasks, batch_size, delay_seconds)
        
        # Organize results by ref_title
        reference_analyses = {}
        for result in analysis_results:
            ref_title = result.get("ref_title")
            if ref_title:
                result_copy = result.copy()
                result_copy.pop("ref_title", None)
                reference_analyses[ref_title] = result_copy

        # Prepare final output object
        output = {
            "metadata": {
                "paper_name": paper_name,
                "analysis_timestamp": datetime.datetime.now().isoformat(),
                "analysis_language": language,
                "user_level": config["user_level"],
                "target_audience": config["target_audience"],
                "analysis_focus": config["analysis_focus"],
                "total_references": len(reference_analyses),
                "total_citations": sum(len(citations) for citations in citations_by_reference.values()),
                "batch_processing": {
                    "batch_size": batch_size,
                    "delay_seconds": delay_seconds,
                    "total_batches": math.ceil(len(analysis_tasks) / batch_size)
                }
            },
            "reference_analyses": reference_analyses
        }
        
        # Save file asynchronously
        paper_dir = await _find_paper_directory(paper_name)
        if paper_dir:
            output_path = paper_dir / f"{paper_name}_reference_analyses.json"
            await _write_file_async(output_path, json.dumps(output, indent=2, ensure_ascii=False))
            logger.info(f"Reference analysis report saved to {output_path}")
        else:
            logger.warning(f"Paper directory not found for {paper_name}")
        
        state['reference_analyses'] = output
        success_count = sum(1 for analysis in reference_analyses.values() if "error" not in analysis)
        final_message = f"Reference analysis completed. Successfully analyzed {success_count} out of {len(reference_analyses)} papers."
        state['messages'].append(AIMessage(content=final_message))

        return state
        
    except Exception as e:
        error_msg = f"Error during reference analysis for '{paper_name}': {e}"
        logger.error(error_msg, exc_info=True)
        state['messages'].append(AIMessage(content=error_msg))
        return state