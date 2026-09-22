"""Ciphertext-only, independently verifiable archive snapshots (Linux).

Manifests expose public recipients, receipt times, opaque filenames, sizes and
checksums, never local configuration or identities. Checksums detect damage;
only an explicit decryption check authenticates the age records. Neither check
proves that the source capture was complete or that no historical backup was
deleted. A same-device snapshot is a restore rehearsal, not disaster recovery.
"""

from contextlib import contextmanager
import ctypes
from datetime import datetime, timezone
import hashlib
import json
import os
import re
import shutil
import stat
import uuid

from .memory_io import _constant, _object, _parent, _private, safe_path
from .memory_store import EventStore, StoreError, _EVENT, _MAX_BYTES, _outside_git


_FORMAT = "personal-context-archive-backup"
_FIELDS = {"format", "version", "created_at", "recipient", "retention_days",
           "events", "ciphertext_bytes", "files"}
MAX_EVENTS = 10000
MAX_CIPHERTEXT_BYTES = 256 * 1024 * 1024


def _checked_path(value, exclusions=()):
    path = safe_path(value)
    _outside_git(path)
    for excluded in exclusions:
        root = safe_path(excluded)
        if path.is_relative_to(root) or root.is_relative_to(path):
            raise StoreError("backup paths must be separate from active archives and identity directories")
    return path


def _recipient(cipher):
    recipient = getattr(cipher, "recipient", None)
    if not isinstance(recipient, str) or not re.fullmatch(r"age1[a-z0-9]{20,120}", recipient):
        raise StoreError("backup requires an age public recipient")
    return recipient


def _permissions(info, *, directory=False, transport=False):
    if not transport:
        _private(info, directory=directory)
        return
    kind = stat.S_ISDIR(info.st_mode) if directory else stat.S_ISREG(info.st_mode)
    modes = (0o700, 0o755) if directory else (0o600, 0o644)
    if (not kind or info.st_uid != os.getuid() or stat.S_IMODE(info.st_mode) not in modes
            or (not directory and info.st_nlink != 1)):
        raise StoreError("Git transport requires owner-owned ordinary files without shared write access or hard links")


def _read(fd, name, *, transport=False, expected_bytes=None):
    child = os.open(name, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK, dir_fd=fd)
    try:
        info = os.fstat(child)
        _permissions(info, transport=transport)
        if not 0 < info.st_size <= _MAX_BYTES:
            raise StoreError("backup contains an invalid file size")
        if expected_bytes is not None and info.st_size != expected_bytes:
            raise StoreError("backup file size does not match manifest")
        with os.fdopen(child, "rb") as stream:
            child = None
            # A concurrent grow must not expand this allocation beyond the
            # already bounded manifest size (plus one byte to detect changes).
            data = stream.read(info.st_size + 1)
        if len(data) != info.st_size:
            raise StoreError("backup file changed during read")
        return data
    finally:
        if child is not None:
            os.close(child)


def _write(fd, name, data):
    child = os.open(name, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW,
                    0o600, dir_fd=fd)
    with os.fdopen(child, "wb") as stream:
        _private(os.fstat(stream.fileno()))
        stream.write(data)
        stream.flush()
        os.fsync(stream.fileno())
    if _read(fd, name, expected_bytes=len(data)) != data:
        raise StoreError("backup copy verification failed")


def _publish(parent_fd, temporary, name):
    # os.rename can replace an existing empty directory. Fail closed unless
    # the host supports atomic publication that cannot overwrite any target.
    operation = getattr(ctypes.CDLL(None, use_errno=True), "renameat2", None)
    if operation is None:
        raise StoreError("atomic backup publication requires Linux renameat2")
    operation.argtypes = [ctypes.c_int, ctypes.c_char_p, ctypes.c_int,
                          ctypes.c_char_p, ctypes.c_uint]
    operation.restype = ctypes.c_int
    if operation(parent_fd, os.fsencode(temporary), parent_fd, os.fsencode(name), 1):
        raise StoreError("backup destination exists or atomic publication is unavailable")
    os.fsync(parent_fd)


