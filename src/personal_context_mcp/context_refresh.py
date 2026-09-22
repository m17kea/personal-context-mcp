"""Guarded local overlay of an already verified context export.

The caller owns import, sensitivity, provenance and supersession decisions.
This module treats every file as opaque bytes and never decrypts, executes,
commits or publishes it. Deletion is always an explicit list of files. Git
metadata and other live files absent from that list are preserved.

Apply is a recoverable sequence of atomic file replacements, not an atomic
whole-tree transaction. Its directory lock coordinates other refresh callers;
uncooperative external writers must be paused. Rechecks detect changed inputs.
Rollback never overwrites a conflicting concurrent edit and retains the private
backup if automatic recovery cannot restore the original tree.
"""

from contextlib import contextmanager
import fcntl
import hashlib
import json
import os
from pathlib import Path
import stat
import unicodedata

from . import migration_bundle as boundary
from .memory_io import safe_path
from .memory_store import _outside_git


FORMAT = "personal-context-refresh-plan/v1"
MAX_FILES = 100000
MAX_TOTAL_BYTES = 32 * 1024 * 1024 * 1024
_CHUNK = 1024 * 1024
_TEMP = ".context-refresh-pending"
_DIR = os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW
_READ = os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK


class RefreshError(ValueError):
    """Operational error which contains no file content or private path names."""


def _fail(message):
    raise RefreshError(message)


def _relative(path):
    try:
        boundary._logical_path(path)
    except (TypeError, ValueError, UnicodeError):
        _fail("Refresh path is unsafe")
    if any(unicodedata.normalize("NFKC", part).casefold() == ".git" or part == _TEMP
           for part in path.split("/")):
        _fail("Refresh path uses reserved metadata")
    return path


def _permissions(info, directory=False):
    kind = stat.S_ISDIR(info.st_mode) if directory else stat.S_ISREG(info.st_mode)
    if (not kind or info.st_uid != os.getuid() or info.st_mode & 0o7022
            or (directory and info.st_mode & 0o700 != 0o700)
            or (not directory and info.st_nlink != 1)):
        _fail("Refresh requires owned regular files and safe directories without links")


@contextmanager
def _root(path):
    path = safe_path(path)
    if path == Path(path.anchor):
        _fail("Refresh requires dedicated roots")
    with boundary._parent(path) as (parent, name):
        descriptor = os.open(name, _DIR, dir_fd=parent)
        try:
            _permissions(os.fstat(descriptor), directory=True)
            yield descriptor
        finally:
            os.close(descriptor)


@contextmanager
def _parent(root, path):
    parts = _relative(path).split("/")
    descriptor = os.dup(root)
    try:
        for part in parts[:-1]:
            child = os.open(part, _DIR, dir_fd=descriptor)
            os.close(descriptor)
            descriptor = child
            _permissions(os.fstat(descriptor), directory=True)
        yield descriptor, parts[-1]
    finally:
        os.close(descriptor)


def _identity(descriptor):
    info = os.fstat(descriptor)
    return {"device": info.st_dev, "inode": info.st_ino, "mode": stat.S_IMODE(info.st_mode)}


def _consume(parent, name, output=None):
    descriptor = os.open(name, _READ, dir_fd=parent)
    try:
        before = os.fstat(descriptor)
        _permissions(before)
        if before.st_size > MAX_TOTAL_BYTES:
            _fail("Refresh file exceeds its size bound")
        digest, size = hashlib.sha256(), 0
        while True:
            chunk = os.read(descriptor, _CHUNK)
            if not chunk:
                break
            size += len(chunk)
            if size > MAX_TOTAL_BYTES:
                _fail("Refresh file exceeds its size bound")
            digest.update(chunk)
            if output is not None:
                output.write(chunk)
        after = os.fstat(descriptor)
        current = os.stat(name, dir_fd=parent, follow_symlinks=False)
        if boundary._signature(before) != boundary._signature(after) or boundary._signature(after) != boundary._signature(current):
            _fail("Refresh file changed during read")
        return {"sha256": digest.hexdigest(), "bytes": size, "mode": stat.S_IMODE(before.st_mode)}
    finally:
        os.close(descriptor)


