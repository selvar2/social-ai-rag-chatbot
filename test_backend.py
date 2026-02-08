#!/usr/bin/env python3
"""
Unit tests for chat_api backend fixes:
  - Fix 1: Remote file deletion from Google File Search store
  - Fix 2: Async upload indexing via ThreadPoolExecutor

Run:  python -m pytest test_backend.py -v
"""

import io
import os
import sys
import time
import json
import unittest
from pathlib import Path
from unittest.mock import patch, MagicMock, PropertyMock

# Ensure GOOGLE_API_KEY is set so the module loads without sys.exit
os.environ.setdefault("GOOGLE_API_KEY", "test-key-for-unit-tests")

# Mock google.genai before importing chat_api
mock_genai_module = MagicMock()
mock_types_module = MagicMock()
sys.modules['google'] = MagicMock()
sys.modules['google.genai'] = mock_genai_module
sys.modules['google.genai.types'] = mock_types_module
mock_genai_module.Client = MagicMock

import chat_api


class TestDeleteFileFromStore(unittest.TestCase):
    """Tests for the delete_file_from_store() helper."""

    def setUp(self):
        chat_api.client = MagicMock()

    def test_success(self):
        """Remote delete succeeds → returns success."""
        result = chat_api.delete_file_from_store("store-123", "fileSearchStores/store-123/documents/doc-456")
        chat_api.client.file_search_stores.documents.delete.assert_called_once_with(
            name="fileSearchStores/store-123/documents/doc-456"
        )
        self.assertTrue(result["success"])

    def test_api_error_returns_failure(self):
        """Google API raises → returns failure dict (never raises)."""
        chat_api.client.file_search_stores.documents.delete.side_effect = Exception("API 404")
        result = chat_api.delete_file_from_store("store-123", "fileSearchStores/store-123/documents/doc-456")
        self.assertFalse(result["success"])
        self.assertIn("API 404", result["message"])

    def test_never_raises(self):
        """Even on unexpected error, returns dict rather than raising."""
        chat_api.client.file_search_stores.documents.delete.side_effect = RuntimeError("boom")
        result = chat_api.delete_file_from_store("s", "f")
        self.assertFalse(result["success"])


class TestDeleteEndpoint(unittest.TestCase):
    """Tests for DELETE /api/uploads/<session_id>/<file_id>."""

    def setUp(self):
        self.app = chat_api.app.test_client()
        chat_api.client = MagicMock()
        # Reset state
        chat_api.uploaded_files.clear()
        chat_api.user_stores.clear()
        chat_api.upload_jobs.clear()

    def test_idempotent_unknown_file(self):
        """Deleting a non-existent file returns success (idempotent)."""
        resp = self.app.delete('/api/uploads/sess-1/nonexistent')
        data = resp.get_json()
        self.assertEqual(resp.status_code, 200)
        self.assertTrue(data["success"])
        self.assertIn("already deleted", data["message"])

    def test_calls_google_delete(self):
        """Endpoint calls delete_file_from_store when google_doc_name is set."""
        chat_api.uploaded_files["f1"] = {
            "filename": "test.pdf",
            "path": "/tmp/nonexistent.pdf",
            "session_id": "s1",
            "status": "indexed",
            "category": "user-upload",
            "store_name": "stores/abc",
            "google_doc_name": "fileSearchStores/abc/documents/doc-789"
        }
        chat_api.user_stores["s1"] = {
            "store_name": "stores/abc",
            "files": [{"file_id": "f1", "filename": "test.pdf", "display_name": "test"}],
            "created_at": 0
        }

        resp = self.app.delete('/api/uploads/s1/f1')
        data = resp.get_json()

        self.assertEqual(resp.status_code, 200)
        self.assertTrue(data["success"])
        # Verify Google API was called
        chat_api.client.file_search_stores.documents.delete.assert_called_once_with(
            name="fileSearchStores/abc/documents/doc-789"
        )
        # Verify local state cleaned up
        self.assertNotIn("f1", chat_api.uploaded_files)
        self.assertEqual(len(chat_api.user_stores["s1"]["files"]), 0)

    def test_local_cleanup_on_remote_failure(self):
        """If Google delete fails, local cleanup still happens."""
        chat_api.client.file_search_stores.documents.delete.side_effect = Exception("Network error")
        chat_api.uploaded_files["f2"] = {
            "filename": "doc.pdf",
            "path": "/tmp/nonexistent2.pdf",
            "session_id": "s2",
            "status": "indexed",
            "category": "user-upload",
            "store_name": "stores/xyz",
            "google_doc_name": "fileSearchStores/xyz/documents/doc-111"
        }

        resp = self.app.delete('/api/uploads/s2/f2')
        data = resp.get_json()

        self.assertEqual(resp.status_code, 200)
        self.assertTrue(data["success"])
        # Local state still cleaned up despite remote failure
        self.assertNotIn("f2", chat_api.uploaded_files)

    def test_no_google_doc_name_skips_remote(self):
        """Files without google_doc_name skip remote delete gracefully."""
        chat_api.uploaded_files["f3"] = {
            "filename": "partial.pdf",
            "path": "/tmp/nonexistent3.pdf",
            "session_id": "s3",
            "status": "error",
            "category": "user-upload",
            "store_name": None,
            "google_doc_name": None
        }

        resp = self.app.delete('/api/uploads/s3/f3')
        data = resp.get_json()

        self.assertEqual(resp.status_code, 200)
        self.assertTrue(data["success"])
        chat_api.client.file_search_stores.documents.delete.assert_not_called()


