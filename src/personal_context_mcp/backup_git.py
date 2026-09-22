"""Explicit ciphertext snapshot transfer across a Git checkout boundary.

The active archive remains outside Git. This module never stages, commits,
pushes, changes Git configuration, or runs checkout filters or hooks. Git is
invoked only for read-only repository identification. Decryption validates
payload integrity and envelopes; it does not establish who created a snapshot.
"""

from contextlib import contextmanager
import os
import re
import shutil
import stat
import subprocess
import uuid

from . import backup
from .memory_io import _parent, safe_path
from .memory_store import StoreError


_DIRECTORY_FLAGS = os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW
_SNAPSHOT_ID = re.compile(r"[a-f0-9]{64}\Z")


def _transport_stat(info, *, directory=False):
    kind = stat.S_ISDIR(info.st_mode) if directory else stat.S_ISREG(info.st_mode)
    modes = {0o700, 0o755} if directory else {0o600, 0o644}
    if (not kind or info.st_uid != os.getuid()
            or stat.S_IMODE(info.st_mode) not in modes
            or (not directory and info.st_nlink != 1)):
        raise StoreError("Git backup paths require owner-owned unshared ordinary files and directories")


@contextmanager
def _directory(path):
    with _parent(path) as (parent_fd, name):
        fd = os.open(name, _DIRECTORY_FLAGS, dir_fd=parent_fd)
        try:
            _transport_stat(os.fstat(fd), directory=True)
            yield fd
        finally:
            os.close(fd)


def _metadata_entry(fd):
    """Validate .git without following a linked Git metadata entry."""
    child = os.open(".git", os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK, dir_fd=fd)
    try:
        info = os.fstat(child)
        _transport_stat(info, directory=stat.S_ISDIR(info.st_mode))
    finally:
        os.close(child)


def _git_info(root, fd):
    _metadata_entry(fd)
    executable = shutil.which("git")
    if executable is None:
        raise StoreError("Git backup transfer requires an installed Git executable")
    # Discard inherited GIT_DIR/GIT_WORK_TREE/config injections. rev-parse does
    # not need global aliases, credentials, filters, hooks or filesystem monitors.
    env = {key: value for key, value in os.environ.items() if not key.startswith("GIT_")}
    env.update(GIT_CONFIG_NOSYSTEM="1", GIT_CONFIG_GLOBAL=os.devnull,
               GIT_OPTIONAL_LOCKS="0", GIT_TERMINAL_PROMPT="0")
    try:
        result = subprocess.run(
            [executable, "-c", "core.fsmonitor=false", "-c", "core.hooksPath=" + os.devnull,
             "rev-parse", "--path-format=absolute", "--show-toplevel",
             "--git-common-dir", "--absolute-git-dir"],
            cwd=f"/proc/self/fd/{fd}", pass_fds=(fd,), env=env,
            stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, timeout=10, check=True,
        )
        lines = result.stdout.decode("utf-8").splitlines()
        if len(lines) != 3:
            raise ValueError()
        top, common, actual = (safe_path(line) for line in lines)
        if top != root:
            raise ValueError()
        # Common-directory equality also rejects another worktree of the public
        # project. Checking metadata ownership prevents dubious external roots.
        with _directory(common) as common_fd, _directory(actual):
            info = os.fstat(common_fd)
            common_identity = (info.st_dev, info.st_ino)
        return common, common_identity
    except (subprocess.SubprocessError, UnicodeError, ValueError):
        raise StoreError("Git backup requires an existing ordinary Git checkout root") from None


@contextmanager
def _repository(repository, project_root):
    root = safe_path(repository)
    project = safe_path(project_root)
    if root.is_relative_to(project) or project.is_relative_to(root):
        raise StoreError("Git backups must use a separate repository from the public project")
    with _directory(project) as project_fd, _directory(root) as root_fd:
        _, public_identity = _git_info(project, project_fd)
        _, selected_identity = _git_info(root, root_fd)
        if selected_identity == public_identity:
            raise StoreError("Git backups cannot use the public project's Git worktrees or common directory")
        yield root, root_fd


