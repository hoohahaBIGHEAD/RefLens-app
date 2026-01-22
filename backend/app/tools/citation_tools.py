# app/tools/citation_tools.py

import json
import logging
from pathlib import Path

from langchain_core.tools import tool
from app.config import PROCESSED_MD_DIR
from app.utils.citation_utils import extract_and_save_citations # Import the new utility

logger = logging.getLogger(__name__)

# @tool
def extract_citation_details(paper_name: str) -> str:
    """
    [New] Based on the markdown file and BibTeX JSON file, finds the actual citations in the text
    and creates a structured `_citations.json` file.
    This tool is an essential preliminary step for generating the final report.

    Args:
        paper_name (str): The name of the paper from which to extract citations.
    """
    paper_dir = PROCESSED_MD_DIR / paper_name
    md_path = paper_dir / f"{paper_name}.md"
    bibtex_path = paper_dir / f"{paper_name}_references_bibtex.json"
    json_output_path = paper_dir / f"{paper_name}_citations.json"

    if not md_path.is_file():
        return f"Error: Markdown file not found at {md_path}"
    if not bibtex_path.is_file():
        return f"Error: BibTeX JSON file not found at {bibtex_path}. Run 'preprocess_references_to_bibtex' first."
    if json_output_path.exists():
        return f"Citation JSON file for '{paper_name}' already exists. Skipping."

    try:
        md_content = md_path.read_text(encoding="utf-8")
        bibtex_data = json.loads(bibtex_path.read_text(encoding="utf-8"))
        bibtex_entries = bibtex_data.get("entries", [])

        success, message = extract_and_save_citations(
            paper_name=paper_name,
            paper_dir=paper_dir,
            md_content=md_content,
            bibtex_entries=bibtex_entries
        )
        return message

    except Exception as e:
        error_msg = f"Failed to execute extract_citation_details tool for '{paper_name}': {e}"
        logger.error(error_msg, exc_info=True)
        return error_msg