class TestUploadStatusEndpoint(unittest.TestCase):
    """Tests for GET /api/upload-status/<file_id>."""

    def setUp(self):
        self.app = chat_api.app.test_client()
        chat_api.uploaded_files.clear()
        chat_api.upload_jobs.clear()

    def test_not_found(self):
        """Unknown file_id → 404."""
        resp = self.app.get('/api/upload-status/unknown')
        self.assertEqual(resp.status_code, 404)

    def test_returns_job_progress(self):
        """Returns correct progress from upload_jobs."""
        chat_api.uploaded_files["j1"] = {
            "filename": "report.pdf",
            "status": "processing",
            "store_name": None,
            "google_doc_name": None
        }
        with chat_api.upload_lock:
            chat_api.upload_jobs["j1"] = {
                "status": "indexing",
                "progress": 60,
                "error": None,
                "started_at": time.time()
            }

        resp = self.app.get('/api/upload-status/j1')
        data = resp.get_json()

        self.assertEqual(resp.status_code, 200)
        self.assertEqual(data["status"], "indexing")
        self.assertEqual(data["progress"], 60)
        self.assertIsNone(data["error"])
        self.assertEqual(data["filename"], "report.pdf")

    def test_completed_file_without_job(self):
        """Already-indexed file with no active job → progress 100."""
        chat_api.uploaded_files["j2"] = {
            "filename": "done.pdf",
            "status": "indexed",
            "store_name": "stores/s",
            "google_doc_name": "fileSearchStores/s/documents/gf-1"
        }

        resp = self.app.get('/api/upload-status/j2')
        data = resp.get_json()

        self.assertEqual(data["status"], "indexed")
        self.assertEqual(data["progress"], 100)


class TestAsyncUploadEndpoint(unittest.TestCase):
    """Tests for POST /api/upload in async mode."""

    def setUp(self):
        self.app = chat_api.app.test_client()
        chat_api.client = MagicMock()
        chat_api.uploaded_files.clear()
        chat_api.user_stores.clear()
        chat_api.upload_jobs.clear()

        # Mock store creation
        mock_store = MagicMock()
        mock_store.name = "stores/test-store"
        chat_api.client.file_search_stores.create.return_value = mock_store
        chat_api.client.file_search_stores.list.return_value = []

    @patch.object(chat_api, 'USE_ASYNC_INDEXING', True)
    @patch.object(chat_api, 'upload_executor')
    def test_returns_202(self, mock_executor):
        """Async mode returns 202 Accepted immediately."""
        data = {
            'file': (io.BytesIO(b'%PDF-1.4 test'), 'test.pdf'),
            'session_id': 'sess-async',
            'category': 'test'
        }
        resp = self.app.post('/api/upload', data=data, content_type='multipart/form-data')
        result = resp.get_json()

        self.assertEqual(resp.status_code, 202)
        self.assertTrue(result["success"])
        self.assertTrue(result["async"])
        self.assertIn("file_id", result)
        self.assertEqual(result["filename"], "test.pdf")

        # Verify executor.submit was called
        mock_executor.submit.assert_called_once()

    @patch.object(chat_api, 'USE_ASYNC_INDEXING', False)
    def test_sync_mode_blocks(self):
        """Sync mode (USE_ASYNC_INDEXING=false) calls upload_pdf_to_store directly."""
        # Mock the upload function
        with patch.object(chat_api, 'upload_pdf_to_store') as mock_upload:
            mock_upload.return_value = {
                "success": True,
                "message": "Indexed",
                "google_doc_name": "fileSearchStores/test-store/documents/gf-sync"
            }

            data = {
                'file': (io.BytesIO(b'%PDF-1.4 test'), 'sync_test.pdf'),
                'session_id': 'sess-sync',
                'category': 'test'
            }
            resp = self.app.post('/api/upload', data=data, content_type='multipart/form-data')
            result = resp.get_json()

            self.assertEqual(resp.status_code, 200)
            self.assertTrue(result["success"])
            self.assertFalse(result["async"])
            mock_upload.assert_called_once()

    def test_validation_no_file(self):
        """Upload with no file → 400."""
        resp = self.app.post('/api/upload', data={}, content_type='multipart/form-data')
        self.assertEqual(resp.status_code, 400)

    def test_validation_non_pdf(self):
        """Upload with non-PDF file → 400."""
        data = {'file': (io.BytesIO(b'not a pdf'), 'test.txt')}
        resp = self.app.post('/api/upload', data=data, content_type='multipart/form-data')
        self.assertEqual(resp.status_code, 400)


