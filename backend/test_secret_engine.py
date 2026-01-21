import modal
import os
from pathlib import Path
import time

# --- Secret Configuration ---
MODAL_APP_NAME = "reflens-marker"
MODAL_FUNCTION_NAME = "parse_pdf_remote"

# Path to the paper "Attention Is All You Need"
PDF_PATH = Path("data/crawled_references/Attention is all you need (2017 Ashish Vaswani).pdf")
OUTPUT_DIR = Path("test_output")

def test_secret_engine():
    if not PDF_PATH.exists():
        print(f"Error: PDF not found at {PDF_PATH}")
        return

    print("--- [SECRET TEST] Testing Remote Cloud Engine ---")
    print(f"Target PDF: {PDF_PATH}")
    print(f"Modal App: {MODAL_APP_NAME}")
    
    try:
        # 1. Look up the remote function
        # Note: The app must be deployed for this to work
        # (uv run modal deploy .cloud_engine/engine.py)
        print("Looking up remote function...")
        remote_func = modal.Function.lookup(MODAL_APP_NAME, MODAL_FUNCTION_NAME)
        
        # 2. Read PDF bytes
        print("Reading local PDF...")
        pdf_bytes = PDF_PATH.read_bytes()
        
        # 3. Execute remotely
        print("Sending to Singapore/US Cloud GPU...")
        start_time = time.time()
        
        # Call the remote function
        result = remote_func.remote("test-job-001", pdf_bytes)
        
        duration = time.time() - start_time
        print(f"Remote execution finished in {duration:.2f} seconds.")
        
        if not result.get("success"):
            print(f"FAILURE: Remote execution returned success=False. Result: {result}")
            return

        # 4. Save results
        OUTPUT_DIR.mkdir(exist_ok=True)
        md_content = result["md"]
        images = result.get("images", {})
        
        md_path = OUTPUT_DIR / f"{PDF_PATH.stem}.md"
        md_path.write_text(md_content, encoding='utf-8')
        
        print(f"Markdown saved to: {md_path}")
        print(f"Extracted Images: {len(images)}")
        
        for name, data in images.items():
            (OUTPUT_DIR / name).write_bytes(data)
            
        print("\nSUCCESS! Secret engine is working.")
        print(f"Preview:\n{md_content[:200]}...")

    except Exception as e:
        print(f"\nCRITICAL FAILURE: {e}")

if __name__ == "__main__":
    test_secret_engine()
