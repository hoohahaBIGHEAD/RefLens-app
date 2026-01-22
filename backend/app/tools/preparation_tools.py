# app/tools/preparation_tools.py

import subprocess
import sys
import logging
import shutil
import PyPDF2 
from pathlib import Path
# from langchain_core.tools import tool
from app.config import PDF_SOURCE_DIR, PROCESSED_MD_DIR, CRAWLED_REF_DIR

logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(name)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

import os

def convert_pdf_to_md_fast(pdf_path: Path, output_md_path: Path) -> bool:
    """
    Converts PDF to Markdown using PyPDF2 (Fast Mode).
    Text is extracted page by page and simply appended.
    Metadata '<!-- info: generator=pypdf -->' is added at the top.
    """
    try:
        text_content = []
        text_content.append("<!-- info: generator=pypdf -->")
        text_content.append(f"# {pdf_path.stem}") # Add title as H1
        
        with open(pdf_path, 'rb') as f:
            reader = PyPDF2.PdfReader(f)
            num_pages = len(reader.pages)
            logger.info(f"Fast converting '{pdf_path.name}' ({num_pages} pages) using PyPDF2...")
            
            for i, page in enumerate(reader.pages):
                page_text = page.extract_text()
                if page_text:
                    text_content.append(f"\n\n## Page {i+1}\n\n")
                    text_content.append(page_text)
        
        output_md_path.parent.mkdir(parents=True, exist_ok=True)
        output_md_path.write_text("\n".join(text_content), encoding='utf-8')
        return True
    except Exception as e:
        logger.error(f"Fast conversion failed for '{pdf_path.name}': {e}", exc_info=True)
        return False

