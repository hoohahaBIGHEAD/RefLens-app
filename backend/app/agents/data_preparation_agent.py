# app/agents/data_preparation_agent.py

import logging
import re
import os
from pathlib import Path
import concurrent.futures
from typing import List, Dict, Optional

from langchain_core.runnables import Runnable
from langchain_core.messages import AIMessage, BaseMessage

from app.state import AgentState
from app.config import PDF_SOURCE_DIR, CRAWLED_REF_DIR, PROCESSED_MD_DIR
from app.utils.name_matching_utils import find_best_nltk_match

# 1단계 처리에 필요한 모든 도구를 직접 import 합니다.
from app.tools.preparation_tools import convert_pdf_to_md
from app.tools.markdown_tools import (
    relocate_spans_in_file,
    extract_and_process_toc,
    update_markdown_headings,
    extract_reference_section,
)
# --- START: 함수명 변경에 따른 import 수정 ---
from app.tools.file_tools import (
    get_cited_papers_for_processing,
    read_stage1_status_file,
    write_stage1_status_file
)
# --- END: 함수명 변경에 따른 import 수정 ---

logger = logging.getLogger(__name__)

# Set the number of concurrent workers for parallel processing
MAX_WORKERS = 8

def _execute_single_paper_pipeline(paper_name_from_query: str) -> Dict[str, any]:
    """
    [Final] Sequentially executes the entire Stage 1 preprocessing pipeline for a single paper.
    1. First, establish the 'Canonical Name'.
    2. Check the processing status using the 'Canonical Name' and decide whether to skip.
    3. Consistently use the 'Canonical Name' for all subsequent tasks.
    4. Finally, return both the 'query name' and 'canonical name' together to update the state map.
    """
    name_for_error_report = paper_name_from_query
    canonical_paper_name = ""
    try:
        # 1. Establish 'Canonical Name' (perform this first)
        logger.debug(f"Finding the actual PDF file path for [{paper_name_from_query}]...")
        search_dirs = [PDF_SOURCE_DIR, CRAWLED_REF_DIR]
        all_pdfs_on_disk = []
        for sdir in search_dirs:
            if sdir.exists():
                all_pdfs_on_disk.extend([f.name for f in sdir.glob("*.pdf")])

        actual_filename = find_best_nltk_match(paper_name_from_query, all_pdfs_on_disk, threshold=0.85)

        if not actual_filename:
            raise FileNotFoundError(f"Could not find the PDF file corresponding to '{paper_name_from_query}' in local directories.")

        canonical_paper_name = Path(actual_filename).stem
        name_for_error_report = canonical_paper_name
        
        if canonical_paper_name != paper_name_from_query:
            logger.info(f"Canonical name established: '{paper_name_from_query}' -> '{canonical_paper_name}'")

        # 2. Check status and decide to skip using the 'Canonical Name'
        # --- START: Apply function name change ---
        status = read_stage1_status_file(canonical_paper_name)
        # --- END: Apply function name change ---
        pipeline_steps = {k: v for k, v in status.items() if k in ['converted', 'spans_relocated', 'toc_extracted', 'headings_updated', 'reference_section_extracted']}
        
        if all(pipeline_steps.values()):
             logger.info(f"SKIPPING: '{canonical_paper_name}' has already completed all Stage 1 processing.")
             return {
                 "query_name": paper_name_from_query, 
                 "canonical_name": canonical_paper_name, 
                 "status": "skipped"
             }
        
        logger.info(f"PIPELINE START: Starting Stage 1 MD conversion for '{canonical_paper_name}'.")
        
        # 3. Execute pipeline (all tasks use 'canonical_paper_name')
        if not status.get('converted'):
            result = convert_pdf_to_md.invoke({"pdf_name": canonical_paper_name})
            if "Error" in result: raise Exception(f"PDF to MD conversion failed: {result}")
            # --- START: Apply function name change ---
            status['converted'] = True; write_stage1_status_file(canonical_paper_name, status)
            # --- END: Apply function name change ---
            logger.info(f"[{canonical_paper_name}] 1/5 - PDF conversion complete.")

        if not status.get('spans_relocated'):
            result = relocate_spans_in_file.invoke({"paper_name": canonical_paper_name})
            if "Failed" in result: raise Exception(f"Span tag relocation failed: {result}")
            # --- START: Apply function name change ---
            status['spans_relocated'] = True; write_stage1_status_file(canonical_paper_name, status)
            # --- END: Apply function name change ---
            logger.info(f"[{canonical_paper_name}] 2/5 - Span tag relocation complete.")
        
        if not status.get('toc_extracted'):
            result = extract_and_process_toc.invoke({"paper_name": canonical_paper_name})
            if "Failed" in result: raise Exception(f"TOC extraction failed: {result}")
            # --- START: Apply function name change ---
            status['toc_extracted'] = True; write_stage1_status_file(canonical_paper_name, status)
            # --- END: Apply function name change ---
            logger.info(f"[{canonical_paper_name}] 3/5 - TOC extraction complete.")

        if not status.get('headings_updated'):
            result = update_markdown_headings.invoke({"paper_name": canonical_paper_name})
            if "Failed" in result: raise Exception(f"Heading update failed: {result}")
            # --- START: Apply function name change ---
            status['headings_updated'] = True; write_stage1_status_file(canonical_paper_name, status)
            # --- END: Apply function name change ---
            logger.info(f"[{canonical_paper_name}] 4/5 - Heading update complete.")

        if not status.get('reference_section_extracted'):
            result = extract_reference_section.invoke({"paper_name": canonical_paper_name})
            if "Error" in result: raise Exception(f"Reference section extraction failed: {result}")
            # --- START: Apply function name change ---
            status['reference_section_extracted'] = True; write_stage1_status_file(canonical_paper_name, status)
            # --- END: Apply function name change ---
            logger.info(f"[{canonical_paper_name}] 5/5 - Reference section extraction complete.")

        logger.info(f"PIPELINE SUCCESS: Stage 1 MD conversion for '{canonical_paper_name}' completed successfully.")
        return {
            "query_name": paper_name_from_query,
            "canonical_name": canonical_paper_name,
            "status": "success"
        }

    except Exception as e:
        logger.error(f"PIPELINE FAILED: Error processing '{name_for_error_report}': {e}", exc_info=False)
        return {
            "query_name": paper_name_from_query,
            "canonical_name": name_for_error_report,
            "status": "failed",
            "error": str(e)
        }

