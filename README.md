# RefLens: End-to-End Evidence-Grounded Citation Verification with LLM Agents

RefLens is a full-stack web application designed to provide deep insights into academic papers by analyzing their citation networks. It leverages a multi-agent system built with LangGraph to automate the entire workflow, from extracting references in a PDF to fetching cited papers and performing in-depth analysis.

## ✨ Core Features

-   **High-Speed Processing**: Uses a parallel Producer-Consumer architecture for crawling and PDF processing.
-   **Smart Model Selection**:
    -   **Fast Mode**: Default to **Gemini Flash** for quick, lightweight analysis.
    -   **Pro Mode**: Default to **Gemini Pro** for deep, reasoning-heavy verification.
-   **PDF Upload & Preprocessing**: Smartly handles new uploads vs. existing files using fuzzy matching to prevent duplicates.
-   **Automated Reference Crawling**: 
    -   **Hybrid Search**: Prioritizes ArXiv/Semantic Scholar APIs for speed, falling back to a Selenium-based crawler only when necessary.
    -   **Robustness**: Features self-healing, CAPTCHA handling, and text-based citation matching.
-   **In-depth Citation Verification**: Two-tiered analysis using LLMs:
    -   **Sentence-Level**: Validates individual citation claims against the referenced text.
    -   **Paper-Level**: Assesses the strategic importance of each reference.
-   **Real-time Analysis**: WebSocket-based status updates for live feedback.
-   **Interactive Reports**: Dynamic charts, data tables, and downloadable JSON/Markdown reports.

## 🏗️ Architecture

```
┌───────────────────────────────┐      ┌───────────────────────────────────┐
│        Frontend (Client)      │      │          Backend (Server)         │
│      (React + Vite)           │      │       (FastAPI + LangGraph)       │
│      [hahaha1321/frontend]    │      │       [hahaha1321/backend]        │
├───────────────────────────────┤      ├───────────────────────────────────┤
│  - PDF Upload UI              │◀─────┼───▶ API Endpoints (/api/*)        │
│  - Real-time Status Display   │      │  - /upload                        │
│  - Interactive Reports        │      │  - /finalize_analysis             │
├───────────────────────────────┤      ├───────────────────────────────────┤
│                               │      │         Multi-Agent System        │
│                               │◀─────┼───▶ WebSocket (/api/ws)           │
│                               │      │  - Crawler Agent (Parallel)       │
│                               │      │  - Verification Agent             │
└───────────────────────────────┘      └───────────────────────────────────┘
```

## 🛠️ Tech Stack

| Category | Technology |
| --- | --- |
| **Frontend** | React, Vite, Tailwind (CSS), Nginx |
| **Backend** | FastAPI, Python 3.10+, Uvicorn |
| **AI Agents** | LangGraph, LangChain, OpenAI/Gemini/Anthropic |
| **OCR & PDF** | Marker (PyTorch), PyPDF2, Tesseract |
| **Crawling** | Selenium, ArXiv API, Semantic Scholar API |
| **Infrastructure** | Docker, Docker Compose |

## 🚀 Getting Started

### Option 1: Quick Start with Docker (Recommended)

You can run RefLens anywhere without installing Python or Node.js dependencies manually.

**Prerequisites:**
- Docker & Docker Compose

**Steps:**
1.  **Clone the repository.**
2.  **Configure Environment:**
    ```bash
    cp backend/.env.template backend/.env
    # Edit backend/.env with your API Keys (OPENAI_API_KEY, GOOGLE_API_KEY, etc.)
    ```
3.  **Run with Pre-built Images:**
    Use `docker-compose.release.yml` to pull images from Docker Hub.
    ```bash
    # (Optional) Rename/Alias it for convenience
    mv docker-compose.release.yml docker-compose.yml 
    
    docker-compose up -d
    ```
    *Images will be pulled from `hahaha1321/reflens-backend` and `hahaha1321/reflens-frontend`.*

4.  **Access the App:**
    -   Frontend: `http://localhost`
    -   API Documentation: `http://localhost/api/docs`

### Option 2: Build & Run Locally (For Developers)

If you want to modify code or debug locally, you can either run the services directly or build the Docker images from source.

**A. Run with Docker (Build from Source):**
```bash
docker-compose up --build
```
*This uses `docker-compose.yml` to build images locally from your current code.*

**B. Run Directly (No Docker):**

1.  **Backend Setup**:
    ```bash
    cd backend
    uv venv           # Create venv
    source .venv/bin/activate
    uv pip install -r requirements.txt
    
    # Run Server
    uvicorn main:app --port 8000 --reload
    ```

2.  **Frontend Setup**:
    ```bash
    cd frontend
    npm install
    npm run dev
    ```

## 🐋 Docker Hub Repository

The official images are hosted on Docker Hub:
-   **Backend**: `hahaha1321/reflens-backend:latest`
-   **Frontend**: `hahaha1321/reflens-frontend:latest`

## 📂 Project Structure

```
RefLens/
├── backend/
│   ├── app/                # Core Logic & Agents
│   ├── data/               # Persistent data (PDFs, Logs)
│   ├── main.py             # Entry point
│   ├── requirements.txt    # Dependencies (Optimized for Docker)
│   └── Dockerfile          # Backend Image Build
├── frontend/
│   ├── src/                # React Source
│   ├── nginx.conf          # Nginx Proxy Config
│   └── Dockerfile          # Frontend Image Build
├── docker-compose.yml      # Local Build Config
├── docker-compose.release.yml # Production/Pre-built Config
└── push_to_hub.sh          # Deployment Script
```

## 📝 License

This project is open-source.