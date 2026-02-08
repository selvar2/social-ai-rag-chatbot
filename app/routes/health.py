"""Health check route."""

from flask import Blueprint, jsonify

from app.config import MODEL_NAME, USE_ASYNC_INDEXING
import app.services.genai_client as gc

health_bp = Blueprint("health", __name__)


@health_bp.route("/api/health", methods=["GET"])
def health_check():
    """Health check endpoint."""
    with gc.upload_lock:
        pending = sum(1 for j in gc.upload_jobs.values()
                      if j.get("status") in ("uploading", "indexing"))
    return jsonify({
        "status": "healthy",
        "model": MODEL_NAME,
        "default_store_initialized": gc.default_store_name is not None,
        "active_user_sessions": len(gc.user_stores),
        "uploaded_files": len(gc.uploaded_files),
        "async_indexing_enabled": USE_ASYNC_INDEXING,
        "pending_jobs": pending,
    })
