"""Small POSIX file boundary for private configuration and transcript reads.

Path checks alone do not prevent ancestor substitution. Every actual operation
also walks directory descriptors without following symlinks. Private writes are
atomic, never place their content in arguments, and preserve existing files
unless replacement is explicitly requested.
"""

from contextlib import contextmanager
import json
import os
from pathlib import Path
import stat
import uuid

from .memory_store import _outside_git


MAX_BYTES = 16 * 1024 * 1024
_DIRECTORY_FLAGS = os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW
_READ_FLAGS = os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK


def safe_path(value):
    """Return an absolute path; reject traversal and any existing symlink."""
    path = Path(value).expanduser()
    if ".." in path.parts:
        raise ValueError("Parent traversal is not allowed")
    path = path.absolute()
    for component in (path, *path.parents):
        if component.is_symlink():
            raise ValueError("Symlink paths are not allowed")
    return path


def outside_repositories(value, project_root):
    """Reject the public project and real Git repositories, including worktrees."""
    path = safe_path(value)
    project = safe_path(project_root)
    if path == project or project in path.parents:
        raise ValueError("Private state must be outside the public project")
    _outside_git(path)
    return path


def _private(info, *, directory=False):
    expected = 0o700 if directory else 0o600
    kind = stat.S_ISDIR(info.st_mode) if directory else stat.S_ISREG(info.st_mode)
    if (not kind or info.st_uid != os.getuid()
            or stat.S_IMODE(info.st_mode) != expected):
        raise ValueError("Private files require owner ownership, mode 0600 and parent mode 0700")
    if not directory and info.st_nlink != 1:
        raise ValueError("Hard-linked private files are not allowed")


@contextmanager
def _parent(path, *, create=False, private=False):
    path = safe_path(path)
    if path == Path(path.anchor):
        raise ValueError("Expected a file in a dedicated directory")
    fd = os.open(path.anchor, _DIRECTORY_FLAGS)
    try:
        for component in path.parts[1:-1]:
            if create:
                try:
                    os.mkdir(component, 0o700, dir_fd=fd)
                except FileExistsError:
                    pass
            next_fd = os.open(component, _DIRECTORY_FLAGS, dir_fd=fd)
            os.close(fd)
            fd = next_fd
        if private:
            _private(os.fstat(fd), directory=True)
        yield fd, path.name
    finally:
        os.close(fd)


def _replacement_target(parent_fd, name):
    """Require an existing replacement target to be a private ordinary file."""
    try:
        fd = os.open(name, _READ_FLAGS, dir_fd=parent_fd)
    except FileNotFoundError:
        return
    try:
        _private(os.fstat(fd))
    finally:
        os.close(fd)


def write_private(path, value, replace=False):
    """Atomically write bytes or a JSON dict, using protected local files.

    All newly created parent directories request mode 0700. The final parent
    must already be owner-owned mode 0700. Replacement is opt-in and refuses
    symlinks, nonregular files, hard links, wrong ownership or unsafe modes.
    """
    if isinstance(value, bytes):
        data = value
    elif isinstance(value, dict):
        data = (json.dumps(value, indent=2, ensure_ascii=False, allow_nan=False)
                + "\n").encode("utf-8")
    else:
        raise ValueError("Private writes require bytes or a JSON object")
    if type(replace) is not bool:
        raise ValueError("Replace must be a boolean")
    with _parent(path, create=True, private=True) as (parent_fd, name):
        if replace:
            _replacement_target(parent_fd, name)
        temporary = ".pending-" + uuid.uuid4().hex
        fd = os.open(temporary, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW,
                     0o600, dir_fd=parent_fd)
        try:
            with os.fdopen(fd, "wb") as stream:
                _private(os.fstat(stream.fileno()))
                stream.write(data)
                stream.flush()
                os.fsync(stream.fileno())
            if replace:
                _replacement_target(parent_fd, name)
                os.replace(temporary, name, src_dir_fd=parent_fd, dst_dir_fd=parent_fd)
            else:
                # Atomic no-overwrite installation, including dangling symlinks.
                os.link(temporary, name, src_dir_fd=parent_fd, dst_dir_fd=parent_fd,
                        follow_symlinks=False)
        finally:
            try:
                os.unlink(temporary, dir_fd=parent_fd)
            except FileNotFoundError:
                pass
        os.fsync(parent_fd)


@contextmanager
def open_regular(path, *, private=False):
    """Open a binary regular file without symlinks or blocking on a FIFO.

    Nonprivate mode is suitable for caller-selected host transcripts whose file
    permissions are managed by the host. It makes no project-selection checks;
    callers must validate the transcript header before reading remaining data.
    """
    with _parent(path, private=private) as (parent_fd, name):
        fd = os.open(name, _READ_FLAGS, dir_fd=parent_fd)
        try:
            info = os.fstat(fd)
            if private:
                _private(info)
            elif not stat.S_ISREG(info.st_mode):
                raise ValueError("Expected a regular file")
            # No read-ahead: callers inspect an enrollment header before they
            # are authorized to read the remaining transcript body.
            with os.fdopen(fd, "rb", buffering=0) as stream:
                fd = None
                yield stream
        finally:
            if fd is not None:
                os.close(fd)


def _object(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("Duplicate JSON fields are not allowed")
        result[key] = value
    return result


def _constant(value):
    raise ValueError("Nonfinite JSON values are not allowed")


def read_json(path, max_bytes=MAX_BYTES, private=False):
    """Read bounded strict JSON; private mode also validates its file boundary."""
    if type(max_bytes) is not int or max_bytes < 1:
        raise ValueError("JSON input limit must be a positive integer")
    with open_regular(path, private=private) as stream:
        data = stream.read(max_bytes + 1)
    if len(data) > max_bytes:
        raise ValueError("Input exceeds size limit")
    return json.loads(data, object_pairs_hook=_object, parse_constant=_constant)
