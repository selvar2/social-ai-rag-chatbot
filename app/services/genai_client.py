"""
Google GenAI client singleton and query logic.

All shared mutable state (client, stores, uploaded_files, upload_jobs)
is centralised here so every other module imports from one place.
"""

import logging
import threading
from typing import Optional, Dict, List

from app.config import MODEL_NAME, GOOGLE_API_KEY

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Global state
# ---------------------------------------------------------------------------
client = None
default_store_name: Optional[str] = None

user_stores: Dict[str, dict] = {}        # session_id -> {store_name, files, created_at}
uploaded_files: Dict[str, dict] = {}      # file_id   -> {filename, path, session_id, ...}
upload_jobs: Dict[str, dict] = {}         # file_id   -> {status, progress, error, started_at}
upload_lock = threading.Lock()


# ---------------------------------------------------------------------------
# Client initialisation
# ---------------------------------------------------------------------------
def init_client():
    """Initialise the GenAI client singleton.  Call once at startup."""
    global client

    if not GOOGLE_API_KEY:
        raise RuntimeError("GOOGLE_API_KEY not set")

    from google import genai           # deferred so tests can mock first
    client = genai.Client()
    logger.info("GenAI client initialised")


def get_client():
    """Return the initialised client (or raise if not yet init'd)."""
    if client is None:
        raise RuntimeError("GenAI client not initialised — call init_client() first")
    return client


# ---------------------------------------------------------------------------
# Query
# ---------------------------------------------------------------------------
def query_stores(query: str, store_names: List[str],
                 metadata_filter: Optional[str] = None) -> dict:
    """Query one or more file search stores and return the AI response."""
    from google.genai import types     # deferred for testability

    if not store_names:
        return {"response": "Error: No stores available for querying.",
                "sources": [], "error": True}

    try:
        if metadata_filter:
            file_search_config = types.FileSearch(
                file_search_store_names=store_names,
                metadata_filter=metadata_filter,
            )
        else:
            file_search_config = types.FileSearch(
                file_search_store_names=store_names,
            )

        response = client.models.generate_content(
            model=MODEL_NAME,
            contents=query,
            config=types.GenerateContentConfig(
                tools=[types.Tool(file_search=file_search_config)]
            ),
        )

        # Extract grounding sources
        sources = []
        try:
            if (hasattr(response, "candidates")
                    and response.candidates
                    and hasattr(response.candidates[0], "grounding_metadata")
                    and response.candidates[0].grounding_metadata
                    and hasattr(response.candidates[0].grounding_metadata,
                                "grounding_chunks")):
                chunks = response.candidates[0].grounding_metadata.grounding_chunks
                if chunks:
                    seen = set()
                    for chunk in chunks:
                        if hasattr(chunk, "retrieved_context"):
                            ctx = chunk.retrieved_context
                            name = getattr(ctx, "title", "Unknown")
                            if name not in seen:
                                seen.add(name)
                                snippet = (getattr(ctx, "text", "")[:200]
                                           if hasattr(ctx, "text") else "")
                                sources.append({"name": name, "snippet": snippet})
        except Exception as e:
            logger.warning("Error extracting sources: %s", e)

        return {"response": response.text, "sources": sources, "error": False}

    except Exception as e:
        logger.error("Error querying: %s", e, exc_info=True)
        return {"response": "Error processing your question. Please try again.",
                "sources": [], "error": True}
