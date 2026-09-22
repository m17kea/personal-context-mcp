"""Validate explicit conversation renames against exact retained evidence.

These helpers do not read files or discover authorization in saved provenance.
The caller supplies a new review decision and ordinary source bytes, then owns
path allocation, collision checks, link rebasing, and retaining the decision.
"""

from collections.abc import Mapping
import hashlib
import json
import re
import unicodedata

from .context_links import _code_mask, validate_readable_name
from .conversation_layout import _RANDOM_NAME
from .graph_review import _identity_fields, canonical_name, read_review
from .sensitivity import MAX_TEXT_BYTES, classify_bytes


RENAME_FORMAT = "personal-context-conversation-renames/v1"
RENAME_PATH = "_system/graph/conversation-renames.json"
MAX_CONVERSATIONS = 20000
MAX_TITLE_CHARS = 96
_HASH = re.compile(r"[a-f0-9]{64}\Z")
_FIELDS = frozenset({"source_id", "name", "title", "note_sha256", "source_sha256"})
_RESERVED = frozenset({"index", "log", "transcript", "reviews", "sub-agents"})


def _digest(data):
    return hashlib.sha256(data).hexdigest()


def _ordinary(data, label):
    if not isinstance(data, bytes) or classify_bytes(data)["sensitivity"] != "ordinary":
        raise ValueError(f"Conversation rename {label} requires ordinary evidence")


def _text(value, maximum):
    return (isinstance(value, str) and bool(value) and len(value) <= maximum
            and not any(unicodedata.category(char).startswith("C") for char in value))


def _title(value):
    if (not _text(value, MAX_TITLE_CHARS) or value != value.strip()
            or len(value.splitlines()) != 1 or value != " ".join(value.split())
            or any(char.isspace() and char != " " for char in value)
            or value.startswith(("#", ">", "*", "-")) or re.search(r"[`*_<>\[\]{}]", value)):
        raise ValueError("Conversation rename title must be a short single-line label")
    _ordinary(value.encode("utf-8"), "title")
    return value


def _source_path(value):
    if (not _text(value, 4096) or len(value.encode("utf-8")) > 4096
            or "\\" in value or any(part in {"", ".", "..", ".git"} for part in value.split("/"))):
        raise ValueError("Invalid conversation rename source path")
    parts = value.split("/")
    if (len(parts) != 5 or parts[:3] != ["_system", "sources", "conversations"]
            or not parts[-1].endswith(".json")):
        raise ValueError("Conversation rename needs retained adapter JSON paths")
    _ordinary(value.encode("utf-8"), "source path")
    return value


