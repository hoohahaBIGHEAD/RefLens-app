# backend/main.py

from dotenv import load_dotenv
load_dotenv() # Execute this first to resolve API key issues

import json
import shutil
import logging
import re
import asyncio
from pathlib import Path
from typing import Dict
from fastapi import FastAPI, UploadFile, File, HTTPException, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from langchain_core.messages import AIMessage

# --- 1. Import all the 'tools' and 'agent nodes' we will use directly. ---
from app.config import PDF_SOURCE_DIR, PROCESSED_MD_DIR, CRAWLED_REF_DIR, DATA_DIR
from app.state import AgentState
from app.ws_manager import manager
from app.utils.name_matching_utils import find_best_nltk_match

# Stage 1 tools
from app.tools.preparation_tools import convert_pdf_to_md
from app.tools.markdown_tools import (
    relocate_spans_in_file,
    extract_and_process_toc,
    update_markdown_headings,
    extract_reference_section,
)

# Stage 2 tools
from app.tools.bibtex_tools import preprocess_references_to_bibtex
from app.tools.filename_tools import generate_reference_search_queries
from app.tools.citation_tools import extract_citation_details

# Stage 3, 4, 5 agent nodes
from app.agents.crawler_agent import crawler_agent_node
from app.agents.sentence_verification_agent import sentence_verification_agent_node
from app.agents.reference_verification_agent import reference_verification_agent_node


# Logging setup
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(name)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

app = FastAPI(title="RefLens Analysis Server")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# --- WebSocket Endpoint ---
@app.websocket("/api/ws/{client_id}")
async def websocket_endpoint(websocket: WebSocket, client_id: str):
    await manager.connect(websocket, client_id)
    try:
        while True:
            # We can receive messages from the client, but this app only uses server->client unidirectional communication.
            await websocket.receive_text()
    except WebSocketDisconnect:
        manager.disconnect(client_id)
        logger.info(f"Client #{client_id} disconnected")


# --- API Request/Response Model Definition ---
class UploadRequest(BaseModel):
    client_id: str

class FinalizeRequest(BaseModel):
    paper_name_stem: str
    client_id: str
    force_reprocess_md: bool = False
    # --- Frontend settings added ---
    citation_prompt: str | None = None
    user_level: str | None = None
    analysis_focus: str | None = None
    target_audience: str | None = None
    reference_prompt: str | None = None

class CheckRequest(BaseModel):
    paper_name_stem: str

