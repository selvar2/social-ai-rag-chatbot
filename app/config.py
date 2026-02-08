"""
Application configuration.

All constants, paths, and environment-driven settings live here.
"""

import os
import secrets
from pathlib import Path
from dotenv import load_dotenv

# Load .env from project root
load_dotenv(Path(__file__).parent.parent / ".env")

# ---------------------------------------------------------------------------
# Paths
# ---------------------------------------------------------------------------
PROJECT_ROOT = Path(__file__).parent.parent
DATA_DIR = PROJECT_ROOT / "data"
UPLOAD_FOLDER = PROJECT_ROOT / "uploads"
UPLOAD_FOLDER.mkdir(exist_ok=True)

# ---------------------------------------------------------------------------
# Google GenAI
# ---------------------------------------------------------------------------
GOOGLE_API_KEY = os.getenv("GOOGLE_API_KEY")
MODEL_NAME = "gemini-2.5-flash"

# ---------------------------------------------------------------------------
# File Search Store
# ---------------------------------------------------------------------------
DEFAULT_STORE_NAME = "fda-drug-labels"
USER_STORE_PREFIX = "user-uploads"

PDF_FILES = [
    str(DATA_DIR / "metformin.pdf"),
    str(DATA_DIR / "atorvastatin.pdf"),
    str(DATA_DIR / "lisinopril.pdf"),
]

DRUG_METADATA = {
    "metformin.pdf": {
        "display_name": "metformin",
        "metadata": [
            {"key": "category", "string_value": "diabetes"},
            {"key": "year", "numeric_value": 2017},
            {"key": "drug_class", "string_value": "biguanide"},
        ],
    },
    "atorvastatin.pdf": {
        "display_name": "atorvastatin",
        "metadata": [
            {"key": "category", "string_value": "cardiovascular"},
            {"key": "year", "numeric_value": 2019},
            {"key": "drug_class", "string_value": "statin"},
        ],
    },
    "lisinopril.pdf": {
        "display_name": "lisinopril",
        "metadata": [
            {"key": "category", "string_value": "cardiovascular"},
            {"key": "year", "numeric_value": 2018},
            {"key": "drug_class", "string_value": "ace-inhibitor"},
        ],
    },
}

# ---------------------------------------------------------------------------
# Upload
# ---------------------------------------------------------------------------
ALLOWED_EXTENSIONS = {"pdf"}
MAX_CONTENT_LENGTH = 50 * 1024 * 1024  # 50 MB

# ---------------------------------------------------------------------------
# Async indexing
# ---------------------------------------------------------------------------
USE_ASYNC_INDEXING = os.getenv("USE_ASYNC_INDEXING", "true").lower() == "true"

# ---------------------------------------------------------------------------
# Security
# ---------------------------------------------------------------------------
SECRET_KEY = os.getenv("SECRET_KEY", secrets.token_hex(32))
DEBUG = os.getenv("FLASK_DEBUG", "false").lower() == "true"

# ---------------------------------------------------------------------------
# Server
# ---------------------------------------------------------------------------
PORT = int(os.getenv("PORT", 5001))
