# Backend Dockerfile

# Use Python 3.10 as base (compatible with most ML libraries)
# using bookworm (Debian 12) for better compatibility with system libraries
FROM python:3.10-bookworm

# Set environment variables
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    # Set marker model directory to a fixed location in the image
    MARKER_CACHE_DIR=/root/.cache/marker \
    # Helper for selenium
    CHROME_BIN=/usr/bin/chromium \
    CHROMEDRIVER_PATH=/usr/bin/chromedriver

# Install system dependencies
# - poppler-utils: for PDF processing (used by marker/pdf2image)
# - chromium + chromedriver: for Selenium
# - libgl1: for OpenCV
# - tesseract-ocr: for OCR fallback
# - ghostscript: often needed by PDF tools
RUN apt-get update && apt-get install -y --no-install-recommends \
    wget \
    curl \
    git \
    poppler-utils \
    libgl1 \
    tesseract-ocr \
    tesseract-ocr-eng \
    chromium \
    chromium-driver \
    ghostscript \
    && apt-get clean && rm -rf /var/lib/apt/lists/*

# Set working directory
WORKDIR /app

# Install Python dependencies
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# --- Bake Marker Models into Image ---
# Create a python script to generate a dummy PDF and run marker on it.
# This forces the download of models into MARKER_CACHE_DIR during the build.
RUN python3 -c ' \
    import os; \
    pdf_content = b"%PDF-1.4\n1 0 obj\n<< /Type /Catalog /Pages 2 0 R >>\nendobj\n2 0 obj\n<< /Type /Pages /Kids [3 0 R] /Count 1 >>\nendobj\n3 0 obj\n<< /Type /Page /Parent 2 0 R /Resources << /Font << /F1 4 0 R >> >> /MediaBox [0 0 612 792] /Contents 5 0 R >>\nendobj\n4 0 obj\n<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>\nendobj\n5 0 obj\n<< /Length 44 >>\nstream\nBT /F1 24 Tf 100 700 Td (Hello World) Tj ET\nendstream\nendobj\nxref\n0 6\n0000000000 65535 f \n0000000010 00000 n \n0000000060 00000 n \n0000000117 00000 n \n0000000224 00000 n \n0000000302 00000 n \ntrailer\n<< /Size 6 /Root 1 0 R >>\nstartxref\n396\n%%EOF"; \
    with open("dummy.pdf", "wb") as f: f.write(pdf_content); \
    from marker.convert import convert_single_pdf; \
    from marker.models import load_all_models; \
    try: \
    # Try to load models explicitly if function exists \
    load_all_models(); \
    print("Models loaded successfully."); \
    except Exception as e: \
    print(f"load_all_models not found or failed: {e}. Running conversion to trigger download."); \
    try: \
    convert_single_pdf("dummy.pdf", {"output_dir": "."}, None); \
    print("Dummy conversion complete."); \
    except Exception as e2: \
    print(f"Dummy conversion failed (expected if models missing, but should have triggered download): {e2}"); \
    os.remove("dummy.pdf"); \
    ' || echo "Model baking script encountered errors but continuing..."

# Copy the rest of the application
COPY . .

# Expose port
EXPOSE 8000

# Start command
CMD ["uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8000"]