class TestAsyncWorker(unittest.TestCase):
    """Tests for _async_upload_worker()."""

    def setUp(self):
        chat_api.client = MagicMock()
        chat_api.uploaded_files.clear()
        chat_api.user_stores.clear()
        chat_api.upload_jobs.clear()

    @patch.object(chat_api, 'upload_pdf_to_store')
    def test_success_updates_state(self, mock_upload):
        """Successful background upload updates all state dicts."""
        mock_upload.return_value = {
            "success": True,
            "message": "Indexed",
            "google_doc_name": "fileSearchStores/ws/documents/gf-worker-1"
        }

        # Set up pre-conditions
        chat_api.uploaded_files["w1"] = {
            "filename": "worker_test.pdf",
            "path": "/tmp/w1.pdf",
            "session_id": "ws1",
            "status": "processing",
            "category": "test",
            "store_name": "stores/ws",
            "google_doc_name": None
        }
        chat_api.user_stores["ws1"] = {
            "store_name": "stores/ws",
            "files": [],
            "created_at": 0
        }

        # Run the worker synchronously (in test)
        chat_api._async_upload_worker(
            "w1", "/tmp/w1.pdf", "stores/ws", "worker_test", "test", "ws1"
        )

        # Verify state updates
        self.assertEqual(chat_api.uploaded_files["w1"]["status"], "indexed")
        self.assertEqual(chat_api.uploaded_files["w1"]["google_doc_name"], "fileSearchStores/ws/documents/gf-worker-1")
        self.assertEqual(len(chat_api.user_stores["ws1"]["files"]), 1)
        self.assertEqual(chat_api.user_stores["ws1"]["files"][0]["file_id"], "w1")

        with chat_api.upload_lock:
            self.assertEqual(chat_api.upload_jobs["w1"]["status"], "completed")
            self.assertEqual(chat_api.upload_jobs["w1"]["progress"], 100)

    @patch.object(chat_api, 'upload_pdf_to_store')
    def test_failure_sets_error(self, mock_upload):
        """Failed background upload sets error status."""
        mock_upload.return_value = {
            "success": False,
            "message": "Timeout indexing"
        }

        chat_api.uploaded_files["w2"] = {
            "filename": "fail.pdf",
            "path": "/tmp/w2.pdf",
            "session_id": "ws2",
            "status": "processing",
            "category": "test",
            "store_name": "stores/wf",
            "google_doc_name": None
        }

        chat_api._async_upload_worker(
            "w2", "/tmp/w2.pdf", "stores/wf", "fail", "test", "ws2"
        )

        self.assertEqual(chat_api.uploaded_files["w2"]["status"], "error")
        with chat_api.upload_lock:
            self.assertEqual(chat_api.upload_jobs["w2"]["status"], "error")
            self.assertIn("Timeout", chat_api.upload_jobs["w2"]["error"])

    @patch.object(chat_api, 'upload_pdf_to_store')
    def test_exception_sets_error(self, mock_upload):
        """Exception in worker sets error status without crashing."""
        mock_upload.side_effect = RuntimeError("Unexpected crash")

        chat_api.uploaded_files["w3"] = {
            "filename": "crash.pdf",
            "path": "/tmp/w3.pdf",
            "session_id": "ws3",
            "status": "processing",
            "category": "test",
            "store_name": "stores/wc",
            "google_doc_name": None
        }

        # Should not raise
        chat_api._async_upload_worker(
            "w3", "/tmp/w3.pdf", "stores/wc", "crash", "test", "ws3"
        )

        self.assertEqual(chat_api.uploaded_files["w3"]["status"], "error")
        with chat_api.upload_lock:
            self.assertEqual(chat_api.upload_jobs["w3"]["status"], "error")


class TestHealthEndpoint(unittest.TestCase):
    """Tests for GET /api/health."""

    def setUp(self):
        self.app = chat_api.app.test_client()
        chat_api.upload_jobs.clear()

    def test_includes_async_fields(self):
        """Health response includes async_indexing_enabled and pending_jobs."""
        resp = self.app.get('/api/health')
        data = resp.get_json()

        self.assertEqual(resp.status_code, 200)
        self.assertIn("async_indexing_enabled", data)
        self.assertIn("pending_jobs", data)
        self.assertEqual(data["pending_jobs"], 0)


class TestWaitForOperation(unittest.TestCase):
    """Tests for wait_for_operation() returning (done, op) tuple."""

    def setUp(self):
        chat_api.client = MagicMock()

    def test_returns_tuple(self):
        """wait_for_operation returns (bool, operation) tuple."""
        mock_op = MagicMock()
        mock_op.done = True

        done, op = chat_api.wait_for_operation(mock_op, "test", max_attempts=1)

        self.assertTrue(done)
        self.assertEqual(op, mock_op)

    def test_polls_until_done(self):
        """Polls client.operations.get until op.done is True."""
        mock_op = MagicMock()
        mock_op.done = False

        updated_op = MagicMock()
        updated_op.done = True
        chat_api.client.operations.get.return_value = updated_op

        with patch('chat_api.time.sleep'):  # Skip actual sleep
            done, op = chat_api.wait_for_operation(mock_op, "test", max_attempts=5)

        self.assertTrue(done)
        chat_api.client.operations.get.assert_called()


if __name__ == '__main__':
    unittest.main()
