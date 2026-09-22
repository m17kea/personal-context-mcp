"""Readable file export with encryption only for explicitly sensitive files.

This format is distinct from opaque machine snapshots. Ordinary files retain
their names and exact bytes; sensitive file bodies and their path inventory go
under .metadata/export/. The caller supplies classification for every exact revision.
No function stages files, contacts a remote, or changes a live working vault.
"""

from contextlib import contextmanager
import json
import os
import re
import uuid

from . import migration_bundle as boundary
from .store_layout import (METADATA_DIR, EXPORT_DIR, MANIFEST_PATH, INVENTORY_PATH,
                           ENCRYPTED_INVENTORY_PATH, PAYLOAD_PATTERN,
                           has_legacy_layout, normalized_path)


FORMAT = "personal-context-selective-files"
VERSION = 2
MAX_FILE_BYTES = 32 * 1024 * 1024 - 65536
_ENCRYPTED_LIMIT = 32 * 1024 * 1024
_FRAME = b"personal-context-sensitive-file/v1\n"
_OBJECT = re.compile(PAYLOAD_PATTERN)
ExportError = boundary.BundleError


def _path(value):
    value = boundary._logical_path(value)
    normalized = normalized_path(value)
    if (normalized in ("_system", METADATA_DIR, EXPORT_DIR)
            or normalized.startswith(EXPORT_DIR + "/")
            or (normalized.split("/")[0] in {"_system", METADATA_DIR}
                and value.split("/")[0] != normalized.split("/")[0])
            or has_legacy_layout((value,))):
        boundary._fail("export logical paths must not use reserved or retired metadata")
    return value


def _json_bytes(value, maximum):
    """Readable deterministic transport JSON; legacy serializers stay unchanged."""
    try:
        data = (json.dumps(value, indent=2, sort_keys=True, ensure_ascii=False,
                           allow_nan=False) + "\n").encode("utf-8")
    except (ValueError, TypeError, UnicodeError, RecursionError):
        boundary._fail("selective export metadata is not bounded JSON")
    if len(data) > maximum:
        boundary._fail("selective export metadata exceeds its size limit")
    return data


def _summary(index):
    return {"format": FORMAT, "files": len(index["files"]),
            "ordinary_files": sum(r["sensitivity"] == "ordinary" for r in index["files"]),
            "sensitive_files": sum(r["sensitivity"] == "sensitive" for r in index["files"]),
            "plaintext_bytes": sum(r["bytes"] for r in index["files"])}


def export_files(entries, destination, cipher=None, public_root=None):
    """Publish one new export; ordinary files need no cipher or recovery key."""
    try:
        destination = boundary._destination(destination, cipher, public_root)
        entries = sorted(boundary._entries(entries, destination, cipher), key=lambda entry: entry["path"])
        for entry in entries:
            _path(entry["path"])
        encrypted = any(e["sensitivity"] == "sensitive" for e in entries)
        recipient = boundary._recipient(cipher) if encrypted else None
        index = {"format": FORMAT, "version": VERSION, "files": []}
        total = 0
        with boundary._new_tree(destination) as root:
            for entry in entries:
                with boundary._parent(entry["source"]) as (parent, name):
                    before = os.stat(name, dir_fd=parent, follow_symlinks=False)
                    data = boundary._read(parent, name, MAX_FILE_BYTES)
                    after = os.stat(name, dir_fd=parent, follow_symlinks=False)
                    if boundary._signature(before) != boundary._signature(after):
                        boundary._fail("export source changed during read")
                total += len(data)
                if total > boundary.MAX_TOTAL_BYTES:
                    boundary._fail("export exceeds total byte limit")
                record = {key: entry[key] for key in ("path", "group", "sensitivity")}
                record.update(boundary._details(data), executable=bool(before.st_mode & 0o111))
                if entry["sensitivity"] == "sensitive":
                    payload = boundary._crypt(cipher, "encrypt", _FRAME + data, _ENCRYPTED_LIMIT)
                    stored_path = EXPORT_DIR + "/" + uuid.uuid4().hex + ".age"
                else:
                    payload, stored_path = data, entry["path"]
                with boundary._restore_file(root, stored_path,
                                            record["executable"] and entry["sensitivity"] == "ordinary") as stream:
                    stream.write(payload)
                record["stored"] = {"path": stored_path, **boundary._details(payload)}
                index["files"].append(record)
            data = _json_bytes(index, boundary.MAX_INDEX_BYTES)
            payload = boundary._crypt(cipher, "encrypt", data, boundary.MAX_INDEX_BYTES + 65536) if encrypted else data
            index_path = ENCRYPTED_INVENTORY_PATH if encrypted else INVENTORY_PATH
            manifest = {"format": FORMAT, "version": VERSION, "recipient": recipient,
                        "inventory": {"encrypted": encrypted, "path": index_path, **boundary._details(payload)}}
            for path, content in ((index_path, payload), (MANIFEST_PATH, _json_bytes(manifest, 4096))):
                with boundary._restore_file(root, path, False) as stream:
                    stream.write(content)
        return _summary(index)
    except ExportError:
        raise
    except (OSError, ValueError, TypeError, UnicodeError, RecursionError):
        boundary._fail("selective export source or destination is unsafe or unavailable")


