# app/utils/citation_utils.py

import re
import json
import logging
from typing import List, Dict, Tuple, Any, Optional
from pathlib import Path

logger = logging.getLogger(__name__)

def create_reference_maps(bibtex_entries: List[Dict]) -> Tuple[Dict[str, str], Dict[str, Dict]]:
    """
    Creates dictionaries mapping span_ids to reference numbers (ref_num) based on a list of BibTeX entries.
    """
    span_id_to_ref_num_map = {}
    ref_num_to_bib_entry_map = {}
    processed_span_ids = set()
    ref_num_counter = 1

    for entry in bibtex_entries:
        if not isinstance(entry, dict) or entry.get("error"):
            continue

        span_id = entry.get("span_id")
        if span_id and span_id not in processed_span_ids:
            ref_num_str = str(ref_num_counter)
            entry["assigned_ref_num"] = ref_num_str

            span_id_to_ref_num_map[span_id] = ref_num_str
            ref_num_to_bib_entry_map[ref_num_str] = entry
            processed_span_ids.add(span_id)
            ref_num_counter += 1
        elif span_id:
            logger.warning(f"Duplicate span_id '{span_id}' detected. Skipping mapping.")

    logger.info(f"Created reference maps: {len(span_id_to_ref_num_map)} entries mapped from {len(bibtex_entries)} bibtex entries.")
    return span_id_to_ref_num_map, ref_num_to_bib_entry_map

def _parse_md_for_citations(md_text: str) -> List[Dict[str, Any]]:
    """Parses the markdown document and returns a list of text blocks per section, excluding latter sections like 'References'."""
    lines = md_text.split('\n')
    heading_pat = re.compile(r'^(#+)\s+(.*)$')
    skip_section_pat = re.compile(r'\b(references?|bibliography|acknowledgements?|appendix|appendices)\b', re.IGNORECASE)
    sections = []
    current_section = {"depth": 0, "title": "Prologue", "blocks": []}
    in_skip_section = False

    for line in lines:
        head_m = heading_pat.match(line)
        if head_m:
            if current_section["blocks"] and not in_skip_section:
                sections.append(current_section)
            hashes, title = head_m.groups()
            current_section = {"depth": len(hashes), "title": title.strip(), "blocks": []}
            in_skip_section = bool(skip_section_pat.search(title))
        elif not in_skip_section and line.strip():
            current_section["blocks"].append(line)
    
    if current_section["blocks"] and not in_skip_section:
        sections.append(current_section)
        
    return sections

def _split_into_sentences(text: str) -> List[str]:
    """Splits text into sentences."""
    text = re.sub(r'(?<!\w)e\.g\.', 'e.g', text, flags=re.IGNORECASE)
    text = re.sub(r'(?<!\w)i\.e\.', 'i.e', text, flags=re.IGNORECASE)
    text = re.sub(r'et al\.', 'et al', text, flags=re.IGNORECASE)
    # Prevent incorrect sentence splitting due to periods inside markdown links
    temp_placeholder = "DOT_PLACEHOLDER"
    text = re.sub(r'(\[[^\]]+)(\.)([^\]]+\])', rf'\1{temp_placeholder}\3', text)
    sentences = re.split(r'(?<=[.?!])\s+(?=[A-Z"\'(])', text)
    return [s.replace(temp_placeholder, '.').strip() for s in sentences if s.strip()]

def _find_span_ids_in_text(text: str) -> List[str]:
    """Finds and extracts span_ids in the format `(#page-x-y)` from the text in order."""
    return re.findall(r'\(#([a-zA-Z0-9_-]+)\)', text)

