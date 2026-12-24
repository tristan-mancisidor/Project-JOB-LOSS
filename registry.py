"""Registry manager for Project JOB LOSS.

Handles loading, saving, and updating sources/registry.json with the
document tracking schema.
"""

import json
import logging
import os
from datetime import datetime, timezone

logger = logging.getLogger(__name__)

REGISTRY_PATH = os.path.join(os.path.dirname(__file__), "sources", "registry.json")


def load_registry():
    """Load registry.json, returning the full dict."""
    with open(REGISTRY_PATH, "r") as f:
        return json.load(f)


def save_registry(registry):
    """Write registry dict back to registry.json."""
    registry["last_updated"] = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    with open(REGISTRY_PATH, "w") as f:
        json.dump(registry, f, indent=2)
        f.write("\n")
    logger.info("Registry saved with %d documents", len(registry["documents"]))


def find_document(registry, file_id):
    """Find a document entry by file_id. Returns (index, entry) or (-1, None)."""
    for i, doc in enumerate(registry["documents"]):
        if doc.get("file_id") == file_id:
            return i, doc
    return -1, None


def upsert_document(registry, file_info, **values):
    """Add a document, or update the entry with the same id. Returns the entry.

    file_info holds id, name, mimeType and modifiedTime. values holds the rest:
    status, corpus_path, synthesis_path, summary, fields, evidence and so on.
    """
    idx, existing = find_document(registry, file_info["id"])
    entry = {
        **(existing or {}),
        "file_id": file_info["id"],
        "file_name": file_info["name"],
        "mime_type": file_info["mimeType"],
        "last_modified": file_info["modifiedTime"],
        "last_processed": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        **values,
    }
    if idx >= 0:
        registry["documents"][idx] = entry
    else:
        registry["documents"].append(entry)
    return entry