# @tool
def convert_pdf_to_md(pdf_name: str, is_ref: bool = False, force_reprocess: bool = False, use_fast_mode: bool = False) -> str:
    """
    Converts a PDF file with the specified name to a markdown (.md) file using `marker-pdf` (default) or `PyPDF2` (fast mode).
    This tool is the **very first step** of the entire data processing pipeline.
    
    Smart Skip/Upgrade Logic:
    - If file exists with 'generator=pypdf' and request is for 'marker' (slow) -> UPGRADE (Reforce conversion).
    - If file exists with 'generator=marker' and request is for 'pypdf' (fast) -> PRESERVE (Skip conversion).
    - If generators match -> Follow `force_reprocess`.

    Args:
        pdf_name (str): The name of the PDF file to convert (without extension).
        is_ref (bool): If True, finds the PDF in the reference directory; if False, finds it in the main upload directory.
        force_reprocess (bool): If True, forces reconversion even if an .md file already exists (subject to Smart Logic).
        use_fast_mode (bool): If True, uses PyPDF2 for faster but less structured extraction (Reference Only).
    """
    logger.info(f"--- Starting 'convert_pdf_to_md' for: '{pdf_name}' (is_ref: {is_ref}, force: {force_reprocess}, fast: {use_fast_mode}) ---")

    processed_dir = PROCESSED_MD_DIR / pdf_name
    original_md_path = processed_dir / f"{pdf_name}.md"
    init_marker_path = processed_dir / f"{pdf_name}_init.md"

    # --- Smart Skip/Upgrade Logic ---
    if original_md_path.is_file():
        try:
            # Read only the first few bytes/lines to check generator
            with open(original_md_path, 'r', encoding='utf-8') as f:
                first_line = f.readline().strip()
            
            is_fast_file = "generator=pypdf" in first_line
            is_marker_file = "generator=marker" in first_line or not is_fast_file # Assume non-tagged files are marker (legacy)
            
            should_upgrade = is_fast_file and not use_fast_mode
            should_preserve = is_marker_file and use_fast_mode
            
            if should_upgrade:
                logger.info(f"UPGRADE required for '{pdf_name}': Existing file is Fast(PyPDF), but High-Quality(Marker) is requested. Forcing reprocess.")
                force_reprocess = True # Force reprocess to upgrade
            elif should_preserve:
                msg = f"PRESERVE '{pdf_name}': Existing file is High-Quality(Marker), keeping it even though Fast(PyPDF) was requested."
                logger.info(msg)
                return msg
            elif not force_reprocess:
                # Same type or no specific reason to change, and nor forced
                msg = f"INFO: '{pdf_name}' already converted (Type match or acceptable). Skipping."
                logger.info(msg)
                return msg

        except Exception as e:
            logger.warning(f"Error checking metadata for '{pdf_name}': {e}. Proceeding with standard logic.")
    
    # --- End Smart Logic ---

    # 2. Check if the source PDF file exists
    source_dir = CRAWLED_REF_DIR if is_ref else PDF_SOURCE_DIR
    input_filepath = source_dir / f"{pdf_name}.pdf"
    if not input_filepath.is_file():
        error_message = f"Error: Source PDF not found at '{input_filepath}'"
        logger.error(error_message)
        return error_message

    # 3. Execute the conversion process
    try:
        # Check Execution Mode (Local or Modal)
        marker_mode = os.getenv("MARKER_EXECUTION_MODE", "LOCAL").upper()
        
        # REMOTE MODE (Modal)
        if marker_mode == "MODAL" and not use_fast_mode:
            logger.info(f"Attempting Remote Marker Execution (Modal) for '{pdf_name}'...")
            try:
                import modal
                # Look up the deployed secret engine
                f = modal.Function.from_name("reflens-marker", "parse_pdf_remote") 
                
                pdf_bytes = input_filepath.read_bytes()
                logger.info(f"Sending {len(pdf_bytes)} bytes to remote engine...")
                
                # Execute remote function
                ret = f.remote(f"job-{pdf_name}", pdf_bytes)
                
                if not ret.get("success"):
                     raise Exception(f"Remote processing reported failure: {ret}")

                # 1. Save Markdown
                processed_dir.mkdir(parents=True, exist_ok=True)
                md_content = ret["md"]
                # Ensure metadata for smart logic
                if "generator=marker" not in md_content:
                    md_content = "<!-- info: generator=marker -->\n" + md_content
                original_md_path.write_text(md_content, encoding='utf-8')
                
                # 2. Save Images (The requested feature)
                images = ret.get("images", {})
                logger.info(f"Saving {len(images)} images from remote engine...")
                for img_name, img_bytes in images.items():
                    img_path = processed_dir / img_name
                    img_path.write_bytes(img_bytes)
                
                # 3. Create Init Copy
                shutil.copy(original_md_path, init_marker_path)
                
                return f"Successfully converted '{pdf_name}.pdf' (Remote Modal). Images saved: {len(images)}"

            except Exception as e:
                logger.error(f"Remote Marker Execution failed: {e}. Falling back to LOCAL execution if possible.", exc_info=True)
                # Fallthrough to Local standard mode if remote fails? 
                # Or just fail? Given "secret engine" might be preferred, let's fallthrough or just fail. 
                # Let's fail for now to be explicit about errors, or maybe fallthrough is safer. 
                # User asked for "specific pdf... come to local storage". 
                # If remote fails, local might work. Let's allowing falling through by logging error but not returning yet.
                pass 

        # FAST MODE (PyPDF2)
        if use_fast_mode and is_ref: # Only allow fast mode for references logic-wise
            success = convert_pdf_to_md_fast(input_filepath, original_md_path)
            if success:
                 # Copy to _init.md
                shutil.copy(original_md_path, init_marker_path)
                return f"Successfully converted '{pdf_name}.pdf' using Fast Mode (PyPDF2)."
            else:
                 return f"Error: Fast conversion failed for '{pdf_name}.pdf'."

        # STANDARD MODE (Local Marker)
        python_executable = sys.executable
        marker_executable = Path(python_executable).parent / "marker_single"
        if not marker_executable.is_file():
            marker_executable = Path(python_executable).parent / "marker_single.exe"
            if not marker_executable.is_file():
                return "Error: 'marker_single' executable not found."

        command = [str(marker_executable), str(input_filepath), "--output_dir", str(PROCESSED_MD_DIR)]
        logger.info(f"Executing Local Marker command: {' '.join(command)}")

        process = subprocess.Popen(
            command, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
            text=True, encoding='utf-8', bufsize=1
        )
        
        if process.stdout:
            for line in iter(process.stdout.readline, ''):
                logger.info(f"[marker_single] {line.strip()}")
            process.stdout.close()

        return_code = process.wait()
        if return_code != 0:
            error_output = process.stderr.read()
            logger.error(f"Error executing 'marker_single' (Exit Code: {return_code}):\n{error_output}")
            return f"Error during conversion of '{pdf_name}.pdf'. Check server logs for details."

        if original_md_path.is_file():
             # Inject Metadata for Marker
            try:
                content = original_md_path.read_text(encoding='utf-8')
                if "generator=marker" not in content:
                    new_content = "<!-- info: generator=marker -->\n" + content
                    original_md_path.write_text(new_content, encoding='utf-8')
            except Exception as e:
                logger.warning(f"Failed to inject metadata for marker file '{pdf_name}': {e}")

            shutil.copy(original_md_path, init_marker_path)
            return f"Successfully converted '{pdf_name}.pdf' (Marker). Initial copy created."
        else:
            return f"Error: Converted markdown file ('{original_md_path}') not found after process."

    except Exception as e:
        error_msg = f"An unexpected error occurred during conversion of '{pdf_name}.pdf': {e}"
        logger.error(error_msg, exc_info=True)
        return error_msg