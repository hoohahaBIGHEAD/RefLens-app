# app/utils/name_matching_utils.py

import logging
import re
import nltk
import threading  # Import the threading library
from typing import List, Optional, Dict

from nltk.corpus import stopwords
from nltk.tokenize import word_tokenize
from nltk.metrics.distance import edit_distance

logger = logging.getLogger(__name__)


# --- START: Thread-Safe NLTK resource loading logic implementation ---
_nltk_lock = threading.Lock()
_nltk_resources_ensured = False

def ensure_nltk_resources():
    """
    [Thread-Safe] Ensures that all necessary NLTK resources are downloaded and ready.
    Uses threading.Lock to prevent race conditions in a multi-threaded environment.
    """
    global _nltk_resources_ensured
    # If the check is already complete, exit the function quickly to avoid unnecessary lock acquisition.
    if _nltk_resources_ensured:
        return

    # Lock to allow only one thread to execute this block at a time.
    with _nltk_lock:
        # After acquiring the lock, re-check if another thread has already completed initialization.
        if _nltk_resources_ensured:
            return

        logger.info("Verifying NLTK resources (thread-safe initialization)...")
        try:
            # Remove the 'quiet' argument that was causing a TypeError.
            nltk.data.find('tokenizers/punkt')
        except LookupError:
            logger.info("Downloading NLTK resource: punkt")
            nltk.download('punkt', quiet=True)
        try:
            # Remove the 'quiet' argument that was causing a TypeError.
            nltk.data.find('corpora/stopwords')
        except LookupError:
            logger.info("Downloading NLTK resource: stopwords")
            nltk.download('stopwords', quiet=True)

        # Once all resources are successfully prepared, set the flag to True.
        _nltk_resources_ensured = True
        logger.info("NLTK resources are ready for parallel processing.")

# Run this only once when the module is imported to prepare resources in advance.
ensure_nltk_resources()
# --- END: Thread-Safe NLTK resource loading logic implementation ---


def _parse_paper_string(name: str) -> Dict[str, Optional[str]]:
    """Parses a paper name string into 'title', 'year', 'author', and 'ID'."""
    # Remove .pdf extension if it exists
    name = name.rsplit('.pdf', 1)[0]

    parentheses_pattern = re.compile(r'\s*\((?P<year>\d{4})\s+(?P<author>.+?)\)\s*')
    id_pattern = re.compile(r'\s*(?P<id>\d{4}\.\d{4,5}(?:v\d+)?)$')

    title = name
    year, author, paper_id = None, None, None

    id_match = id_pattern.search(title)
    if id_match:
        paper_id = id_match.group('id')
        title = id_pattern.sub('', title).strip()

    parentheses_match = parentheses_pattern.search(title)
    if parentheses_match:
        year = parentheses_match.group('year')
        author = parentheses_match.group('author').strip()
        title = parentheses_pattern.sub('', title).strip()

    return {"title": title.strip(), "year": year, "author": author, "id": paper_id}


def find_best_nltk_match(new_name: str, existing_names: List[str], threshold: float = 0.8) -> Optional[str]:
    """
    [Advanced] Finds the most similar paper name based on multi-dimensional features (title, author, year, ID).
    """
    if not existing_names:
        return None

    stop_words = set(stopwords.words('english'))

    query_parts = _parse_paper_string(new_name)
    norm_query_title = normalize_text(query_parts['title'])
    norm_query_author = normalize_text(query_parts['author'])

    best_match_filename = None
    best_similarity = 0.0

    logger.debug(f"Attempting match: '{new_name}' -> Searching among {len(existing_names)} candidates")

    for old_name_with_ext in existing_names:
        candidate_parts = _parse_paper_string(old_name_with_ext)

        norm_cand_title = normalize_text(candidate_parts['title'])
        dist = edit_distance(norm_query_title, norm_cand_title)
        max_len = max(len(norm_query_title), len(norm_cand_title)) or 1
        title_similarity = (1 - dist / max_len) * 0.7

        norm_cand_author = normalize_text(candidate_parts['author'])
        dist = edit_distance(norm_query_author, norm_cand_author)
        max_len = max(len(norm_query_author), len(norm_cand_author)) or 1
        author_similarity = (1 - dist / max_len) * 0.2 if norm_query_author and norm_cand_author else 0.0

        year_similarity = 0.1 if query_parts['year'] and query_parts['year'] == candidate_parts['year'] else 0.0
        total_similarity = title_similarity + author_similarity + year_similarity

        if query_parts['id'] and query_parts['id'] == candidate_parts['id']:
            total_similarity = 1.0
        
        if total_similarity > best_similarity:
            best_similarity = total_similarity
            best_match_filename = old_name_with_ext

    if best_match_filename and best_similarity >= threshold:
        logger.info(f"Paper name match successful: '{new_name}' -> '{best_match_filename}' (Overall similarity: {best_similarity:.4f})")
        return best_match_filename
    else:
        logger.warning(f"Paper name match failed: '{new_name}' (Best similarity: {best_similarity:.4f}, Threshold: {threshold})")
        return None


def normalize_text(text: Optional[str]) -> str:
    """
    Normalizes text by removing non-alphanumeric characters, converting to lowercase, 
    and removing stop words.
    """
    if not text:
        return ""
    
    # Ensure NLTK resources are ready before using them
    ensure_nltk_resources()
    
    stop_words = set(stopwords.words('english'))
    text = re.sub(r'[^\w\s]', ' ', text)
    tokens = word_tokenize(text.lower())
    return " ".join([w for w in tokens if w.isalpha() and w not in stop_words and len(w) > 1])