def _snapshot(root, *, live):
    files, directories, total = {}, {}, 0

    def visit(descriptor, prefix):
        nonlocal total
        before = os.fstat(descriptor)
        _permissions(before, directory=True)
        for name in sorted(os.listdir(descriptor)):
            if name == ".git":
                if live:
                    continue
                _fail("Refresh candidate must not contain Git metadata")
            path = _relative(prefix + name)
            info = os.stat(name, dir_fd=descriptor, follow_symlinks=False)
            if stat.S_ISDIR(info.st_mode):
                _permissions(info, directory=True)
                directories[path] = stat.S_IMODE(info.st_mode)
                if len(files) + len(directories) > MAX_FILES:
                    _fail("Refresh inventory exceeds its count bound")
                child = os.open(name, _DIR, dir_fd=descriptor)
                try:
                    visit(child, path + "/")
                    if boundary._signature(os.fstat(child)) != boundary._signature(os.stat(name, dir_fd=descriptor, follow_symlinks=False)):
                        _fail("Refresh directory changed during read")
                finally:
                    os.close(child)
            else:
                _permissions(info)
                files[path] = _consume(descriptor, name)
                total += files[path]["bytes"]
                if total > MAX_TOTAL_BYTES or len(files) + len(directories) > MAX_FILES:
                    _fail("Refresh inventory exceeds its bound")
        if boundary._signature(before) != boundary._signature(os.fstat(descriptor)):
            _fail("Refresh directory changed during read")

    # A held directory descriptor can retain a stale enumeration position after
    # atomic replacements on Btrfs. A dup shares that open file description, so
    # open '.' afresh instead. Keep the original descriptor alive: apply holds
    # its flock there throughout verification, writes and any rollback.
    fresh = os.open(".", _DIR, dir_fd=root)
    try:
        if _identity(fresh) != _identity(root):
            _fail("Refresh root changed before enumeration")
        visit(fresh, "")
    finally:
        os.close(fresh)
    return {"files": dict(sorted(files.items())), "directories": dict(sorted(directories.items()))}


def _collisions(live, candidate):
    known = {}
    for snapshot in (live, candidate):
        for kind, collection in (("file", snapshot["files"]), ("directory", snapshot["directories"])):
            for path in collection:
                folded = unicodedata.normalize("NFKC", path).casefold()
                previous = known.setdefault(folded, (path, kind))
                if previous != (path, kind):
                    _fail("Refresh paths collide after normalization or change file/directory kind")


