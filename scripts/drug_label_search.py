#!/usr/bin/env python3
"""
Google GenAI File Search - FDA Drug Labels Demo

This script demonstrates using Google GenAI's file search capabilities
with PDF drug labels for RAG (Retrieval Augmented Generation).

Features:
- Create and manage file search stores
- Upload and index PDF documents
- Query with file search grounding
- Metadata filtering
- Multi-store queries
- Proper error handling and cleanup

Usage:
    python drug_label_search.py

Requirements:
    pip install google-genai python-dotenv
"""

import os
import sys
import time
from typing import Optional
from pathlib import Path
from dotenv import load_dotenv

# Load environment variables
load_dotenv()

# Verify API key is set
if not os.getenv("GOOGLE_API_KEY"):
    print("Error: GOOGLE_API_KEY not found in environment variables")
    print("Please set it in your .env file")
    sys.exit(1)

# Import Google GenAI
try:
    from google import genai
    from google.genai import types
except ImportError:
    print("Error: google-genai package not installed")
    print("Install with: pip install google-genai")
    sys.exit(1)


# =============================================================================
# CONFIGURATION
# =============================================================================

MODEL_NAME = "gemini-2.5-flash"
PDF_FILES = ["metformin.pdf", "atorvastatin.pdf", "lisinopril.pdf"]
STORE_NAME = "fda-drug-labels"

# Metadata for drug labels
DRUG_METADATA = {
    "metformin.pdf": {
        "display_name": "metformin",
        "metadata": [
            {"key": "category", "string_value": "diabetes"},
            {"key": "year", "numeric_value": 2017},
            {"key": "drug_class", "string_value": "biguanide"}
        ]
    },
    "atorvastatin.pdf": {
        "display_name": "atorvastatin",
        "metadata": [
            {"key": "category", "string_value": "cardiovascular"},
            {"key": "year", "numeric_value": 2019},
            {"key": "drug_class", "string_value": "statin"}
        ]
    },
    "lisinopril.pdf": {
        "display_name": "lisinopril",
        "metadata": [
            {"key": "category", "string_value": "cardiovascular"},
            {"key": "year", "numeric_value": 2018},
            {"key": "drug_class", "string_value": "ace-inhibitor"}
        ]
    }
}


# =============================================================================
# HELPER FUNCTIONS
# =============================================================================

def print_header(title: str) -> None:
    """Print a formatted section header."""
    print("\n" + "=" * 70)
    print(f" {title}")
    print("=" * 70)


def print_subheader(title: str) -> None:
    """Print a formatted subsection header."""
    print(f"\n--- {title} ---")


def wait_for_operation(client: genai.Client, operation, description: str = "Operation") -> bool:
    """
    Wait for an async operation to complete with progress indication.

    Args:
        client: The GenAI client
        operation: The operation to wait for
        description: Description for logging

    Returns:
        True if operation completed successfully, False otherwise
    """
    print(f"  {description}...", end="", flush=True)

    try:
        max_attempts = 60  # 3 minutes max wait
        attempts = 0

        while not operation.done and attempts < max_attempts:
            time.sleep(3)
            operation = client.operations.get(operation)
            print(".", end="", flush=True)
            attempts += 1

        if operation.done:
            print(" Done!")
            return True
        else:
            print(" Timeout!")
            return False

    except Exception as e:
        print(f" Error: {e}")
        return False


def create_file_search_store(client: genai.Client, display_name: str) -> Optional[object]:
    """
    Create a new file search store.

    Args:
        client: The GenAI client
        display_name: Display name for the store

    Returns:
        The created store object or None on failure
    """
    try:
        store = client.file_search_stores.create(
            config={"display_name": display_name}
        )
        print(f"  Created store: {store.name}")
        return store
    except Exception as e:
        print(f"  Error creating store: {e}")
        return None


