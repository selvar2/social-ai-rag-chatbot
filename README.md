<p align="center">
  <img src="https://img.shields.io/badge/Python-3.13+-3776AB?style=for-the-badge&logo=python&logoColor=white" />
  <img src="https://img.shields.io/badge/Flask-3.0+-000000?style=for-the-badge&logo=flask&logoColor=white" />
  <img src="https://img.shields.io/badge/Google%20Gemini-File%20Search-4285F4?style=for-the-badge&logo=google&logoColor=white" />
  <img src="https://img.shields.io/badge/License-MIT-green?style=for-the-badge" />
</p>

# RAG Chatbot

**AI-powered document Q&A using Google Gemini File Search**

A Retrieval-Augmented Generation (RAG) application that lets users upload PDF documents and ask natural-language questions about their content. Built on the **Google Gemini File Search API** (`google-genai` SDK), it indexes uploaded documents into searchable vector stores and returns AI-generated answers grounded in the actual document text — with source citations.

---

## Overview

- **Upload any PDF** — drug labels, research papers, manuals, contracts — and have it indexed automatically.
- **Ask questions in plain English** — the Gemini model searches your documents and generates answers backed by real content.
- **Source citations included** — every answer shows which document(s) were used, so you can verify the information.
- **Pre-loaded sample data** — ships with 3 FDA drug labels (Metformin, Atorvastatin, Lisinopril) so you can try it immediately.

---

## Architecture

### How It Works

```
 User                    Flask Backend              Google Cloud
  │                          │                          │
  ├─── Upload PDF ──────────►│                          │
  │                          ├─── Save locally          │
  │                          ├─── Upload to File ──────►│
  │                          │    Search Store           │
  │                          │◄── Index + confirm ──────┤
  │◄── 202 Accepted ────────┤                          │
  │                          │                          │
  ├─── Ask Question ────────►│                          │
  │                          ├─── Query Gemini  ───────►│
  │                          │    + File Search Tool    │
  │                          │◄── Grounded Answer ──────┤
  │◄── Answer + Sources ────┤                          │
```

### Data Flow Diagram

```mermaid
flowchart TB
    subgraph Client["Browser (chat.html)"]
        UI[Chat Interface]
        UP[PDF Upload Panel]
    end

    subgraph Server["Flask Backend"]
        direction TB
        RF["Route Layer<br/>(Blueprints)"]
        SVC["Service Layer"]
        CFG["Config"]
    end

    subgraph Google["Google Cloud"]
        GFS["Gemini File Search<br/>Store (Vector DB)"]
        GM["Gemini 2.5 Flash<br/>Model"]
    end

    UP -->|"POST /api/upload<br/>(multipart/form-data)"| RF
    UI -->|"POST /api/chat<br/>(JSON)"| RF
    RF --> SVC
    SVC -->|"upload_to_file_search_store()"| GFS
    SVC -->|"generate_content()<br/>+ File Search Tool"| GM
    GM -->|"Retrieves context"| GFS
    GM -->|"Grounded answer<br/>+ sources"| SVC
    SVC --> RF
    RF -->|"JSON response"| UI
```

### Request Lifecycle

```mermaid
sequenceDiagram
    participant U as User
    participant F as Flask API
    participant W as Async Worker
    participant G as Google GenAI

    Note over U,G: PDF Upload Flow (Async)
    U->>F: POST /api/upload (PDF file)
    F->>F: Validate (extension + magic bytes)
    F->>F: secure_filename() + save locally
    F->>W: Submit to ThreadPoolExecutor
    F-->>U: 202 Accepted {file_id, async: true}
    U->>F: GET /api/upload-status/{file_id}
    F-->>U: {status: "indexing", progress: 30}
    W->>G: upload_to_file_search_store()
    G-->>W: Operation complete
    W->>W: Update upload_jobs state
    U->>F: GET /api/upload-status/{file_id}
    F-->>U: {status: "completed", progress: 100}

    Note over U,G: Chat / Q&A Flow
    U->>F: POST /api/chat {message, session_id}
    F->>G: generate_content() + FileSearch tool
    G->>G: Search indexed documents
    G-->>F: Answer + grounding_metadata
    F->>F: Extract source citations
    F-->>U: {response, sources[], error: false}
```

### Component Architecture

