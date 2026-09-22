"""Bounded portable file snapshots for a private Git transport (Linux).

The encrypted index holds logical paths, sensitivity and recovery metadata.
Only explicitly ordinary file bodies remain plaintext in opaque objects. This
is a file transport, not an installer: restoration publishes a new private tree
outside Git, never writes into a live home and never executes restored content.
The caller owns source selection and sensitivity decisions. No global snapshot
consistency is claimed for a collection of changing application files.
"""

from contextlib import contextmanager
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import re
import shutil
import stat
import uuid

from .backup import _publish
from .memory_io import _constant, _object, safe_path
from .memory_store import StoreError, _outside_git


CHUNK_BYTES = 4 * 1024 * 1024
MAX_INDEX_BYTES = 16 * 1024 * 1024
MAX_METADATA_BYTES = 256 * 1024
MAX_FILES = 100000
MAX_OBJECTS = 100000
MAX_TOTAL_BYTES = 32 * 1024 * 1024 * 1024
MAX_OBJECT_BYTES = CHUNK_BYTES + 65536
_FORMAT = "personal-context-machine-bundle"
_INDEX_FORMAT = "personal-context-machine-index"
_OBJECT_NAME = re.compile(r"[a-f0-9]{32}\.bin\Z")
_DIGEST = re.compile(r"[a-f0-9]{64}\Z")
_GROUP = re.compile(r"[a-z][a-z0-9_-]{0,63}\Z")
_RECIPIENT = re.compile(r"age1[a-z0-9]{20,120}\Z")
_DIR_FLAGS = os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW
_READ_FLAGS = os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK


class BundleError(StoreError):
    """Content-free operational failure; no source paths or payload excerpts."""


def _fail(message="invalid or unsafe migration bundle"):
    raise BundleError(message)


def _json_bytes(value, maximum):
    try:
        encoded = (json.dumps(value, ensure_ascii=False, allow_nan=False,
                              sort_keys=True, separators=(",", ":")) + "\n").encode("utf-8")
    except (ValueError, TypeError, UnicodeError, RecursionError):
        _fail("migration metadata is not bounded JSON")
    if len(encoded) > maximum:
        _fail("migration metadata exceeds its size limit")
    return encoded


def _json(data):
    try:
        return json.loads(data, object_pairs_hook=_object, parse_constant=_constant)
    except (ValueError, TypeError, UnicodeError, RecursionError):
        _fail("migration metadata is not valid strict JSON")


def _recipient(cipher):
    value = getattr(cipher, "recipient", None)
    if not isinstance(value, str) or not _RECIPIENT.fullmatch(value):
        _fail("migration requires an age public recipient")
    return value


def _digest(data):
    return hashlib.sha256(data).hexdigest()


def _details(data):
    return {"bytes": len(data), "sha256": _digest(data)}


def _number(value, maximum, minimum=0):
    return type(value) is int and minimum <= value <= maximum


def _valid_digest(value):
    return isinstance(value, str) and _DIGEST.fullmatch(value) is not None


def _logical_path(value):
    if (not isinstance(value, str) or not value or len(value.encode("utf-8")) > 4096
            or "\\" in value or any(ord(char) < 32 or ord(char) == 127 for char in value)):
        _fail("invalid logical migration path")
    parts = value.split("/")
    if (value.startswith("/") or len(parts) > 64
            or any(part in ("", ".", "..", ".git") or len(part.encode("utf-8")) > 255 for part in parts)):
        _fail("invalid logical migration path")
    if str(PurePosixPath(value)) != value:
        _fail("invalid logical migration path")
    return value


def _paths_do_not_collide(paths):
    occupied = set()
    parents = set()
    for value in paths:
        value = _logical_path(value)
        ancestors = {str(parent) for parent in PurePosixPath(value).parents if str(parent) != "."}
        if value in occupied or value in parents or occupied.intersection(ancestors):
            _fail("migration paths duplicate or overlap")
        occupied.add(value)
        parents.update(ancestors)


