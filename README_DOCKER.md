# Docker Deployment Guide for RefLens

This guide explains how to deploy the RefLens project using Docker.
It runs both the Backend (FastAPI + Marker/PyTorch) and Frontend (React + Nginx) as Docker containers.

## System Requirements
- Docker Desktop (MacBook M-series recommended)
- Recommended: Allocate at least 4GB of RAM to Docker (for OCR models)

## Architecture
- **Backend Service**: 
  - Python 3.10 based
  - Includes PyTorch and Marker PDF(OCR) models
  - Includes Selenium (Chromium)
  - Persistent data storage via `/app/data` volume
- **Frontend Service**:
  - React application built and served via Nginx
  - Accessible on Port 80
  - Proxies `/api` requests to the Backend

## How to Run

### 1. Environment Configuration
Ensure the `backend/.env` file exists. If not, copy it from `backend/.env.template`.
```bash
cp backend/.env.template backend/.env
# Edit .env file as needed (API Keys, etc.)
```

### 2. Run Docker Compose
Execute the following command from the project root directory:
```bash
docker-compose up --build
```
The `--build` flag ensures images are rebuilt. This is required for the first run or if code changes.

### 3. Access
- **Frontend**: http://localhost
- **Backend API Docs**: http://localhost/api/docs (or http://localhost:8000/docs)

## Notes for MacBook Users
-   **Performance**: When running PyTorch models (OCR) in Docker, they default to CPU mode. GPU acceleration (MPS) on Apple Silicon is not directly accessible inside standard Docker containers. Therefore, OCR speed may be slower compared to native local execution.
-   **Memory**: We recommend allocating 4GB-8GB of memory in your Docker Desktop settings, as `marker-pdf` models can be memory-intensive.
- **Build Time**: The build process attempts to download `marker` models to bake them into the image. The first build may take some time.

## Development Guide
- If you modify the code, you must rebuild the images for changes to take effect (`docker-compose up --build`).
- Data in `backend/data` is shared with the host and persists across container restarts.
