"""Encrypted local conversation events, with recipient-only collection.

The external age executable provides encryption. This module never persists a
plaintext envelope or a private key. Filenames reveal receipt time, file count,
size and a hash of the event ID; callers must use opaque, session-derived IDs,
never email addresses or hashes of message text alone. A ciphertext checksum
detects accidental damage for writers without a decryption identity. It is not
an authentication mechanism: age authenticates ciphertext when it is decrypted.

Retention covers this archive only, not the host's transcripts or backups.
"""

from contextlib import contextmanager
import fcntl
import hashlib
import json
import os
from pathlib import Path
import re
import stat
import subprocess
import time
import uuid


class StoreError(ValueError):
    """Content-free error safe for a collector's operational status."""


_EVENT = re.compile(r"([0-9]{20})-([a-f0-9]{64})-([a-f0-9]{64})\.age\Z")
_PENDING = re.compile(r"\.pending-[a-f0-9]{32}\Z")
_MAX_BYTES = 32 * 1024 * 1024


def _path(value):
    result = Path(value).expanduser()
    if ".." in result.parts:
        raise StoreError("parent traversal is not permitted")
    return result.absolute()


def _outside_git(path):
    for candidate in (path, *path.parents):
        metadata = candidate / ".git"
        # Some sandboxes mount an empty read-only .git sentinel in /tmp. It
        # is not a repository. A worktree file or populated Git metadata is.
        if (metadata.is_file() or metadata.is_symlink()
                or any((metadata / marker).exists() for marker in ("HEAD", "config", "objects"))):
            raise StoreError("private storage and identities must be outside Git repositories")
        if (candidate / "HEAD").is_file() and (candidate / "objects").is_dir() and (candidate / "refs").is_dir():
            raise StoreError("private storage and identities must be outside Git repositories")


def _no_symlinks(path):
    for candidate in reversed((path, *path.parents)):
        if candidate.is_symlink():
            raise StoreError("symlink paths are not permitted")


def _private_stat(value, *, directory=False):
    correct_kind = stat.S_ISDIR(value.st_mode) if directory else stat.S_ISREG(value.st_mode)
    if not correct_kind or value.st_uid != os.getuid() or value.st_mode & 0o077:
        raise StoreError("private files require owner-only permissions and ownership")
    if not directory and value.st_nlink != 1:
        raise StoreError("hard-linked private files are not permitted")


