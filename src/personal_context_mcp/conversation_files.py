"""Import explicitly selected pasted files without interpreting source instructions.

The caller supplies each local path and both preimage hashes. Imported messages
only corroborate that selection; they never cause filesystem discovery. Retained
attachments are verified from the export on later runs, without reopening the
original machine's files.
"""

from copy import deepcopy
import hashlib
import json
import os
from pathlib import PurePosixPath
import posixpath
import re
from urllib.parse import quote

from .context_links import _code_mask, _logical, _safe_folder, validate_readable_name
from .graph_review import canonical_name, path_key
from .memory_io import open_regular, safe_path
from .sensitivity import _CREDENTIAL_NAMES, classify_bytes


FORMAT = "personal-context-conversation-files/v1"
MAX_FILE_BYTES = 8 * 1024 * 1024
MAX_FILES = 20000
MAX_TOTAL_BYTES = 256 * 1024 * 1024
_HASH = re.compile(r"[a-f0-9]{64}\Z")
_FIELDS = {"source_id", "source_path", "source_sha256", "message_index",
           "file_source", "file_sha256", "name"}
_STAT_FIELDS = ("st_dev", "st_ino", "st_size", "st_mtime_ns", "st_ctime_ns", "st_nlink")


def _digest(data):
    return hashlib.sha256(data).hexdigest()


def _ordinary(data):
    if classify_bytes(data)["sensitivity"] != "ordinary":
        raise ValueError("Conversation file requires sensitivity review")


def _name(value):
    if not isinstance(value, str) or not _safe_folder(value):
        raise ValueError("Conversation file needs a safe readable basename")
    stem, dot, suffix = value.rpartition(".")
    if not dot:
        stem = value
    elif not re.fullmatch(r"[a-z0-9]{1,12}", suffix):
        raise ValueError("Conversation file needs a canonical extension")
    validate_readable_name(stem)
    if (stem in {"index", "log", "transcript"} or value.casefold() in _CREDENTIAL_NAMES
            or value.endswith((".agekey", ".p12", ".pfx"))):
        raise ValueError("Conversation file name is reserved")
    _ordinary(value.encode())
    return value


def _local_path(value):
    # Retained validation is lexical; it does not inspect the old host's path.
    if (not isinstance(value, str) or len(value) > 4096 or not value.startswith("/")
            or "\\" in value or any(ord(char) < 32 for char in value)
            or any(part in {"", ".", "..", ".git"} for part in value.split("/")[1:])):
        raise ValueError("Selected conversation file needs an absolute local path")
    basename = PurePosixPath(value).name.casefold()
    if basename in _CREDENTIAL_NAMES or basename.endswith((".agekey", ".p12", ".pfx")):
        raise ValueError("Credential files cannot be imported as conversation files")
    return value


def _document(data):
    def unique(pairs):
        result = {}
        for key, value in pairs:
            if key in result:
                raise ValueError("Duplicate conversation source field")
            result[key] = value
        return result
    try:
        return json.loads(data, object_pairs_hook=unique)
    except (UnicodeError, RecursionError):
        raise ValueError("Invalid conversation file source document") from None


