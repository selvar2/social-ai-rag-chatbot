"""
File search store lifecycle — create, initialise, look up.
"""

import time
import logging
from pathlib import Path
from typing import Optional

from app.config import DEFAULT_STORE_NAME, PDF_FILES, DRUG_METADATA
from app.utils.helpers import wait_for_operation
from app.services.genai_client import (
    get_client, user_stores,
    default_store_name as _unused,   # we mutate the module-level variable directly
)
import app.services.genai_client as _gc            # for mutating default_store_name

logger = logging.getLogger(__name__)


def initialize_default_store() -> Optional[str]:
    """Initialise the default file search store with sample drug labels."""
    client = get_client()

    logger.info("Initialising default file search store...")

    # Check if store already exists
    try:
        stores = list(client.file_search_stores.list())
        for store in stores:
            if DEFAULT_STORE_NAME in store.display_name:
                logger.info("Using existing store: %s", store.name)
                _gc.default_store_name = store.name
                return store.name
    except Exception as e:
        logger.warning("Error listing stores: %s", e)

    # Create new store
    try:
        store = client.file_search_stores.create(
            config={"display_name": DEFAULT_STORE_NAME}
        )
        logger.info("Created store: %s", store.name)
        _gc.default_store_name = store.name

        # Upload PDF files
        for pdf_path_str in PDF_FILES:
            pdf_path = Path(pdf_path_str)
            filename = pdf_path.name
            if pdf_path.exists():
                metadata = DRUG_METADATA.get(filename, {})
                display_name = metadata.get("display_name", filename.replace(".pdf", ""))
                custom_metadata = metadata.get("metadata")

                config = {"display_name": display_name}
                if custom_metadata:
                    config["custom_metadata"] = custom_metadata

                logger.info("Uploading %s...", filename)
                op = client.file_search_stores.upload_to_file_search_store(
                    file=str(pdf_path),
                    file_search_store_name=store.name,
                    config=config,
                )
                done, _ = wait_for_operation(client, op, f"Indexing {display_name}")
                if done:
                    logger.info("Uploaded default file: %s", display_name)
                else:
                    logger.warning("Timeout uploading default file: %s", display_name)
            else:
                logger.warning("File not found: %s", pdf_path)

        return store.name

    except Exception as e:
        logger.error("Error creating store: %s", e)
        return None


def get_or_create_user_store(session_id: str) -> Optional[str]:
    """Get or create a per-session file search store for user uploads."""
    from app.config import USER_STORE_PREFIX

    if session_id in user_stores:
        return user_stores[session_id]["store_name"]

    try:
        client = get_client()
        display = f"{USER_STORE_PREFIX}-{session_id[:8]}"
        store = client.file_search_stores.create(config={"display_name": display})
        user_stores[session_id] = {
            "store_name": store.name,
            "files": [],
            "created_at": time.time(),
        }
        logger.info("Created user store: %s", store.name)
        return store.name
    except Exception as e:
        logger.error("Error creating user store: %s", e)
        return None