# --- Pipeline Helper Functions ---
async def run_stage1_preprocessing(paper_name_stem: str, client_id: str = None, is_ref: bool = False, force_reprocess: bool = False):
    """Executes the entire stage 1 preprocessing for a given paper. (Returns success/failure/skip status)"""
    logger.info(f"--- STAGE 1 for '{paper_name_stem}' (is_ref: {is_ref}, force_reprocess: {force_reprocess}) ---")
    if client_id:
        await manager.send_status_update(client_id, {"status": "in_progress", "agent": "Data Preparation", "message": f"Stage 1 for '{paper_name_stem}': Converting PDF to Markdown..."})
    try:
        # 1-1: PDF to MD (run sync function in a thread)
        result_msg = await asyncio.to_thread(
            convert_pdf_to_md.invoke, 
            {"pdf_name": paper_name_stem, "is_ref": is_ref, "force_reprocess": force_reprocess}
        )
        if "skipping" in result_msg.lower():
            logger.info(f"'{paper_name_stem}' is already processed. Skipping Stage 1.")
            if client_id:
                await manager.send_status_update(client_id, {"status": "in_progress", "agent": "Data Preparation", "message": f"'{paper_name_stem}' is already processed. Skipping Stage 1."})
            return True
        if "Error" in result_msg: raise Exception(f"PDF->MD conversion failed: {result_msg}")
        if client_id:
            await manager.send_status_update(client_id, {"status": "in_progress", "agent": "Data Preparation", "message": "Relocating text spans..."})

        # 1-2 ~ 1-5 (run sync functions in threads)
        result_msg = await asyncio.to_thread(relocate_spans_in_file.invoke, {"paper_name": paper_name_stem})
        if "Failed" in result_msg: raise Exception(f"Span relocation failed: {result_msg}")
        if client_id:
            await manager.send_status_update(client_id, {"status": "in_progress", "agent": "Data Preparation", "message": "Extracting and processing TOC..."})
        result_msg = await asyncio.to_thread(extract_and_process_toc.invoke, {"paper_name": paper_name_stem})
        if "Failed" in result_msg: raise Exception(f"TOC extraction failed: {result_msg}")
        if client_id:
            await manager.send_status_update(client_id, {"status": "in_progress", "agent": "Data Preparation", "message": "Updating Markdown headings..."})
        result_msg = await asyncio.to_thread(update_markdown_headings.invoke, {"paper_name": paper_name_stem})
        if "Failed" in result_msg: raise Exception(f"Heading update failed: {result_msg}")
        if client_id:
            await manager.send_status_update(client_id, {"status": "in_progress", "agent": "Data Preparation", "message": "Extracting reference section..."})
        
        # Changed to 'to_thread' as 'ainvoke' may not be suitable, and modified return value handling.
        result_msg = await asyncio.to_thread(extract_reference_section.invoke, {"paper_name": paper_name_stem})
        # "Warning" messages are considered successful, and only a log is left, instead of "Error" or "Failed".
        if "Error" in result_msg or "Failed" in result_msg:
             # Raise an exception only for critical errors.
             # E.g., if a required file is missing.
            raise Exception(f"Reference extraction failed: {result_msg}")
        elif "Warning" in result_msg:
            logger.warning(f"Stage 1 reference extraction warning: {result_msg}")

        logger.info(f"--- COMPLETED STAGE 1 for '{paper_name_stem}' ---")
        if client_id:
            await manager.send_status_update(client_id, {"status": "in_progress", "agent": "Data Preparation", "message": f"Stage 1 pre-processing for '{paper_name_stem}' complete."})
        return True
    except Exception as e:
        logger.error(f"Stage 1 failed for '{paper_name_stem}': {e}")
        if client_id:
            await manager.send_status_update(client_id, {"status": "error", "agent": "Data Preparation", "message": f"Stage 1 pre-processing for '{paper_name_stem}' failed: {e}"})
        return False


# --- API Endpoint Redesign ---

@app.post("/api/check_references")
async def check_references(request: CheckRequest):
    """
    (Intermediate API) Before the final analysis, checks how many required reference files are ready.
    """
    paper_name_stem = request.paper_name_stem
    queries_path = PROCESSED_MD_DIR / paper_name_stem / f"{paper_name_stem}_references_search_queries.md"
    
    if not queries_path.exists():
        raise HTTPException(status_code=404, detail="Reference search query file not found.")
        
    all_references = [line.strip() for line in queries_path.read_text(encoding="utf-8").splitlines() if line.strip()]
    
    # Get a list of pdf filenames from CRAWLED_REF_DIR.
    existing_pdf_filenames = [p.name for p in CRAWLED_REF_DIR.glob("*.pdf")]
    
    missing_references = []
    
    for ref_name in all_references:
        # Check for file existence using NLP-based similarity matching.
        match = find_best_nltk_match(ref_name, existing_pdf_filenames, threshold=0.85)
        if not match:
            missing_references.append(ref_name)
            
    available_count = len(all_references) - len(missing_references)
    
    return {
        "total_references": len(all_references),
        "available_references_count": available_count,
        "missing_references": missing_references
    }