def _binding(row, files, conversations):
    if not isinstance(row, dict) or set(row) != _FIELDS:
        raise ValueError("Invalid conversation file binding")
    source_id = row["source_id"]
    if (not isinstance(source_id, str) or not 0 < len(source_id) <= 4096
            or any(ord(char) < 32 for char in source_id)):
        raise ValueError("Invalid conversation file identity")
    source = row["source_path"]
    if not isinstance(source, str):
        raise ValueError("Invalid conversation file evidence path")
    _logical(source)
    if (not source.startswith("_system/sources/conversations/") or not source.endswith(".json")
            or source not in files):
        raise ValueError("Conversation file needs retained source evidence")
    for key in ("source_sha256", "file_sha256"):
        if not isinstance(row[key], str) or not _HASH.fullmatch(row[key]):
            raise ValueError("Invalid conversation file digest")
    if _digest(files[source]) != row["source_sha256"]:
        raise ValueError("Conversation file source digest changed")
    position = row["message_index"]
    if type(position) is not int or position < 0:
        raise ValueError("Invalid conversation file message index")
    _local_path(row["file_source"])
    name = _name(row["name"])
    _ordinary(json.dumps(row, ensure_ascii=False, sort_keys=True).encode())
    document = _document(files[source])
    if (not isinstance(document, dict)
            or document.get("schema") != "personal-context-visible-conversation/v1"
            or not isinstance(document.get("metadata"), dict)
            or document["metadata"].get("id") != source_id
            or not isinstance(document.get("messages"), list)
            or position >= len(document["messages"])):
        raise ValueError("Conversation file binding disagrees with its source")
    message = document["messages"][position]
    if not isinstance(message, dict) or message.get("role") != "user" or not isinstance(message.get("text"), str):
        raise ValueError("Conversation file requires a user attachment reference")
    text = message["text"]
    header = re.match(r"\A\s*# Files pasted by the user:[ \t]*\r?\n", text)
    if not header:
        raise ValueError("Conversation file needs the captured pasted-file wrapper")
    request = re.search(r"(?m)^## My request:[ \t]*\r?$", text[header.end():])
    if not request:
        raise ValueError("Conversation file wrapper has no request boundary")
    section = text[header.end():header.end() + request.start()]
    reference = re.compile(r"(?m)^## [^\r\n]+: " + re.escape(row["file_source"]) + r"\r?$")
    mask = _code_mask(text)
    matches = [match for match in reference.finditer(section)
               if not mask[header.end() + match.start()]]
    if len(matches) != 1:
        raise ValueError("Selected file has no exact captured attachment reference")
    identity = _digest(source_id.encode())
    conversation = conversations.get(identity)
    if not isinstance(conversation, dict):
        raise ValueError("Conversation file has no ordinary parent conversation")
    parent = conversation.get("path")
    canonical_name("Conversation", parent)
    if parent not in files:
        raise ValueError("Conversation file parent note is missing")
    destination = posixpath.dirname(parent) + "/files/" + name
    _ordinary(destination.encode())
    return destination, parent


def _read_selected(row):
    with open_regular(safe_path(row["file_source"])) as stream:
        before = os.fstat(stream.fileno())
        if before.st_nlink != 1 or before.st_size > MAX_FILE_BYTES:
            raise ValueError("Selected conversation file exceeds its boundary")
        data = stream.read(MAX_FILE_BYTES + 1)
        after = os.fstat(stream.fileno())
    if (len(data) > MAX_FILE_BYTES
            or any(getattr(before, key) != getattr(after, key) for key in _STAT_FIELDS)):
        raise ValueError("Selected conversation file changed during read or exceeds its bound")
    if _digest(data) != row["file_sha256"]:
        raise ValueError("Selected conversation file digest changed")
    _ordinary(data)
    return data


def _link(origin, target):
    return quote(posixpath.relpath(target, posixpath.dirname(origin)), safe="/.-_~")


def _index(index, parent, source_id, entries):
    lines = ["---", "type: Reference", "title: Conversation files",
             "pc_conversation_id: " + json.dumps(source_id, ensure_ascii=False),
             "description: Explicitly imported pasted files with retained source references.",
             "status: draft", "---", "", "# Conversation files", "",
             "[Conversation](" + _link(index, parent) + ")", "",
             "File bytes are retained as source evidence, not active instructions.", ""]
    for path, row in sorted(entries.items()):
        label = row["name"].replace("\\", "\\\\").replace("[", "\\[").replace("]", "\\]")
        lines.append("- [" + label + "](" + _link(index, path) + ") — [Captured file reference]("
                     + _link(index, row["source_path"]) + ") at `/messages/"
                     + str(row["message_index"]) + "/text`.")
    data = ("\n".join(lines) + "\n").encode()
    _ordinary(data)
    return data


def _collision(path, files):
    folded = path_key(path)
    for present in files:
        other = path_key(present)
        if other == folded or folded.startswith(other + "/") or other.startswith(folded + "/"):
            raise ValueError("Conversation file collides with existing context")


