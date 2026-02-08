"""
PDF upload, indexing, and deletion logic.
"""

import time
import logging
from typing import Optional
from concurrent.futures import ThreadPoolExecutor

from app.utils.helpers import wait_for_operation
from app.services.genai_client import (
    get_client,
    uploaded_files, upload_jobs, upload_lock, user_stores,
)

logger = logging.getLogger(__name__)

# Thread pool for async uploads
upload_executor = ThreadPoolExecutor(max_workers=3, thread_name_prefix="upload-")


# ---------------------------------------------------------------------------
# Upload / index
# ---------------------------------------------------------------------------
def upload_pdf_to_store(file_path: str, store_name: str, display_name: str,
                        category: str = "user-upload") -> dict:
    """Upload a PDF file to a Google file search store and wait for indexing."""
    client = get_client()
    try:
        config = {
            "display_name": display_name,
            "custom_metadata": [
                {"key": "category", "string_value": category},
                {"key": "upload_time", "string_value": time.strftime("%Y-%m-%d %H:%M:%S")},
            ],
        }

        op = client.file_search_stores.upload_to_file_search_store(
            file=file_path,
            file_search_store_name=store_name,
            config=config,
        )

        done, finished_op = wait_for_operation(client, op, f"Indexing {display_name}",
                                               max_attempts=40)

        if done:
            google_doc_name = _extract_google_doc_name(finished_op, store_name,
                                                       display_name)
            logger.info("Indexed %s, google_doc_name=%s", display_name, google_doc_name)
            return {
                "success": True,
                "message": f"Successfully indexed {display_name}",
                "google_doc_name": google_doc_name,
            }
        else:
            return {"success": False, "message": f"Timeout indexing {display_name}"}

    except Exception as e:
        return {"success": False, "message": f"Error uploading: {e}"}


def _extract_google_doc_name(finished_op, store_name: str,
                             display_name: str) -> Optional[str]:
    """Extract the full Google document name after upload completes."""
    client = get_client()

    # Method 1: operation result
    try:
        if hasattr(finished_op, "result") and finished_op.result:
            result = finished_op.result
            if hasattr(result, "name") and result.name:
                return result.name
    except Exception:
        pass

    # Method 2: list documents
    try:
        docs = list(client.file_search_stores.documents.list(parent=store_name))
        for doc in docs:
            if hasattr(doc, "display_name") and doc.display_name == display_name:
                return doc.name
    except Exception as e:
        logger.warning("Could not extract google_doc_name for %s: %s",
                       display_name, e)

    return None


# ---------------------------------------------------------------------------
# Delete
# ---------------------------------------------------------------------------
def delete_file_from_store(store_name: str, google_doc_name: str) -> dict:
    """Delete a document from a Google file search store.

    Best-effort: logs failures but never raises.
    """
    client = get_client()
    try:
        client.file_search_stores.documents.delete(name=google_doc_name)
        logger.info("Deleted from Google store: %s", google_doc_name)
        return {"success": True, "message": "File deleted from store"}
    except Exception as e:
        logger.warning("Failed to delete from Google store: doc=%s, error=%s",
                       google_doc_name, e)
        return {"success": False, "message": str(e)}


# ---------------------------------------------------------------------------
# Async worker
# ---------------------------------------------------------------------------
def async_upload_worker(file_id: str, file_path: str, store_name: str,
                        display_name: str, category: str, session_id: str):
    """Background worker that uploads and indexes a PDF, updating job status."""
    try:
        with upload_lock:
            upload_jobs[file_id] = {
                "status": "uploading",
                "progress": 10,
                "error": None,
                "started_at": time.time(),
            }

        logger.info("[async] Upload started: file_id=%s, name=%s",
                    file_id, display_name)

        with upload_lock:
            upload_jobs[file_id]["status"] = "indexing"
            upload_jobs[file_id]["progress"] = 30

        result = upload_pdf_to_store(str(file_path), store_name,
                                     display_name, category)

        if result["success"]:
            with upload_lock:
                upload_jobs[file_id]["status"] = "completed"
                upload_jobs[file_id]["progress"] = 100

            if file_id in uploaded_files:
                uploaded_files[file_id]["status"] = "indexed"
                uploaded_files[file_id]["google_doc_name"] = result.get("google_doc_name")
                uploaded_files[file_id]["store_name"] = store_name

            if session_id in user_stores:
                user_stores[session_id]["files"].append({
                    "file_id": file_id,
                    "filename": uploaded_files.get(file_id, {}).get("filename",
                                                                     display_name),
                    "display_name": display_name,
                })

            logger.info("[async] Upload completed: file_id=%s", file_id)
        else:
            with upload_lock:
                upload_jobs[file_id]["status"] = "error"
                upload_jobs[file_id]["error"] = result.get("message", "Upload failed")

            if file_id in uploaded_files:
                uploaded_files[file_id]["status"] = "error"

            logger.error("[async] Upload failed: file_id=%s, error=%s",
                         file_id, result.get("message"))

    except Exception as e:
        logger.error("[async] Upload exception: file_id=%s, error=%s", file_id, e)
        with upload_lock:
            upload_jobs[file_id] = {
                "status": "error",
                "progress": 0,
                "error": str(e),
                "started_at": upload_jobs.get(file_id, {}).get("started_at", 0),
            }
        if file_id in uploaded_files:
            uploaded_files[file_id]["status"] = "error"