def _read_path(root, path, maximum):
    """Read through pinned directory descriptors, never through symlinks."""
    boundary._logical_path(path)
    parts = path.split("/")
    current = os.dup(root)
    try:
        for part in parts[:-1]:
            child = os.open(part, boundary._DIR_FLAGS, dir_fd=current)
            os.close(current)
            current = child
            boundary._permissions(os.fstat(current), directory=True)
        return boundary._read(current, parts[-1], maximum)
    finally:
        os.close(current)


@contextmanager
def _root(export):
    with boundary._parent(export) as (parent, name):
        root = os.open(name, boundary._DIR_FLAGS, dir_fd=parent)
        try:
            boundary._permissions(os.fstat(root), directory=True)
            yield root
        finally:
            os.close(root)


def _reject_retired_layout(root):
    """Inspect pinned names, rejecting old/mixed layouts and reserved aliases."""
    for name in boundary._names(root, boundary.MAX_FILES + 2):
        normalized = normalized_path(name)
        if normalized not in {METADATA_DIR, "_system"}:
            continue
        if name != normalized:
            boundary._fail("selective export contains a reserved metadata alias")
        directory = os.open(name, boundary._DIR_FLAGS, dir_fd=root)
        try:
            boundary._permissions(os.fstat(directory), directory=True)
            for child in boundary._names(directory, boundary.MAX_FILES + 2):
                if has_legacy_layout((name + "/" + child,)):
                    boundary._fail("retired selective export layout is unsupported")
                if name == METADATA_DIR and normalized_path(child) == "export" and child != "export":
                    boundary._fail("selective export contains a reserved metadata alias")
        finally:
            os.close(directory)


def _manifest(root):
    _reject_retired_layout(root)
    value = boundary._json(_read_path(root, MANIFEST_PATH, 4096))
    if (not isinstance(value, dict) or set(value) != {"format", "version", "recipient", "inventory"}
            or value["format"] != FORMAT or type(value["version"]) is not int or value["version"] != VERSION):
        boundary._fail("invalid selective export manifest")
    item = value["inventory"]
    if (not isinstance(item, dict) or set(item) != {"encrypted", "path", "bytes", "sha256"}
            or type(item["encrypted"]) is not bool
            or not boundary._number(item["bytes"], boundary.MAX_INDEX_BYTES + 65536, 1)
            or not boundary._valid_digest(item["sha256"])
            or item["path"] != (ENCRYPTED_INVENTORY_PATH if item["encrypted"] else INVENTORY_PATH)):
        boundary._fail("invalid selective export inventory descriptor")
    if item["encrypted"]:
        if not isinstance(value["recipient"], str) or not boundary._RECIPIENT.fullmatch(value["recipient"]):
            boundary._fail("invalid selective export recipient")
    elif value["recipient"] is not None:
        boundary._fail("ordinary export must not require a recipient")
    return value


def inspect_manifest(export):
    """Read public envelope metadata only; this does not verify file contents."""
    try:
        with _root(export) as root:
            return _manifest(root)
    except ExportError:
        raise
    except (OSError, ValueError, TypeError, UnicodeError, RecursionError):
        boundary._fail("selective export manifest is unsafe or unavailable")


