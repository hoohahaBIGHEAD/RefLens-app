# app/agents/crawler_agent.py

import os
import logging
from typing import List

from langchain_core.messages import AIMessage

from app.utils.download_utils import (
    sanitize_filename_for_os,
    ensure_directory_exists,
    setup_driver,
    crawl_paper,
    save_reference_failed_file
)
from app.utils.name_matching_utils import find_best_nltk_match
from app.state import AgentState
from app.config import PROCESSED_MD_DIR, CRAWLED_REF_DIR, PDF_SOURCE_DIR

logger = logging.getLogger("agents.paper_crawler")

def crawler_agent_node(state: AgentState) -> dict:
    """
    ## CrawlerAgent: Stage 3 Automated Research Assistant & Web Crawler

    **Identity and Mission:**
    The CrawlerAgent is a tireless automated research assistant responsible for 'Stage 3: Reference Collection'.
    Its mission is to navigate the actual web (primarily Google Scholar) based on the extensive list of reference search queries
    generated in Stage 2, to find and download the PDF file for each paper. It automates the repetitive and arduous task of
    information gathering, which could take a person days, into a matter of hours, maximizing research efficiency.

    **Core Functions and Workflow:**
    1.  **Receiving Task List:** It reads the `_references_search_queries.md` file created by the `CitationPreprocessingAgent`
        to secure a list of all references to be collected.

    2.  **Intelligent Duplicate Prevention (Pre-flight Check):** To prevent indiscriminate crawling, it performs a sophisticated
        pre-check using `name_matching_utils` before starting the task.
        - **1st Check:** It checks if the paper already exists in the system's primary source folder (`data/pdf_source`)
          based on similarity.
        - **2nd Check:** It also checks if the paper is already in the central reference repository (`data/paper/pdf_sources`)
          from previous analyses of other papers.
        - These two steps minimize unnecessary network traffic and time wastage, enhancing system efficiency.

    3.  **Automated Web Crawling:**
        - It runs a `Selenium`-based web driver only for papers that do not exist locally.
        - It accesses Google Scholar for each search query and analyzes the search results.
        - It intelligently finds direct PDF links or links to reputable paper archives like arXiv, IEEE Xplore, etc.,
          from the search result pages.
        - It can include functionality to detect exceptional situations like CAPTCHAs and request user intervention if necessary.
        - Finally, it downloads the PDF file via the discovered link and saves it to the central reference repository.

    4.  **Detailed Reporting:** After all crawling tasks are completed, it generates a detailed report for the user:
        - It summarizes the total number of targets, successes, failures, and pre-existing files.
        - It separately lists the papers that failed to be crawled.
        - Furthermore, it creates a `_references_failed.md` file containing the list of failed papers, the reasons for failure,
          and Google Scholar links for manual searching. The content of this file is attached to the final response message
          to help the user immediately identify the cause and take follow-up actions.

    Args:
        state (AgentState): The workflow state containing `current_paper_name`.

    Returns:
        dict: An `AIMessage` containing a summary of the crawling task's success/failure and the detailed failure report.
              This node is typically the last in the pipeline, so it usually terminates the process.
    """
    try:
        logger.info("--- Starting CrawlerAgent ---")

        paper_name = state.get("current_paper_name")
        if not paper_name:
            error_message = "Error: Paper name to perform crawling on is not specified."
            logger.error(error_message)
            return {"messages": [AIMessage(content=error_message)]}

        # 1. Set and load search query list file path
        paper_dir = PROCESSED_MD_DIR / paper_name
        queries_path = paper_dir / f"{paper_name}_references_search_queries.md"

        if not queries_path.exists():
            error_message = f"Error: The search query list file '{queries_path.name}' required for crawling could not be found."
            logger.error(error_message)
            return {"messages": [AIMessage(content=error_message)]}

        with open(queries_path, "r", encoding="utf-8") as f:
            target_queries = [line.strip() for line in f if line.strip()]
        
        if not target_queries:
            message = "The search query list file has no content to process. Terminating crawling."
            logger.warning(message)
            return {"messages": [AIMessage(content=message)]}
        logger.info(f"Loaded {len(target_queries)} search queries from '{queries_path.name}'.")

        # 2. Similarity-based pre-flight file check (2 directories)
        source_pdfs = [f.name for f in PDF_SOURCE_DIR.glob("*.pdf")]
        crawled_ref_pdfs = [f.name for f in CRAWLED_REF_DIR.glob("*.pdf")]
        ensure_directory_exists(str(CRAWLED_REF_DIR))

        papers_to_crawl = []
        already_exist_count = 0
        for query in target_queries:
            # First, check in the `pdf_source` directory (similarity >= 85%)
            match_in_source = find_best_nltk_match(query, source_pdfs, threshold=0.85)
            if match_in_source:
                logger.info(f"SKIPPING: A file similar to '{query}' exists in 'pdf_source': '{match_in_source}'")
                already_exist_count += 1
                continue

            # Next, check in the `crawled_references` directory (similarity >= 85%)
            match_in_crawled = find_best_nltk_match(query, crawled_ref_pdfs, threshold=0.85)
            if match_in_crawled:
                logger.info(f"SKIPPING: A file similar to '{query}' exists in 'crawled_references': '{match_in_crawled}'")
                already_exist_count += 1
                continue
            
            # If not found in either place, add to the crawl list
            papers_to_crawl.append(query)

        if not papers_to_crawl:
            final_message = f"All reference PDFs ({len(target_queries)}) already exist locally. Exiting crawler without execution."
            logger.info(final_message)
            return {"messages": [AIMessage(content=final_message)]}

        logger.info(f"Out of {len(target_queries)} total, {already_exist_count} already exist. Starting crawling for {len(papers_to_crawl)} items.")

        # 3. Execute crawling
        failed_queries = []
        downloaded_count = 0
        driver = None
        try:
            # It's recommended to use headless=True in a server environment.
            driver = setup_driver(use_remote_debug=False, headless=False) 
            
            for i, query in enumerate(papers_to_crawl):
                logger.info(f"Crawling progress: [{i+1}/{len(papers_to_crawl)}] - {query}")
                pdf_output_path = crawl_paper(query, driver, str(CRAWLED_REF_DIR))
                if pdf_output_path and os.path.exists(pdf_output_path):
                    downloaded_count += 1
                else:
                    failed_queries.append({"title": query, "error": "PDF download failed or file invalid"})
        finally:
            if driver:
                driver.quit()
                logger.info("Web driver has been terminated.")

        # 4. Summarize results and generate/attach report
        total_count = len(target_queries)
        success_count = downloaded_count + already_exist_count
        failed_count = len(failed_queries)
        
        logger.info(f"Crawling complete: {success_count} succeeded, {failed_count} failed out of {total_count} total.")

        failed_report_path = None
        if failed_queries:
            md_base_path = str(PROCESSED_MD_DIR)
            safe_paper_name = sanitize_filename_for_os(paper_name)
            failed_report_path = save_reference_failed_file(failed_queries, md_base_path, safe_paper_name)
        
        summary_message = f"Crawling for references in '{paper_name}' complete.\n\n"
        summary_message += f"- **Total Targets**: {total_count}\n"
        summary_message += f"- **Success (New + Existing)**: {success_count}\n"
        summary_message += f"  - Newly Downloaded: {downloaded_count}\n"
        summary_message += f"  - Already Existed: {already_exist_count}\n"
        summary_message += f"- **Download Failed**: {failed_count}"

        if failed_queries:
            failed_titles = [q.get('title', 'Untitled') for q in failed_queries]
            summary_message += f"\n\n**List of Failed Papers:**\n- " + "\n- ".join(failed_titles)

            if failed_report_path and os.path.exists(failed_report_path):
                try:
                    failed_report_content = open(failed_report_path, 'r', encoding='utf-8').read()
                    summary_message += f"\n\n---\n\n"
                    summary_message += f"{os.path.basename(failed_report_path)}:\n"
                    summary_message += failed_report_content
                except Exception as e:
                    logger.error(f"Error reading the failure report file: {e}")
                    summary_message += f"\n\n(Error: Could not read '{os.path.basename(failed_report_path)}'.)"
            elif failed_report_path:
                 summary_message += f"\n\n(For detailed failure information, check the '{failed_report_path}' file.)"

        logger.info(f"--- CrawlerAgent finished successfully ---")
        return {"messages": [AIMessage(content=summary_message)]}

    except Exception as e:
        # Catch any error, return an error message, and terminate gracefully
        logger.error(f"A fatal error occurred during CrawlerAgent node execution: {e}", exc_info=True)
        error_message = f"A critical error occurred in the Crawler Agent. Needs investigation.\nError: {e}"
        return {"messages": [AIMessage(content=error_message)]}