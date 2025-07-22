# app/tools/preparation_tools.py

import subprocess
import sys
import logging
import shutil
from pathlib import Path
from langchain_core.tools import tool
from app.config import PDF_SOURCE_DIR, PROCESSED_MD_DIR, CRAWLED_REF_DIR

logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(name)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

@tool
def convert_pdf_to_md(pdf_name: str, is_ref: bool = False, force_reprocess: bool = False) -> str:
    """
    Converts a PDF file with the specified name to a markdown (.md) file using the `marker-pdf` library.
    This tool is the **very first step** of the entire data processing pipeline.
    Upon successful conversion, a base `.md` file for subsequent tasks and an `_init.md` file for preserving the original are created.

    Args:
        pdf_name (str): The name of the PDF file to convert (without extension).
        is_ref (bool): If True, finds the PDF in the reference directory; if False, finds it in the main upload directory.
        force_reprocess (bool): If True, forces reconversion even if an .md file already exists.
    """
    logger.info(f"--- Starting 'convert_pdf_to_md' for: '{pdf_name}' (is_ref: {is_ref}, force_reprocess: {force_reprocess}) ---")

    processed_dir = PROCESSED_MD_DIR / pdf_name
    original_md_path = processed_dir / f"{pdf_name}.md"
    init_marker_path = processed_dir / f"{pdf_name}_init.md"

    # 1. Check if already converted (only if force_reprocess is False)
    if not force_reprocess and original_md_path.is_file():
        message = f"INFO: '{pdf_name}' already appears to be converted. Skipping conversion."
        logger.info(message)
        return message

    # 2. Check if the source PDF file exists
    source_dir = CRAWLED_REF_DIR if is_ref else PDF_SOURCE_DIR
    input_filepath = source_dir / f"{pdf_name}.pdf"
    if not input_filepath.is_file():
        error_message = f"Error: Source PDF not found at '{input_filepath}'"
        logger.error(error_message)
        return error_message

    # 3. Execute the conversion process
    try:
        python_executable = sys.executable
        # Locate the marker_single executable more reliably.
        marker_executable = Path(python_executable).parent / "marker_single"
        if not marker_executable.is_file():
            marker_executable = Path(python_executable).parent / "marker_single.exe" # For Windows
            if not marker_executable.is_file():
                return "Error: 'marker_single' executable not found. Ensure 'marker-pdf' is installed correctly in your environment."

        command = [str(marker_executable), str(input_filepath), "--output_dir", str(PROCESSED_MD_DIR)]
        # command = [str(marker_executable), str(input_filepath), "--output_dir", str(PROCESSED_MD_DIR), "--use_llm"]
        logger.info(f"Executing Marker command: {' '.join(command)}")

        process = subprocess.Popen(
            command, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
            text=True, encoding='utf-8', bufsize=1
        )
        
        # Real-time log output
        if process.stdout:
            for line in iter(process.stdout.readline, ''):
                logger.info(f"[marker_single] {line.strip()}")
            process.stdout.close()

        return_code = process.wait()
        if return_code != 0:
            error_output = process.stderr.read()
            logger.error(f"Error executing 'marker_single' (Exit Code: {return_code}):\n{error_output}")
            return f"Error during conversion of '{pdf_name}.pdf'. Check server logs for details."

        # 4. Check for the converted file and create an _init.md copy
        if original_md_path.is_file():
            # Copy the original .md file to _init.md to preserve the initial state.
            shutil.copy(original_md_path, init_marker_path)
            success_message = f"Successfully converted '{pdf_name}.pdf'. Initial copy '{init_marker_path.name}' created."
            logger.info(success_message)
            return success_message
        else:
            error_message = f"Error: Converted markdown file ('{original_md_path}') not found after process."
            logger.error(error_message)
            return error_message

    except Exception as e:
        error_msg = f"An unexpected error occurred during conversion of '{pdf_name}.pdf': {e}"
        logger.error(error_msg, exc_info=True)
        return error_msg