def _permissions(info, directory=False):
    expected_kind = stat.S_ISDIR(info.st_mode) if directory else stat.S_ISREG(info.st_mode)
    if (not expected_kind or info.st_uid != os.getuid() or info.st_mode & 0o022
            or (not directory and info.st_nlink != 1)):
        _fail("migration files require safe ownership, permissions and no hard links")


@contextmanager
def _parent(path, *, create=False):
    """Pin each ancestor, reject writable nonsticky ancestors and all links."""
    path = _safe_path(path)
    if path == Path(path.anchor):
        _fail("migration requires a dedicated file or directory")
    fd = os.open(path.anchor, _DIR_FLAGS)
    try:
        for component in path.parts[1:-1]:
            info = os.fstat(fd)
            # Shared sticky roots such as /tmp are safe for owned child names;
            # the final parent is checked separately without this exception.
            if info.st_mode & 0o022 and not info.st_mode & stat.S_ISVTX:
                _fail("migration path has a writable ancestor")
            if create:
                try:
                    os.mkdir(component, 0o700, dir_fd=fd)
                except FileExistsError:
                    pass
            child = os.open(component, _DIR_FLAGS, dir_fd=fd)
            os.close(fd)
            fd = child
        if os.fstat(fd).st_mode & 0o022:
            _fail("migration path has an unsafe writable parent")
        yield fd, path.name
    finally:
        os.close(fd)


def _signature(info):
    return (info.st_dev, info.st_ino, info.st_size, info.st_mtime_ns, info.st_ctime_ns,
            info.st_mode, info.st_uid, info.st_nlink)


def _safe_path(value):
    try:
        return safe_path(value)
    except (ValueError, TypeError, OSError, RuntimeError):
        _fail("migration path is unsafe or unavailable")


def _separate(first, second):
    return not (first.is_relative_to(second) or second.is_relative_to(first))


def _destination(value, cipher, public_root, *, restore=False, bundle=None):
    path = _safe_path(value)
    if path == Path(path.anchor):
        _fail("migration requires a new dedicated destination")
    if public_root is not None and not _separate(path, _safe_path(public_root)):
        _fail("migration destination must be separate from public code")
    identity = getattr(cipher, "identity", None)
    if identity is not None and _safe_path(identity).is_relative_to(path):
        _fail("migration destination must not contain the private identity")
    if bundle is not None and not _separate(path, _safe_path(bundle)):
        _fail("migration source and destination must be separate")
    if restore:
        try:
            _outside_git(path)
        except StoreError:
            _fail("restoration requires a new private directory outside Git")
    return path


@contextmanager
def _new_tree(destination):
    # The parent can be a normal private Git checkout (0755); the unpublished
    # tree and all plaintext restoration directories are always mode 0700.
    with _parent(destination, create=True) as (parent_fd, name):
        _permissions(os.fstat(parent_fd), directory=True)
        try:
            os.stat(name, dir_fd=parent_fd, follow_symlinks=False)
        except FileNotFoundError:
            pass
        else:
            _fail("migration requires a destination that does not exist")
        temporary = ".migration-pending-" + uuid.uuid4().hex
        os.mkdir(temporary, 0o700, dir_fd=parent_fd)
        fd = os.open(temporary, _DIR_FLAGS, dir_fd=parent_fd)
        try:
            yield fd
            os.fsync(fd)
            try:
                _publish(parent_fd, temporary, name)
            except StoreError:
                _fail("migration destination exists or atomic publication is unavailable")
        finally:
            os.close(fd)
            try:
                shutil.rmtree(temporary, dir_fd=parent_fd)
            except FileNotFoundError:
                pass


def _write(directory_fd, name, data):
    fd = os.open(name, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW,
                 0o600, dir_fd=directory_fd)
    with os.fdopen(fd, "wb") as stream:
        stream.write(data)
        stream.flush()
        os.fsync(stream.fileno())


