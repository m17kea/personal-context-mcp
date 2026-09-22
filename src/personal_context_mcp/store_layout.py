"""Current passive metadata paths and detection of retired transport layouts.

Detection is deliberately separate from validation. A present malformed, linked
or retired transport must reach a rejecting reader, never a plaintext fallback.
Historical source evidence under ``_system/sources`` is not transport metadata.
"""

import os
from pathlib import Path
import re
import unicodedata


METADATA_DIR = ".metadata"
REQUIREMENT_PATH = METADATA_DIR + "/plugin-requirements.json"
EXPORT_DIR = METADATA_DIR + "/export"
MANIFEST_PATH = EXPORT_DIR + "/manifest.json"
INVENTORY_PATH = EXPORT_DIR + "/inventory.json"
ENCRYPTED_INVENTORY_PATH = EXPORT_DIR + "/inventory.age"
PAYLOAD_PATTERN = re.escape(EXPORT_DIR) + r"/[a-f0-9]{32}\.age\Z"
LEGACY_PATHS = (
    "_system/plugin.json", "_system/plugin-requirements.json",
    "_system/protected", "_system/export",
    ".metadata/plugin.json", ".metadata/protected",
)


def normalized_path(path):
    """Recognize reserved aliases without rewriting authored logical paths."""
    return unicodedata.normalize("NFKC", path).casefold()


def has_legacy_layout(paths):
    """Inspect relative path names only; do not treat source evidence as layout."""
    return any(any(normalized_path(path) == legacy or normalized_path(path).startswith(legacy + "/")
                   for legacy in LEGACY_PATHS) for path in paths)


def _present(path):
    try:
        os.lstat(path)
    except (FileNotFoundError, NotADirectoryError):
        return False
    return True


def legacy_layout_present(root):
    """Include symlinks and case/Unicode aliases; callers validate safe roots."""
    root = Path(root)
    for parent in root.iterdir():
        prefix = normalized_path(parent.name)
        if prefix not in {"_system", METADATA_DIR}:
            continue
        # A metadata-root alias or symlink is unsafe even without known children.
        if parent.name != prefix or parent.is_symlink():
            return True
        if parent.is_dir() and has_legacy_layout(parent.name + "/" + item.name for item in parent.iterdir()):
            return True
    return False


def transport_present(root):
    """Detect any transport signal, including malformed or retired artifacts."""
    root = Path(root)
    if _present(root / EXPORT_DIR) or legacy_layout_present(root):
        return True
    metadata = root / METADATA_DIR
    return metadata.is_dir() and any(normalized_path(item.name) == "export" for item in metadata.iterdir())
