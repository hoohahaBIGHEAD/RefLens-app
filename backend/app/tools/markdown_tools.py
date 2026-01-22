# app/tools/markdown_tools.py

import re
import json
import logging
from pathlib import Path
from typing import List, Tuple, Optional
from difflib import SequenceMatcher

# from langchain_core.tools import tool
from langchain_core.prompts import PromptTemplate
from langchain_core.language_models import BaseLanguageModel
from langchain_core.output_parsers import StrOutputParser

from app.models import model_manager
from app.config import PROCESSED_MD_DIR
from app.prompts.tasks.toc import TOC_EXTRACTION_PROMPT, TOC_DEPTH_ADJUSTMENT_PROMPT
from app.prompts.tasks.references import REFERENCE_HEADING_DETECTION_PROMPT

logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(name)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

# --- Helper Functions (Not exposed as tools) ---

def _compile_span_pattern():
    """Compiles a regex pattern to find <span id="..."> tags."""
    return re.compile(r'(<span id=\"[^\"]*\"></span>)')

def _extract_spans_from_line(line: str, span_pattern) -> Tuple[List[str], str]:
    """Separates all span tags and the text without tags from a single line."""
    spans = span_pattern.findall(line)
    line_no_spans = span_pattern.sub("", line)
    return spans, line_no_spans

def _similarity(a: str, b: str) -> float:
    """Calculates the similarity between two strings."""
    if not a or not b: return 0.0
    return SequenceMatcher(None, a.strip().upper(), b.strip().upper()).ratio()

def _extract_headings_from_toc_text(toc_text: str) -> List[Tuple[int, str]]:
    """Extracts headings and their levels from the table of contents text."""
    headings = []
    heading_pattern = re.compile(r'^(#+)\s+(.*?)$')
    for line in toc_text.splitlines():
        match = heading_pattern.match(line.strip())
        if match:
            level = len(match.group(1))
            text = match.group(2).strip()
            headings.append((level, text))
    return headings

# --- START: Redesigned logic for detecting reference heading ---
def _detect_reference_heading_from_toc(toc_items: List[dict], model: BaseLanguageModel) -> Optional[str]:
    """
    Detects the reference heading from a list of TOC items.
    It uses all headings in the TOC as context for the LLM to infer.
    """
    if not toc_items:
        logger.warning("Cannot detect reference heading because TOC is empty.")
        return None

    # Provide the full list of headings to the LLM as context (e.g., "# Abstract", "## 1. Introduction", "# References")
    # The 'original' field, which contains the '# heading' format, is best suited for this.
    headings_for_llm = [item.get('original', item.get('content', '')) for item in toc_items]
    headings_text = "\n".join(headings_for_llm)

    prompt = PromptTemplate.from_template(REFERENCE_HEADING_DETECTION_PROMPT)
    chain = prompt | model | StrOutputParser()
    
    try:
        # Get the class name of the model object to be compatible with any model.
        logger.info(f"Starting TOC-based reference heading detection using LLM({type(model).__name__})...")
        result = chain.invoke({"headings": headings_text}).strip().strip("'\"`")
        
        if result and result.upper() != "NOT_FOUND":
            # Verify if the LLM's response is in the actual list of headings, after removing prefixes like '# '.
            # E.g., if LLM returns 'References', check if '# References' is in the actual list.
            for heading_line in headings_for_llm:
                # Separate text content from '# ' or '## ', etc.
                clean_heading_text = re.sub(r'^#+\s*', '', heading_line).strip()
                if clean_heading_text.lower() == result.lower():
                    logger.info(f"LLM detected and verified reference heading: '{clean_heading_text}'")
                    # Return the actual heading text to be used for extraction.
                    return clean_heading_text
            
            logger.warning(f"LLM suggested '{result}', but it's not in the actual list of TOC headings. Assuming reference section was not found.")
        else:
            logger.warning("LLM did not find a reference heading (response: NOT_FOUND or empty).")
        
        return None
    except Exception as e:
        logger.error(f"Error during LLM reference heading detection: {e}", exc_info=True)
        return None

def _extract_references_from_md(md_content: str, reference_heading: str) -> List[str]:
    """Extracts the content of the reference section based on the detected heading."""
    extracted_lines = []
    in_section = False
    # Regex pattern: Match the heading text regardless of the number of '#' characters, case-insensitively.
    # [FIX] Use \s+ to handle any whitespace, and allow for potential trailing characters if they are non-alphanumeric (like basic hygiene)
    # Actually, simpler is better: match line that *contains* the heading surrounded by word boundaries or end of line.
    escaped_heading = re.escape(reference_heading)
    # Pattern: Start of line, Optional #, Whitespace, Heading, Optional Whitespace, End of line
    heading_pattern = re.compile(f"^#*\\s*{escaped_heading}\\s*$", re.IGNORECASE)
    
    lines = md_content.splitlines()
    
    for line in lines:
        if in_section:
            # If the next heading appears (must be same or higher level, but for now any heading), the section ends.
            # But be careful not to trigger on the reference heading itself if we just entered.
            # Simple heuristic: If line starts with # and is NOT the reference heading line (which we already consumed)
            pass 
            # Actually simplest loop:
            if line.strip().startswith('#'):
                 # Check if this is a new section
                 # If it looks like a citation style (e.g. [1]) it's not a header.
                 if not re.match(r'^#+\s*\[\d+\]', line): 
                     break
            extracted_lines.append(line)
        elif heading_pattern.match(line.strip()):
            in_section = True
            extracted_lines.append(line)
            
    return extracted_lines[1:] if extracted_lines else []
