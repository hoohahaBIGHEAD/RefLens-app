# app/agents/crawler_agent.py

import os
import logging
import asyncio
from typing import List, Dict, Any, Optional

from langchain_core.messages import AIMessage

from app.utils.download_utils import (
    sanitize_filename_for_os,
    ensure_directory_exists,
    setup_driver,
    crawl_paper,
    save_reference_failed_file,
    download_pdf
)
from app.utils.name_matching_utils import find_best_nltk_match
from app.state import AgentState
from app.config import PROCESSED_MD_DIR, CRAWLED_REF_DIR, PDF_SOURCE_DIR
from app.tools.search_tools import find_best_pdf_url

logger = logging.getLogger("agents.paper_crawler")

async def crawler_agent_node(state: AgentState) -> dict:
    """
    ## CrawlerAgent: Stage 3 Automated Research Assistant & Web Crawler
    
    Implements a high-performance PRODUCER-CONSUMER pattern:
    1. PRODUCER (API): Checks ArXiv/S2 APIs for all papers in parallel (asyncio).
       - If found: Downloads immediately.
       - If failed: Pushes the search query to the 'selenium_queue'.
    2. CONSUMER (Selenium): A dedicated worker that warms up the browser immediately
       and processes queries from the queue as they arrive.
    """
    try:
        logger.info("--- Starting CrawlerAgent (Parallel Producer-Consumer Mode) ---")

        paper_name = state.get("current_paper_name")
        if not paper_name:
            error_message = "Error: Paper name to perform crawling on is not specified."
            logger.error(error_message)
            return {"messages": [AIMessage(content=error_message)]}

        # 1. Load search queries
        paper_dir = PROCESSED_MD_DIR / paper_name
        queries_path = paper_dir / f"{paper_name}_references_search_queries.md"

        if not queries_path.exists():
            error_message = f"Error: The search query list file '{queries_path.name}' not found."
            logger.error(error_message)
            return {"messages": [AIMessage(content=error_message)]}

        with open(queries_path, "r", encoding="utf-8") as f:
            target_queries = [line.strip() for line in f if line.strip()]
        
        if not target_queries:
            message = "The search query list file has no content to process. Terminating crawling."
            logger.warning(message)
            return {"messages": [AIMessage(content=message)]}
        
        logger.info(f"Loaded {len(target_queries)} search queries.")

        # 2. Pre-flight Check (Skip existing files)
        ensure_directory_exists(str(CRAWLED_REF_DIR))
        source_pdfs = [f.name for f in PDF_SOURCE_DIR.glob("*.pdf")]
        crawled_ref_pdfs = [f.name for f in CRAWLED_REF_DIR.glob("*.pdf")]

        papers_to_process = []
        already_exist_count = 0
        
        # Check existence (this is fast enough to keep sync)
        for query in target_queries:
            if find_best_nltk_match(query, source_pdfs, threshold=0.85) or \
               find_best_nltk_match(query, crawled_ref_pdfs, threshold=0.85):
                already_exist_count += 1
                continue
            papers_to_process.append(query)

        if not papers_to_process:
            final_message = f"All papers ({len(target_queries)}) already exist locally. Crawling skipped."
            logger.info(final_message)
            return {"messages": [AIMessage(content=final_message)]}

        logger.info(f"Skipped {already_exist_count} existing. Starting parallel processing for {len(papers_to_process)} items.")

        # --- Parallel Producer-Consumer Setup ---
        
        # Shared State
        selenium_queue = asyncio.Queue()
        results = {
            "downloaded_api": 0,
            "downloaded_selenium": 0,
            "failed": []
        }
        
        # PRODUCER: API Check Task
        async def api_producer(query: str):
            try:
                # Async wrapper for blocking API call
                api_url = await asyncio.to_thread(find_best_pdf_url, query)
                
                if api_url:
                    logger.info(f"[API Found] {query} -> {api_url}")
                    safe_filename = sanitize_filename_for_os(query)
                    pdf_path = str(CRAWLED_REF_DIR / f"{safe_filename}.pdf")
                    
                    # Async wrapper for blocking download
                    downloaded_path = await asyncio.to_thread(download_pdf, api_url, pdf_path)
                    
                    if downloaded_path and os.path.exists(downloaded_path):
                        results["downloaded_api"] += 1
                        logger.info(f"[API Download Success] {query}")
                        return # Success! No need for Selenium.
                
                # If API failed or waiting, push to Selenium queue
                # logger.info(f"[API Failed] Pushing to Selenium Queue: {query}")
                await selenium_queue.put(query)
                
            except Exception as e:
                logger.error(f"Producer Error ({query}): {e}")
                await selenium_queue.put(query)

        # CONSUMER: Selenium Worker Task
        async def selenium_consumer():
            logger.info("Starting Selenium Consumer (Warming up driver)...")
            driver = None
            try:
                # Initialize driver in a separate thread to avoid blocking main loop during warmup
                driver = await asyncio.to_thread(setup_driver, use_remote_debug=False, headless=False)
                logger.info("Selenium Driver Ready. Waiting for tasks...")
                
                while True:
                    # Get a "unit of work" from the queue
                    query = await selenium_queue.get()
                    
                    # Sentinel value None means "No more work"
                    if query is None:
                        selenium_queue.task_done()
                        break
                    
                    logger.info(f"[Selenium Processing] {query}")
                    try:
                        # Blocking Selenium crawl (must be run in thread if we wanted truly async, 
                        # but we need 1 consumer so direct call in this async worker is okay 
                        # IF we wrap it to not block the event loop heartbeats if they matter.
                        # Actually standard Selenium blocks. We should probably wrap it too
                        # to play nice with other async tasks if any.)
                        
                        pdf_path = await asyncio.to_thread(crawl_paper, query, driver, str(CRAWLED_REF_DIR))
                        
                        if pdf_path and os.path.exists(pdf_path):
                            results["downloaded_selenium"] += 1
                            logger.info(f"[Selenium Success] {query}")
                        else:
                            results["failed"].append({"title": query, "error": "Download failed (API & Selenium)"})
                            logger.warning(f"[Selenium Failed] {query}")
                            
                    except Exception as e:
                        logger.error(f"Consumer Error ({query}): {e}")
                        results["failed"].append({"title": query, "error": str(e)})
                    
                    # Notify queue that this item is done
                    selenium_queue.task_done()
                    
            except Exception as e:
                logger.error(f"Fatal Selenium Consumer Error: {e}")
            finally:
                if driver:
                    await asyncio.to_thread(driver.quit)
                    logger.info("Selenium Driver Terminated.")

        # --- Execution ---
        
        # Start Consumer
        consumer_task = asyncio.create_task(selenium_consumer())
        
        # Run Producers (in parallel)
        # We can use limited semaphore if we worry about too many concurrent API requests,
        # but for 30-50 papers, full parallel is usually fine for these APIs.
        producer_tasks = [api_producer(q) for q in papers_to_process]
        await asyncio.gather(*producer_tasks)
        
        # All producers finished. Send Signal to Consumer.
        await selenium_queue.put(None)
        
        # Wait for consumer to finish processing the queue
        await consumer_task
        
        # --- Reporting ---
        success_count = results["downloaded_api"] + results["downloaded_selenium"] + already_exist_count
        failed_count = len(results["failed"])
        total_count = len(target_queries)
        
        logger.info(f"Crawling Done. API: {results['downloaded_api']}, Selenium: {results['downloaded_selenium']}, Existed: {already_exist_count}, Failed: {failed_count}")

        # Generate Report
        failed_report_path = None
        if results["failed"]:
            md_base_path = str(PROCESSED_MD_DIR)
            safe_paper_name = sanitize_filename_for_os(paper_name)
            failed_report_path = save_reference_failed_file(results["failed"], md_base_path, safe_paper_name)

        summary_message = f"Crawling for '{paper_name}' complete (Parallel Mode).\n\n"
        summary_message += f"- **Total**: {total_count}\n"
        summary_message += f"- **Success**: {success_count} (API: {results['downloaded_api']}, Selenium: {results['downloaded_selenium']}, Existed: {already_exist_count})\n"
        summary_message += f"- **Failed**: {failed_count}"

        if results["failed"]:
            failed_titles = [q.get('title', 'Untitled') for q in results["failed"]]
            summary_message += f"\n\n**Failed Papers:**\n- " + "\n- ".join(failed_titles[:10])
            if len(failed_titles) > 10: summary_message += f"\n- ...and {len(failed_titles)-10} more."
            if failed_report_path:
                 summary_message += f"\n\n(Details in '{os.path.basename(failed_report_path)}')"

        return {"messages": [AIMessage(content=summary_message)]}

    except Exception as e:
        logger.error(f"Fatal Error in CrawlerAgent: {e}", exc_info=True)
        return {"messages": [AIMessage(content=f"Critical Crawler Error: {e}")]}