@contextmanager
def _snapshots(root_fd, *, create=False):
    if create:
        try:
            os.mkdir("snapshots", 0o700, dir_fd=root_fd)
            os.fsync(root_fd)
        except FileExistsError:
            pass
    fd = os.open("snapshots", _DIRECTORY_FLAGS, dir_fd=root_fd)
    try:
        _transport_stat(os.fstat(fd), directory=True)
        yield fd
    finally:
        os.close(fd)


def _write_snapshot(root_fd, files, manifest_bytes):
    os.mkdir("archive", 0o700, dir_fd=root_fd)
    archive_fd = os.open("archive", _DIRECTORY_FLAGS, dir_fd=root_fd)
    try:
        for name, data in files.items():
            backup._write(archive_fd, name, data)
        os.fsync(archive_fd)
    finally:
        os.close(archive_fd)
    backup._write(root_fd, "manifest.json", manifest_bytes)
    os.fsync(root_fd)


def _install(parent_fd, name, files, manifest_bytes):
    try:
        os.stat(name, dir_fd=parent_fd, follow_symlinks=False)
    except FileNotFoundError:
        pass
    else:
        raise StoreError("Git snapshot export requires a new destination")
    temporary = ".backup-pending-" + uuid.uuid4().hex
    os.mkdir(temporary, 0o700, dir_fd=parent_fd)
    fd = os.open(temporary, _DIRECTORY_FLAGS, dir_fd=parent_fd)
    try:
        _write_snapshot(fd, files, manifest_bytes)
        backup._publish(parent_fd, temporary, name)
    finally:
        os.close(fd)
        try:
            shutil.rmtree(temporary, dir_fd=parent_fd)
        except FileNotFoundError:
            pass


def export_git_backup(snapshot, repository, *, project_root, cipher,
                      expected_manifest_sha256=None):
    """Authenticate and export an exact snapshot without any Git mutation.

    The caller must deliberately designate a private repository. Local Git
    metadata cannot establish whether its remote is private. Every record is
    decrypted in memory before ciphertext is installed; no plaintext is copied.
    """
    if cipher is None:
        raise StoreError("Git snapshot export requires an explicit decryption cipher")
    try:
        with _repository(repository, project_root) as (root, root_fd):
            manifest, files, digest, manifest_bytes = backup._load(
                snapshot, cipher, expected_manifest_sha256)
            with _snapshots(root_fd, create=True) as snapshots_fd:
                _install(snapshots_fd, digest, files, manifest_bytes)
            return {"repository": str(root), "snapshot": str(root / "snapshots" / digest),
                    "snapshot_id": digest, "exported": True,
                    "staged": False, "committed": False, "pushed": False,
                    **backup._summary(manifest, True, digest)}
    except OSError:
        raise StoreError("Git snapshot export files are unsafe or unavailable") from None


def import_git_backup(repository, snapshot_id, destination, *, project_root, cipher):
    """Authenticate one named Git snapshot into a NEW private outside-Git tree.

    snapshot_id is the expected exact manifest SHA-256. Obtain it from a trusted
    receipt to detect manifest replacement, rather than trusting a remote list.
    The result is a private snapshot for ordinary verify/restore commands.
    """
    if cipher is None:
        raise StoreError("Git snapshot import requires an explicit decryption cipher")
    if not isinstance(snapshot_id, str) or not _SNAPSHOT_ID.fullmatch(snapshot_id):
        raise StoreError("Git snapshot ID must be a lowercase SHA-256 value")
    exclusions = [repository]
    identity = getattr(cipher, "identity", None)
    if identity is not None:
        exclusions.append(safe_path(identity).parent)
    destination = backup._checked_path(destination, exclusions)
    try:
        with _repository(repository, project_root) as (root, root_fd):
            with _snapshots(root_fd):
                manifest, files, digest, manifest_bytes = backup._load(
                    root / "snapshots" / snapshot_id, cipher, snapshot_id, transport=True)
            with backup._new_tree(destination) as destination_fd:
                _write_snapshot(destination_fd, files, manifest_bytes)
            return {"snapshot": str(destination), "snapshot_id": digest, "imported": True,
                    **backup._summary(manifest, True, digest)}
    except OSError:
        raise StoreError("Git snapshot import files are unsafe or unavailable") from None