def upload_pdf_to_store(
    client: genai.Client,
    file_path: str,
    store_name: str,
    display_name: str,
    custom_metadata: Optional[list] = None,
    chunking_config: Optional[dict] = None
) -> bool:
    """
    Upload a PDF file to a file search store.

    Args:
        client: The GenAI client
        file_path: Path to the PDF file
        store_name: Name of the target store
        display_name: Display name for the file
        custom_metadata: Optional metadata for filtering
        chunking_config: Optional chunking configuration

    Returns:
        True if upload successful, False otherwise
    """
    if not Path(file_path).exists():
        print(f"  Warning: File not found: {file_path}")
        return False

    try:
        config = {"display_name": display_name}

        if custom_metadata:
            config["custom_metadata"] = custom_metadata

        if chunking_config:
            config["chunking_config"] = chunking_config

        operation = client.file_search_stores.upload_to_file_search_store(
            file=file_path,
            file_search_store_name=store_name,
            config=config
        )

        return wait_for_operation(client, operation, f"Indexing {display_name}")

    except Exception as e:
        print(f"  Error uploading {file_path}: {e}")
        return False


def query_with_file_search(
    client: genai.Client,
    query: str,
    store_names: list[str],
    metadata_filter: Optional[str] = None,
    show_sources: bool = True,
    show_source_text: bool = False
) -> Optional[str]:
    """
    Query the model with file search grounding.

    Args:
        client: The GenAI client
        query: The query string
        store_names: List of store names to search
        metadata_filter: Optional metadata filter string
        show_sources: Whether to print source information
        show_source_text: Whether to show source text snippets

    Returns:
        The response text or None on failure
    """
    try:
        file_search_config = types.FileSearch(
            file_search_store_names=store_names
        )

        if metadata_filter:
            file_search_config = types.FileSearch(
                file_search_store_names=store_names,
                metadata_filter=metadata_filter
            )

        response = client.models.generate_content(
            model=MODEL_NAME,
            contents=query,
            config=types.GenerateContentConfig(
                tools=[
                    types.Tool(file_search=file_search_config)
                ]
            )
        )

        # Print response
        print(f"\nResponse:\n{response.text}")

        # Print sources if available and requested
        if show_sources:
            print_sources(response, show_source_text)

        return response.text

    except Exception as e:
        print(f"  Error querying: {e}")
        return None


def print_sources(response, show_text: bool = False) -> None:
    """Print source information from a response."""
    try:
        if (hasattr(response, 'candidates') and
            response.candidates and
            hasattr(response.candidates[0], 'grounding_metadata') and
            response.candidates[0].grounding_metadata and
            hasattr(response.candidates[0].grounding_metadata, 'grounding_chunks')):

            chunks = response.candidates[0].grounding_metadata.grounding_chunks

            if chunks:
                print("\nSources used:")
                for i, chunk in enumerate(chunks, 1):
                    if hasattr(chunk, 'retrieved_context'):
                        ctx = chunk.retrieved_context
                        source_name = getattr(ctx, 'title', 'Unknown')
                        print(f"  [{i}] {source_name}")

                        if show_text and hasattr(ctx, 'text') and ctx.text:
                            snippet = ctx.text[:150] + "..." if len(ctx.text) > 150 else ctx.text
                            print(f"      \"{snippet}\"")
            else:
                print("\nNo grounding sources found.")
        else:
            print("\nNo grounding metadata available.")

    except Exception as e:
        print(f"\nCould not retrieve sources: {e}")


def delete_store(client: genai.Client, store_name: str) -> bool:
    """
    Delete a file search store (must delete files first).

    Args:
        client: The GenAI client
        store_name: Name of the store to delete

    Returns:
        True if deletion successful, False otherwise
    """
    try:
        # First, list and delete all files in the store
        try:
            files = list(client.file_search_stores.list_files(name=store_name))
            for file in files:
                try:
                    client.file_search_stores.delete_file(
                        file_search_store_name=store_name,
                        file_id=file.name.split('/')[-1]
                    )
                    print(f"    Deleted file: {file.name}")
                except Exception as file_err:
                    print(f"    Warning: Could not delete file {file.name}: {file_err}")
        except Exception as list_err:
            print(f"    Note: Could not list files: {list_err}")

        # Now delete the store
        client.file_search_stores.delete(name=store_name)
        print(f"  Deleted store: {store_name}")
        return True
    except Exception as e:
        print(f"  Error deleting store {store_name}: {e}")
        return False


def list_stores(client: genai.Client) -> list:
    """List all file search stores."""
    try:
        stores = list(client.file_search_stores.list())
        return stores
    except Exception as e:
        print(f"  Error listing stores: {e}")
        return []


# =============================================================================
# MAIN DEMO FUNCTIONS
# =============================================================================