def _open_directory(path, *, create=False):
    """Walk using directory descriptors so swapped ancestors cannot redirect us."""
    fd = os.open(path.anchor, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        for part in path.parts[1:]:
            if create:
                try:
                    os.mkdir(part, 0o700, dir_fd=fd)
                except FileExistsError:
                    pass
            child = os.open(part, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW, dir_fd=fd)
            os.close(fd)
            fd = child
        return fd
    except BaseException:
        os.close(fd)
        raise


class AgeCipher:
    """Invoke age with a public recipient; an explicit identity enables reads."""

    def __init__(self, binary="age", recipient=None, identity=None):
        if not isinstance(recipient, str) or not re.fullmatch(r"age1[a-z0-9]{20,120}", recipient):
            raise StoreError("an age X25519 public recipient is required")
        self.binary = os.fspath(binary)
        self.recipient = recipient
        self.identity = _path(identity) if identity is not None else None

    def _run(self, arguments, data, pass_fds=()):
        try:
            result = subprocess.run(
                [self.binary, *arguments], input=data, stdout=subprocess.PIPE,
                stderr=subprocess.DEVNULL, check=True, timeout=30,
                pass_fds=pass_fds,
            )
        except (OSError, subprocess.SubprocessError):
            raise StoreError("age operation failed; check installation and key configuration") from None
        if not result.stdout or len(result.stdout) > _MAX_BYTES:
            raise StoreError("age returned an invalid output size")
        return result.stdout

    def encrypt(self, data):
        if not isinstance(data, bytes) or not data or len(data) > _MAX_BYTES:
            raise StoreError("invalid encryption input size")
        result = self._run(["--encrypt", "--recipient", self.recipient], data)
        if not result.startswith(b"age-encryption.org/v1\n"):
            raise StoreError("age returned an invalid ciphertext header")
        return result

    def decrypt(self, data):
        if self.identity is None:
            raise StoreError("an explicit private identity is required to read events")
        _outside_git(self.identity)
        _no_symlinks(self.identity)
        parent_fd = fd = None
        try:
            parent_fd = _open_directory(self.identity.parent)
            fd = os.open(self.identity.name, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK, dir_fd=parent_fd)
            _private_stat(os.fstat(fd))
            return self._run(["--decrypt", "--identity", f"/dev/fd/{fd}"], data, (fd,))
        except OSError:
            raise StoreError("private identity is unavailable") from None
        finally:
            if fd is not None:
                os.close(fd)
            if parent_fd is not None:
                os.close(parent_fd)


class EventStore:
    """An opt-in local archive. Construction creates an empty protected root.

    No scheduler, hook, key generation, capture enrollment or automatic pruning
    is enabled here. Callers choose a bounded retention explicitly, or None to
    retain records until explicit deletion without automatic expiry.
    Append idempotency is scoped to retained records; replaying an event after
    retention removed it can create a new receipt.
    """

    def __init__(self, root, cipher, retention_days, project_root=None):
        if retention_days is not None and (type(retention_days) is not int or not 1 <= retention_days <= 3650):
            raise StoreError("retention_days must be null or an integer between 1 and 3650")
        self.root = _path(root)
        self.cipher = cipher
        self.retention_days = retention_days
        if project_root is not None and self.root.is_relative_to(_path(project_root).resolve()):
            raise StoreError("the event store must be outside the project")
        identity = getattr(cipher, "identity", None)
        if identity is not None and _path(identity).is_relative_to(self.root):
            raise StoreError("the private identity must be outside the event store")
        _outside_git(self.root)
        _no_symlinks(self.root)
        fd = None
        try:
            fd = _open_directory(self.root, create=True)
            _private_stat(os.fstat(fd), directory=True)
        except OSError:
            raise StoreError("unsafe or unavailable event store directory") from None
        finally:
            if fd is not None:
                os.close(fd)

    @contextmanager
    def _locked(self):
        root_fd = lock_fd = None
        try:
            _outside_git(self.root)
            _no_symlinks(self.root)
            root_fd = _open_directory(self.root)
            _private_stat(os.fstat(root_fd), directory=True)
            lock_fd = os.open(".lock", os.O_RDWR | os.O_CREAT | os.O_NOFOLLOW, 0o600, dir_fd=root_fd)
            _private_stat(os.fstat(lock_fd))
            fcntl.flock(lock_fd, fcntl.LOCK_EX)
            self._bind_recipient(root_fd)
            yield root_fd
        except OSError:
            raise StoreError("event store filesystem operation failed") from None
        finally:
            if lock_fd is not None:
                os.close(lock_fd)
            if root_fd is not None:
                os.close(root_fd)

    def _read(self, root_fd, name):
        fd = os.open(name, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK, dir_fd=root_fd)
        try:
            info = os.fstat(fd)
            _private_stat(info)
            if not 0 < info.st_size <= _MAX_BYTES:
                raise StoreError("event store contains an invalid file size")
            chunks = []
            remaining = _MAX_BYTES + 1
            while remaining:
                chunk = os.read(fd, min(65536, remaining))
                if not chunk:
                    break
                chunks.append(chunk)
                remaining -= len(chunk)
            result = b"".join(chunks)
            if len(result) != info.st_size:
                raise StoreError("event store file changed during read")
            return result
        finally:
            os.close(fd)

    def _inventory(self, root_fd):
        records = []
        pending = 0
        ids = set()
        for name in sorted(os.listdir(root_fd)):
            if name in (".lock", ".recipient"):
                continue
            if _PENDING.fullmatch(name):
                # A crash may leave a ciphertext-only temporary. Surface it;
                # never acknowledge it as a successful capture or delete it.
                self._read(root_fd, name)
                pending += 1
                continue
            match = _EVENT.fullmatch(name)
            if not match:
                raise StoreError("event store contains an unrecognized file")
            receipt, identifier, checksum = match.groups()
            data = self._read(root_fd, name)
            if hashlib.sha256(data).hexdigest() != checksum:
                raise StoreError("event store ciphertext checksum mismatch")
            if identifier in ids:
                raise StoreError("event store contains duplicate record identities")
            ids.add(identifier)
            records.append((name, int(receipt), identifier, data))
        return records, pending

    def _bind_recipient(self, root_fd):
        # This public fingerprint is not a secret or an authenticity proof. It
        # prevents accidentally mixing different recipients in one archive.
        recipient = getattr(self.cipher, "recipient", type(self.cipher).__qualname__)
        expected = (hashlib.sha256(recipient.encode("utf-8")).hexdigest() + "\n").encode("ascii")
        try:
            actual = self._read(root_fd, ".recipient")
        except FileNotFoundError:
            if any(_EVENT.fullmatch(name) for name in os.listdir(root_fd)):
                raise StoreError("event store recipient binding is missing") from None
            self._write_atomic(root_fd, ".recipient", expected)
            return
        if actual != expected:
            raise StoreError("event store recipient does not match configuration")

    def _write_atomic(self, root_fd, name, ciphertext):
        temporary = ".pending-" + uuid.uuid4().hex
        fd = None
        try:
            fd = os.open(temporary, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600, dir_fd=root_fd)
            with os.fdopen(fd, "wb") as stream:
                fd = None
                stream.write(ciphertext)
                stream.flush()
                os.fsync(stream.fileno())
            os.replace(temporary, name, src_dir_fd=root_fd, dst_dir_fd=root_fd)
            os.fsync(root_fd)
        finally:
            if fd is not None:
                os.close(fd)
            try:
                os.unlink(temporary, dir_fd=root_fd)
            except FileNotFoundError:
                pass

    @staticmethod
    def _validate_event(event):
        if not isinstance(event, dict) or not isinstance(event.get("event_id"), str) or not event["event_id"]:
            raise StoreError("event requires a nonempty event_id string")
        try:
            identifier = hashlib.sha256(event["event_id"].encode("utf-8")).hexdigest()
            received = time.time_ns()
            envelope = json.dumps(
                {"version": 1, "received_at_ns": received, "event": event},
                ensure_ascii=False, sort_keys=True, separators=(",", ":"), allow_nan=False,
            ).encode("utf-8")
        except (TypeError, ValueError, UnicodeError):
            raise StoreError("event is not valid JSON data") from None
        if len(envelope) > _MAX_BYTES - 4096:
            raise StoreError("event exceeds the capture size limit")
        return identifier, received, envelope

    def append(self, event):
        result = self.append_many([event])
        return "created" if result["created"] else "duplicate"

    def append_many(self, events):
        """Validate a bounded batch, then commit each event durably under a lock.

        A failure can leave earlier events committed; replay resumes safely.
        Changed content must receive a new event_id from the source adapter.
        """
        if not isinstance(events, (list, tuple)) or len(events) > 10000:
            raise StoreError("an event batch must contain at most 10000 events")
        validated = []
        batch_size = 0
        for event in events:
            item = self._validate_event(event)
            batch_size += len(item[2])
            if batch_size > _MAX_BYTES:
                raise StoreError("event batch exceeds the capture size limit")
            validated.append(item)
        with self._locked() as root_fd:
            records, _ = self._inventory(root_fd)
            ids = {record[2] for record in records}
            result = {"created": 0, "duplicate": 0}
            for identifier, received, envelope in validated:
                if identifier in ids:
                    result["duplicate"] += 1
                    continue
                ciphertext = self.cipher.encrypt(envelope)
                if not isinstance(ciphertext, bytes) or not 0 < len(ciphertext) <= _MAX_BYTES:
                    raise StoreError("cipher returned an invalid ciphertext size")
                name = f"{received:020d}-{identifier}-{hashlib.sha256(ciphertext).hexdigest()}.age"
                self._write_atomic(root_fd, name, ciphertext)
                ids.add(identifier)
                result["created"] += 1
            return result

    def delete_events(self, event_ids):
        """Delete explicitly selected retained IDs; leaves keys and gaps intact.

        Does not erase host transcripts, decrypted copies or backups. A later
        reconciliation can reimport a deleted source, so pause/exclude it first.
        """
        if not isinstance(event_ids, (list, tuple)) or len(event_ids) > 10000:
            raise StoreError("deletion requires a bounded list of event IDs")
        if any(not isinstance(value, str) or not value for value in event_ids):
            raise StoreError("deletion requires nonempty event ID strings")
        try:
            ids = {hashlib.sha256(value.encode("utf-8")).hexdigest() for value in event_ids}
        except UnicodeError:
            raise StoreError("invalid event ID") from None
        with self._locked() as root_fd:
            records, _ = self._inventory(root_fd)
            selected = [name for name, _, identifier, _ in records if identifier in ids]
            for name in selected:
                os.unlink(name, dir_fd=root_fd)
            if selected:
                os.fsync(root_fd)
            return len(selected)

    def read_events(self):
        with self._locked() as root_fd:
            records, _ = self._inventory(root_fd)
            result = []
            for _, received, identifier, data in records:
                try:
                    envelope = json.loads(self.cipher.decrypt(data))
                    event = envelope["event"]
                    valid = (envelope["version"] == 1 and envelope["received_at_ns"] == received
                             and isinstance(event, dict) and isinstance(event.get("event_id"), str)
                             and hashlib.sha256(event["event_id"].encode("utf-8")).hexdigest() == identifier)
                except (ValueError, KeyError, TypeError, UnicodeError):
                    raise StoreError("encrypted event could not be authenticated or decoded") from None
                if not valid:
                    raise StoreError("encrypted event envelope does not match its receipt")
                result.append(event)
            return result

    def status(self):
        with self._locked() as root_fd:
            records, pending = self._inventory(root_fd)
            cutoff = None if self.retention_days is None else time.time_ns() - self.retention_days * 86400 * 1_000_000_000
            return {
                "events": len(records), "pending_files": pending,
                "expired_events": sum(cutoff is not None and received < cutoff for _, received, _, _ in records),
                "retention_days": self.retention_days,
                "ciphertext_bytes": sum(len(data) for _, _, _, data in records),
            }

    def prune(self):
        with self._locked() as root_fd:
            records, _ = self._inventory(root_fd)
            cutoff = None if self.retention_days is None else time.time_ns() - self.retention_days * 86400 * 1_000_000_000
            expired = [name for name, received, _, _ in records if cutoff is not None and received < cutoff]
            for name in expired:
                os.unlink(name, dir_fd=root_fd)
            if expired:
                os.fsync(root_fd)
            return len(expired)
