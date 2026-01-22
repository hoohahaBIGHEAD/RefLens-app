import json
import logging
import re
from pathlib import Path
from typing import Any, Dict, List

from langchain_core.tools import tool

from app.config import PROCESSED_MD_DIR

logger = logging.getLogger(__name__)

INVALID_FILENAME_CHARS_PATTERN = re.compile(r'[\\/:*?"<>|]+')

def _sanitize_filename(name: str) -> str:
    """Removes or replaces characters that are invalid in file/folder names."""
    sanitized = INVALID_FILENAME_CHARS_PATTERN.sub(' ', name)
    sanitized = re.sub(r'\s+', ' ', sanitized).strip().strip('. ')
    return sanitized

def _generate_paper_filename(bibtex_entry: Dict[str, Any]) -> str:
    """
    Generates a standardized filename string from a BibTeX entry.
    The format is "Paper Title (Year FirstAuthorFullName)".
    """
    if not isinstance(bibtex_entry, dict) or bibtex_entry.get("error"):
        return f"Invalid_Reference_{_sanitize_filename(str(bibtex_entry.get('original_reference', ''))[:50])}"

    title = bibtex_entry.get("title", "Untitled Paper")
    year = bibtex_entry.get("year", "Unknown Year")
    authors = bibtex_entry.get("authors", [])
    arxiv_id = bibtex_entry.get("arxiv_id")

    # Modified logic for extracting first author's name ('Last' -> 'Fullname')
    first_author_fullname = "Unknown Author"
    if authors and isinstance(authors, list) and authors[0]:
        raw_name = authors[0].strip()
        if ',' in raw_name:
            # Convert "Last, First" format to "First Last"
            parts = [p.strip() for p in raw_name.split(',', 1)]
            if len(parts) == 2:
                first_author_fullname = f"{parts[1]} {parts[0]}"
            else:
                # If the comma format is unexpected, use the original string
                first_author_fullname = raw_name
        else:
            # Use "First Last" format as is
            first_author_fullname = raw_name
    # Modified logic end

    sanitized_title = _sanitize_filename(title)
    # Also change the variable name to match its meaning (lastname -> fullname)
    sanitized_author_fullname = _sanitize_filename(first_author_fullname)
    sanitized_year = _sanitize_filename(str(year))
    
    # Final filename generation: "Title (Year FullAuthorName)" format
    filename = f"{sanitized_title} ({sanitized_year} {sanitized_author_fullname})"
    
    # Add arXiv ID if it exists
    if arxiv_id:
        filename += f" {arxiv_id}"

    return filename

# @tool
def generate_reference_search_queries(paper_name: str) -> str:
    """
    Reads a BibTeX JSON file, generates standardized search queries (in filename format) for each reference,
    and saves them to a separate file. The generated format is "Paper Title (Year FirstAuthorFullName)".
    These queries are used for subsequent internet searches and crawling. This tool should be run after
    'preprocess_references_to_bibtex' is complete.

    Args:
        paper_name (str): The name of the paper to process.
    """
    logger.info(f"Starting search query generation for '{paper_name}'.")
    
    paper_dir = PROCESSED_MD_DIR / paper_name
    bibtex_json_path = paper_dir / f"{paper_name}_references_bibtex.json"
    output_path = paper_dir / f"{paper_name}_references_search_queries.md"

    if output_path.exists():
        if output_path.stat().st_size > 0:
            message = f"Search query file already exists: '{output_path.name}'. Skipping."
            logger.info(message)
            return message
        else:
            logger.info(f"Search query file exists but is empty. Reprocessing '{paper_name}'.")

    if not bibtex_json_path.exists():
        error_msg = f"Error: BibTeX file ('{bibtex_json_path.name}') not found. 'preprocess_references_to_bibtex' must be run first."
        logger.error(error_msg)
        return error_msg

    try:
        data = json.loads(bibtex_json_path.read_text(encoding='utf-8'))
        bibtex_entries = data.get("entries", [])
        
        if not bibtex_entries:
            message = "No entries to process in the BibTeX file."
            logger.warning(message)
            output_path.write_text("", encoding='utf-8') # Create an empty file
            return message

        search_queries = [_generate_paper_filename(entry) for entry in bibtex_entries]
        
        output_path.write_text("\n".join(search_queries), encoding='utf-8')
        
        message = f"Generated {len(search_queries)} search queries and saved them to '{output_path.name}'."
        logger.info(message)
        return message

    except Exception as e:
        error_msg = f"An error occurred during search query generation: {e}"
        logger.error(error_msg, exc_info=True)
        return error_msg