# --- END: Redesigned logic for detecting reference heading ---

# --- Agent-Usable Tools ---

# @tool
def relocate_spans_in_file(paper_name: str) -> str:
    """
    Finds footnote `<span id="...">` tags mixed in the markdown body and relocates them to the line immediately above the content.
    This is an essential cleanup step to improve markdown readability and facilitate subsequent processing.
    Should be called after the 'convert_pdf_to_md' tool has completed successfully.

    Args:
        paper_name (str): The name of the paper for which to relocate <span> tags.
    """
    md_path = PROCESSED_MD_DIR / paper_name / f"{paper_name}.md"
    if not md_path.is_file(): return f"Error: Markdown file not found at {md_path}"
    logger.info(f"Relocating spans for {md_path}...")
    try:
        original_content = md_path.read_text(encoding='utf-8')
        md_lines = original_content.splitlines(True)
        span_pattern = _compile_span_pattern()
        processed_lines = []
        span_count = 0
        for line in md_lines:
            spans, line_no_spans = _extract_spans_from_line(line, span_pattern)
            if spans:
                span_count += len(spans)
                for span in spans: processed_lines.append(span + "\n")
                if line_no_spans.strip():
                    if not line_no_spans.endswith('\n'): line_no_spans += '\n'
                    processed_lines.append(line_no_spans)
            else:
                processed_lines.append(line)
        
        md_path.write_text("".join(processed_lines), encoding='utf-8')
        return f"Successfully relocated {span_count} spans in '{md_path.name}'."
    except Exception as e:
        return f"Failed to relocate spans in '{md_path.name}': {e}"

# @tool
def extract_and_process_toc(paper_name: str, model_name: str = "fast") -> str:
    """
    Intelligently extracts the Table of Contents (TOC) from the entire body of a markdown file,
    analyzes its hierarchical structure, and saves it as a JSON file.
    This should be executed after the 'relocate_spans_in_file' tool is complete.
    The output of this tool is used by `update_markdown_headings`.

    Args:
        paper_name (str): The name of the paper from which to extract the TOC.
        model_name (str): The name of the model to use for extraction (default: "fast").
    """
    md_path = PROCESSED_MD_DIR / paper_name / f"{paper_name}.md"
    if not md_path.is_file(): return f"Error: Markdown file not found at {md_path}"
    toc_json_path = md_path.parent / f"{paper_name}_toc.json"
    if toc_json_path.is_file(): return f"TOC already exists for '{paper_name}'. Skipping."
    logger.info(f"Extracting TOC for {md_path} using model '{model_name}'...")
    try:
        md_content = md_path.read_text(encoding='utf-8')
        llm = model_manager.get_model("fast", override_model_name=model_name)
        extract_prompt = PromptTemplate.from_template(TOC_EXTRACTION_PROMPT)
        extract_chain = extract_prompt | llm | StrOutputParser()
        extracted_toc = extract_chain.invoke({"text": md_content})
        logger.info("Step 1: TOC extraction from full text complete.")
        adjust_prompt = PromptTemplate.from_template(TOC_DEPTH_ADJUSTMENT_PROMPT)
        adjust_chain = adjust_prompt | llm | StrOutputParser()
        adjusted_toc = adjust_chain.invoke({"text": extracted_toc})
        logger.info("Step 2: TOC depth adjustment complete.")
        toc_items = [{"level": len(match.group(1)), "content": match.group(2).strip(), "original": match.group(0).strip()} for match in re.finditer(r"^(#+)\s+(.*)", adjusted_toc, re.MULTILINE)]
        result = {"paper_name": paper_name, "adjusted_toc_markdown": adjusted_toc, "toc_items": toc_items}
        toc_json_path.write_text(json.dumps(result, indent=2, ensure_ascii=False), encoding='utf-8')
        message = f"Successfully extracted and processed TOC for '{paper_name}'. Saved to {toc_json_path.name}."
        logger.info(message)
        return message
    except Exception as e:
        error_msg = f"Failed during TOC extraction for '{paper_name}': {e}"
        logger.error(error_msg, exc_info=True)
        return error_msg

