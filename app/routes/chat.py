"""Chat, drugs, session, and initialise routes.

# SECURITY TODO: Add rate limiting (e.g. flask-limiter) to /api/chat
# to prevent abuse. Recommended: 30 requests/minute per IP.
# SECURITY TODO: Add authentication to /api/initialize endpoint
# to prevent unauthorized store re-initialization.
"""

import uuid
import logging
from flask import Blueprint, request, jsonify

logger = logging.getLogger(__name__)

from app.config import DRUG_METADATA
from app.services.genai_client import (
    default_store_name, user_stores, query_stores,
)
from app.services.store_service import initialize_default_store
import app.services.genai_client as _gc

chat_bp = Blueprint("chat", __name__)


@chat_bp.route("/api/chat", methods=["POST"])
def chat():
    """Main chat endpoint — queries file search stores."""
    try:
        data = request.get_json()
        if not data or "message" not in data:
            return jsonify({"response": "Error: No message provided",
                            "sources": [], "error": True}), 400

        message = data["message"]
        if not isinstance(message, str) or len(message) > 10000:
            return jsonify({"response": "Error: Message too long or invalid",
                            "sources": [], "error": True}), 400
        session_id = data.get("session_id")
        include_default = data.get("include_default", True)
        metadata_filter = data.get("filter")

        store_names = []
        if include_default and _gc.default_store_name:
            store_names.append(_gc.default_store_name)
        if session_id and session_id in user_stores:
            store_names.append(user_stores[session_id]["store_name"])
        if not store_names:
            if not _gc.default_store_name:
                initialize_default_store()
            if _gc.default_store_name:
                store_names.append(_gc.default_store_name)

        result = query_stores(message, store_names, metadata_filter)
        return jsonify(result)

    except Exception as e:
        logger.error("Chat error: %s", e, exc_info=True)
        return jsonify({"response": "An internal error occurred. Please try again.",
                        "sources": [], "error": True}), 500


@chat_bp.route("/api/drugs", methods=["GET"])
def list_drugs():
    """List available default drugs and their metadata."""
    drugs = []
    for filename, data in DRUG_METADATA.items():
        info = {"name": data["display_name"], "file": filename, "metadata": {}}
        for meta in data.get("metadata", []):
            key = meta["key"]
            value = meta.get("string_value") or meta.get("numeric_value")
            info["metadata"][key] = value
        drugs.append(info)
    return jsonify({"drugs": drugs})


@chat_bp.route("/api/initialize", methods=["POST"])
def initialize():
    """Re-initialise the default file search store."""
    _gc.default_store_name = None
    store_name = initialize_default_store()
    if store_name:
        return jsonify({"status": "initialized", "store_name": store_name})
    return jsonify({"status": "error",
                    "message": "Failed to initialize store"}), 500


@chat_bp.route("/api/session", methods=["POST"])
def create_session():
    """Create a new upload session."""
    session_id = str(uuid.uuid4())
    return jsonify({"session_id": session_id,
                    "message": "Session created. Use this ID for uploads."})
