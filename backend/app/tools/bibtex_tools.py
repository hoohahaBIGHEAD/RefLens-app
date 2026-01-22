# app/tools/bibtex_tools.py

import asyncio
import json
import logging
import re
from pathlib import Path
from typing import Any, Coroutine, Dict, List, Optional

from langchain_core.language_models import BaseLanguageModel
from langchain_core.output_parsers.json import JsonOutputParser
from langchain_core.prompts import PromptTemplate
from langchain_core.tools import tool

from app.config import PROCESSED_MD_DIR
from app.models import model_manager

logger = logging.getLogger(__name__)

# Porting the core logic from the original ReferenceFinder

# Prompt import (same as before)
try:
    from app.prompts.tasks.bibtex import BIBTEX_EXTRACTOR_PROMPT
except ImportError:
    logger.warning("Could not find BIBTEX_EXTRACTOR_PROMPT in app/prompts.py. Using a temporary prompt.")
    BIBTEX_EXTRACTOR_PROMPT = "..." # Placeholder

# 1. Regex pattern definition
# [MODIFIED] Relaxed pattern: Match any markdown list item as start of reference.
# Supports both '- <span id="...">...' and '- [Key]...' styles.
REFERENCE_ITEM_START_PATTERN = re.compile(r'^\s*-\s+')
SPAN_ID_PATTERN = re.compile(r'<span id="([^"]+)">')

# 2. BibtexJsonParser (same as before)
class BibtexJsonParser(JsonOutputParser):
    def parse(self, text: str) -> Dict[str, Any]:
        try:
            cleaned_text = re.sub(r'^```json\s*|\s*```$', '', text.strip(), flags=re.MULTILINE)
            return super().parse(cleaned_text)
        except json.JSONDecodeError as e:
            logger.warning(f"BibTeX JSON parsing failed: {e}. Original text: {text[:200]}...")
            return {"error": "JSON parsing failed", "original_llm_output": text}

BIBTEX_PROMPT_TEMPLATE = PromptTemplate.from_template(BIBTEX_EXTRACTOR_PROMPT)
BIBTEX_JSON_PARSER = BibtexJsonParser()

# 3. Function to validate and enrich BibTeX entries (newly added)
def validate_and_fix_bibtex_entry(entry: Dict, original_ref_text: str, span_id: Optional[str]) -> Dict:
    """Validates the parsed BibTeX entry and enriches it with additional information like span_id."""
    if not isinstance(entry, dict) or entry.get("error"):
        error_payload = entry if isinstance(entry, dict) else {"error": "LLM response is not a valid dict", "raw_output": str(entry)}
        error_payload["original_reference"] = original_ref_text
        error_payload["span_id"] = span_id
        return error_payload

    result = entry.copy()
    result["original_reference"] = original_ref_text
    result["span_id"] = span_id
    
    # Always unify the authors field into a list
    if "authors" in result and isinstance(result["authors"], str):
        result["authors"] = [author.strip() for author in result["authors"].split(' and ')]
    
    # Try to convert the year field to an integer
    if "year" in result and isinstance(result["year"], str):
        year_match = re.search(r'\d{4}', result["year"])
        if year_match:
            result["year"] = int(year_match.group(0))
        else:
            result["year"] = None # Treat invalid years as None
            
    return result

# 3. Validation and Enrichment Runnable
def _validate_and_enrich_entry(input_data: Dict) -> Dict:
    """RunnableLambda to validate and enrich the LLM output."""
    # input_data comes from the previous step in the chain. 
    # We might need to pass original reference text through the chain somehow.
    # Approach: The chain input should be a dict {"reference": "..."} so we can pass it through.
    
    # Inputs from the chain
    parsed_entry = input_data.get("parsed", {})
    original_ref = input_data.get("original_ref", "")
    span_id = input_data.get("span_id")

    return validate_and_fix_bibtex_entry(parsed_entry, original_ref, span_id)

# 4. Refactored Chain Factory
def create_bibtex_chain(model: BaseLanguageModel) -> Any:
    """
    Creates a unified LangChain Runnable for processing a single reference string.
    
    Chain Structure:
    1. Preprocessing (Extract span_id, clean text)
    2. Generation (Prompt + LLM + Parser)
    3. Post-processing (Enrichment + Validation)
    """
    from langchain_core.runnables import RunnableLambda, RunnablePassthrough

    def _preprocess_ref(reference: str) -> Dict[str, Any]:
        if not reference or not reference.strip():
             return {"reference": "", "span_id": None, "skip": True}
        
        span_id_match = SPAN_ID_PATTERN.search(reference)
        span_id = span_id_match.group(1) if span_id_match else None
        clean_reference = SPAN_ID_PATTERN.sub('', reference).strip()
        
        return {"reference": clean_reference, "span_id": span_id, "original_ref": reference, "skip": False}

    def _call_llm_branch(input_dict: Dict) -> Dict:
        if input_dict.get("skip"):
            return {"parsed": {"error": "Input empty"}, "original_ref": input_dict["original_ref"], "span_id": input_dict["span_id"]}
        
        # Sub-chain for LLM interaction
        llm_chain = BIBTEX_PROMPT_TEMPLATE | model | BIBTEX_JSON_PARSER
        
        try:
            # We must invoke the chain explicitly here or return it? 
            # Ideally this is part of the composition. 
            # Let's use RunnablePassthrough.assign to call LLM while keeping inputs.
            pass
        except Exception:
            pass
        return {} # Placeholder, see actual chain construction below

    # Better Composition:
    # Input: str (reference line)
    # Step 1: Preprocess to Dict -> {"reference": cleaned, "span_id": ..., "original_ref": ...}
    
    preprocess_step = RunnableLambda(_preprocess_ref)
    
    # Step 2: LLM Call 
    # We use .assign to keep the context (span_id, etc.) and add 'parsed' key.
    llm_step = RunnablePassthrough.assign(
        parsed=(
            lambda x: (BIBTEX_PROMPT_TEMPLATE | model | BIBTEX_JSON_PARSER).invoke({"reference": x["reference"]}) 
            if not x.get("skip") else {"error": "Skipped"}
        )
    )
    # Note: .invoke inside lambda makes it synchronous? 
    # No, if we use abatch, RunnableLambda can be async if the function is async.
    # But sticking a synchronous .invoke inside a lambda blocks.
    # The clean way is:
    
    generate_step = (
        BIBTEX_PROMPT_TEMPLATE | model | BIBTEX_JSON_PARSER
    )

    # Branching logic for empty input is tricky in linear chain. 
    # We'll rely on the model handling empty string or handle it in validator.
    # Let's optimize: The chain expects {"reference": ...}.
    
    chain = (
        preprocess_step 
        | RunnablePassthrough.assign(
             parsed=generate_step.with_fallbacks([RunnableLambda(lambda x: {"error": "LLM Failed"})])
          )
        | RunnableLambda(_validate_and_enrich_entry)
    )
    
    return chain