def _find_citations_by_text(sentence: str, bibtex_entries: List[Dict], ref_num_to_bib_entry_map: Dict) -> List[str]:
    """
    Fallback method: Finds citations in text by matching Author/Year patterns when span_ids are missing.
    Matches formats like: (Author et al., Year), (Author, Year), (Author & Author, Year)
    """
    found_ref_nums = set()
    
    # 1. Extract potential citation markers from text
    # Pattern A: (Author, Year) or (Author et al., 20XX)
    parenthetical_cites = re.findall(r'\(([^)]*\d{4}[^)]*)\)', sentence)
    
    # Pattern B: [N] or [N, M] numeric citations (common in CS/Engineering)
    numeric_cites = re.findall(r'\[([\d,\s]+)\]', sentence)
    
    # Process Parenthetical Citations (Author/Year)
    for marker in parenthetical_cites:
        for ref_num, entry in ref_num_to_bib_entry_map.items():
            if not isinstance(entry, dict): continue
            try:
                year = str(entry.get("year", ""))
                authors = entry.get("authors", [])
                if not year or not authors: continue
                
                # Check Year matches
                if year not in marker: continue
                # Check Author matches
                first_author = authors[0]
                surname = first_author.split()[-1]
                if surname.lower() in marker.lower():
                    found_ref_nums.add(ref_num)
            except Exception: pass

    # Process Numeric Citations [1], [1, 2]
    # This assumes 'ref_num' in map corresponds to the number in brackets.
    # Note: 'ref_num_to_bib_entry_map' keys are "1", "2"... assigned sequentially based on BibTeX order.
    # If the paper is numeric style, the Reference list usually starts with [1]... which matches our BibTeX order (usually).
    for marker in numeric_cites:
        # distinct numbers in the bracket
        numbers = re.split(r'[,\s]+', marker)
        for num_str in numbers:
            if num_str in ref_num_to_bib_entry_map:
                found_ref_nums.add(num_str)
                
    return list(found_ref_nums)

def extract_and_save_citations(
    paper_name: str, 
    paper_dir: Path, 
    md_content: str, 
    bibtex_entries: List[Dict]
) -> Tuple[bool, str]:
    """
    Core logic to extract citations from the markdown body and BibTeX info, and save to a file.
    """
    json_output_path = paper_dir / f"{paper_name}_citations.json"
    
    # 1. Create reference maps from BibTeX info
    span_id_to_ref_num_map, ref_num_to_bib_entry_map = create_reference_maps(bibtex_entries)
    
    # [MODIFIED] Allow proceeding without spans if we have bibtex entries (Fallback Mode)
    use_text_fallback = False
    if not span_id_to_ref_num_map and bibtex_entries:
        logger.warning(f"No valid span_ids found. Enabling Text-Based Citation Matching fallback for '{paper_name}'.")
        use_text_fallback = True
        # Populate ref_num_to_bib_entry_map manually if create_reference_maps skipped them
        if not ref_num_to_bib_entry_map:
             for i, entry in enumerate(bibtex_entries):
                 if not isinstance(entry, dict) or entry.get("error"): continue
                 ref_num = str(i + 1)
                 entry["assigned_ref_num"] = ref_num
                 ref_num_to_bib_entry_map[ref_num] = entry

    if not ref_num_to_bib_entry_map:
         return False, "Error: No valid references found to map. Cannot extract citation details."

    # 2. Parse markdown
    sections = _parse_md_for_citations(md_content)
    
    # 3. Extract citations and structure data
    all_cited_sentences = []
    for section in sections:
        content_block = "\n".join(section['blocks'])
        sentences = _split_into_sentences(content_block)
        
        for sentence in sentences:
            if use_text_fallback:
                 ref_nums_in_sentence = _find_citations_by_text(sentence, bibtex_entries, ref_num_to_bib_entry_map)
            else:
                span_ids_in_sentence = _find_span_ids_in_text(sentence)
                if not span_ids_in_sentence:
                    continue
                ref_nums_in_sentence = [span_id_to_ref_num_map[sid] for sid in span_ids_in_sentence if sid in span_id_to_ref_num_map]
            
            if not ref_nums_in_sentence:
                continue
            
            # De-duplicate references
            ref_nums_in_sentence = list(set(ref_nums_in_sentence))
            
            refs_object = {ref_num: ref_num_to_bib_entry_map.get(ref_num) for ref_num in ref_nums_in_sentence}

            all_cited_sentences.append({
                "section": section.get('title', 'Unknown Section'),
                "section_depth": section.get('depth', 0),
                "text": sentence,
                "refs": refs_object
            })
    
    # 4. Save JSON file
    with open(json_output_path, "w", encoding="utf-8") as f:
        json.dump({"citations": all_cited_sentences}, f, ensure_ascii=False, indent=2)
    
    message = f"Successfully extracted {len(all_cited_sentences)} citation details for '{paper_name}'."
    if use_text_fallback:
        message += " (Used Text-Based Matching Fallback)."
        
    if len(all_cited_sentences) == 0:
        message += " (Warning: No citation sentences were found in the document body)."
    
    logger.info(message)
    return True, message