def _read(directory_fd, name, maximum, expected=None):
    fd = os.open(name, _READ_FLAGS, dir_fd=directory_fd)
    with os.fdopen(fd, "rb") as stream:
        before = os.fstat(stream.fileno())
        _permissions(before)
        if not _number(before.st_size, maximum) or (expected is not None and before.st_size != expected):
            _fail("migration object has an invalid size")
        data = stream.read(before.st_size + 1)
        after = os.fstat(stream.fileno())
        current = os.stat(name, dir_fd=directory_fd, follow_symlinks=False)
        if (len(data) != before.st_size or _signature(before) != _signature(after)
                or _signature(before) != _signature(current)):
            _fail("migration object changed during read")
        return data


def _names(fd, maximum):
    names = set()
    with os.scandir(fd) as items:
        for item in items:
            names.add(item.name)
            if len(names) > maximum:
                _fail("migration object count exceeds its limit")
    return names


def _crypt(cipher, operation, data, maximum):
    try:
        result = getattr(cipher, operation)(data)
    except Exception:
        _fail("migration encryption or decryption failed")
    if not isinstance(result, bytes) or not result or len(result) > maximum:
        _fail("migration cipher returned an invalid output size")
    return result


def _entries(entries, destination, cipher):
    if not isinstance(entries, (list, tuple)) or not 1 <= len(entries) <= MAX_FILES:
        _fail("migration requires a bounded nonempty list of files")
    result = []
    identity = getattr(cipher, "identity", None)
    identity = _safe_path(identity) if identity is not None else None
    for entry in entries:
        if not isinstance(entry, dict) or set(entry) != {"source", "path", "sensitivity", "group"}:
            _fail("invalid migration entry schema")
        source = _safe_path(entry["source"])
        if not Path(entry["source"]).expanduser().is_absolute():
            _fail("migration sources must use absolute paths")
        if source == identity or source.is_relative_to(destination):
            _fail("migration source overlaps the identity or destination")
        if (entry["sensitivity"] not in ("ordinary", "sensitive")
                or not isinstance(entry["group"], str) or not _GROUP.fullmatch(entry["group"])):
            _fail("migration requires explicit sensitivity and a valid group")
        result.append({**entry, "source": source, "path": _logical_path(entry["path"])})
    _paths_do_not_collide(entry["path"] for entry in result)
    return result


def _summary(index, manifest_bytes, *, authenticated):
    return {"files": len(index["files"]),
            "ordinary_files": sum(item["sensitivity"] == "ordinary" for item in index["files"]),
            "sensitive_files": sum(item["sensitivity"] == "sensitive" for item in index["files"]),
            "objects": sum(len(item["chunks"]) for item in index["files"]),
            "plaintext_bytes": sum(item["bytes"] for item in index["files"]),
            "authenticated": authenticated, "manifest_sha256": _digest(manifest_bytes)}