def _plan(live_path, candidate_path, live_root, candidate_root, superseded):
    if not isinstance(superseded, (list, tuple)) or len(superseded) > MAX_FILES:
        _fail("Refresh superseded files must be an explicit bounded list")
    removal = [_relative(path) for path in superseded]
    if len(set(removal)) != len(removal):
        _fail("Refresh superseded list contains duplicates")
    current, incoming = _snapshot(live_root, live=True), _snapshot(candidate_root, live=False)
    _collisions(current, incoming)
    old, new = current["files"], incoming["files"]
    if any(path not in old or path in new for path in removal):
        _fail("Superseded files must exist in live context and be absent from candidate")
    result = {"format": FORMAT, "live_root": str(live_path), "candidate_root": str(candidate_path),
              "root_identities": {"live": _identity(live_root), "candidate": _identity(candidate_root)},
              "live": current, "candidate": incoming, "superseded": sorted(removal),
              "additions": sorted(set(new) - set(old)),
              "replacements": sorted(path for path in new if path in old and old[path] != new[path]),
              "unchanged": sorted(path for path in new if old.get(path) == new[path]),
              "preserved": sorted(set(old) - set(new) - set(removal))}
    result["plan_sha256"] = hashlib.sha256(json.dumps(result, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()).hexdigest()
    return result


def _paths(live_root, candidate_root):
    live, candidate = safe_path(live_root), safe_path(candidate_root)
    if live == candidate or live in candidate.parents or candidate in live.parents:
        _fail("Refresh roots must be separate")
    return live, candidate


def plan_refresh(live_root, candidate_root, superseded):
    """Read-only exact plan. Files absent from candidate are retained by default.

    Existing directory modes are preserved, and candidate directories which do
    not yet exist are created with their candidate modes. Empty old directories
    are retained; deletion entries may identify regular files only.
    """
    try:
        live, candidate = _paths(live_root, candidate_root)
        with _root(live) as old_root, _root(candidate) as new_root:
            return _plan(live, candidate, old_root, new_root, superseded)
    except RefreshError:
        raise
    except (OSError, ValueError, TypeError, UnicodeError, RecursionError):
        _fail("Refresh plan input is unsafe or unavailable")


def _mkdirs(root, path):
    descriptor = os.dup(root)
    try:
        for part in path.split("/") if path else []:
            try:
                os.mkdir(part, 0o700, dir_fd=descriptor)
            except FileExistsError:
                pass
            else:
                # Persist every directory entry in the backup hierarchy before
                # placing originals beneath it or beginning live mutations.
                os.fsync(descriptor)
            child = os.open(part, _DIR, dir_fd=descriptor)
            os.close(descriptor)
            descriptor = child
            _permissions(os.fstat(descriptor), directory=True)
    finally:
        os.close(descriptor)


def _data_equal(first, second):
    return all(first[key] == second[key] for key in ("sha256", "bytes"))


def _copy_new(source_root, source_path, destination_root, destination_path, expected):
    _mkdirs(destination_root, destination_path.rpartition("/")[0])
    with _parent(destination_root, destination_path) as (parent, name):
        descriptor = os.open(name, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600, dir_fd=parent)
        with os.fdopen(descriptor, "wb") as output, _parent(source_root, source_path) as (source_parent, source_name):
            copied = _consume(source_parent, source_name, output)
            if copied != expected:
                _fail("Refresh source changed while preparing backup")
            output.flush()
            os.fsync(output.fileno())
        os.fsync(parent)


def _atomic_copy(source_root, source_path, destination_root, destination_path, expected, *, preimage):
    with _parent(destination_root, destination_path) as (parent, name):
        descriptor = os.open(_TEMP, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600, dir_fd=parent)
        try:
            with os.fdopen(descriptor, "wb") as output, _parent(source_root, source_path) as (source_parent, source_name):
                copied = _consume(source_parent, source_name, output)
                if not _data_equal(copied, expected):
                    _fail("Prepared refresh bytes changed")
                output.flush()
                os.fchmod(output.fileno(), expected["mode"])
                os.fsync(output.fileno())
            try:
                current = _consume(parent, name)
            except FileNotFoundError:
                current = None
            if current != preimage:
                _fail("Refresh destination changed while preparing replacement")
            os.replace(_TEMP, name, src_dir_fd=parent, dst_dir_fd=parent)
            os.fsync(parent)
        finally:
            try:
                os.unlink(_TEMP, dir_fd=parent)
            except FileNotFoundError:
                pass


def _install_file(backup, live, path, expected, preimage):
    _atomic_copy(backup, "incoming/" + path, live, path, expected, preimage=preimage)


def _current(root, path):
    try:
        with _parent(root, path) as (parent, name):
            return _consume(parent, name)
    except FileNotFoundError:
        return None


def _unlink(root, path):
    with _parent(root, path) as (parent, name):
        os.unlink(name, dir_fd=parent)
        os.fsync(parent)


def _receipt(backup, plan, status):
    data = (json.dumps({"format": "personal-context-refresh-receipt/v1", "status": status, "plan": plan},
                       ensure_ascii=False, sort_keys=True, indent=2) + "\n").encode()
    descriptor = os.open(_TEMP, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600, dir_fd=backup)
    try:
        with os.fdopen(descriptor, "wb") as output:
            output.write(data)
            output.flush()
            os.fsync(output.fileno())
        try:
            _permissions(os.stat("receipt.json", dir_fd=backup, follow_symlinks=False))
        except FileNotFoundError:
            pass
        os.replace(_TEMP, "receipt.json", src_dir_fd=backup, dst_dir_fd=backup)
        os.fsync(backup)
    finally:
        try:
            os.unlink(_TEMP, dir_fd=backup)
        except FileNotFoundError:
            pass


def _assert_roots(live, candidate, old_root, new_root):
    with _root(live) as current_live, _root(candidate) as current_candidate:
        if _identity(current_live) != _identity(old_root) or _identity(current_candidate) != _identity(new_root):
            _fail("Refresh root changed after planning")


def _assert_plan(plan, live, candidate, old_root, new_root):
    _assert_roots(live, candidate, old_root, new_root)
    if _plan(live, candidate, old_root, new_root, plan["superseded"]) != plan:
        _fail("Refresh input membership, bytes or modes changed after planning")


def _rollback(plan, live, backup, attempted, created):
    complete = True
    for kind, path in reversed(attempted):
        try:
            original = plan["live"]["files"].get(path)
            current = _current(live, path)
            if current == original:
                continue
            if kind == "delete":
                if current is not None:
                    _fail("Concurrent edit prevents rollback")
            elif current != plan["candidate"]["files"][path]:
                _fail("Concurrent edit prevents rollback")
            if original is None:
                _unlink(live, path)
            else:
                _atomic_copy(backup, "originals/" + path, live, path, original, preimage=current)
        except (OSError, ValueError, TypeError):
            complete = False
    for path in reversed(created):
        try:
            with _parent(live, path) as (parent, name):
                os.rmdir(name, dir_fd=parent)
        except OSError:
            complete = False
    try:
        complete = _snapshot(live, live=True) == plan["live"] and complete
    except (OSError, ValueError, TypeError):
        complete = False
    return complete


def apply_refresh(plan, backup_root):
    """Apply an unchanged plan using a new private backup outside both roots.

    Every replaced/deleted original and incoming changed file is copied into
    the backup before live writes begin. All root membership, candidate bytes,
    live preimages and modes must still match. Automatic rollback restores file
    bytes/modes and removes additions; concurrent conflicting edits are retained
    with a recovery-required error and the complete original backup.
    """
    backup_path = None
    try:
        if not isinstance(plan, dict) or plan.get("format") != FORMAT:
            _fail("Invalid refresh plan")
        live, candidate = _paths(plan["live_root"], plan["candidate_root"])
        backup_path = safe_path(backup_root)
        if any(backup_path == tree or backup_path in tree.parents or tree in backup_path.parents for tree in (live, candidate)):
            _fail("Refresh backup must be outside both roots")
        _outside_git(backup_path)
        with _root(live) as old_root, _root(candidate) as new_root:
            try:
                fcntl.flock(old_root, fcntl.LOCK_EX | fcntl.LOCK_NB)
            except BlockingIOError:
                _fail("Another refresh holds the live context lock")
            _assert_plan(plan, live, candidate, old_root, new_root)
            with boundary._parent(backup_path) as (parent, name):
                os.mkdir(name, 0o700, dir_fd=parent)
                os.fsync(parent)
            with _root(backup_path) as backup:
                if stat.S_IMODE(os.fstat(backup).st_mode) != 0o700:
                    _fail("Refresh backup must be owner-only")
                _receipt(backup, plan, "preparing")
                attempted, created = [], []
                try:
                    for path in sorted(plan["replacements"] + plan["superseded"]):
                        _copy_new(old_root, path, backup, "originals/" + path, plan["live"]["files"][path])
                    for path in sorted(plan["additions"] + plan["replacements"]):
                        _copy_new(new_root, path, backup, "incoming/" + path, plan["candidate"]["files"][path])
                    _assert_plan(plan, live, candidate, old_root, new_root)
                    _receipt(backup, plan, "prepared")
                    for path in sorted(set(plan["candidate"]["directories"]) - set(plan["live"]["directories"]),
                                       key=lambda value: (value.count("/"), value)):
                        with _parent(old_root, path) as (parent, name):
                            os.mkdir(name, plan["candidate"]["directories"][path], dir_fd=parent)
                            created.append(path)
                            child = os.open(name, _DIR, dir_fd=parent)
                            try:
                                os.fchmod(child, plan["candidate"]["directories"][path])
                            finally:
                                os.close(child)
                            os.fsync(parent)
                    for path in sorted(plan["additions"] + plan["replacements"]):
                        _assert_roots(live, candidate, old_root, new_root)
                        if _current(old_root, path) != plan["live"]["files"].get(path):
                            _fail("Refresh live preimage changed before replacement")
                        attempted.append(("write", path))
                        _install_file(backup, old_root, path, plan["candidate"]["files"][path], plan["live"]["files"].get(path))
                    for path in plan["superseded"]:
                        _assert_roots(live, candidate, old_root, new_root)
                        if _current(old_root, path) != plan["live"]["files"][path]:
                            _fail("Refresh live preimage changed before deletion")
                        attempted.append(("delete", path))
                        _unlink(old_root, path)
                    expected = {"files": {**plan["live"]["files"], **plan["candidate"]["files"]},
                                "directories": {**plan["candidate"]["directories"], **plan["live"]["directories"]}}
                    for path in plan["superseded"]:
                        del expected["files"][path]
                    _assert_roots(live, candidate, old_root, new_root)
                    if _snapshot(old_root, live=True) != expected or _snapshot(new_root, live=False) != plan["candidate"]:
                        _fail("Refresh final verification failed")
                    _receipt(backup, plan, "applied")
                except BaseException:
                    restored = _rollback(plan, old_root, backup, attempted, created)
                    try:
                        _receipt(backup, plan, "rolled-back" if restored else "recovery-required")
                    except (OSError, ValueError, TypeError):
                        pass
                    _fail("Refresh failed; original files restored and backup retained" if restored
                          else "Refresh failed; recovery required from retained backup; conflicting edits preserved")
        return {"format": FORMAT, "applied": True, "additions": len(plan["additions"]),
                "replacements": len(plan["replacements"]), "removed": len(plan["superseded"]),
                "preserved": len(plan["preserved"]), "backup_root": str(backup_path), "published": False}
    except RefreshError:
        raise
    except (OSError, ValueError, TypeError, KeyError, UnicodeError, RecursionError):
        _fail("Refresh input, backup or destination is unsafe or unavailable")