@contextmanager
def _new_tree(destination):
    with _parent(destination, create=True, private=True) as (parent_fd, name):
        try:
            os.stat(name, dir_fd=parent_fd, follow_symlinks=False)
        except FileNotFoundError:
            pass
        else:
            raise StoreError("backup and restore require a new destination")
        temporary = ".backup-pending-" + uuid.uuid4().hex
        os.mkdir(temporary, 0o700, dir_fd=parent_fd)
        fd = os.open(temporary, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW,
                     dir_fd=parent_fd)
        try:
            _private(os.fstat(fd), directory=True)
            yield fd
            os.fsync(fd)
            _publish(parent_fd, temporary, name)
        finally:
            os.close(fd)
            # Descriptor-relative rmtree does not follow a swapped symlink.
            try:
                shutil.rmtree(temporary, dir_fd=parent_fd)
            except FileNotFoundError:
                pass


def _details(data):
    return {"bytes": len(data), "sha256": hashlib.sha256(data).hexdigest()}


def _summary(manifest, authenticated, manifest_sha256):
    return {"events": manifest["events"], "ciphertext_bytes": manifest["ciphertext_bytes"],
            "created_at": manifest["created_at"], "recipient": manifest["recipient"],
            "retention_days": manifest["retention_days"],
            "authenticated": authenticated and manifest["events"] > 0,
            "decrypted_events": manifest["events"] if authenticated else 0,
            "manifest_sha256": manifest_sha256}


def create_backup(store, destination, recovery_metadata=None):
    """Copy a consistent locked archive to a NEW atomic snapshot directory.

    recovery_metadata accepts recipient/retention_days assertions and optional
    excluded_roots for additional path separation; none of those paths are
    written into the snapshot. Pending source records fail the backup visibly.
    The private key is never needed, copied, or read by this operation.
    The prototype accepts at most 10,000 events / 256 MiB of ciphertext.
    """
    metadata = {} if recovery_metadata is None else recovery_metadata
    if not isinstance(metadata, dict) or set(metadata) - {"recipient", "retention_days", "excluded_roots"}:
        raise StoreError("unsupported backup recovery metadata")
    recipient = _recipient(store.cipher)
    if (metadata.get("recipient", recipient) != recipient
            or metadata.get("retention_days", store.retention_days) != store.retention_days):
        raise StoreError("backup recovery metadata must match the active archive")
    roots = metadata.get("excluded_roots", [])
    if not isinstance(roots, (list, tuple)):
        raise StoreError("backup exclusions require a list of directory paths")
    exclusions = [store.root, *roots]
    identity = getattr(store.cipher, "identity", None)
    if identity is not None:
        exclusions.append(safe_path(identity).parent)
    destination = _checked_path(destination, exclusions)
    try:
        with store._locked() as source_fd:
            names = [name for name in os.listdir(source_fd) if _EVENT.fullmatch(name)]
            if (len(names) > MAX_EVENTS or sum(os.stat(name, dir_fd=source_fd, follow_symlinks=False).st_size
                                             for name in names) > MAX_CIPHERTEXT_BYTES):
                raise StoreError("archive exceeds the bounded backup capacity")
            records, pending = store._inventory(source_fd)
            if pending:
                raise StoreError("archive has pending ciphertext files; reconcile before backup")
            if len(records) > MAX_EVENTS or sum(len(data) for _, _, _, data in records) > MAX_CIPHERTEXT_BYTES:
                raise StoreError("archive exceeds the bounded backup capacity")
            files = {".recipient": store._read(source_fd, ".recipient")}
            files.update((name, data) for name, _, _, data in records)
            manifest = {"format": _FORMAT, "version": 1,
                        "created_at": datetime.now(timezone.utc).isoformat(),
                        "recipient": recipient, "retention_days": store.retention_days,
                        "events": len(records),
                        "ciphertext_bytes": sum(len(data) for _, _, _, data in records),
                        "files": {name: _details(data) for name, data in files.items()}}
            manifest_bytes = (json.dumps(manifest, sort_keys=True, indent=2) + "\n").encode()
            with _new_tree(destination) as root_fd:
                os.mkdir("archive", 0o700, dir_fd=root_fd)
                archive_fd = os.open("archive", os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW, dir_fd=root_fd)
                try:
                    for name, data in files.items():
                        _write(archive_fd, name, data)
                    os.fsync(archive_fd)
                finally:
                    os.close(archive_fd)
                _write(root_fd, "manifest.json", manifest_bytes)
        return {"snapshot": str(destination), **_summary(manifest, False, hashlib.sha256(manifest_bytes).hexdigest())}
    except OSError:
        raise StoreError("backup filesystem operation failed") from None