@app.post("/api/upload")
async def upload_and_start_preprocessing(client_id: str, file: UploadFile = File(...)):
    """
    (1st API) Receives a PDF upload, runs stages 1, 2, and 3,
    and returns the crawling results, pausing briefly.
    """
    await manager.send_status_update(client_id, {"status": "in_progress", "agent": "System", "message": f"Starting upload for '{file.filename}'..."})

    # 1. Save file
    filename_with_ext = file.filename
    paper_name_stem = Path(filename_with_ext).stem
    
    # Use path from config.py (data/uploads)
    source_pdf_path = PDF_SOURCE_DIR / filename_with_ext
    
    try:
        # Run synchronous file saving in a separate thread to avoid blocking the event loop
        def save_file_sync(file_obj, path):
            with open(path, "wb") as buffer:
                shutil.copyfileobj(file_obj, buffer)
        
        await asyncio.to_thread(save_file_sync, file.file, source_pdf_path)

        logger.info(f"File saved successfully: {source_pdf_path}")
        await manager.send_status_update(client_id, {"status": "in_progress", "agent": "System", "message": f"File saved. Starting analysis."})
    except Exception as e:
        logger.error(f"File saving failed: {e}", exc_info=True)
        await manager.send_status_update(client_id, {"status": "error", "agent": "System", "message": "Failed to save file."})
        raise HTTPException(status_code=500, detail="An error occurred while saving the file on the server.")

    try:
        # 2. Execute stages 1 & 2 for the main paper
        await run_stage1_preprocessing(paper_name_stem, client_id)
        
        await manager.send_status_update(client_id, {"status": "in_progress", "agent": "Citation Agent", "message": "Stage 2: Converting references to BibTeX format..."})
        logger.info(f"--- STARTING STAGE 2: Citation Structuring for '{paper_name_stem}' ---")
        result_msg = await preprocess_references_to_bibtex.ainvoke({"paper_name": paper_name_stem})
        if "Error" in result_msg: raise Exception(f"BibTeX conversion failed: {result_msg}")
        
        await manager.send_status_update(client_id, {"status": "in_progress", "agent": "Citation Agent", "message": "Generating reference search queries..."})
        result_msg = await asyncio.to_thread(generate_reference_search_queries.invoke, {"paper_name": paper_name_stem})
        if "Error" in result_msg: raise Exception(f"Search query generation failed: {result_msg}")
        
        await manager.send_status_update(client_id, {"status": "in_progress", "agent": "Citation Agent", "message": "Extracting citation details from the main text..."})
        result_msg = await asyncio.to_thread(extract_citation_details.invoke, {"paper_name": paper_name_stem})
        if "Error" in result_msg: raise Exception(f"Citation extraction failed: {result_msg}")
        logger.info(f"--- COMPLETED STAGE 2 ---")
        await manager.send_status_update(client_id, {"status": "in_progress", "agent": "Citation Agent", "message": "Stage 2 complete."})


        # 3. Execute crawling
        await manager.send_status_update(client_id, {"status": "in_progress", "agent": "Crawler Agent", "message": "Stage 3: Starting reference crawling..."})
        logger.info(f"--- STARTING STAGE 3: Reference Crawling ---")
        initial_state = AgentState(messages=[], current_paper_name=paper_name_stem)
        crawler_result = crawler_agent_node(initial_state)
        crawler_summary = crawler_result['messages'][-1].content
        logger.info(f"Crawler execution result:\n{crawler_summary}")
        logger.info(f"--- COMPLETED STAGE 3 ---")
        await manager.send_status_update(client_id, {"status": "in_progress", "agent": "Crawler Agent", "message": f"Stage 3 complete. Crawler result: {crawler_summary}"})

        # Read crawling failure report
        failed_report_path = PROCESSED_MD_DIR / paper_name_stem / f"{paper_name_stem}_references_failed.md"
        failed_report_content = ""
        if failed_report_path.exists():
            failed_report_content = failed_report_path.read_text(encoding="utf-8")
        
        # Return intermediate results for Human-in-the-Loop
        return {
            "paper_name_stem": paper_name_stem,
            "crawler_summary": crawler_summary,
            "failed_report_content": failed_report_content,
            "message": "Crawling complete. Please review any failed documents, add them manually if needed, and then start the final analysis."
        }

    except Exception as e:
        logger.error(f"Error during initial processing and crawling: {e}", exc_info=True)
        await manager.send_status_update(client_id, {"status": "error", "agent": "System", "message": f"Processing failed: {e}"})
        raise HTTPException(status_code=500, detail=f"Processing failed: {e}")