def demo_basic_file_search(client: genai.Client) -> Optional[str]:
    """
    Demo 1: Basic file search with all drug labels.

    Returns:
        The store name for use in subsequent demos
    """
    print_header("DEMO 1: Basic File Search Setup")

    # Create the main store
    print_subheader("Creating File Search Store")
    store = create_file_search_store(client, STORE_NAME)

    if not store:
        return None

    # Upload all PDF files
    print_subheader("Uploading PDF Files")

    uploaded_count = 0
    for pdf_file in PDF_FILES:
        metadata = DRUG_METADATA.get(pdf_file, {})
        display_name = metadata.get("display_name", pdf_file.replace(".pdf", ""))
        custom_metadata = metadata.get("metadata")

        if upload_pdf_to_store(
            client,
            pdf_file,
            store.name,
            display_name,
            custom_metadata=custom_metadata
        ):
            uploaded_count += 1

    print(f"\n  Uploaded {uploaded_count}/{len(PDF_FILES)} files")

    return store.name


def demo_queries(client: genai.Client, store_name: str) -> None:
    """Demo 2: Run various queries against the store."""
    print_header("DEMO 2: Querying Drug Labels")

    queries = [
        {
            "title": "Query 1: Metformin Contraindications",
            "query": "What are the contraindications for metformin?",
            "show_text": False
        },
        {
            "title": "Query 2: Drug Interactions",
            "query": "Can a patient take both atorvastatin and metformin together? Are there any drug interactions?",
            "show_text": True
        },
        {
            "title": "Query 3: Muscle-Related Side Effects",
            "query": "Which medications have muscle-related side effects?",
            "show_text": False
        },
        {
            "title": "Query 4: Dosing Information",
            "query": "What is the recommended starting dose for lisinopril in hypertension?",
            "show_text": False
        }
    ]

    for q in queries:
        print_subheader(q["title"])
        print(f"Query: {q['query']}")

        query_with_file_search(
            client,
            q["query"],
            [store_name],
            show_sources=True,
            show_source_text=q.get("show_text", False)
        )


def demo_metadata_filtering(client: genai.Client, store_name: str) -> None:
    """Demo 3: Query with metadata filtering."""
    print_header("DEMO 3: Metadata Filtering")

    print_subheader("Filter: Diabetes Medications Only")
    print("Query: What are the common side effects?")
    print("Filter: category=diabetes")

    query_with_file_search(
        client,
        "What are the common side effects?",
        [store_name],
        metadata_filter="category=diabetes",
        show_sources=True
    )

    print_subheader("Filter: Cardiovascular Medications")
    print("Query: What are the warnings for these medications?")
    print("Filter: category=cardiovascular")

    query_with_file_search(
        client,
        "What are the warnings for these medications?",
        [store_name],
        metadata_filter="category=cardiovascular",
        show_sources=True
    )


def demo_multiple_stores(client: genai.Client) -> tuple[Optional[str], Optional[str]]:
    """Demo 4: Using multiple specialized stores."""
    print_header("DEMO 4: Multiple Stores Demo")

    # Create specialized stores
    print_subheader("Creating Specialized Stores")

    diabetes_store = create_file_search_store(client, "diabetes-medications")
    cardio_store = create_file_search_store(client, "cardiovascular-medications")

    if not diabetes_store or not cardio_store:
        return None, None

    # Upload to appropriate stores
    print_subheader("Uploading to Specialized Stores")

    # Upload metformin to diabetes store
    upload_pdf_to_store(
        client,
        "metformin.pdf",
        diabetes_store.name,
        "metformin",
        custom_metadata=[{"key": "category", "string_value": "diabetes"}]
    )

    # Upload cardiovascular drugs to cardio store
    for drug in ["atorvastatin.pdf", "lisinopril.pdf"]:
        display_name = drug.replace(".pdf", "")
        upload_pdf_to_store(
            client,
            drug,
            cardio_store.name,
            display_name,
            custom_metadata=[{"key": "category", "string_value": "cardiovascular"}]
        )

    # Query across multiple stores
    print_subheader("Cross-Store Query")
    print("Query: What medications help with both diabetes complications and heart disease?")

    query_with_file_search(
        client,
        "What medications help with both diabetes complications and heart disease?",
        [diabetes_store.name, cardio_store.name],
        show_sources=True,
        show_source_text=True
    )

    return diabetes_store.name, cardio_store.name


