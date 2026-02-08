#!/usr/bin/env python3
"""
Chat API Backend for Drug Label Search with PDF Upload Support

This Flask-based API provides REST endpoints for:
- Querying drug labels using Google GenAI file search
- Uploading custom PDFs for Q&A
- Managing file search stores

Usage:
    python chat_api.py

The API will be available at http://localhost:5000
"""

import os
import sys
import time
import json
import uuid
import tempfile
from pathlib import Path
from typing import Optional, Dict, List
from flask import Flask, request, jsonify, send_from_directory
from flask_cors import CORS
from werkzeug.utils import secure_filename
from dotenv import load_dotenv

# Load environment variables
load_dotenv()

# Verify API key
if not os.getenv("GOOGLE_API_KEY"):
    print("Error: GOOGLE_API_KEY not found in environment variables")
    sys.exit(1)

# Import Google GenAI
try:
    from google import genai
    from google.genai import types
except ImportError:
    print("Error: google-genai package not installed")
    print("Install with: pip install google-genai")
    sys.exit(1)

# =============================================================================
# CONFIGURATION
# =============================================================================

app = Flask(__name__)
CORS(app)  # Enable CORS for frontend requests

# Upload configuration
UPLOAD_FOLDER = Path(__file__).parent / "uploads"
UPLOAD_FOLDER.mkdir(exist_ok=True)
ALLOWED_EXTENSIONS = {'pdf'}
MAX_CONTENT_LENGTH = 50 * 1024 * 1024  # 50MB max file size

app.config['UPLOAD_FOLDER'] = str(UPLOAD_FOLDER)
app.config['MAX_CONTENT_LENGTH'] = MAX_CONTENT_LENGTH

MODEL_NAME = "gemini-2.5-flash"
DEFAULT_STORE_NAME = "fda-drug-labels"
USER_STORE_PREFIX = "user-uploads"
PDF_FILES = ["metformin.pdf", "atorvastatin.pdf", "lisinopril.pdf"]

# Drug metadata
DRUG_METADATA = {
    "metformin.pdf": {
        "display_name": "metformin",
        "metadata": [
            {"key": "category", "string_value": "diabetes"},
            {"key": "year", "numeric_value": 2017},
            {"key": "drug_class", "string_value": "biguanide"}
        ]
    },
    "atorvastatin.pdf": {
        "display_name": "atorvastatin",
        "metadata": [
            {"key": "category", "string_value": "cardiovascular"},
            {"key": "year", "numeric_value": 2019},
            {"key": "drug_class", "string_value": "statin"}
        ]
    },
    "lisinopril.pdf": {
        "display_name": "lisinopril",
        "metadata": [
            {"key": "category", "string_value": "cardiovascular"},
            {"key": "year", "numeric_value": 2018},
            {"key": "drug_class", "string_value": "ace-inhibitor"}
        ]
    }
}

# Global state
client = None
default_store_name = None
user_stores: Dict[str, dict] = {}  # session_id -> {store_name, files: []}
uploaded_files: Dict[str, dict] = {}  # file_id -> {filename, store_name, status}


# =============================================================================
# HELPER FUNCTIONS
# =============================================================================

def allowed_file(filename: str) -> bool:
    """Check if file extension is allowed."""
    return '.' in filename and filename.rsplit('.', 1)[1].lower() in ALLOWED_EXTENSIONS


def wait_for_operation(op, description: str = "Operation", max_attempts: int = 60) -> bool:
    """Wait for an async operation to complete."""
    attempts = 0
    while not op.done and attempts < max_attempts:
        time.sleep(3)
        op = client.operations.get(op)
        attempts += 1
    return op.done