@app.post("/api/finalize_analysis")
async def finalize_analysis(request: FinalizeRequest):
    """
    (2nd API) After user confirmation, executes the final analysis (stages 4, 5).
    """
    paper_name_stem = request.paper_name_stem
    client_id = request.client_id
    force_reprocess = request.force_reprocess_md

    await manager.send_status_update(client_id, {"status": "in_progress", "agent": "System", "message": f"Starting final analysis for '{paper_name_stem}'..."})
    logger.info(f"Starting final analysis for '{paper_name_stem}'. Settings: {request.model_dump(exclude={'paper_name_stem', 'client_id'})}")
    
    try:
        # --- (Core) Before final analysis, run stage 1 MD parsing for all references ---
        logger.info("--- PRE-ANALYSIS: Checking and running MD parsing status for all references ---")
        await manager.send_status_update(client_id, {"status": "in_progress", "agent": "Data Preparation", "message": "Starting MD parsing for all references..."})

        queries_path = PROCESSED_MD_DIR / paper_name_stem / f"{paper_name_stem}_references_search_queries.md"
        if not queries_path.exists():
            raise HTTPException(status_code=404, detail="Reference search query file not found.")

        all_references = [line.strip() for line in queries_path.read_text(encoding="utf-8").splitlines() if line.strip()]
        # List of actually existing PDF filenames (including .pdf) in the filesystem
        existing_pdf_filenames = [p.name for p in CRAWLED_REF_DIR.glob("*.pdf")]

        # List to store matched (original reference, actual filename) pairs
        matched_references_pairs = []
        for ref_name in all_references:
            # Compare original reference name with the list of actual filenames
            match = find_best_nltk_match(ref_name, existing_pdf_filenames, threshold=0.85)
            if match:
                # If successfully matched, store (original reference, actual file's stem)
                matched_references_pairs.append((ref_name, Path(match).stem))

        papers_to_process = [pair[1] for pair in matched_references_pairs] # List of actual file stems

        logger.info(f"Starting MD parsing for {len(papers_to_process)} NLP-matched references out of {len(all_references)} total.")
        await manager.send_status_update(client_id, {"status": "in_progress", "agent": "Data Preparation", "message": f"Starting MD parsing for {len(papers_to_process)} matched references out of {len(all_references)} total."})

        BATCH_SIZE = 4
        total_batches = (len(papers_to_process) + BATCH_SIZE - 1) // BATCH_SIZE
        successful_papers = 0
        failed_papers = 0
        
        for i in range(total_batches):
            batch = papers_to_process[i*BATCH_SIZE:(i+1)*BATCH_SIZE]
            logger.info(f"Processing batch {i+1}/{total_batches}: {len(batch)} papers")
            await manager.send_status_update(client_id, {"status": "in_progress", "agent": "Data Preparation", "message": f"Processing MD parsing batch {i+1}/{total_batches}... ({len(batch)} papers)"})
            
            tasks = [run_stage1_preprocessing(ref_stem, client_id=None, is_ref=True, force_reprocess=force_reprocess) for ref_stem in batch]
            results = await asyncio.gather(*tasks, return_exceptions=True)

            batch_success_count = 0
            for res in results:
                if isinstance(res, bool) and res:
                    batch_success_count += 1
                else:
                    failed_papers += 1
            
            successful_papers += batch_success_count

            logger.info(f"Batch {i+1} complete: {batch_success_count}/{len(batch)} successful")
            await manager.send_status_update(
                client_id, 
                {"status": "in_progress", 
                 "agent": "Data Preparation", 
                 "message": f"Batch {i+1} complete: {batch_success_count}/{len(batch)} successful (Overall progress: {successful_papers}/{len(papers_to_process)})"}
            )

        logger.info(f"Reference MD parsing complete: {successful_papers} out of {len(papers_to_process)} total are available.")
        await manager.send_status_update(client_id, {"status": "in_progress", "agent": "Data Preparation", "message": f"Reference MD parsing complete. {successful_papers} out of {len(papers_to_process)} are available."})
        
        if failed_papers > 0:
            logger.warning(f"{failed_papers} references either had no PDF or failed MD parsing. Analysis will proceed with available papers only.")

        await manager.send_status_update(client_id, {"status": "success", "agent": "System", "message": "MD parsing for all references is complete. Final analysis can now begin."})

        # --- Execute final analysis (stages 4 and 5) ---
        
        # Initialize AgentState once and pass it down the chain.
        current_state = AgentState(
            messages=[],
            current_paper_name=paper_name_stem,
            processed_citations={},
            reference_analyses={}
        )

        # (For debugging) If the stage 4 result file already exists, skip stage 4 and load results from the file.
        paper_dir_in_data = DATA_DIR / "paper" / paper_name_stem
        processed_citations_path = paper_dir_in_data / f"{paper_name_stem}_processed_citations.json"
        
        state_after_sentence_verification = current_state

        if processed_citations_path.exists():
            logger.info(f"--- SKIPPING STAGE 4: Found existing processed_citations.json ---")
            await manager.send_status_update(client_id, {"status": "in_progress", "agent": "Sentence Verification Agent", "message": "Stage 4: Found existing results file, skipping step."})
            
            # Load results from file and save to state
            with open(processed_citations_path, 'r', encoding='utf-8') as f:
                processed_data = json.load(f)
            state_after_sentence_verification['processed_citations'] = processed_data
        else:
            # Stage 4: Execute sentence verification agent
            await manager.send_status_update(client_id, {"status": "in_progress", "agent": "Sentence Verification Agent", "message": "Stage 4: Starting sentence verification by comparing main text with references..."})
            logger.info(f"--- STARTING STAGE 4: Sentence Verification for '{paper_name_stem}' ---")
            
            # sentence_verification_agent_node is a sync function, so run it with to_thread.
            state_after_sentence_verification = await asyncio.to_thread(
                sentence_verification_agent_node, 
                state=current_state, 
                language="English",
                # Pass prompt
                user_prompt=request.citation_prompt
            )
            
            logger.info(f"--- COMPLETED STAGE 4 ---")
            await manager.send_status_update(client_id, {"status": "in_progress", "agent": "Sentence Verification Agent", "message": "Stage 4: Sentence verification complete."})

        # Initialize state for stage 5
        state_after_reference_verification = state_after_sentence_verification.copy()

        # (For debugging) If the stage 5 result file already exists, skip stage 5 and load results from the file.
        reference_analyses_path = paper_dir_in_data / f"{paper_name_stem}_reference_analyses.json"
        if reference_analyses_path.exists():
            logger.info(f"--- SKIPPING STAGE 5: Found existing reference_analyses.json ---")
            await manager.send_status_update(client_id, {"status": "in_progress", "agent": "Reference Verification Agent", "message": "Stage 5: Found existing results file, skipping step."})

            # Load results from file and save to state
            with open(reference_analyses_path, 'r', encoding='utf-8') as f:
                processed_data = json.load(f)
            state_after_reference_verification['reference_analyses'] = processed_data
            state_after_reference_verification['messages'].append(AIMessage(content="Reference verification skipped, loaded from file."))
        else:
            # Stage 5: Execute reference verification agent
            await manager.send_status_update(client_id, {"status": "in_progress", "agent": "Reference Verification Agent", "message": "Stage 5: Starting analysis of each reference for importance and context..."})
            logger.info(f"--- STARTING STAGE 5: Reference Verification for '{paper_name_stem}' ---")
            
            # Use the state from after sentence_verification as input (call async function directly)
            state_after_reference_verification = await reference_verification_agent_node(
                state=state_after_sentence_verification, 
                language="English",
                # Pass configuration values
                user_level=request.user_level,
                analysis_focus=request.analysis_focus,
                target_audience=request.target_audience,
                user_prompt=request.reference_prompt
            )

        # Extract final message from the final state
        final_message_obj = next((msg for msg in reversed(state_after_reference_verification.get('messages', [])) if isinstance(msg, AIMessage)), None)
        final_message = final_message_obj.content if final_message_obj else "Reference analysis complete. All analyses are finished."
        
        logger.info(f"--- COMPLETED STAGE 5 ---")
        await manager.send_status_update(client_id, {"status": "success", "agent": "Reference Verification Agent", "message": f"Stage 5: {final_message}"})
        
        # --- Aggregate and return final results ---
        # Get the results from both agents from the final state.
        final_analysis_result = {
            "sentence_verification_analysis": state_after_reference_verification.get("processed_citations", {}),
            "reference_verification_analysis": state_after_reference_verification.get("reference_analyses", {})
        }
        
        # Add logging for debugging
        logger.info(f"Final data structure for return:")
        logger.info(f"- sentence_verification_analysis keys: {list(final_analysis_result['sentence_verification_analysis'].keys()) if final_analysis_result['sentence_verification_analysis'] else 'None'}")
        logger.info(f"- reference_verification_analysis keys: {list(final_analysis_result['reference_verification_analysis'].keys()) if final_analysis_result['reference_verification_analysis'] else 'None'}")
        
        return final_analysis_result

    except Exception as e:
        logger.error(f"A critical error occurred during final analysis: {e}", exc_info=True)
        await manager.send_status_update(client_id, {"status": "error", "agent": "System", "message": f"Analysis failed: {e}"})
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/")
def health_check():
    return {"status": "ok", "message": "RefLens Analysis Server is running."}