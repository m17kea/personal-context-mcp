"""Retire an explicitly reviewed empty conversation section from a new export.

Conversation outcomes belong to their owning knowledge records. This migration
never deletes retained conversations or rewrites authored notes to hide broken
references. Historical input remains unchanged and readable by legacy readers.
"""

import hashlib
import json
import re

from .store_layout import REQUIREMENT_PATH
from .canonical_context import catalog_document, validate_files
from .context_links import _code_mask
from .memory_io import read_json, safe_path
from .memory_store import _outside_git


CAPABILITY = "distilled-context-v1"
REVIEW_FORMAT = "personal-context-conversation-retirement-review/v1"
INDEX = "conversations/index.md"
_EMPTY_PARAGRAPHS = {
    "# Conversations",
    "Canonical records maintained through the Personal Context plugin.",
    "Sensitive records are available in the separate private Markdown vault.",
    "[Personal Context](../index.md)",
}
_NAVIGATION = re.compile(r"(?m)^- \[Conversations\]\(conversations/index\.md\)[ \t]*\r?\n")


def _fail(code):
    raise ValueError(code)


def retire_files(files, *, protected_paths=(), reviewed_replacements=None):
    """Return a validated new map, preserving every unrelated logical byte."""
    files = dict(files)
    protected = set(protected_paths)
    if not protected.issubset(files) or not validate_files(files, protected_paths=protected)["valid"]:
        _fail("retirement-requires-valid-canonical-context")
    review = {} if reviewed_replacements is None else reviewed_replacements
    if (type(review) is not dict or set(review) - {INDEX, "index.md"}
            or any(type(digest) is not str or not re.fullmatch(r"[a-f0-9]{64}", digest)
                   for digest in review.values())):
        _fail("invalid-conversation-retirement-review")
    for path, digest in review.items():
        if path not in files or hashlib.sha256(files[path]).hexdigest() != digest:
            _fail("conversation-retirement-review-is-stale")
    requirement = json.loads(files[REQUIREMENT_PATH])
    if CAPABILITY in requirement["required_capabilities"]:
        return {"files": files, "protected_paths": protected, "removed": [],
                "validation": validate_files(files, protected_paths=protected)}

    conversation_paths = {path for path in files if path.startswith("conversations/")}
    if conversation_paths != {INDEX}:
        _fail("retained-conversation-content-needs-explicit-curation")
    paragraphs = [part.strip() for part in re.split(r"\n[ \t]*\n", files[INDEX].decode("utf-8")) if part.strip()]
    if not paragraphs or paragraphs[0] != "# Conversations" or any(part not in _EMPTY_PARAGRAPHS for part in paragraphs):
        _fail("conversation-index-contains-unrecognised-authored-content")
    if INDEX not in review:
        _fail("conversation-index-needs-exact-retirement-review")

    output = dict(files)
    del output[INDEX]
    root_text = files["index.md"].decode("utf-8")
    mask = _code_mask(root_text)
    navigation = _NAVIGATION.sub(
        lambda match: match[0] if any(mask[match.start():match.end()]) else "",
        root_text,
    ).encode("utf-8")
    if navigation != files["index.md"]:
        if "index.md" not in review:
            _fail("root-navigation-needs-exact-retirement-review")
        output["index.md"] = navigation
    requirement["required_capabilities"].append(CAPABILITY)
    output[REQUIREMENT_PATH] = (json.dumps(requirement, indent=2) + "\n").encode()
    output_protected = protected - {INDEX}
    validation = validate_files(output, protected_paths=output_protected)
    if not validation["valid"]:
        _fail("remaining-context-needs-reconciliation-before-retirement")
    if catalog_document(files) != catalog_document(output):
        _fail("retirement-changed-repository-ownership")
    return {"files": output, "protected_paths": output_protected, "removed": [INDEX],
            "validation": validation}


def prepare_retirement(repository, destination, cipher=None, public_root=None, review=None):
    """Write a separate selective export; never mutate the repository or vault."""
    from .canonical_migration import _load, _export
    from .migration_bundle import _destination
    repository, destination = safe_path(repository), safe_path(destination)
    _destination(destination, cipher, public_root, bundle=repository)
    files, protected = _load(repository, cipher)
    replacements = None
    if review is not None:
        review = safe_path(review)
        _outside_git(review)
        document = read_json(review, private=True, max_bytes=1024 * 1024)
        if (type(document) is not dict or set(document) != {"format", "replacements"}
                or document["format"] != REVIEW_FORMAT):
            _fail("invalid-conversation-retirement-review")
        replacements = document["replacements"]
    result = retire_files(files, protected_paths=protected, reviewed_replacements=replacements)
    summary = _export(result["files"], result["protected_paths"], destination, cipher, public_root)
    return {**summary, "profile": CAPABILITY, "removed_logical_files": len(result["removed"]),
            "source_modified": False, "published": False, "validation": result["validation"]}
