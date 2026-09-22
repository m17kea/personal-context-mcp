"""Explicit, source-bound naming and curated-note adoption for graph exports.

This is an offline review document, not an instruction inferred from a chat.
It never reads files or changes an existing registered path.
"""

import hashlib
import json
import posixpath
import re
import unicodedata

from .context_links import _safe_folder, validate_readable_name
from .sensitivity import classify_bytes


REVIEW_FORMAT = "personal-context-graph-review/v1"
REVIEW_PATH = "_system/graph/reviewed-concepts.json"
DOMAINS = {"Conversation": "conversations", "Project": "projects", "Repository": "repositories"}
ID_FIELDS = {"Conversation": "pc_conversation_id", "Project": "pc_project_id", "Repository": "pc_repository_id"}
_HASH = re.compile(r"[a-f0-9]{64}\Z")
_PROJECT = re.compile(r"[a-z0-9][a-z0-9-]{0,79}\Z")


def source_identity(kind, source_id):
    if not isinstance(source_id, str) or not source_id or len(source_id) > 4096 or any(ord(c) < 32 for c in source_id):
        raise ValueError("Invalid reviewed source identity")
    if kind == "Conversation":
        return "conversation:" + hashlib.sha256(source_id.encode()).hexdigest()
    if kind == "Project" and _PROJECT.fullmatch(source_id):
        return "project:" + source_id
    if kind == "Repository" and source_id.startswith("repo-") and _HASH.fullmatch(source_id[5:]):
        return source_id
    raise ValueError("Invalid reviewed concept type or identity")


def canonical_type(identity):
    if isinstance(identity, str):
        if identity.startswith("conversation:") and _HASH.fullmatch(identity[13:]):
            return "Conversation"
        if identity.startswith("project:") and _PROJECT.fullmatch(identity[8:]):
            return "Project"
        if identity.startswith("repo-") and _HASH.fullmatch(identity[5:]):
            return "Repository"
    return None


def path_key(path):
    return unicodedata.normalize("NFKC", path).casefold()


def canonical_name(kind, path):
    """Validate a registered path without renaming legacy readable/hash names."""
    if not isinstance(path, str):
        raise ValueError("Invalid registered concept path")
    parts = path.split("/")
    conversation = kind == "Conversation"
    valid_shape = (len(parts) >= 3 and len(parts) % 2 == 1
                   and all(part in {"reviews", "sub-agents"} for part in parts[2:-1:2])
                   and all(_safe_folder(part) for part in parts[1:-1:2])) if conversation else len(parts) == 2
    if (not valid_shape or parts[0] != DOMAINS[kind] or not parts[-1].endswith(".md")
            or not _safe_folder(parts[-1][:-3]) or parts[-1] in {"index.md", "log.md"}
            or len(path.encode("utf-8")) > 4096):
        raise ValueError("Invalid registered concept path")
    return parts[-2] if conversation else parts[-1][:-3]


def reservations(existing):
    """Reserve canonical paths even when an inventory temporarily omits a source."""
    saved = existing.get("reserved_nodes", {})
    if not isinstance(saved, dict):
        raise ValueError("Invalid reserved graph names")
    result = {}
    for collection in (saved, existing.get("nodes", {})):
        for identity, row in collection.items():
            kind = canonical_type(identity)
            if kind is None:
                if collection is saved:
                    raise ValueError("Invalid reserved graph identity")
                continue
            if not isinstance(row, dict) or row.get("type") != kind or not isinstance(row.get("title"), str):
                raise ValueError("Invalid reserved graph concept")
            canonical_name(kind, row.get("path"))
            if identity in result and result[identity]["path"] != row["path"]:
                raise ValueError("Registered graph path changed without migration")
            result[identity] = dict(row)
    owners = {}
    for identity, row in result.items():
        # Conversations reserve their whole folder, not just the entry filename.
        scope = posixpath.dirname(row["path"]) if row["type"] == "Conversation" else row["path"]
        key = path_key(scope)
        if key in owners and owners[key] != identity:
            raise ValueError("Registered concept path collision; review names first")
        owners[key] = identity
    return result


def read_review(data):
    def unique(pairs):
        value = {}
        for key, item in pairs:
            if key in value:
                raise ValueError("Duplicate reviewed JSON key")
            value[key] = item
        return value
    try:
        return json.loads(data, object_pairs_hook=unique)
    except (UnicodeError, RecursionError):
        raise ValueError("Invalid reviewed concepts JSON") from None


def parse_review(document, files, known):
    if document is None:
        return {}
    if (not isinstance(document, dict) or set(document) != {"format", "concepts"}
            or document["format"] != REVIEW_FORMAT or not isinstance(document["concepts"], list)
            or len(document["concepts"]) > 20000):
        raise ValueError("Invalid reviewed concepts document")
    try:
        matches = read_review(files.get(REVIEW_PATH, b"null")) == document
    except (ValueError, UnicodeError, RecursionError):
        matches = False
    if not matches:
        raise ValueError("Reviewed concepts require matching ordinary evidence")
    if classify_bytes(json.dumps(document, ensure_ascii=False).encode())["sensitivity"] != "ordinary":
        raise ValueError("Reviewed concepts require sensitivity review")
    result = {}
    for ordinal, row in enumerate(document["concepts"]):
        if (not isinstance(row, dict) or not {"type", "source_id", "name"} <= set(row)
                or set(row) - {"type", "source_id", "name", "title", "adopt_sha256", "session_kind", "source_sha256"}):
            raise ValueError("Invalid reviewed concept entry")
        identity = source_identity(row["type"], row["source_id"])
        if identity not in known or known[identity] != (row["type"], row["source_id"]):
            raise ValueError("Reviewed concept has no matching ordinary source")
        if identity in result:
            raise ValueError("Duplicate reviewed concept identity")
        validate_readable_name(row["name"])
        if row["name"] in {"index", "log"}:
            raise ValueError("Reviewed concept name is reserved for bundle navigation")
        if "title" in row and (not isinstance(row["title"], str) or not row["title"].strip()):
            raise ValueError("Invalid reviewed concept title")
        if "adopt_sha256" in row and (not isinstance(row["adopt_sha256"], str) or not _HASH.fullmatch(row["adopt_sha256"])):
            raise ValueError("Invalid reviewed note digest")
        if "session_kind" in row and (row["type"] != "Conversation" or
                row["session_kind"] not in {"conversation", "internal_action_review"}):
            raise ValueError("Invalid reviewed session kind")
        if "session_kind" in row or "source_sha256" in row:
            hashes = row.get("source_sha256")
            if ("session_kind" not in row or not isinstance(hashes, dict) or not hashes
                    or any(not isinstance(path, str) or not isinstance(digest, str)
                           or not _HASH.fullmatch(digest) for path, digest in hashes.items())):
                raise ValueError("Reviewed session kind requires exact source digests")
        result[identity] = {**row, "ordinal": ordinal}
    return result


