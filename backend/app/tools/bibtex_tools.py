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
# Assumes each reference item starts with '- <span...' or '<span...'
REFERENCE_ITEM_START_PATTERN = re.compile(r'^\s*(?:-\s*)?<span id="[^"]+">')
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

# 4. Enhanced asynchronous processing logic
async def _process_single_ref_to_bibtex(reference: str, chain: Coroutine) -> Dict[str, Any]:
    """Converts a single reference to BibTeX JSON and returns it along with the extracted span_id."""
    if not reference or not reference.strip():
        return {"error": "Input reference is empty.", "original_reference": reference}
    
    span_id_match = SPAN_ID_PATTERN.search(reference)
    span_id = span_id_match.group(1) if span_id_match else None
    
    # Remove span tags to pass only clean text to the LLM
    clean_reference = SPAN_ID_PATTERN.sub('', reference).strip()

    try:
        # Assuming get_format_instructions() is already included in the prompt
        response = await chain.ainvoke({"reference": clean_reference})
        # Process the result through the validation and enrichment function
        validated_response = validate_and_fix_bibtex_entry(response, reference, span_id)
        return validated_response
    except Exception as e:
        logger.error(f"Async task error during BibTeX conversion: {e}", exc_info=True)
        return validate_and_fix_bibtex_entry({"error": f"LLM call failed: {e}"}, reference, span_id)

async def _process_all_references_async(references: List[str], model: BaseLanguageModel) -> List[Dict[str, Any]]:
    chain = BIBTEX_PROMPT_TEMPLATE | model | BIBTEX_JSON_PARSER
    tasks = [_process_single_ref_to_bibtex(ref, chain) for ref in references]
    results = await asyncio.gather(*tasks)
    return results

# --- END: Porting the core logic from the original ReferenceFinder ---


@tool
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
        message = f"BibTeX file already exists: '{bibtex_json_path.name}'. Skipping."
        logger.info(message)
        return message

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