```mermaid
graph LR
    subgraph "app/"
        INIT["__init__.py<br/>App Factory"]
        CONFIG["config.py<br/>Settings"]

        subgraph "routes/"
            CHAT["chat.py"]
            UPLOAD["upload.py"]
            HEALTH["health.py"]
        end

        subgraph "services/"
            GC["genai_client.py<br/>Client Singleton<br/>+ Global State"]
            SS["store_service.py<br/>Store Lifecycle"]
            US["upload_service.py<br/>Upload / Delete"]
        end

        subgraph "utils/"
            HELP["helpers.py<br/>Validation"]
        end
    end

    INIT --> CHAT
    INIT --> UPLOAD
    INIT --> HEALTH
    CHAT --> GC
    CHAT --> SS
    UPLOAD --> US
    UPLOAD --> SS
    UPLOAD --> HELP
    US --> GC
    SS --> GC
    CONFIG --> INIT
    CONFIG --> GC
```

---

## Tech Stack

| Layer | Technology |
|-------|-----------|
| **AI / LLM** | Google Gemini 2.5 Flash (`google-genai` SDK) |
| **Retrieval** | Google Gemini File Search API (vector store + semantic search) |
| **Backend** | Python 3.13+, Flask 3.x, Flask-CORS |
| **Frontend** | Vanilla HTML / CSS / JS (Neo-Brutalist terminal theme) |
| **PDF Preview** | PDF.js (client-side rendering) |
| **Async Processing** | `concurrent.futures.ThreadPoolExecutor` |
| **Testing** | pytest (unit), Puppeteer (E2E) |
| **Environment** | python-dotenv, `.env` file |

---

## Project Structure

```
rag-socialai/
├── app/                          # Python application package
│   ├── __init__.py               # Flask app factory (create_app)
│   ├── config.py                 # All configuration & environment vars
│   ├── routes/                   # Flask Blueprints (API layer)
│   │   ├── chat.py               # /api/chat, /api/drugs, /api/session, /api/initialize
│   │   ├── upload.py             # /api/upload, /api/upload-status, /api/uploads, DELETE
│   │   └── health.py             # /api/health
│   ├── services/                 # Business logic layer
│   │   ├── genai_client.py       # GenAI client singleton + shared state
│   │   ├── store_service.py      # File search store lifecycle
│   │   └── upload_service.py     # PDF upload, indexing, deletion
│   └── utils/
│       └── helpers.py            # File validation, operation polling
├── templates/
│   └── chat.html                 # Full-featured chat UI (single-page app)
├── static/                       # Static assets (CSS, JS, images)
├── tests/
│   ├── test_backend.py           # 20 Python unit tests (pytest)
│   └── test_upload_ui.js         # 27 Puppeteer E2E tests
├── scripts/
│   ├── create_sample_pdfs.py     # Generate sample FDA drug label PDFs
│   └── drug_label_search.py      # Standalone search utility
├── data/                         # Sample PDF documents
│   ├── metformin.pdf
│   ├── atorvastatin.pdf
│   └── lisinopril.pdf
├── uploads/                      # User-uploaded PDFs (gitignored)
├── run.py                        # Application entry point
├── requirements.txt              # Python dependencies
├── package.json                  # Node.js config (Puppeteer tests)
├── .env                          # Environment variables (gitignored)
└── .gitignore
```

---

## Getting Started

### Prerequisites