def _manifest(data):
    try:
        value = json.loads(data, object_pairs_hook=_object, parse_constant=_constant)
        if not isinstance(value, dict) or set(value) != _FIELDS:
            raise ValueError()
        if value["format"] != _FORMAT or type(value["version"]) is not int or value["version"] != 1:
            raise ValueError()
        if not isinstance(value["created_at"], str) or datetime.fromisoformat(value["created_at"]).utcoffset().total_seconds() != 0:
            raise ValueError()
        if not isinstance(value["recipient"], str) or not re.fullmatch(r"age1[a-z0-9]{20,120}", value["recipient"]):
            raise ValueError()
        retention = value["retention_days"]
        if retention is not None and (type(retention) is not int or not 1 <= retention <= 3650):
            raise ValueError()
        if any(type(value[key]) is not int or value[key] < 0 for key in ("events", "ciphertext_bytes")):
            raise ValueError()
        files = value["files"]
        if not isinstance(files, dict) or ".recipient" not in files or len(files) != value["events"] + 1:
            raise ValueError()
        for name, details in files.items():
            if name != ".recipient" and not _EVENT.fullmatch(name):
                raise ValueError()
            if (not isinstance(details, dict) or set(details) != {"bytes", "sha256"}
                    or type(details["bytes"]) is not int or not 0 < details["bytes"] <= _MAX_BYTES
                    or not isinstance(details["sha256"], str) or not re.fullmatch(r"[a-f0-9]{64}", details["sha256"])):
                raise ValueError()
        if (value["events"] > MAX_EVENTS or value["ciphertext_bytes"] > MAX_CIPHERTEXT_BYTES
                or sum(details["bytes"] for name, details in files.items() if name != ".recipient") != value["ciphertext_bytes"]):
            raise ValueError()
        return value
    except (ValueError, TypeError, AttributeError, OverflowError):
        raise StoreError("invalid backup manifest") from None