def _index(root, manifest, cipher):
    descriptor = manifest["inventory"]
    data = _read_path(root, descriptor["path"], boundary.MAX_INDEX_BYTES + 65536)
    if boundary._details(data) != {key: descriptor[key] for key in ("bytes", "sha256")}:
        boundary._fail("selective export inventory checksum does not match")
    if descriptor["encrypted"]:
        if boundary._recipient(cipher) != manifest["recipient"]:
            boundary._fail("selective export recipient does not match")
        data = boundary._crypt(cipher, "decrypt", data, boundary.MAX_INDEX_BYTES)
    elif len(data) > boundary.MAX_INDEX_BYTES:
        boundary._fail("selective export inventory exceeds its size limit")
    index = boundary._json(data)
    if (not isinstance(index, dict) or set(index) != {"format", "version", "files"}
            or index["format"] != FORMAT or type(index["version"]) is not int or index["version"] != VERSION
            or not isinstance(index["files"], list) or not 1 <= len(index["files"]) <= boundary.MAX_FILES):
        boundary._fail("invalid selective export inventory")
    stored_paths = []
    total = 0
    sensitive = 0
    for record in index["files"]:
        if (not isinstance(record, dict)
                or set(record) != {"path", "group", "sensitivity", "bytes", "sha256", "executable", "stored"}
                or record["sensitivity"] not in ("ordinary", "sensitive")
                or not isinstance(record["group"], str) or not boundary._GROUP.fullmatch(record["group"])
                or not boundary._number(record["bytes"], MAX_FILE_BYTES)
                or not boundary._valid_digest(record["sha256"]) or type(record["executable"]) is not bool):
            boundary._fail("invalid selective export file descriptor")
        _path(record["path"])
        item = record["stored"]
        if (not isinstance(item, dict) or set(item) != {"path", "bytes", "sha256"}
                or not isinstance(item["path"], str) or not boundary._number(item["bytes"], _ENCRYPTED_LIMIT)
                or not boundary._valid_digest(item["sha256"])):
            boundary._fail("invalid selective export stored file descriptor")
        if record["sensitivity"] == "ordinary":
            if item != {key: record[key] for key in ("path", "bytes", "sha256")}:
                boundary._fail("ordinary export file must retain its path and bytes")
        else:
            sensitive += 1
            if not _OBJECT.fullmatch(item["path"]) or item["bytes"] == 0:
                boundary._fail("invalid protected export file")
        stored_paths.append(item["path"])
        total += record["bytes"]
    if total > boundary.MAX_TOTAL_BYTES or bool(sensitive) != descriptor["encrypted"]:
        boundary._fail("selective export size or index protection is invalid")
    boundary._paths_do_not_collide(record["path"] for record in index["files"])
    boundary._paths_do_not_collide(stored_paths)
    paths = [record["path"] for record in index["files"]]
    if paths != sorted(paths):
        boundary._fail("selective export inventory must use sorted logical paths")
    return index


def _contents(root, record, cipher):
    item = record["stored"]
    data = _read_path(root, item["path"], _ENCRYPTED_LIMIT)
    if boundary._details(data) != {key: item[key] for key in ("bytes", "sha256")}:
        boundary._fail("selective export stored file checksum does not match")
    if record["sensitivity"] == "sensitive":
        data = boundary._crypt(cipher, "decrypt", data, MAX_FILE_BYTES + len(_FRAME))
        if not data.startswith(_FRAME):
            boundary._fail("invalid protected export file content")
        data = data[len(_FRAME):]
    if boundary._details(data) != {key: record[key] for key in ("bytes", "sha256")}:
        boundary._fail("selective export file checksum does not match")
    return data


def _consume(export, cipher, destination=None, public_root=None):
    try:
        if destination is not None:
            destination = boundary._destination(destination, cipher, public_root, restore=True, bundle=export)
        with _root(export) as root:
            manifest = _manifest(root)
            index = _index(root, manifest, cipher)
            expected = {r["stored"]["path"] for r in index["files"] if r["sensitivity"] == "sensitive"} | {manifest["inventory"]["path"], MANIFEST_PATH}
            system = os.open(METADATA_DIR, boundary._DIR_FLAGS, dir_fd=root)
            try:
                protected = os.open("export", boundary._DIR_FLAGS, dir_fd=system)
                try:
                    if {EXPORT_DIR + "/" + name for name in boundary._names(protected, boundary.MAX_FILES + 2)} != expected:
                        boundary._fail("selective export has missing or unexpected transport files")
                finally:
                    os.close(protected)
            finally:
                os.close(system)
            if destination is None:
                for record in index["files"]:
                    _contents(root, record, cipher)
            else:
                with boundary._new_tree(destination) as output:
                    for record in index["files"]:
                        data = _contents(root, record, cipher)
                        with boundary._restore_file(output, record["path"], record["executable"]) as stream:
                            stream.write(data)
        return _summary(index)
    except ExportError:
        raise
    except (OSError, ValueError, TypeError, UnicodeError, RecursionError):
        boundary._fail("selective export verification or restoration failed")


def verify_export(export, cipher=None):
    """Verify every selected file; plaintext checksums are not authentication."""
    return _consume(export, cipher)


def import_files(export, destination, cipher=None, public_root=None):
    """Verify and restore exact bytes into a new private directory outside Git."""
    return _consume(export, cipher, destination, public_root)