def attach_files(files, registry, bindings=None):
    """Return an ordinary file inventory plus verified attachment ownership.

    Explicit bindings authorize bounded local reads; omitted bindings only check
    retained bytes and provenance. This function neither mutates its arguments
    nor writes files. The exporter remains responsible for protected collisions.
    """
    if (not isinstance(files, dict) or len(files) > MAX_FILES or not isinstance(registry, dict)
            or not isinstance(registry.get("conversations"), dict)):
        raise ValueError("Invalid conversation file inventory")
    for path, data in files.items():
        _logical(path)
        if not isinstance(data, bytes) or len(data) > MAX_FILE_BYTES:
            raise ValueError("Conversation file inventory exceeds its bound")
    if sum(map(len, files.values())) > MAX_TOTAL_BYTES:
        raise ValueError("Conversation file inventory exceeds its bound")
    if bindings is not None and (not isinstance(bindings, list) or len(bindings) > MAX_FILES):
        raise ValueError("Invalid conversation file bindings")
    result, updated = dict(files), deepcopy(registry)
    retained = updated.get("conversation_files", {"format": FORMAT, "files": {}, "indexes": {}})
    if (not isinstance(retained, dict) or set(retained) != {"format", "files", "indexes"}
            or retained["format"] != FORMAT or not isinstance(retained["files"], dict)
            or not isinstance(retained["indexes"], dict)
            or len(retained["files"]) > MAX_FILES or len(retained["indexes"]) > MAX_FILES):
        raise ValueError("Invalid conversation file ownership")
    owned, indexes = retained["files"], retained["indexes"]
    for path in (*owned, *indexes):
        _logical(path)
    by_parent = {}
    for path, entry in sorted(owned.items()):
        if not isinstance(entry, dict) or set(entry) != _FIELDS | {"sha256"}:
            raise ValueError("Invalid retained conversation file ownership")
        row = {key: entry[key] for key in _FIELDS}
        expected, parent = _binding(row, result, updated["conversations"])
        if (path != expected or entry["sha256"] != row["file_sha256"] or path not in result
                or _digest(result[path]) != entry["sha256"]):
            raise ValueError("Retained conversation file changed; preserve and reconcile it first")
        _ordinary(result[path])
        by_parent.setdefault(parent, {})[path] = entry
    expected_indexes = set()
    for parent, entries in sorted(by_parent.items()):
        index = posixpath.dirname(parent) + "/files/index.md"
        source_id = next(iter(entries.values()))["source_id"]
        if any(row["source_id"] != source_id for row in entries.values()):
            raise ValueError("Conversation files have conflicting parent identities")
        expected_indexes.add(index)
        info = indexes.get(index)
        if (not isinstance(info, dict) or set(info) != {"sha256", "source_id", "conversation_path"}
                or info["source_id"] != source_id or info["conversation_path"] != parent
                or index not in result or _digest(result[index]) != info["sha256"]
                or result[index] != _index(index, parent, source_id, entries)):
            raise ValueError("Retained conversation files index changed; preserve and reconcile it first")
    if set(indexes) != expected_indexes:
        raise ValueError("Conversation files index ownership disagrees with retained files")
    added, selected, affected = 0, set(), set()
    for row in bindings or []:
        destination, parent = _binding(row, result, updated["conversations"])
        if destination in selected:
            raise ValueError("Duplicate conversation file binding")
        selected.add(destination)
        entry = {**row, "sha256": row["file_sha256"]}
        if destination in owned:
            if owned[destination] != entry:
                raise ValueError("Conversation file ownership changed; reconcile it first")
            continue
        _collision(destination, result)
        result[destination] = _read_selected(row)
        owned[destination] = entry
        by_parent.setdefault(parent, {})[destination] = entry
        if any(value["source_id"] != row["source_id"] for value in by_parent[parent].values()):
            raise ValueError("Conversation files have conflicting parent identities")
        affected.add(parent)
        added += 1
    for parent in sorted(affected):
        index = posixpath.dirname(parent) + "/files/index.md"
        if index not in indexes:
            _collision(index, result)
        entries = by_parent[parent]
        source_id = next(iter(entries.values()))["source_id"]
        result[index] = _index(index, parent, source_id, entries)
        indexes[index] = {"sha256": _digest(result[index]), "source_id": source_id,
                          "conversation_path": parent}
    if len(result) > MAX_FILES or sum(map(len, result.values())) > MAX_TOTAL_BYTES:
        raise ValueError("Conversation file inventory exceeds its bound")
    if owned or "conversation_files" in registry:
        updated["conversation_files"] = {"format": FORMAT, "files": dict(sorted(owned.items())),
                                         "indexes": dict(sorted(indexes.items()))}
    return {"files": dict(sorted(result.items())), "registry": updated, "added": added}
