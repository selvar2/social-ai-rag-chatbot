#!/usr/bin/env python3
"""
Entry point for RAG SocialAI.

Usage:
    python run.py
"""

import os
import sys
import logging

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
)
logger = logging.getLogger(__name__)

from app import create_app
from app.config import PORT, USE_ASYNC_INDEXING, UPLOAD_FOLDER, DEBUG

app = create_app()

if __name__ == "__main__":
    print("=" * 60)
    print(" RAG SocialAI - Chat API Server with PDF Upload")
    print("=" * 60)

    # Initialise GenAI client
    print("\nInitialising GenAI client...")
    try:
        from app.services.genai_client import init_client
        init_client()
        print("  Client initialised successfully")
    except Exception as e:
        print(f"  Error: {e}")
        sys.exit(1)

    # Initialise default store
    print("\nInitialising default file search store...")
    from app.services.store_service import initialize_default_store
    initialize_default_store()

    # Start Flask
    print("\n" + "-" * 60)
    print(f" API Server starting on http://localhost:{PORT}")
    print("-" * 60)
    print(f"\nAsync indexing: {'ENABLED' if USE_ASYNC_INDEXING else 'DISABLED'}")
    print("\nEndpoints:")
    print("  POST /api/chat              - Send chat messages")
    print("  POST /api/upload            - Upload PDF files")
    print("  GET  /api/upload-status/:id - Poll upload/indexing progress")
    print("  GET  /api/uploads/:sid      - List uploaded files")
    print("  DELETE /api/uploads/:sid/:fid - Delete uploaded file (local + remote)")
    print("  GET  /api/health            - Health check")
    print("  GET  /api/drugs             - List default drugs")
    print("  POST /api/session           - Create new session")
    print("  POST /api/initialize        - Reinitialise default store")
    print(f"\nUpload folder: {UPLOAD_FOLDER}")
    print("\nPress Ctrl+C to stop the server")
    print("-" * 60 + "\n")

    app.run(host="0.0.0.0", port=PORT, debug=DEBUG)