def _identity_fields(data, fields):
    """Read a deliberately small scalar subset; preserve all other YAML bytes.

    Adoption fails for ambiguous required keys rather than introducing a YAML
    dependency or guessing at aliases, merges, complex keys or folded scalars.
    A non-identity key with no inline value may own an indentless sequence;
    its items are opaque metadata, never top-level identity declarations.
    """
    text = data.decode("utf-8")
    match = re.match(r"\A\ufeff?---\r?\n(.*?)\r?\n---(?:\r?\n|\Z)", text, re.S)
    if not match:
        raise ValueError("Reviewed note needs typed frontmatter")
    result = {}
    allows_sequence = False
    identity_scalar = False
    for line in match[1].splitlines():
        if not line.strip() or line.lstrip().startswith("#"):
            continue
        if line[0].isspace():
            if identity_scalar:
                raise ValueError("Reviewed identity scalar must occupy one line")
            continue
        if re.match(r"^-(?:[ \t]|$)", line):
            if not allows_sequence:
                raise ValueError("Reviewed note has an unattached metadata sequence")
            continue
        key = re.match(r"([A-Za-z_][A-Za-z0-9_-]*):(?:[ \t]+(.*)|[ \t]*)$", line)
        if not key:
            raise ValueError("Reviewed note needs unambiguous top-level metadata keys")
        name, value = key[1], (key[2] or "").strip()
        identity_scalar = name in fields
        allows_sequence = name not in fields and (not value or value.startswith("#"))
        if name not in fields:
            continue
        if name in result:
            raise ValueError("Reviewed note repeats an identity or type field")
        if value.startswith('"'):
            try:
                scalar, end = json.JSONDecoder().raw_decode(value)
            except ValueError:
                raise ValueError("Unsupported reviewed identity scalar") from None
            suffix = value[end:].strip()
            if not isinstance(scalar, str) or (suffix and not suffix.startswith("#")):
                raise ValueError("Unsupported reviewed identity scalar")
        elif value.startswith("'"):
            quoted = re.fullmatch(r"'((?:[^']|'')*)'\s*(?:#.*)?", value)
            if not quoted:
                raise ValueError("Unsupported reviewed identity scalar")
            scalar = quoted[1].replace("''", "'")
        else:
            plain = re.fullmatch(r"([A-Za-z0-9_:.-]+)(?:\s+#.*)?", value)
            if not plain:
                raise ValueError("Unsupported reviewed identity scalar")
            scalar = plain[1]
            if (scalar.casefold() in {"null", "true", "false", "yes", "no", "on", "off", ".nan", ".inf", "-.inf"}
                    or re.fullmatch(r"-?(?:[0-9][0-9_]*(?:\.[0-9_]*)?|\.[0-9_]+)(?:[eE][-+]?[0-9]+)?", scalar)
                    or re.fullmatch(r"-?0[xXbBoO][0-9a-fA-F_]+", scalar)
                    or re.fullmatch(r"[0-9]+(?::[0-9]+)+(?:\.[0-9]+)?", scalar)
                    or re.match(r"[0-9]{4}-[0-9]{2}-[0-9]{2}(?:$|[Tt])", scalar)):
                raise ValueError("Ambiguous reviewed identity scalar must be quoted")
        result[name] = scalar
    return result


def check_adoption(data, review, kind, source_id):
    if not review or review.get("adopt_sha256") != hashlib.sha256(data).hexdigest():
        raise ValueError("Canonical graph note collides with an existing authored file; review its exact digest to adopt")
    if classify_bytes(data)["sensitivity"] != "ordinary":
        raise ValueError("Reviewed note requires sensitivity review")
    check_note_identity(data, kind, source_id)


def check_note_identity(data, kind, source_id, legacy_identity=None):
    """Ownership never permits attaching another entity's authored note."""
    metadata = _identity_fields(data, {"type", *ID_FIELDS.values()})
    if metadata.get("type") != kind:
        raise ValueError("Reviewed note type conflicts with its source")
    identity_field = ID_FIELDS[kind]
    if any(field in metadata for field in ID_FIELDS.values() if field != identity_field):
        raise ValueError("Reviewed note has a conflicting identity field")
    allowed = {source_id} if source_id is not None else set()
    if kind == "Conversation" and source_id is not None:
        allowed.add(hashlib.sha256(source_id.encode()).hexdigest())
    if legacy_identity is not None:
        allowed.add(legacy_identity)
    if identity_field in metadata and metadata[identity_field] not in allowed:
        raise ValueError("Reviewed note identity conflicts with its source")