# End of Factory

async def _process_all_references_async(references: List[str], model: BaseLanguageModel) -> List[Dict[str, Any]]:
    """
    [Refactored] Processes all references in parallel using the unified LangChain object.
    """
    # Create the unified chain
    bibtex_chain = create_bibtex_chain(model)
    
    # Use .abatch for efficient parallel processing with implicit rate limiting/concurrency
    # We can set config={"max_concurrency": 10} if needed.
    results = await bibtex_chain.abatch(references, config={"max_concurrency": 20})
    
    return results

# --- END: Porting the core logic from the original ReferenceFinder ---


# @tool
async def preprocess_references_to_bibtex(paper_name: str, model_name: str = "standard") -> str: # Changed to async def
    """
    Receives a list of extracted reference text (`_references.md`) and converts each reference to a structured BibTeX JSON object using LLM, then saves it to a file.
    This task is the first step in the citation processing pipeline (Stage 2) and generates essential data for subsequent tasks.
    It should only be called after `extract_reference_section` tool is completed.

    Args:
        paper_name (str): The name of the paper to process.
        model_name (str): The name of the model to use (default: "standard").
    """
    logger.info(f"Starting BibTeX preprocessing for '{paper_name}' using model '{model_name}'.")
    
    paper_dir = PROCESSED_MD_DIR / paper_name
    references_md_path = paper_dir / f"{paper_name}_references.md"
    bibtex_json_path = paper_dir / f"{paper_name}_references_bibtex.json"

    if bibtex_json_path.exists():
        try:
            existing_data = json.loads(bibtex_json_path.read_text(encoding='utf-8'))
            if existing_data.get("metadata", {}).get("count", 0) > 0:
                message = f"BibTeX file already exists with {existing_data['metadata']['count']} entries. Skipping."
                logger.info(message)
                return message
            else:
                logger.info(f"BibTeX file exists but is empty (count=0). Reprocessing to attempt recovery for '{paper_name}'.")
        except Exception:
             logger.warning(f"BibTeX file exists but is corrupt. Reprocessing '{paper_name}'.")

    if not references_md_path.exists():
        error_msg = f"Error: Could not find reference file ('{references_md_path.name}')."
        return error_msg
        
    try:
        # Reference separation logic modification
        content = references_md_path.read_text(encoding='utf-8')
        lines = content.splitlines()
        
        references = []
        current_ref_lines = []
        for line in lines:
            line_stripped = line.strip()
            if not line_stripped:
                continue
            # Skip title lines
            if line_stripped.startswith('#'):
                continue
            
            # Detect start of a new reference item
            if REFERENCE_ITEM_START_PATTERN.match(line):
                if current_ref_lines: # If previous item exists, save it
                    references.append("\n".join(current_ref_lines))
                current_ref_lines = [line] # Start new item
            elif current_ref_lines: # Append to previous item
                current_ref_lines.append(line)
        
        if current_ref_lines: # Save last item
            references.append("\n".join(current_ref_lines))
        # Reference separation logic modification end

        if not references:
            message = "Reference file contains no content to process."
            logger.warning(message)
            final_json_output = {"metadata": {"count": 0}, "entries": []}
            bibtex_json_path.write_text(json.dumps(final_json_output, indent=2, ensure_ascii=False), encoding='utf-8')
            return message
            
        logger.info(f"Extracted {len(references)} reference items from the file.")
    except Exception as e:
        error_msg = f"Error reading or separating reference file: {e}"
        logger.error(error_msg, exc_info=True)
        return error_msg

    try:
        model = model_manager.get_model("standard", override_model_name=model_name)
        
        # Error correction
        # Use await directly instead of asyncio.run()
        bibtex_entries = await _process_all_references_async(references, model)
        # Error correction end
    
        # JSON saving format modification
        final_json_output = {"metadata": {"count": len(bibtex_entries)}, "entries": bibtex_entries}
        bibtex_json_path.write_text(json.dumps(final_json_output, indent=2, ensure_ascii=False), encoding='utf-8')
        # JSON saving format modification end
        
        success_count = sum(1 for entry in bibtex_entries if "error" not in entry)
        message = (
            f"Completed BibTeX preprocessing for '{paper_name}'. "
            f"Converted {len(bibtex_entries)} entries, of which {success_count} were successfully saved to '{bibtex_json_path.name}'."
        )
        logger.info(message)
        return message
        
    except Exception as e:
        error_msg = f"Exception occurred during BibTeX conversion and saving: {e}"
        logger.error(error_msg, exc_info=True)
        return error_msg
