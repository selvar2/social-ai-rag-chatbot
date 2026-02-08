"""
Shared utility helpers.
"""

import time
from app.config import ALLOWED_EXTENSIONS

# PDF magic bytes: %PDF
PDF_MAGIC_BYTES = b"%PDF"


def allowed_file(filename: str) -> bool:
    """Check if file extension is allowed."""
    return "." in filename and filename.rsplit(".", 1)[1].lower() in ALLOWED_EXTENSIONS


def validate_pdf_content(file_stream) -> bool:
    """Validate that the file content starts with PDF magic bytes.

    Reads the first 4 bytes, then seeks back to the start so the
    stream can still be saved afterward.
    """
    header = file_stream.read(4)
    file_stream.seek(0)
    return header == PDF_MAGIC_BYTES


def wait_for_operation(client, op, description: str = "Operation", max_attempts: int = 60):
    """Wait for a Google GenAI async operation to complete.

    Returns:
        Tuple of (done: bool, operation: object) so callers can inspect results.
    """
    attempts = 0
    while not op.done and attempts < max_attempts:
        time.sleep(3)
        op = client.operations.get(op)
        attempts += 1
    return op.done, op