def data_preparation_agent_node(state: AgentState, agent_runnable: Runnable = None) -> dict:
    """
    ## Data_Preparation_Agent: Stage 1 Document Preprocessing Expert (Single/Batch Capable)

    **Identity and Mission:**
    This agent is a specialist dedicated to 'Stage 1: Document Preprocessing' and also serves as an
    efficient **'Batch Job Orchestrator'** for large-scale tasks.
    It has the flexibility to handle both single paper processing and batch processing for all cited papers
    by understanding the user's request intent.

    **Core Functionality and Operating Method (Dual Mode):**
    When invoked, the agent analyzes the user's last request to operate in either 'Single Mode' or 'Batch Mode'.

    **1. Single Mode:**
    - **Trigger:** When the user's request does not contain keywords like 'cited by', 'references', etc.
    - **Action:** Executes the Stage 1 preprocessing pipeline (`_execute_single_paper_pipeline`) for the single
      paper specified in `current_paper_name`. If the processing is already complete, it skips the task and
      reports the status.

    **2. Batch Mode:**
    - **Trigger:** When the user's request contains keywords indicating batch processing, such as
      "papers cited by A", "references of A".
    - **Action:**
        a.  Considers `current_paper_name` as the 'source of the job list' and calls the
            `get_cited_papers_for_processing` tool to get the list of cited papers to process.
        b.  Uses `ThreadPoolExecutor` to process up to 4 papers in parallel, utilizing system
            resources efficiently.
        c.  Executes `_execute_single_paper_pipeline` for each paper, automatically skipping already
            processed ones.
        d.  Once all parallel jobs are complete, it consolidates the success/failure/skip results of the
            entire batch job, creates a **'name_mapping' to update the system state**, and returns the final report.
    """
    try:
        last_user_message = ""
        for msg in reversed(state.get('messages', [])):
            msg_type = ""
            if isinstance(msg, BaseMessage): msg_type = msg.type
            elif isinstance(msg, dict) and 'type' in msg: msg_type = msg['type']
            
            if msg_type == 'human':
                if isinstance(msg, BaseMessage): last_user_message = msg.content
                elif isinstance(msg, dict): last_user_message = msg.get('content', '')
                break
        
        batch_keywords = ['cited by', 'references in', 'cited', 'references'] # English keywords
        is_batch_mode = any(keyword in last_user_message.lower() for keyword in batch_keywords)
        
        paper_name = state.get("current_paper_name")
        if not paper_name:
            return {"messages": [AIMessage(content="Error: No paper name specified for processing.")]}

        if is_batch_mode:
            logger.info(f"Executing in Batch Processing Mode. Source paper: '{paper_name}'")
            
            exclude_list = []
            if "excluding" in last_user_message.lower(): # English keyword
                parts = re.split(r'excluding', last_user_message, flags=re.IGNORECASE)
                if len(parts) > 1:
                    excluded_text = parts[0].strip()
                if excluded_text: exclude_list.append(excluded_text)

            tool_input = {"source_paper_name": paper_name}
            if exclude_list: tool_input["exclude_papers"] = exclude_list
            cited_papers_result = get_cited_papers_for_processing.invoke(tool_input)

            if "error" in cited_papers_result:
                return {"messages": [AIMessage(content=f"Error: {cited_papers_result['error']}")]}
            
            papers_to_process = cited_papers_result.get("papers_to_process", [])
            if not papers_to_process:
                return {"messages": [AIMessage(content="No papers to process for MD conversion.")]}

            total_count = len(papers_to_process)
            logger.info(f"Starting parallel MD conversion for a total of {total_count} papers (Concurrent workers: {MAX_WORKERS}).")

            success_count, skipped_count, failed_papers = 0, 0, []
            new_name_mappings = {}

            with concurrent.futures.ThreadPoolExecutor(max_workers=MAX_WORKERS) as executor:
                future_to_paper = {executor.submit(_execute_single_paper_pipeline, p): p for p in papers_to_process}
                for i, future in enumerate(concurrent.futures.as_completed(future_to_paper)):
                    result = future.result()
                    paper_name_for_log = result.get('canonical_name') or result.get('query_name', 'Unknown')
                    logger.info(f"Progress: [{i+1}/{total_count}] - '{paper_name_for_log}' ({result.get('status', 'Unknown')})")
                    
                    status = result.get('status')
                    if status == 'success':
                        success_count += 1
                        new_name_mappings[result['query_name']] = result['canonical_name']
                    elif status == 'skipped':
                        skipped_count += 1
                        # It's safer to record the name mapping even for skipped items
                        if result.get('canonical_name'):
                            new_name_mappings[result['query_name']] = result['canonical_name']
                    else:
                        failed_papers.append(result)

            final_message = f"Batch MD conversion for {total_count} cited papers is complete.\n\n"
            final_message += f"- **Success**: {success_count}\n"
            final_message += f"- **Skipped (already processed)**: {skipped_count}\n"
            final_message += f"- **Failed**: {len(failed_papers)}"
            if failed_papers:
                final_message += "\n\n**List of failed papers:**\n"
                for item in failed_papers:
                    final_message += f"- {item.get('query_name', 'Unknown')} (Error: {item.get('error', 'Unknown')})\n"

            existing_mapping = state.get('name_mapping', {}) or {}
            updated_mapping = {**existing_mapping, **new_name_mappings}

            return {
                "messages": [AIMessage(content=final_message)],
                "name_mapping": updated_mapping
            }
        
        else: # Single Mode
            logger.info(f"Executing in Single Processing Mode. Target paper: '{paper_name}'")
            result = _execute_single_paper_pipeline(paper_name)
            
            final_message = ""
            updated_mapping = state.get('name_mapping', {}) or {}
            
            canonical_name = result.get('canonical_name', paper_name)
            if result.get('status') == 'success':
                updated_mapping[result['query_name']] = canonical_name
                final_message = f"Successfully completed Stage 1 MD conversion for '{canonical_name}'."
            elif result.get('status') == 'skipped':
                updated_mapping[result['query_name']] = canonical_name
                final_message = f"Skipped processing for '{canonical_name}' as Stage 1 MD conversion is already complete."
            else:
                final_message = f"An error occurred while processing '{paper_name}'.\n- Error: {result.get('error', 'Unknown')}"

            return {
                "messages": [AIMessage(content=final_message)],
                "name_mapping": updated_mapping
            }

    except Exception as e:
        logger.error(f"A critical error occurred in the Data_Preparation_Agent node: {e}", exc_info=True)
        error_message = f"A critical error occurred in the document preprocessing agent.\nError: {e}"
        return {"messages": [AIMessage(content=error_message)]}