def create_bundle(entries, destination, cipher, metadata=None, public_root=None):
    """Publish a new mixed plaintext/encrypted snapshot, without keys or Git IO.

    Entries are exactly {source: absolute path, path: relative logical path,
    sensitivity: 'ordinary'|'sensitive', group: simple identifier}. Metadata is
    a bounded JSON object kept inside the encrypted index. Existing files and
    destinations are never replaced. Sources must be stable regular files.
    """
    try:
        _recipient(cipher)
        destination = _destination(destination, cipher, public_root)
        entries = _entries(entries, destination, cipher)
        metadata = {} if metadata is None else metadata
        if not isinstance(metadata, dict):
            _fail("migration metadata must be an object")
        _json_bytes(metadata, MAX_METADATA_BYTES)
        index = {"format": _INDEX_FORMAT, "version": 1,
                 "created_at": datetime.now(timezone.utc).isoformat(),
                 "metadata": metadata, "files": []}
        total_bytes = object_count = 0
        with _new_tree(destination) as root_fd:
            os.mkdir("objects", 0o700, dir_fd=root_fd)
            objects_fd = os.open("objects", _DIR_FLAGS, dir_fd=root_fd)
            try:
                for entry in entries:
                    with _parent(entry["source"]) as (parent_fd, name):
                        fd = os.open(name, _READ_FLAGS, dir_fd=parent_fd)
                        with os.fdopen(fd, "rb") as stream:
                            before = os.fstat(stream.fileno())
                            _permissions(before)
                            total_bytes += before.st_size
                            if total_bytes > MAX_TOTAL_BYTES:
                                _fail("migration exceeds total byte limit")
                            record = {key: entry[key] for key in ("path", "group", "sensitivity")}
                            record.update(bytes=before.st_size, executable=bool(before.st_mode & 0o111), chunks=[])
                            digest = hashlib.sha256()
                            remaining = before.st_size
                            while remaining:
                                data = stream.read(min(CHUNK_BYTES, remaining))
                                if not data:
                                    _fail("migration source changed during read")
                                digest.update(data)
                                remaining -= len(data)
                                object_count += 1
                                if object_count > MAX_OBJECTS:
                                    _fail("migration exceeds object count limit")
                                payload = (_crypt(cipher, "encrypt", data, MAX_OBJECT_BYTES)
                                           if entry["sensitivity"] == "sensitive" else data)
                                object_name = uuid.uuid4().hex + ".bin"
                                _write(objects_fd, object_name, payload)
                                record["chunks"].append({"name": object_name, "plain_bytes": len(data),
                                                          **_details(payload)})
                            after = os.fstat(stream.fileno())
                            current = os.stat(name, dir_fd=parent_fd, follow_symlinks=False)
                            if (stream.read(1) or _signature(before) != _signature(after)
                                    or _signature(before) != _signature(current)):
                                _fail("migration source changed during read")
                            record["sha256"] = digest.hexdigest()
                            index["files"].append(record)
                os.fsync(objects_fd)
            finally:
                os.close(objects_fd)
            index_bytes = _json_bytes(index, MAX_INDEX_BYTES)
            encrypted_index = _crypt(cipher, "encrypt", index_bytes, MAX_INDEX_BYTES + 65536)
            manifest = {"format": _FORMAT, "version": 1, "recipient": _recipient(cipher),
                        "index": _details(encrypted_index)}
            manifest_bytes = _json_bytes(manifest, 4096)
            _write(root_fd, "index.age", encrypted_index)
            _write(root_fd, "manifest.json", manifest_bytes)
        return _summary(index, manifest_bytes, authenticated=False)
    except BundleError:
        raise
    except (OSError, ValueError, TypeError, UnicodeError, RecursionError):
        _fail("migration source or destination is unsafe, changed or unavailable")


def _validate_manifest(data):
    value = _json(data)
    if (not isinstance(value, dict) or set(value) != {"format", "version", "recipient", "index"}
            or value["format"] != _FORMAT or type(value["version"]) is not int or value["version"] != 1):
        _fail("invalid migration manifest")
    if not isinstance(value["recipient"], str) or not _RECIPIENT.fullmatch(value["recipient"]):
        _fail("invalid migration public recipient")
    details = value["index"]
    if (not isinstance(details, dict) or set(details) != {"bytes", "sha256"}
            or not _number(details["bytes"], MAX_INDEX_BYTES + 65536, 1)
            or not _valid_digest(details["sha256"])):
        _fail("invalid migration index descriptor")
    return value