def initialize_default_store() -> Optional[str]:
    """Initialize the default file search store with drug labels."""
    global default_store_name

    print("Initializing default file search store...")

    # Check if store already exists
    try:
        stores = list(client.file_search_stores.list())
        for store in stores:
            if DEFAULT_STORE_NAME in store.display_name:
                print(f"Using existing store: {store.name}")
                default_store_name = store.name
                return store.name
    except Exception as e:
        print(f"Error listing stores: {e}")

    # Create new store
    try:
        store = client.file_search_stores.create(
            config={"display_name": DEFAULT_STORE_NAME}
        )
        print(f"Created store: {store.name}")
        default_store_name = store.name

        # Upload PDF files
        for pdf_file in PDF_FILES:
            if Path(pdf_file).exists():
                metadata = DRUG_METADATA.get(pdf_file, {})
                display_name = metadata.get("display_name", pdf_file.replace(".pdf", ""))
                custom_metadata = metadata.get("metadata")

                config = {"display_name": display_name}
                if custom_metadata:
                    config["custom_metadata"] = custom_metadata

                print(f"Uploading {pdf_file}...")
                op = client.file_search_stores.upload_to_file_search_store(
                    file=pdf_file,
                    file_search_store_name=store.name,
                    config=config
                )
                if wait_for_operation(op, f"Indexing {display_name}"):
                    print(f"  Uploaded: {display_name}")
                else:
                    print(f"  Timeout uploading: {display_name}")
            else:
                print(f"  Warning: File not found: {pdf_file}")

        return store.name

    except Exception as e:
        print(f"Error creating store: {e}")
        return None


def get_or_create_user_store(session_id: str) -> Optional[str]:
    """Get or create a file search store for user uploads."""
    global user_stores

    if session_id in user_stores:
        return user_stores[session_id]['store_name']

    try:
        store_display_name = f"{USER_STORE_PREFIX}-{session_id[:8]}"
        store = client.file_search_stores.create(
            config={"display_name": store_display_name}
        )
        user_stores[session_id] = {
            'store_name': store.name,
            'files': [],
            'created_at': time.time()
        }
        print(f"Created user store: {store.name}")
        return store.name
    except Exception as e:
        print(f"Error creating user store: {e}")
        return None


def upload_pdf_to_store(file_path: str, store_name: str, display_name: str,
                        category: str = "user-upload") -> dict:
    """Upload a PDF file to a file search store."""
    try:
        config = {
            "display_name": display_name,
            "custom_metadata": [
                {"key": "category", "string_value": category},
                {"key": "upload_time", "string_value": time.strftime("%Y-%m-%d %H:%M:%S")}
            ]
        }

        op = client.file_search_stores.upload_to_file_search_store(
            file=file_path,
            file_search_store_name=store_name,
            config=config
        )

        if wait_for_operation(op, f"Indexing {display_name}", max_attempts=40):
            return {"success": True, "message": f"Successfully indexed {display_name}"}
        else:
            return {"success": False, "message": f"Timeout indexing {display_name}"}

    except Exception as e:
        return {"success": False, "message": f"Error uploading: {str(e)}"}


def query_stores(query: str, store_names: List[str], metadata_filter: Optional[str] = None) -> dict:
    """Query multiple file search stores."""
    if not store_names:
        return {
            "response": "Error: No stores available for querying.",
            "sources": [],
            "error": True
        }

    try:
        # Configure file search
        if metadata_filter:
            file_search_config = types.FileSearch(
                file_search_store_names=store_names,
                metadata_filter=metadata_filter
            )
        else:
            file_search_config = types.FileSearch(
                file_search_store_names=store_names
            )

        # Generate response
        response = client.models.generate_content(
            model=MODEL_NAME,
            contents=query,
            config=types.GenerateContentConfig(
                tools=[
                    types.Tool(file_search=file_search_config)
                ]
            )
        )

        # Extract sources
        sources = []
        try:
            if (hasattr(response, 'candidates') and
                response.candidates and
                hasattr(response.candidates[0], 'grounding_metadata') and
                response.candidates[0].grounding_metadata and
                hasattr(response.candidates[0].grounding_metadata, 'grounding_chunks')):

                chunks = response.candidates[0].grounding_metadata.grounding_chunks
                if chunks:
                    seen_sources = set()
                    for chunk in chunks:
                        if hasattr(chunk, 'retrieved_context'):
                            ctx = chunk.retrieved_context
                            source_name = getattr(ctx, 'title', 'Unknown')
                            if source_name not in seen_sources:
                                seen_sources.add(source_name)
                                source_text = getattr(ctx, 'text', '')[:200] if hasattr(ctx, 'text') else ''
                                sources.append({
                                    "name": source_name,
                                    "snippet": source_text
                                })
        except Exception as e:
            print(f"Error extracting sources: {e}")

        return {
            "response": response.text,
            "sources": sources,
            "error": False
        }

    except Exception as e:
        print(f"Error querying: {e}")
        return {
            "response": f"Error processing your question: {str(e)}",
            "sources": [],
            "error": True
        }