def parse_renames(document, files, previous, groups):
    """Return source-hash keyed explicit decisions after verifying all preimages.

    ``files`` contains ordinary bytes, including the matching review document.
    ``previous`` holds registered conversations and ``groups`` holds their
    identity-verified adapter documents. Every selected conversation must already
    have its canonical note and its complete, unchanged source set available.
    Nothing in this function applies a retained review automatically.
    """
    if document is None:
        return {}
    if (not isinstance(document, dict) or set(document) != {"format", "conversations"}
            or document["format"] != RENAME_FORMAT or not isinstance(document["conversations"], list)
            or len(document["conversations"]) > MAX_CONVERSATIONS):
        raise ValueError("Invalid conversation renames document")
    if not all(isinstance(value, Mapping) for value in (files, previous, groups)):
        raise ValueError("Invalid conversation rename inventory")
    evidence = files.get(RENAME_PATH)
    _ordinary(evidence, "provenance")
    try:
        matches = read_review(evidence) == document
    except (ValueError, UnicodeError, RecursionError):
        matches = False
    if not matches:
        raise ValueError("Conversation renames require matching ordinary evidence")
    result = {}
    for ordinal, row in enumerate(document["conversations"]):
        if not isinstance(row, dict) or set(row) != _FIELDS:
            raise ValueError("Invalid conversation rename entry")
        source_id = row["source_id"]
        if not _text(source_id, 4096) or not source_id.strip():
            raise ValueError("Invalid conversation rename source identity")
        identity = _digest(source_id.encode("utf-8"))
        if identity in result:
            raise ValueError("Duplicate conversation rename identity")
        registered, group = previous.get(identity), groups.get(identity)
        if not isinstance(registered, Mapping) or not isinstance(group, Mapping):
            raise ValueError("Conversation rename has no existing ordinary source")
        validate_readable_name(row["name"])
        if row["name"] in _RESERVED:
            raise ValueError("Conversation rename name is reserved for navigation")
        if _RANDOM_NAME.search(row["name"]):
            raise ValueError("Conversation rename name must be readable without random identifiers")
        _title(row["title"])
        if not isinstance(row["note_sha256"], str) or not _HASH.fullmatch(row["note_sha256"]):
            raise ValueError("Invalid conversation rename note digest")
        note_path = registered.get("path")
        leaf = canonical_name("Conversation", note_path)
        if leaf != registered.get("folder"):
            raise ValueError("Conversation rename canonical path disagrees with its registration")
        note = files.get(note_path)
        _ordinary(note, "canonical note")
        if _digest(note) != row["note_sha256"]:
            raise ValueError("Conversation rename canonical note digest does not match")
        expected = row["source_sha256"]
        documents = group.get("documents")
        if (not isinstance(expected, dict) or not expected or len(expected) > MAX_CONVERSATIONS
                or any(not isinstance(value, str) or not _HASH.fullmatch(value) for value in expected.values())
                or not isinstance(documents, list) or not documents or len(documents) > MAX_CONVERSATIONS):
            raise ValueError("Conversation rename requires exact source digests")
        for path in expected:
            _source_path(path)
        actual = {}
        for pair in documents:
            if not isinstance(pair, (tuple, list)) or len(pair) != 2:
                raise ValueError("Invalid conversation rename source entry")
            path, source_document = pair
            _source_path(path)
            if path in actual:
                raise ValueError("Duplicate conversation rename source path")
            data = files.get(path)
            _ordinary(data, "source")
            try:
                retained = read_review(data)
            except (ValueError, UnicodeError, RecursionError):
                raise ValueError("Invalid conversation rename retained source") from None
            if (not isinstance(source_document, Mapping) or retained != source_document
                    or source_document.get("schema") != "personal-context-visible-conversation/v1"
                    or not isinstance(source_document.get("metadata"), Mapping)
                    or source_document["metadata"].get("id") != source_id):
                raise ValueError("Conversation rename source identity or document disagrees")
            actual[path] = _digest(data)
        if actual != expected:
            raise ValueError("Conversation rename source digests do not match current evidence")
        result[identity] = {**row, "source_sha256": dict(expected), "ordinal": ordinal}
    return result


def retitle_note(data, old_title, new_title):
    """Replace only the exact generated title field and sole ordinary H1.

    The note revision must already be authorized by ``parse_renames``. Unknown
    formatting is rejected rather than normalized; all other bytes, including
    authored prose and code containing the old title, remain unchanged.
    """
    _title(old_title)
    _title(new_title)
    if not isinstance(data, bytes) or len(data) > MAX_TEXT_BYTES:
        raise ValueError("Unsupported conversation rename note bytes")
    try:
        text = data.decode("utf-8")
    except UnicodeError:
        raise ValueError("Unsupported conversation rename note encoding") from None
    frontmatter = re.match(r"\A(?:\ufeff)?---\r?\n(.*?)\r?\n---(?:\r?\n|\Z)", text, re.S)
    if not frontmatter or _identity_fields(data, {"title"}).get("title") != old_title:
        raise ValueError("Conversation rename needs the exact generated title frontmatter")
    old_scalar = "title: " + json.dumps(old_title, ensure_ascii=False)
    title_lines = list(re.finditer(r"(?m)^" + re.escape(old_scalar) + r"(?=\r?$)", frontmatter[1]))
    if len(title_lines) != 1:
        raise ValueError("Conversation rename needs one exact generated title scalar")
    body = text[frontmatter.end():]
    mask = _code_mask(body)
    headings = [match for match in re.finditer(r"(?m)^ {0,3}#(?:[ \t]+[^\r\n]*|[ \t]*)(?=\r?$)", body)
                if not any(mask[match.start():match.end()])]
    if len(headings) != 1 or headings[0].group() != "# " + old_title:
        raise ValueError("Conversation rename needs one exact generated H1")
    title_start = frontmatter.start(1) + title_lines[0].start()
    title_end = frontmatter.start(1) + title_lines[0].end()
    heading_start = frontmatter.end() + headings[0].start()
    heading_end = frontmatter.end() + headings[0].end()
    return (text[:title_start] + "title: " + json.dumps(new_title, ensure_ascii=False)
            + text[title_end:heading_start] + "# " + new_title + text[heading_end:]).encode("utf-8")