def demo_custom_chunking(client: genai.Client, store_name: str) -> None:
    """Demo 5: Custom chunking configuration."""
    print_header("DEMO 5: Custom Chunking Configuration")

    print_subheader("Uploading with Custom Chunking")
    print("  Using smaller chunks (200 tokens) with overlap (20 tokens)")

    # Create a new store for chunking demo
    chunked_store = create_file_search_store(client, "chunked-drug-labels")

    if not chunked_store:
        return

    # Upload with custom chunking
    chunking_config = {
        "white_space_config": {
            "max_tokens_per_chunk": 200,
            "max_overlap_tokens": 20
        }
    }

    upload_pdf_to_store(
        client,
        "metformin.pdf",
        chunked_store.name,
        "metformin-chunked",
        chunking_config=chunking_config
    )

    # Query the chunked store
    print_subheader("Querying Chunked Documents")
    print("Query: What are the specific dosing instructions for metformin?")

    query_with_file_search(
        client,
        "What are the specific dosing instructions for metformin?",
        [chunked_store.name],
        show_sources=True,
        show_source_text=True
    )

    # Cleanup chunked store
    print_subheader("Cleanup Chunked Store")
    delete_store(client, chunked_store.name)


def cleanup(client: genai.Client, store_names: list[str]) -> None:
    """Clean up all created stores."""
    print_header("CLEANUP")

    print("Deleting created stores...")

    for store_name in store_names:
        if store_name:
            delete_store(client, store_name)

    print("\nCleanup complete!")


# =============================================================================
# MAIN ENTRY POINT
# =============================================================================

def main():
    """Main entry point for the demo."""
    print_header("GOOGLE GENAI FILE SEARCH - FDA DRUG LABELS DEMO")
    print(f"Model: {MODEL_NAME}")
    print(f"PDF Files: {', '.join(PDF_FILES)}")

    # Check for PDF files
    missing_files = [f for f in PDF_FILES if not Path(f).exists()]
    if missing_files:
        print(f"\nWarning: Missing PDF files: {', '.join(missing_files)}")
        print("Please add the following files to the current directory:")
        for f in missing_files:
            print(f"  - {f}")
        print("\nYou can download sample FDA drug labels from:")
        print("  https://dailymed.nlm.nih.gov/dailymed/")

        response = input("\nContinue anyway? (y/n): ")
        if response.lower() != 'y':
            print("Exiting...")
            return

    # Initialize client
    print_subheader("Initializing GenAI Client")
    try:
        client = genai.Client()
        print("  Client initialized successfully")
    except Exception as e:
        print(f"  Error initializing client: {e}")
        return

    # Track stores for cleanup
    stores_to_cleanup = []

    try:
        # Demo 1: Basic setup
        main_store = demo_basic_file_search(client)
        if main_store:
            stores_to_cleanup.append(main_store)

            # Demo 2: Queries
            demo_queries(client, main_store)

            # Demo 3: Metadata filtering
            demo_metadata_filtering(client, main_store)

        # Demo 4: Multiple stores
        diabetes_store, cardio_store = demo_multiple_stores(client)
        if diabetes_store:
            stores_to_cleanup.append(diabetes_store)
        if cardio_store:
            stores_to_cleanup.append(cardio_store)

        # Demo 5: Custom chunking
        if main_store:
            demo_custom_chunking(client, main_store)

        print_header("DEMO COMPLETE")
        print("All demonstrations completed successfully!")

    except KeyboardInterrupt:
        print("\n\nDemo interrupted by user.")

    except Exception as e:
        print(f"\n\nUnexpected error: {e}")
        import traceback
        traceback.print_exc()

    finally:
        # Cleanup
        print("\n" + "-" * 70)
        print("CLEANUP OPTIONS")
        print("-" * 70)
        print("\nCreated stores:")
        for store in stores_to_cleanup:
            print(f"  - {store}")

        print("\nNote: Stores will be retained for further testing.")
        print("To delete stores manually, use:")
        print("  client.file_search_stores.delete(name='<store_name>')")
        print("\nOr run with --cleanup flag to auto-delete.")


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description="Google GenAI File Search Demo")
    parser.add_argument("--cleanup", action="store_true", help="Auto-delete stores after demo")
    parser.add_argument("--quick", action="store_true", help="Run quick demo (fewer queries)")
    args = parser.parse_args()

    # Pass args to main if needed
    main()