def _load(snapshot, cipher, expected_manifest_sha256=None, *, transport=False):
    """Read exact bytes without locks. transport is ONLY for backup_git's gate.

    Transport accepts Git's normal read permissions for ciphertext, with the
    same owner/no-links/no-shared-writes policy. Public local APIs never opt in.
    """
    snapshot = safe_path(snapshot) if transport else _checked_path(snapshot)
    if expected_manifest_sha256 is not None and (not isinstance(expected_manifest_sha256, str)
                                                or not re.fullmatch(r"[a-f0-9]{64}", expected_manifest_sha256)):
        raise StoreError("expected manifest digest must be a lowercase SHA-256 value")
    try:
        with _parent(snapshot, private=not transport) as (parent_fd, name):
            _permissions(os.fstat(parent_fd), directory=True, transport=transport)
            root_fd = os.open(name, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW, dir_fd=parent_fd)
            try:
                _permissions(os.fstat(root_fd), directory=True, transport=transport)
                if set(os.listdir(root_fd)) != {"manifest.json", "archive"}:
                    raise StoreError("backup contains missing or unexpected top-level entries")
                manifest_bytes = _read(root_fd, "manifest.json", transport=transport)
                digest = hashlib.sha256(manifest_bytes).hexdigest()
                if expected_manifest_sha256 is not None and digest != expected_manifest_sha256:
                    raise StoreError("backup manifest does not match expected digest")
                manifest = _manifest(manifest_bytes)
                archive_fd = os.open("archive", os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW, dir_fd=root_fd)
                try:
                    _permissions(os.fstat(archive_fd), directory=True, transport=transport)
                    if set(os.listdir(archive_fd)) != set(manifest["files"]):
                        raise StoreError("backup contains missing or unexpected archive entries")
                    files = {name: _read(archive_fd, name, transport=transport, expected_bytes=details["bytes"])
                             for name, details in manifest["files"].items()}
                finally:
                    os.close(archive_fd)
            finally:
                os.close(root_fd)
        expected_binding = (hashlib.sha256(manifest["recipient"].encode()).hexdigest() + "\n").encode()
        if files[".recipient"] != expected_binding:
            raise StoreError("backup recipient binding does not match manifest")
        if cipher is not None and _recipient(cipher) != manifest["recipient"]:
            raise StoreError("backup recipient does not match recovery configuration")
        ids = set()
        for name, data in files.items():
            if _details(data) != manifest["files"][name]:
                raise StoreError("backup checksum or size mismatch")
            if name == ".recipient":
                continue
            received, identifier, checksum = _EVENT.fullmatch(name).groups()
            if identifier in ids or hashlib.sha256(data).hexdigest() != checksum:
                raise StoreError("backup receipt checksum or identity mismatch")
            ids.add(identifier)
            if cipher is not None:
                try:
                    envelope = json.loads(cipher.decrypt(data), object_pairs_hook=_object, parse_constant=_constant)
                    event = envelope["event"]
                    if (type(envelope["version"]) is not int or envelope["version"] != 1
                            or type(envelope["received_at_ns"]) is not int or envelope["received_at_ns"] != int(received)
                            or not isinstance(event, dict) or not isinstance(event.get("event_id"), str)
                            or hashlib.sha256(event["event_id"].encode()).hexdigest() != identifier):
                        raise ValueError()
                except (ValueError, KeyError, TypeError, UnicodeError):
                    raise StoreError("backup encrypted event could not be authenticated or decoded") from None
        if sum(len(data) for name, data in files.items() if name != ".recipient") != manifest["ciphertext_bytes"]:
            raise StoreError("backup ciphertext total does not match manifest")
        return manifest, files, digest, manifest_bytes
    except OSError:
        raise StoreError("backup files are unsafe or unavailable") from None


def verify_backup(snapshot, cipher=None, *, expected_manifest_sha256=None):
    """Check every ciphertext; optionally authenticate/decode all records in RAM."""
    manifest, _, digest, _ = _load(snapshot, cipher, expected_manifest_sha256)
    return {"snapshot": str(safe_path(snapshot)), **_summary(manifest, cipher is not None, digest)}


def restore_backup(snapshot, destination, cipher, *, expected_manifest_sha256=None):
    """Authenticate all records, then install ciphertext into a NEW archive.

    Does not change capture configuration or retention, nor read/write a key.
    An EventStore can subsequently open the result using the returned retention.
    """
    if cipher is None:
        raise StoreError("restore requires an explicit decryption cipher")
    exclusions = [snapshot]
    identity = getattr(cipher, "identity", None)
    if identity is not None:
        exclusions.append(safe_path(identity).parent)
    destination = _checked_path(destination, exclusions)
    manifest, files, digest, _ = _load(snapshot, cipher, expected_manifest_sha256)
    try:
        with _new_tree(destination) as root_fd:
            for name, data in files.items():
                _write(root_fd, name, data)
        return {"destination": str(destination), **_summary(manifest, True, digest)}
    except OSError:
        raise StoreError("restore filesystem operation failed") from None