# =============================================================================
# API ROUTES
# =============================================================================

@app.route('/api/health', methods=['GET'])
def health_check():
    """Health check endpoint."""
    return jsonify({
        "status": "healthy",
        "model": MODEL_NAME,
        "default_store_initialized": default_store_name is not None,
        "active_user_sessions": len(user_stores),
        "uploaded_files": len(uploaded_files)
    })


@app.route('/api/chat', methods=['POST'])
def chat():
    """
    Main chat endpoint.

    Request body:
        {
            "message": "User's question",
            "session_id": "optional session ID for user uploads",
            "include_default": true/false (include default drug labels),
            "filter": "optional metadata filter"
        }

    Response:
        {
            "response": "AI response text",
            "sources": [{"name": "source", "snippet": "text"}],
            "error": false
        }
    """
    try:
        data = request.get_json()

        if not data or 'message' not in data:
            return jsonify({
                "response": "Error: No message provided",
                "sources": [],
                "error": True
            }), 400

        message = data['message']
        session_id = data.get('session_id')
        include_default = data.get('include_default', True)
        metadata_filter = data.get('filter')

        # Build list of stores to query
        store_names = []

        if include_default and default_store_name:
            store_names.append(default_store_name)

        if session_id and session_id in user_stores:
            store_names.append(user_stores[session_id]['store_name'])

        if not store_names:
            # Initialize default store if needed
            if not default_store_name:
                initialize_default_store()
            if default_store_name:
                store_names.append(default_store_name)

        # Query the stores
        result = query_stores(message, store_names, metadata_filter)

        return jsonify(result)

    except Exception as e:
        return jsonify({
            "response": f"Server error: {str(e)}",
            "sources": [],
            "error": True
        }), 500


@app.route('/api/upload', methods=['POST'])
def upload_pdf():
    """
    Upload a PDF file for Q&A.

    Form data:
        - file: The PDF file
        - session_id: Session identifier
        - category: Optional category for the document

    Response:
        {
            "success": true/false,
            "file_id": "unique file ID",
            "filename": "original filename",
            "message": "status message"
        }
    """
    try:
        # Check if file was provided
        if 'file' not in request.files:
            return jsonify({
                "success": False,
                "message": "No file provided"
            }), 400

        file = request.files['file']
        session_id = request.form.get('session_id', str(uuid.uuid4()))
        category = request.form.get('category', 'user-upload')

        if file.filename == '':
            return jsonify({
                "success": False,
                "message": "No file selected"
            }), 400

        if not allowed_file(file.filename):
            return jsonify({
                "success": False,
                "message": "Only PDF files are allowed"
            }), 400

        # Generate unique file ID and save file
        file_id = str(uuid.uuid4())[:8]
        original_filename = secure_filename(file.filename)
        safe_filename = f"{file_id}_{original_filename}"
        file_path = UPLOAD_FOLDER / safe_filename

        file.save(str(file_path))
        print(f"Saved uploaded file: {file_path}")

        # Track the upload
        uploaded_files[file_id] = {
            "filename": original_filename,
            "path": str(file_path),
            "session_id": session_id,
            "status": "uploading",
            "category": category
        }

        # Get or create user store
        store_name = get_or_create_user_store(session_id)
        if not store_name:
            uploaded_files[file_id]["status"] = "error"
            return jsonify({
                "success": False,
                "file_id": file_id,
                "filename": original_filename,
                "message": "Failed to create file search store"
            }), 500

        # Upload to GenAI file search
        display_name = original_filename.replace('.pdf', '')
        result = upload_pdf_to_store(str(file_path), store_name, display_name, category)

        if result["success"]:
            uploaded_files[file_id]["status"] = "indexed"
            user_stores[session_id]['files'].append({
                "file_id": file_id,
                "filename": original_filename,
                "display_name": display_name
            })
            return jsonify({
                "success": True,
                "file_id": file_id,
                "filename": original_filename,
                "session_id": session_id,
                "message": f"Successfully uploaded and indexed {original_filename}"
            })
        else:
            uploaded_files[file_id]["status"] = "error"
            return jsonify({
                "success": False,
                "file_id": file_id,
                "filename": original_filename,
                "message": result["message"]
            }), 500

    except Exception as e:
        print(f"Upload error: {e}")
        return jsonify({
            "success": False,
            "message": f"Upload failed: {str(e)}"
        }), 500


