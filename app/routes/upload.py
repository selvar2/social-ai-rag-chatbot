"""Upload, upload-status, list-uploads, and delete-upload routes.

# SECURITY TODO: Add rate limiting (e.g. flask-limiter) to /api/upload
# to prevent abuse. Recommended: 10 uploads/minute per IP.
"""

import uuid
import logging
from pathlib import Path

from flask import Blueprint, request, jsonify
from werkzeug.utils import secure_filename

from app.config import UPLOAD_FOLDER, USE_ASYNC_INDEXING
from app.utils.helpers import allowed_file, validate_pdf_content
from app.services.genai_client import (
    uploaded_files, upload_jobs, upload_lock, user_stores,
)
from app.services.store_service import get_or_create_user_store
from app.services.upload_service import (
    upload_pdf_to_store, delete_file_from_store,
    async_upload_worker, upload_executor,
)

logger = logging.getLogger(__name__)

upload_bp = Blueprint("upload", __name__)


# ── POST /api/upload ───────────────────────────────────────────────────────
@upload_bp.route("/api/upload", methods=["POST"])
def upload_pdf():
    """Upload a PDF.  Async mode returns 202; sync mode blocks."""
    try:
        if "file" not in request.files:
            return jsonify({"success": False, "message": "No file provided"}), 400

        file = request.files["file"]
        session_id = request.form.get("session_id", str(uuid.uuid4()))
        category = request.form.get("category", "user-upload")

        if file.filename == "":
            return jsonify({"success": False, "message": "No file selected"}), 400
        if not allowed_file(file.filename):
            return jsonify({"success": False,
                            "message": "Only PDF files are allowed"}), 400

        # Validate PDF magic bytes (content-level check, not just extension)
        if not validate_pdf_content(file.stream):
            return jsonify({"success": False,
                            "message": "File content is not a valid PDF"}), 400

        file_id = str(uuid.uuid4())[:8]
        original_filename = secure_filename(file.filename)
        if not original_filename:
            return jsonify({"success": False,
                            "message": "Invalid filename"}), 400
        safe_filename = f"{file_id}_{original_filename}"
        file_path = UPLOAD_FOLDER / safe_filename

        # Ensure the resolved path stays within UPLOAD_FOLDER (path traversal defense)
        if not file_path.resolve().parent == UPLOAD_FOLDER.resolve():
            return jsonify({"success": False,
                            "message": "Invalid file path"}), 400

        file.save(str(file_path))
        logger.info("Saved file: file_id=%s", file_id)

        uploaded_files[file_id] = {
            "filename": original_filename,
            "path": str(file_path),
            "session_id": session_id,
            "status": "pending",
            "category": category,
            "store_name": None,
            "google_doc_name": None,
        }

        store_name = get_or_create_user_store(session_id)
        if not store_name:
            uploaded_files[file_id]["status"] = "error"
            return jsonify({"success": False, "file_id": file_id,
                            "filename": original_filename,
                            "message": "Failed to create file search store"}), 500

        display_name = original_filename.replace(".pdf", "")

        # ── ASYNC ──────────────────────────────────────────────────────
        if USE_ASYNC_INDEXING:
            uploaded_files[file_id]["status"] = "processing"
            uploaded_files[file_id]["store_name"] = store_name

            upload_executor.submit(
                async_upload_worker,
                file_id, file_path, store_name, display_name,
                category, session_id,
            )
            logger.info("Async upload submitted: file_id=%s", file_id)
            return jsonify({
                "success": True, "file_id": file_id,
                "filename": original_filename, "session_id": session_id,
                "message": "Upload accepted, indexing in progress",
                "async": True,
            }), 202

        # ── SYNC (legacy) ─────────────────────────────────────────────
        uploaded_files[file_id]["status"] = "uploading"
        result = upload_pdf_to_store(str(file_path), store_name,
                                     display_name, category)
        if result["success"]:
            uploaded_files[file_id]["status"] = "indexed"
            uploaded_files[file_id]["google_doc_name"] = result.get("google_doc_name")
            uploaded_files[file_id]["store_name"] = store_name
            user_stores[session_id]["files"].append({
                "file_id": file_id, "filename": original_filename,
                "display_name": display_name,
            })
            return jsonify({
                "success": True, "file_id": file_id,
                "filename": original_filename, "session_id": session_id,
                "message": f"Successfully uploaded and indexed {original_filename}",
                "async": False,
            })
        else:
            uploaded_files[file_id]["status"] = "error"
            return jsonify({"success": False, "file_id": file_id,
                            "filename": original_filename,
                            "message": result["message"]}), 500

    except Exception as e:
        logger.error("Upload error: %s", e, exc_info=True)
        return jsonify({"success": False,
                        "message": "Upload failed due to an internal error"}), 500


# ── GET /api/upload-status/<file_id> ───────────────────────────────────────
@upload_bp.route("/api/upload-status/<file_id>", methods=["GET"])
def get_upload_status(file_id: str):
    """Poll the indexing status of an async upload job."""
    if file_id not in uploaded_files:
        return jsonify({"success": False, "message": "File not found"}), 404

    info = uploaded_files[file_id]
    with upload_lock:
        job = upload_jobs.get(file_id, {})

    return jsonify({
        "file_id": file_id,
        "filename": info["filename"],
        "status": job.get("status", info["status"]),
        "progress": job.get("progress",
                            100 if info["status"] == "indexed" else 0),
        "error": job.get("error"),
        "google_doc_name": info.get("google_doc_name"),
    })


# ── GET /api/uploads/<session_id> ─────────────────────────────────────────
@upload_bp.route("/api/uploads/<session_id>", methods=["GET"])
def list_uploads(session_id: str):
    """List all uploaded files for a session."""
    if session_id not in user_stores:
        return jsonify({"files": [],
                        "message": "No uploads found for this session"})
    files = user_stores[session_id].get("files", [])
    return jsonify({"files": files,
                    "store_name": user_stores[session_id]["store_name"]})


# ── DELETE /api/uploads/<session_id>/<file_id> ────────────────────────────
@upload_bp.route("/api/uploads/<session_id>/<file_id>", methods=["DELETE"])
def delete_upload(session_id: str, file_id: str):
    """Delete an uploaded file locally AND from Google File Search store."""
    if file_id not in uploaded_files:
        return jsonify({"success": True, "message": "File already deleted"})

    try:
        info = uploaded_files[file_id]
        file_path = Path(info["path"])
        store_name = info.get("store_name")
        google_doc_name = info.get("google_doc_name")

        logger.info("DELETE file_id=%s, store=%s, google_doc_name=%s",
                     file_id, store_name, google_doc_name)

        # 1. Remote delete (best-effort)
        if store_name and google_doc_name:
            remote = delete_file_from_store(store_name, google_doc_name)
            if not remote["success"]:
                logger.warning("Remote delete failed for file_id=%s: %s",
                               file_id, remote["message"])

        # 2. Local file
        if file_path.exists():
            file_path.unlink()
            logger.info("Deleted local file: %s", file_path)

        # 3. In-memory state
        del uploaded_files[file_id]

        # 4. User store list
        if session_id in user_stores:
            user_stores[session_id]["files"] = [
                f for f in user_stores[session_id]["files"]
                if f["file_id"] != file_id
            ]

        # 5. Job tracking
        with upload_lock:
            upload_jobs.pop(file_id, None)

        return jsonify({"success": True, "message": "File deleted successfully"})

    except Exception as e:
        logger.error("Error deleting file_id=%s: %s", file_id, e, exc_info=True)
        return jsonify({"success": False,
                        "message": "Error deleting file"}), 500
