import sys
import shutil
import logging
from pathlib import Path
import time

# Add current directory to sys.path to import app modules
sys.path.append(str(Path(__file__).parent))

from app.tools.preparation_tools import convert_pdf_to_md
from app.config import CRAWLED_REF_DIR, PROCESSED_MD_DIR

# Setup
TEST_PDF_NAME = "test_doc_fast_mode"
SOURCE_PDF = CRAWLED_REF_DIR / "A scalable hierarchical distributed language model (2009 Andriy Mnih).pdf"
TARGET_PDF = CRAWLED_REF_DIR / f"{TEST_PDF_NAME}.pdf"
PROCESSED_DIR = PROCESSED_MD_DIR / TEST_PDF_NAME

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("test_fast_mode")

def setup():
    if not SOURCE_PDF.exists():
        print(f"Error: Source PDF {SOURCE_PDF} not found.")
        sys.exit(1)
    
    # Copy source to target
    shutil.copy(SOURCE_PDF, TARGET_PDF)
    print(f"Setup: Copied {SOURCE_PDF.name} to {TARGET_PDF.name}")

    # Clean previous results
    if PROCESSED_DIR.exists():
        shutil.rmtree(PROCESSED_DIR)
        print(f"Setup: Cleaned {PROCESSED_DIR}")

def check_metadata(expected_generator):
    md_path = PROCESSED_DIR / f"{TEST_PDF_NAME}.md"
    if not md_path.exists():
        print(f"FAIL: MD file not found at {md_path}")
        return False
    
    with open(md_path, 'r', encoding='utf-8') as f:
        first_line = f.readline().strip()
    
    if expected_generator in first_line:
        print(f"PASS: Metadata contains '{expected_generator}'")
        return True
    else:
        print(f"FAIL: Metadata mismatch. Expected '{expected_generator}', got '{first_line}'")
        return False

def run_test():
    setup()
    
    print("\n--- Test 1: Fast Mode Creation ---")
    result = convert_pdf_to_md.invoke({"pdf_name": TEST_PDF_NAME, "is_ref": True, "use_fast_mode": True})
    print(f"Result: {result}")
    if "Fast Mode (PyPDF2)" in result and check_metadata("generator=pypdf"):
        print("Test 1 Passed")
    else:
        print("Test 1 Failed")

    print("\n--- Test 2: Fast Mode Idempotency (Already converted) ---")
    result = convert_pdf_to_md.invoke({"pdf_name": TEST_PDF_NAME, "is_ref": True, "use_fast_mode": True})
    print(f"Result: {result}")
    if "already converted" in result or "already appears to be converted" in result:
        print("Test 2 Passed")
    else:
        print("Test 2 Failed")

    '''
    print("\n--- Test 3: Upgrade to Marker (Slow Mode requested on Fast file) ---")
    print("WARNING: This test runs 'Marker' which is SLOW (Deep Learning). Please wait...")
    # This might fail if marker is not installed/working, but we check if it TRIED to upgrade (i.e. didn't say "already converted")
    # Actually, if marker is missing, it returns "Error: 'marker_single' executable not found" or similar.
    # Note: If marker works, it should print "Successfully converted ... (Marker)".
    result = convert_pdf_to_md.invoke({"pdf_name": TEST_PDF_NAME, "is_ref": True, "use_fast_mode": False})
    print(f"Result: {result}")
    
    if "Successfully converted" in result and "Marker" in result:
        if check_metadata("generator=marker"):
            print("Test 3 Passed (Marker success)")
    elif "Error" in result:
         print(f"Test 3 Inconclusive (Marker failed but attempted): {result}")
         # Check if it tried to run marker. Code forces reprocess=True if upgrade needed.
         # If it returns "already converted", then logic failed.
    else:
        print("Test 3 Failed (Did logic fail?)")

    # If Test 3 succeeded (Marker file created), Test 4 checks PRESERVE.
    # If Test 3 failed to create marker file, we can't test 4 fully.
    # Let's fake a Marker file if Test 3 failed for environment reasons
    md_path = PROCESSED_DIR / f"{TEST_PDF_NAME}.md"
    if "generator=marker" not in md_path.read_text(encoding='utf-8'):
        print("Forcing fake marker file for Test 4...")
        md_path.write_text("<!-- info: generator=marker -->\n# Fake Marker Content", encoding='utf-8')

    print("\n--- Test 4: Preserve Marker (Fast Mode requested on Marker file) ---")
    result = convert_pdf_to_md.invoke({"pdf_name": TEST_PDF_NAME, "is_ref": True, "use_fast_mode": True})
    print(f"Result: {result}")
    if "PRESERVE" in result:
        print("Test 4 Passed")
    else:
        print("Test 4 Failed")
    '''
    print("\n--- Skipped Test 3 & 4 (Marker tests) as requested ---")
    
    # Cleanup
    if TARGET_PDF.exists(): TARGET_PDF.unlink()
    if PROCESSED_DIR.exists(): shutil.rmtree(PROCESSED_DIR)

if __name__ == "__main__":
    run_test()