def _validate_index(data):
    if len(data) > MAX_INDEX_BYTES:
        _fail("migration index exceeds its size limit")
    value = _json(data)
    if (not isinstance(value, dict) or set(value) != {"format", "version", "created_at", "metadata", "files"}
            or value["format"] != _INDEX_FORMAT or type(value["version"]) is not int or value["version"] != 1
            or not isinstance(value["metadata"], dict)):
        _fail("invalid migration index")
    try:
        if (not isinstance(value["created_at"], str)
                or datetime.fromisoformat(value["created_at"]).utcoffset().total_seconds() != 0):
            _fail("invalid migration timestamp")
    except (ValueError, TypeError, AttributeError, OverflowError):
        _fail("invalid migration timestamp")
    _json_bytes(value["metadata"], MAX_METADATA_BYTES)
    files = value["files"]
    if not isinstance(files, list) or not 1 <= len(files) <= MAX_FILES:
        _fail("invalid migration file count")
    objects = set()
    total = 0
    for record in files:
        if (not isinstance(record, dict) or set(record) != {"path", "group", "sensitivity", "bytes", "sha256", "executable", "chunks"}
                or not isinstance(record["group"], str) or not _GROUP.fullmatch(record["group"])
                or record["sensitivity"] not in ("ordinary", "sensitive")
                or not _number(record["bytes"], MAX_TOTAL_BYTES)
                or not _valid_digest(record["sha256"]) or type(record["executable"]) is not bool
                or not isinstance(record["chunks"], list)):
            _fail("invalid migration file descriptor")
        _logical_path(record["path"])
        total += record["bytes"]
        if total > MAX_TOTAL_BYTES:
            _fail("migration exceeds total byte limit")
        plain_bytes = 0
        for chunk in record["chunks"]:
            if (not isinstance(chunk, dict) or set(chunk) != {"name", "bytes", "sha256", "plain_bytes"}
                    or not isinstance(chunk["name"], str) or not _OBJECT_NAME.fullmatch(chunk["name"])
                    or not _number(chunk["bytes"], MAX_OBJECT_BYTES, 1)
                    or not _number(chunk["plain_bytes"], CHUNK_BYTES, 1)
                    or not _valid_digest(chunk["sha256"]) or chunk["name"] in objects
                    or (record["sensitivity"] == "ordinary" and chunk["bytes"] != chunk["plain_bytes"])):
                _fail("invalid migration chunk descriptor")
            objects.add(chunk["name"])
            plain_bytes += chunk["plain_bytes"]
            if len(objects) > MAX_OBJECTS or plain_bytes > record["bytes"]:
                _fail("migration chunk count or total is invalid")
        if plain_bytes != record["bytes"]:
            _fail("migration chunk sizes do not match file size")
    _paths_do_not_collide(record["path"] for record in files)
    return value, objects


@contextmanager
def _load(bundle, cipher):
    bundle = _safe_path(bundle)
    with _parent(bundle) as (parent_fd, name):
        root_fd = os.open(name, _DIR_FLAGS, dir_fd=parent_fd)
        try:
            _permissions(os.fstat(root_fd), directory=True)
            if _names(root_fd, 3) != {"manifest.json", "index.age", "objects"}:
                _fail("migration bundle has missing or unexpected entries")
            manifest_bytes = _read(root_fd, "manifest.json", 4096)
            manifest = _validate_manifest(manifest_bytes)
            if manifest["recipient"] != _recipient(cipher):
                _fail("migration public recipient does not match recovery configuration")
            encrypted_index = _read(root_fd, "index.age", MAX_INDEX_BYTES + 65536, manifest["index"]["bytes"])
            if _details(encrypted_index) != manifest["index"]:
                _fail("migration index checksum does not match")
            index, names = _validate_index(_crypt(cipher, "decrypt", encrypted_index, MAX_INDEX_BYTES))
            objects_fd = os.open("objects", _DIR_FLAGS, dir_fd=root_fd)
            try:
                _permissions(os.fstat(objects_fd), directory=True)
                if _names(objects_fd, MAX_OBJECTS) != names:
                    _fail("migration bundle has missing or unexpected objects")
                yield index, objects_fd, manifest_bytes
            finally:
                os.close(objects_fd)
        finally:
            os.close(root_fd)