@app.route('/api/uploads/<session_id>', methods=['GET'])
def list_uploads(session_id: str):
    """List all uploaded files for a session."""
    if session_id not in user_stores:
        return jsonify({
            "files": [],
            "message": "No uploads found for this session"
        })

    files = user_stores[session_id].get('files', [])
    return jsonify({
        "files": files,
        "store_name": user_stores[session_id]['store_name']
    })


@app.route('/api/uploads/<session_id>/<file_id>', methods=['DELETE'])
def delete_upload(session_id: str, file_id: str):
    """Delete an uploaded file."""
    if file_id not in uploaded_files:
        return jsonify({
            "success": False,
            "message": "File not found"
        }), 404

    try:
        file_info = uploaded_files[file_id]
        file_path = Path(file_info['path'])

        # Delete local file
        if file_path.exists():
            file_path.unlink()

        # Remove from tracking
        del uploaded_files[file_id]

        # Remove from user store files list
        if session_id in user_stores:
            user_stores[session_id]['files'] = [
                f for f in user_stores[session_id]['files']
                if f['file_id'] != file_id
            ]

        return jsonify({
            "success": True,
            "message": "File deleted successfully"
        })

    except Exception as e:
        return jsonify({
            "success": False,
            "message": f"Error deleting file: {str(e)}"
        }), 500


@app.route('/api/drugs', methods=['GET'])
def list_drugs():
    """List available default drugs and their metadata."""
    drugs = []
    for filename, data in DRUG_METADATA.items():
        drug_info = {
            "name": data["display_name"],
            "file": filename,
            "metadata": {}
        }
        for meta in data.get("metadata", []):
            key = meta["key"]
            value = meta.get("string_value") or meta.get("numeric_value")
            drug_info["metadata"][key] = value
        drugs.append(drug_info)

    return jsonify({"drugs": drugs})


@app.route('/api/initialize', methods=['POST'])
def initialize():
    """Initialize or reinitialize the default file search store."""
    global default_store_name
    default_store_name = None
    store_name = initialize_default_store()

    if store_name:
        return jsonify({
            "status": "initialized",
            "store_name": store_name
        })
    else:
        return jsonify({
            "status": "error",
            "message": "Failed to initialize store"
        }), 500


@app.route('/api/session', methods=['POST'])
def create_session():
    """Create a new session for uploads."""
    session_id = str(uuid.uuid4())
    return jsonify({
        "session_id": session_id,
        "message": "Session created. Use this ID for uploads."
    })


# =============================================================================
# MAIN
# =============================================================================

if __name__ == "__main__":
    print("=" * 60)
    print(" RAG SocialAI - Chat API Server with PDF Upload")
    print("=" * 60)

    # Initialize GenAI client
    print("\nInitializing GenAI client...")
    try:
        client = genai.Client()
        print("  Client initialized successfully")
    except Exception as e:
        print(f"  Error: {e}")
        sys.exit(1)

    # Initialize default store on startup
    print("\nInitializing default file search store...")
    initialize_default_store()

    # Start Flask server
    print("\n" + "-" * 60)
    print(" API Server starting on http://localhost:5000")
    print("-" * 60)
    print("\nEndpoints:")
    print("  POST /api/chat         - Send chat messages")
    print("  POST /api/upload       - Upload PDF files")
    print("  GET  /api/uploads/:sid - List uploaded files")
    print("  DELETE /api/uploads/:sid/:fid - Delete uploaded file")
    print("  GET  /api/health       - Health check")
    print("  GET  /api/drugs        - List default drugs")
    print("  POST /api/session      - Create new session")
    print("  POST /api/initialize   - Reinitialize default store")
    print("\nUpload folder:", UPLOAD_FOLDER)
    print("\nPress Ctrl+C to stop the server")
    print("-" * 60 + "\n")

    app.run(host='0.0.0.0', port=5000, debug=False)