| Requirement | Version |
|-------------|---------|
| Python | 3.13+ |
| Node.js | 18+ (only for E2E tests) |
| Google API Key | From [Google AI Studio](https://aistudio.google.com/apikey) |

### 1. Clone the Repository

```bash
git clone https://github.com/your-username/rag-socialai.git
cd rag-socialai
```

### 2. Install Python Dependencies

```bash
pip install -r requirements.txt
```

### 3. Set Up Environment Variables

Create a `.env` file in the project root:

```env
# Required
GOOGLE_API_KEY=your-google-api-key-here

# Optional (defaults shown)
PORT=5001
USE_ASYNC_INDEXING=true
FLASK_DEBUG=false
SECRET_KEY=your-random-secret-key
CORS_ORIGINS=http://localhost:5001,http://127.0.0.1:5001
```

> **Get your API key:** Visit [Google AI Studio](https://aistudio.google.com/apikey), sign in, and create a new API key. The Gemini File Search API is included at no cost during the free tier.

### 4. Generate Sample PDFs (Optional)

The sample drug label PDFs can be regenerated if needed:

```bash
python scripts/create_sample_pdfs.py
```

### 5. Run the Application

```bash
python run.py
```

You should see:

```
============================================================
 RAG SocialAI - Chat API Server with PDF Upload
============================================================

Initialising GenAI client...
  Client initialised successfully

Initialising default file search store...

------------------------------------------------------------
 API Server starting on http://localhost:5001
------------------------------------------------------------
```

### 6. Open in Browser

Navigate to **http://localhost:5001** to start chatting.

---

## Usage

### Quick Start (3 Steps)

1. **Open the app** at `http://localhost:5001`
2. **Ask a question** about the pre-loaded drug labels:
   - *"What are the side effects of metformin?"*
   - *"Compare atorvastatin and lisinopril dosage recommendations"*
   - *"What drug class does lisinopril belong to?"*
3. **View the answer** with source citations showing which documents were referenced

### Upload Your Own PDFs

1. Click the **"+ Add PDF"** button or expand the upload panel
2. **Drag & drop** a PDF file or click to browse
3. The file is uploaded and indexed asynchronously — watch the progress indicator
4. Once indexed, ask questions about your uploaded document
5. To remove a file, click the **X** icon on the file tag

### Filter by Drug Category

Use the category dropdown to filter queries to specific drug classes:
- **All Documents** — searches everything
- **Cardiovascular** — atorvastatin, lisinopril
- **Diabetes** — metformin

---

## API Endpoints

### Chat & Query

| Method | Endpoint | Description |
|--------|----------|-------------|
| `POST` | `/api/chat` | Send a question, get an AI answer with sources |
| `GET` | `/api/drugs` | List available pre-loaded drugs and metadata |
| `POST` | `/api/session` | Create a new upload session |
| `POST` | `/api/initialize` | Re-initialize the default document store |

#### `POST /api/chat` — Example

```bash
curl -X POST http://localhost:5001/api/chat \
  -H "Content-Type: application/json" \
  -d '{"message": "What are the side effects of metformin?"}'
```

**Response:**

```json
{
  "response": "Common side effects of metformin include nausea, vomiting, diarrhea...",
  "sources": [
    { "name": "metformin", "snippet": "ADVERSE REACTIONS: The most common..." }
  ],
  "error": false
}
```

### File Upload & Management

| Method | Endpoint | Description |
|--------|----------|-------------|
| `POST` | `/api/upload` | Upload a PDF (returns 202 for async) |
| `GET` | `/api/upload-status/:file_id` | Poll indexing progress |
| `GET` | `/api/uploads/:session_id` | List uploaded files for a session |
| `DELETE` | `/api/uploads/:session_id/:file_id` | Delete a file (local + remote) |

#### `POST /api/upload` — Example

```bash
curl -X POST http://localhost:5001/api/upload \
  -F "file=@document.pdf" \
  -F "session_id=my-session-123"
```

**Response (202 Accepted):**

```json
{
  "success": true,
  "file_id": "a1b2c3d4",
  "filename": "document.pdf",
  "session_id": "my-session-123",
  "message": "Upload accepted, indexing in progress",
  "async": true
}
```

### Monitoring

| Method | Endpoint | Description |
|--------|----------|-------------|
| `GET` | `/api/health` | Health check with system status |

#### `GET /api/health` — Example

```json
{
  "status": "healthy",
  "model": "gemini-2.5-flash",
  "default_store_initialized": true,
  "active_user_sessions": 1,
  "uploaded_files": 3,
  "async_indexing_enabled": true,
  "pending_jobs": 0
}
```

---

## Testing

### Run All Tests

```bash
# Python unit tests (20 tests)
python -m pytest tests/test_backend.py -v

# Puppeteer E2E tests (27 tests)
npm install          # first time only
npm test
```

### Test Coverage

| Suite | Tests | What's Covered |
|-------|-------|----------------|
| `test_backend.py` | 20 | Upload/delete endpoints, async worker, health check, file validation, error handling |
| `test_upload_ui.js` | 27 | UI collapse/expand, drag-and-drop, file chooser, accessibility, responsive layout, async polling |

### Manual Testing Guide

#### Test 1: Health Check

```bash
curl http://localhost:5001/api/health
```

Expected: `{"status": "healthy", ...}`

#### Test 2: Chat with Pre-loaded Documents

```bash
curl -X POST http://localhost:5001/api/chat \
  -H "Content-Type: application/json" \
  -d '{"message": "What is the recommended dosage of atorvastatin?"}'
```

Expected: A detailed answer referencing the atorvastatin drug label.

#### Test 3: Upload a PDF

```bash
curl -X POST http://localhost:5001/api/upload \
  -F "file=@your-document.pdf" \
  -F "session_id=test-session"
```

Expected: `202 Accepted` with a `file_id`.

#### Test 4: Poll Upload Status

```bash
curl http://localhost:5001/api/upload-status/{file_id}
```

Expected: `{"status": "completed", "progress": 100}` after indexing finishes.

#### Test 5: Chat with Uploaded Document

```bash
curl -X POST http://localhost:5001/api/chat \
  -H "Content-Type: application/json" \
  -d '{"message": "Summarize the document", "session_id": "test-session"}'
```

Expected: Answer grounded in your uploaded document.

#### Test 6: Delete an Uploaded File

```bash
curl -X DELETE http://localhost:5001/api/uploads/test-session/{file_id}
```

Expected: `{"success": true, "message": "File deleted successfully"}`

#### Test 7: Browser UI Testing

1. Open `http://localhost:5001`
2. Verify the chat interface loads with the dark terminal theme
3. Click "+ Add PDF" — the upload panel should expand
4. Drag a PDF onto the drop zone — upload should start with progress feedback
5. Type a question and press Enter — the AI response should appear with source tags
6. Click the X on an uploaded file — it should be removed

---

## Environment Variables

| Variable | Required | Default | Description |
|----------|----------|---------|-------------|
| `GOOGLE_API_KEY` | Yes | — | Google AI Studio API key |
| `PORT` | No | `5001` | Server port |
| `USE_ASYNC_INDEXING` | No | `true` | Async PDF indexing (returns 202) |
| `FLASK_DEBUG` | No | `false` | Flask debug mode |
| `SECRET_KEY` | No | Auto-generated | Flask session secret key |
| `CORS_ORIGINS` | No | `localhost:5001` | Allowed CORS origins (comma-separated) |

---

## Security

This application has been through a comprehensive security audit. Key measures include:

| Area | Protection |
|------|-----------|
| **Secrets** | `.env` is gitignored; API keys never exposed to frontend |
| **File Upload** | Extension check + PDF magic bytes validation + `secure_filename()` + path traversal defense |
| **XSS** | All user content is HTML-entity-escaped before DOM insertion |
| **CORS** | Restricted to configured origins (not wildcard `*`) |
| **Error Handling** | Generic error messages to clients; full details logged server-side only |
| **Headers** | `X-Content-Type-Options`, `X-Frame-Options`, `X-XSS-Protection`, `Referrer-Policy` |
| **Debug Mode** | `debug=False` by default; controlled via `FLASK_DEBUG` env var |
| **Secret Key** | Cryptographically random (`secrets.token_hex(32)`) if not set |
| **Dependencies** | Pinned minimum versions for known CVE patches |

---

## Internal Architecture Details

### State Management

All mutable application state is centralized in `app/services/genai_client.py`:

```python
client = None                    # Google GenAI client singleton
default_store_name = None        # Default file search store name
user_stores = {}                 # session_id -> {store_name, files, created_at}
uploaded_files = {}              # file_id -> {filename, path, status, ...}
upload_jobs = {}                 # file_id -> {status, progress, error}
upload_lock = threading.Lock()   # Thread safety for concurrent uploads
```

Other modules access this state via `import app.services.genai_client as gc` (module-level import) to ensure they always read the latest value — not a stale copy captured at import time.

### Async Upload Pipeline

```mermaid
stateDiagram-v2
    [*] --> Pending: File received
    Pending --> Processing: Submitted to ThreadPool
    Processing --> Uploading: Worker starts
    Uploading --> Indexing: File sent to Google
    Indexing --> Completed: Index ready
    Indexing --> Error: Timeout/failure
    Uploading --> Error: API error
    Completed --> [*]
    Error --> [*]
```

The frontend polls `GET /api/upload-status/{file_id}` every 2 seconds to track progress through these states.

### File Search Store Architecture

```mermaid
graph TB
    subgraph "Default Store (fda-drug-labels)"
        D1["metformin.pdf<br/>category: diabetes"]
        D2["atorvastatin.pdf<br/>category: cardiovascular"]
        D3["lisinopril.pdf<br/>category: cardiovascular"]
    end

    subgraph "User Store (user-uploads-{session})"
        U1["uploaded-doc-1.pdf"]
        U2["uploaded-doc-2.pdf"]
    end

    Q["User Query"] --> GM["Gemini 2.5 Flash"]
    GM -->|"FileSearch tool"| D1
    GM -->|"FileSearch tool"| U1
    GM --> R["Grounded Response<br/>+ Source Citations"]
```

When a user asks a question, the query is sent to both the default store and the user's session store simultaneously. The Gemini model searches across all stores and returns answers grounded in the most relevant documents.

---

## Troubleshooting

| Problem | Solution |
|---------|----------|
| `GOOGLE_API_KEY not set` | Create `.env` file with your API key |
| `Port already in use` | Change `PORT` in `.env` or kill the existing process |
| `default_store_initialized: false` | Wait 30-60 seconds for initial PDF indexing to complete |
| Upload fails with "not a valid PDF" | File must start with `%PDF` magic bytes (not just `.pdf` extension) |
| CORS errors in browser | Add your origin to `CORS_ORIGINS` in `.env` |
| `ModuleNotFoundError` | Run `pip install -r requirements.txt` |

---

## License

MIT License. See [LICENSE](LICENSE) for details.

---

<p align="center">
  Built with Google Gemini File Search API + Flask
</p>
