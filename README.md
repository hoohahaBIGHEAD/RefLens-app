# RefLens: AI-Powered Multi-Agent Framework for Academic Citation Analysis

RefLens is a full-stack web application designed to provide deep insights into academic papers by analyzing their citation networks. It leverages a multi-agent system built with LangGraph to automate the entire workflow, from extracting references in a PDF to fetching cited papers and performing in-depth analysis.

## ✨ Core Features

-   **PDF Upload & Preprocessing**: Upload any academic paper in PDF format to kickstart the analysis.
-   **Automated Reference Crawling**: Automatically searches for and downloads cited papers from the web using a Selenium-based crawler.
-   **Real-time Analysis Status**: Monitor the entire multi-stage analysis process in real-time through a WebSocket connection.
-   **In-depth Citation Verification**: Utilizes Large Language Models (LLMs) to perform two levels of analysis:
    -   **Sentence-Level Verification**: Validates each citation sentence in the source paper against the content of the referenced paper.
    -   **Paper-Level Analysis**: Assesses the overall strategic importance and usage of each referenced paper.
-   **Interactive Data Visualization**: Explore the analysis results through interactive charts and filterable data tables.
-   **Dynamic Analysis Configuration**: Customize the analysis by providing your own prompts and setting parameters like user level, analysis focus, and target audience directly from the UI.
-   **View Previous Analyses**: Upload and view previously generated analysis JSON files.

## 🏗️ Architecture

RefLens is built on a modern full-stack architecture, separating the client-side user interface from the backend processing engine.

```
┌───────────────────────────────┐      ┌───────────────────────────────────┐
│        Frontend (Client)      │      │          Backend (Server)         │
│      (React + Vite)           │      │       (FastAPI + LangGraph)       │
├───────────────────────────────┤      ├───────────────────────────────────┤
│  - PDF Upload UI              │◀─────┼───▶ API Endpoints (/api/*)        │
│  - Real-time Status Display   │      │  - /upload                        │
│  - Interactive Reports        │      │  - /finalize_analysis             │
│  - Dynamic Configurations     │      │                                   │
├───────────────────────────────┤      ├───────────────────────────────────┤
│                               │      │         Multi-Agent System        │
│                               │◀─────┼───▶ WebSocket (/api/ws)           │
│                               │      │  - Crawler Agent                  │
│                               │      │  - Sentence Verification Agent    │
│                               │      │  - Reference Verification Agent   │
└───────────────────────────────┘      └───────────────────────────────────┘
```

-   **Frontend**: A single-page application (SPA) built with React and Vite. It handles user interactions, file uploads, and renders the analysis results.
-   **Backend**: A powerful analysis server built with FastAPI. It exposes RESTful APIs to the frontend and uses WebSockets for real-time status updates.
-   **AI Core**: A multi-agent system orchestrated by LangGraph. Each agent is a specialized worker responsible for a specific stage of the analysis pipeline (e.g., crawling, verification, reporting).

## 🛠️ Tech Stack

| Category          | Technology                                   |
| ----------------- | -------------------------------------------- |
| **Frontend**      | React, Vite, JavaScript, CSS                 |
| **Backend**       | FastAPI, Python, LangGraph, LangChain        |
| **LLM Integration** | OpenAI (GPT-4o, GPT-4o-mini)                 |
| **Web Crawling**  | Selenium, WebDriver Manager                  |
| **Async & Real-time** | Uvicorn, WebSockets, `asyncio`             |
| **Data Handling** | Pydantic, NLTK, PyPDF2                       |
| **Dev Tools**     | `uv` (pipenv alternative), ESLint              |

## 🚀 Getting Started

Follow these steps to set up and run the RefLens project on your local machine.

### 1. Prerequisites

-   Python 3.10+
-   Node.js 18+ and npm
-   Google Chrome browser (for Selenium crawler)
-   `uv` Python package manager (`pip install uv`)

### 2. Backend Setup

The installation order is crucial due to specific library dependencies.

1.  **Navigate to the backend directory:**
    ```bash
    cd backend
    ```

2.  **Create and activate a virtual environment:**
    ```bash
    uv venv
    source .venv/bin/activate   // mac
    .\.venv\Scripts\activate    // windows
    ```

3.  **Install base libraries:**
    ```bash
    uv pip install -r requirements.txt
    ```

4.  **Install the conflicting library separately:**
    After the main installation is complete, install `langchain-anthropic` if you wish to use Claude models.
    ```bash
    # Optional, only if you intend to use Anthropic models
    uv pip install langchain-anthropic
    ```

5.  **Set up environment variables:**
    Create a `.env` file in the `backend` directory and add your API key:
    ```
    OPENAI_API_KEY="your_openai_api_key_here"
    ```

6.  **Run the backend server:**
    ```bash
    uvicorn main:app --port 8000 --reload
    ```
    The backend server will be running at `http://localhost:8000`.

### 3. Frontend Setup

1.  **Navigate to the frontend directory in a new terminal:**
    ```bash
    cd frontend
    ```

2.  **Install dependencies:**
    ```bash
    npm install
    ```

3.  **Run the development server:**
    ```bash
    npm run dev
    ```
    The frontend application will be running at `http://localhost:5173`.

### 4. Usage

-   Open your browser and navigate to `http://localhost:5173`.
-   Upload a PDF file to start the pre-analysis (crawling).
-   Once crawling is complete, you can review the status and start the final, in-depth analysis.

## 📁 Project Structure

```
RefLens/
├── backend/
│   ├── app/                # Core application logic
│   │   ├── agents/         # LangGraph agent definitions
│   │   ├── prompts/        # Prompts for LLM agents
│   │   ├── tools/          # Tools used by agents (e.g., file IO)
│   │   ├── utils/          # Utility functions
│   │   ├── config.py       # Path and model configurations
│   │   ├── main.py         # FastAPI server and API endpoints
│   │   └── state.py        # AgentState definition
│   ├── data/               # Directory for all processed data
│   └── requirements.txt    # Python dependencies
│
└── frontend/
    ├── src/
    │   ├── components/     # React components
    │   ├── App.jsx         # Main application component
    │   └── main.jsx        # React entry point
    ├── public/             # Static assets
    └── package.json        # Node.js dependencies
```

## 🔌 API Endpoints

-   `POST /api/upload`: Uploads a PDF, saves it, and runs the initial preprocessing and crawling stages (Stages 1-3).
-   `POST /api/check_references`: Checks the availability of downloaded reference papers before final analysis.
-   `POST /api/finalize_analysis`: Triggers the final, in-depth analysis stages (Stages 4-5), including sentence and reference verification.
-   `GET /`: Health check endpoint.
-   `WS /api/ws/{client_id}`: WebSocket endpoint for real-time status updates. 