# @tool
def update_markdown_headings(paper_name: str) -> str:
    """
    References the TOC JSON file created by 'extract_and_process_toc' to standardize the level (number of '#')
    of all headings in the original markdown file. This ensures consistency in the heading structure throughout the document.
    Should be executed after 'extract_and_process_toc' is complete.

    Args:
        paper_name (str): The name of the paper whose headings need to be updated.
    """
    md_path = PROCESSED_MD_DIR / paper_name / f"{paper_name}.md"
    toc_json_path = md_path.parent / f"{paper_name}_toc.json"
    if not md_path.is_file(): return f"Error: Markdown file not found at {md_path}"
    if not toc_json_path.is_file(): return f"Error: TOC JSON file not found at {toc_json_path}. Run 'extract_and_process_toc' first."
    logger.info(f"Updating headings for {md_path}...")
    try:
        md_content = md_path.read_text(encoding='utf-8')
        toc_data = json.loads(toc_json_path.read_text(encoding='utf-8'))
        toc_info = _extract_headings_from_toc_text(toc_data['adjusted_toc_markdown'])
        result_lines = []
        md_lines = md_content.splitlines(True)
        matched_headings = set()
        for line in md_lines:
            stripped_line = line.strip()
            if not stripped_line.startswith('#'):
                result_lines.append(line)
                continue
            heading_content = re.sub(r'^#+\s*', '', stripped_line)
            best_match_idx = -1; best_match_score = 0.8
            for i, (level, toc_text) in enumerate(toc_info):
                if i in matched_headings: continue
                score = _similarity(heading_content, toc_text)
                if score > best_match_score: best_match_score = score; best_match_idx = i
            if best_match_idx != -1:
                level, text = toc_info[best_match_idx]
                matched_headings.add(best_match_idx)
                new_line = f"{'#' * level} {heading_content}"
                if line.endswith('\n'): new_line += '\n'
                result_lines.append(new_line)
            else:
                result_lines.append(line)
        md_path.write_text("".join(result_lines), encoding='utf-8')
        return f"Successfully updated markdown headings for '{md_path.name}'."
    except Exception as e:
        return f"Failed to update markdown headings for '{paper_name}': {e}"

# --- START: Complete overhaul of the extract_reference_section tool logic ---
# @tool
def extract_reference_section(paper_name: str, model_name: str = "fast") -> str:
    """
    Intelligently finds the 'References' section by reusing the content of the _toc.json file,
    and saves the content of that section into a separate `_references.md` file.
    This should be executed after the 'update_markdown_headings' tool is complete.

    Args:
        paper_name (str): The name of the paper from which to extract the reference section.
        model_name (str): The name of the model to use for extraction (default: "fast").
    """
    md_path = PROCESSED_MD_DIR / paper_name / f"{paper_name}.md"
    toc_json_path = md_path.parent / f"{paper_name}_toc.json"
    output_path = md_path.parent / f"{paper_name}_references.md"

    if not md_path.is_file() or not toc_json_path.is_file():
        return f"Error: Required file (md or toc.json) is missing. Check the previous steps for '{paper_name}'."

    logger.info(f"Extracting reference section for '{paper_name}' using '{toc_json_path.name}' and model '{model_name}'...")

    try:
        md_content = md_path.read_text(encoding='utf-8')
        toc_data = json.loads(toc_json_path.read_text(encoding='utf-8'))
        toc_items = toc_data.get("toc_items", [])
        
        llm = model_manager.get_model("fast", override_model_name=model_name)
        
        # _detect_reference_heading_from_toc now returns Optional[str] without raising an exception.
        reference_heading = _detect_reference_heading_from_toc(toc_items, llm)
        if not reference_heading:
            # Fallback: Manual search for common Reference headings
            logger.info("LLM detection failed. Attempting manual fallback search for 'References'...")
            common_headings = ["References", "Bibliography", "Citations", "Literature Cited"]
            for candidate in common_headings:
                # Check if this candidate exists as a header in the markdown
                match = re.search(f"^#+\s+{re.escape(candidate)}\s*$", md_content, re.MULTILINE | re.IGNORECASE)
                if match:
                    reference_heading = candidate
                    logger.info(f"Fallback search found heading: '{reference_heading}'")
                    break
        
        if not reference_heading:
            # If STILL not found, then give up.
            output_path.write_text("", encoding='utf-8')
            message = f"Warning: Could not find reference heading in '{paper_name}' (LLM & Fallback failed). Created empty reference file."
            logger.warning(message)
            return message

        # Proceed with file extraction and saving only if the reference heading is found.
        references = _extract_references_from_md(md_content, reference_heading)
        
        if not references:
            message = f"Warning: Found heading '{reference_heading}' in '{paper_name}', but the section contains no content."
            logger.warning(message)
            # You can create an empty file even if there is no content. Here, we just move on.
            return message

        output_path.write_text("\n".join(references), encoding='utf-8')
        
        message = f"Successfully extracted {len(references)} lines of references for '{paper_name}' to '{output_path.name}'."
        logger.info(message)
        return message

    except Exception as e:
        # Handle other unexpected errors
        error_msg = f"An unexpected error occurred during reference extraction ('{paper_name}'): {e}"
        logger.error(error_msg, exc_info=True)
        # Return the error message to prevent the pipeline from stopping.
        return error_msg
# --- END: Complete overhaul of the extract_reference_section tool logic ---
