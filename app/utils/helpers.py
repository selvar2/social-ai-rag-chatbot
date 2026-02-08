"""
Shared utility helpers.
"""

import time
from app.config import ALLOWED_EXTENSIONS


def allowed_file(filename: str) -> bool:
    """Check if file extension is allowed."""
    return "." in filename and filename.rsplit(".", 1)[1].lower() in ALLOWED_EXTENSIONS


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