def inspect_manifest(bundle):
    """Return only validated public envelope metadata; this is not verification."""
    try:
        bundle = _safe_path(bundle)
        with _parent(bundle) as (parent_fd, name):
            root_fd = os.open(name, _DIR_FLAGS, dir_fd=parent_fd)
            try:
                _permissions(os.fstat(root_fd), directory=True)
                if _names(root_fd, 3) != {"manifest.json", "index.age", "objects"}:
                    _fail("migration bundle has missing or unexpected entries")
                return _validate_manifest(_read(root_fd, "manifest.json", 4096))
            finally:
                os.close(root_fd)
    except BundleError:
        raise
    except (OSError, ValueError, TypeError, UnicodeError, RecursionError):
        _fail("migration manifest is unsafe or unavailable")


def _file_chunks(record, objects_fd, cipher):
    digest = hashlib.sha256()
    count = 0
    for chunk in record["chunks"]:
        payload = _read(objects_fd, chunk["name"], MAX_OBJECT_BYTES, chunk["bytes"])
        if _details(payload) != {"bytes": chunk["bytes"], "sha256": chunk["sha256"]}:
            _fail("migration object checksum does not match")
        data = (_crypt(cipher, "decrypt", payload, CHUNK_BYTES)
                if record["sensitivity"] == "sensitive" else payload)
        if len(data) != chunk["plain_bytes"]:
            _fail("migration decrypted object size does not match")
        digest.update(data)
        count += len(data)
        yield data
    if count != record["bytes"] or digest.hexdigest() != record["sha256"]:
        _fail("migration file checksum or size does not match")


def verify_bundle(bundle, cipher):
    """Decrypt the bounded index and validate every object without writing files."""
    try:
        with _load(bundle, cipher) as (index, objects_fd, manifest_bytes):
            for record in index["files"]:
                for _ in _file_chunks(record, objects_fd, cipher):
                    pass
            return _summary(index, manifest_bytes, authenticated=True)
    except BundleError:
        raise
    except (OSError, ValueError, TypeError, UnicodeError, RecursionError):
        _fail("migration bundle is unsafe, changed or unavailable")


@contextmanager
def _restore_file(root_fd, path, executable):
    parts = path.split("/")
    parent_fd = os.dup(root_fd)
    try:
        for component in parts[:-1]:
            try:
                os.mkdir(component, 0o700, dir_fd=parent_fd)
            except FileExistsError:
                pass
            child = os.open(component, _DIR_FLAGS, dir_fd=parent_fd)
            os.close(parent_fd)
            parent_fd = child
        fd = os.open(parts[-1], os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW,
                     0o700 if executable else 0o600, dir_fd=parent_fd)
        with os.fdopen(fd, "wb") as stream:
            yield stream
            stream.flush()
            os.fsync(stream.fileno())
        os.fsync(parent_fd)
    finally:
        os.close(parent_fd)


def restore_bundle(bundle, destination, cipher, public_root=None):
    """Validate all objects in a private staging tree, then publish atomically.

    The destination must not exist and must be outside every Git repository.
    Any checksum, decryption or path failure removes unpublished plaintext.
    The resulting home/ and vault/ trees are a rehearsal, never a live install.
    """
    try:
        destination = _destination(destination, cipher, public_root, restore=True, bundle=bundle)
        with _load(bundle, cipher) as (index, objects_fd, manifest_bytes):
            with _new_tree(destination) as root_fd:
                for record in index["files"]:
                    with _restore_file(root_fd, record["path"], record["executable"]) as stream:
                        for data in _file_chunks(record, objects_fd, cipher):
                            stream.write(data)
            return _summary(index, manifest_bytes, authenticated=True)
    except BundleError:
        raise
    except (OSError, ValueError, TypeError, UnicodeError, RecursionError):
        _fail("migration restoration failed; no destination was published")
