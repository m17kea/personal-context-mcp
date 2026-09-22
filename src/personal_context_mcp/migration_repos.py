"""Offline Git history transport for persona components, never live setup.

Bundles preserve committed objects and refs, not working edits, ignored files,
credentials, repository configuration, hooks, LFS payloads or submodule stores.
Every artifact is sensitive until classified by a separate trusted policy.
"""

from contextlib import contextmanager
import hashlib
import json
import os
from pathlib import Path
import re
import selectors
import shutil
import stat
import subprocess
import time
from urllib.parse import urlsplit

from . import backup
from .memory_io import _parent, open_regular, read_json, safe_path
from .memory_store import StoreError


MAX_REPOSITORIES = 32
MAX_BUNDLE_BYTES = 256 * 1024 * 1024
MAX_COMMAND_BYTES = 8 * 1024 * 1024
COMMAND_TIMEOUT = 120
_ROLE = re.compile(r"[a-z][a-z0-9-]{0,63}\Z")
_SHA = re.compile(r"(?:[a-f0-9]{40}|[a-f0-9]{64})\Z")
_DIGEST = re.compile(r"[a-f0-9]{64}\Z")
_FORMAT = "personal-context-repositories/v1"
# New captures exclude the plugin implementation: it is installed separately.
# Captured agent/work-context sources remain passive recovery data. The generic v1 reader
# still recovers previously created bundles without silently changing their roles.
CAPTURE_ROLES = frozenset({"skills", "context", "archive"})


def _role(value):
    if not isinstance(value, str) or not _ROLE.fullmatch(value):
        raise StoreError("Repository roles must be short lowercase identifiers")
    return value


def _environment():
    env = {key: value for key, value in os.environ.items() if not key.startswith("GIT_")}
    env.update(GIT_CONFIG_NOSYSTEM="1", GIT_CONFIG_GLOBAL=os.devnull,
               GIT_OPTIONAL_LOCKS="0", GIT_TERMINAL_PROMPT="0",
               GIT_ALLOW_PROTOCOL="file", GIT_NO_LAZY_FETCH="1")
    return env


def _git(directory, *arguments, pass_fds=(), allowed=(0,), allow_network=False,
         auth_helper=None):
    """Bound runtime and captured output; never include Git stderr in errors."""
    executable = shutil.which("git")
    if executable is None:
        raise StoreError("Repository migration requires Git")
    if auth_helper not in (None, "github") or (auth_helper is not None and not allow_network):
        raise StoreError("Unsupported Git authentication helper")
    authentication = []
    if auth_helper == "github":
        if shutil.which("gh") is None:
            raise StoreError("GitHub authentication requires an installed and authenticated gh CLI")
        # Fixed helper, only for an explicitly requested network clone. No
        # source/global credential configuration is imported or executed.
        authentication = ["-c", "credential.helper=", "-c",
                          "credential.helper=!gh auth git-credential"]
    command = [executable, "-c", "core.fsmonitor=false", "-c",
               "core.hooksPath=" + os.devnull, "-c", "core.attributesFile=" + os.devnull,
               "-c", "init.templateDir=", "-c", "maintenance.auto=false", "-c",
               "gc.auto=0", *authentication, *arguments]
    env = _environment()
    if allow_network:
        env["GIT_ALLOW_PROTOCOL"] = "https:ssh"
    with subprocess.Popen(command, cwd=directory, env=env, pass_fds=pass_fds,
                          stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                          stderr=subprocess.DEVNULL) as process:
        output = bytearray()
        deadline = time.monotonic() + COMMAND_TIMEOUT
        try:
            with selectors.DefaultSelector() as selector:
                selector.register(process.stdout, selectors.EVENT_READ)
                while selector.get_map():
                    remaining = deadline - time.monotonic()
                    if remaining <= 0:
                        raise StoreError("Repository migration Git command timed out")
                    for key, _ in selector.select(min(remaining, 1)):
                        chunk = os.read(key.fd, 65536)
                        if not chunk:
                            selector.unregister(key.fileobj)
                            continue
                        output.extend(chunk)
                        if len(output) > MAX_COMMAND_BYTES:
                            raise StoreError("Repository metadata exceeds the migration limit")
            returncode = process.wait(timeout=max(0.01, deadline - time.monotonic()))
            if returncode not in allowed:
                raise StoreError("Repository migration Git command failed")
            return bytes(output), returncode
        except BaseException:
            process.kill()
            process.wait()
            raise


@contextmanager
def _repository(value):
    root = safe_path(value)
    with _parent(root) as (parent_fd, name):
        fd = os.open(name, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW, dir_fd=parent_fd)
        try:
            info = os.fstat(fd)
            if info.st_uid != os.getuid() or info.st_mode & 0o022:
                raise StoreError("Repository source requires owner-controlled directories")
            metadata = os.stat(".git", dir_fd=fd, follow_symlinks=False)
            if not (stat.S_ISDIR(metadata.st_mode) or stat.S_ISREG(metadata.st_mode)):
                raise StoreError("Repository source must have ordinary Git metadata")
            working = f"/proc/self/fd/{fd}"
            result, _ = _git(working, "rev-parse", "--path-format=absolute",
                             "--show-toplevel", "--git-common-dir", "--absolute-git-dir",
                             pass_fds=(fd,))
            lines = result.decode("utf-8").splitlines()
            if len(lines) != 3 or safe_path(lines[0]) != root:
                raise StoreError("Repository source must be a Git checkout root")
            for path in lines[1:]:
                metadata_path = safe_path(path)
                with _parent(metadata_path) as (metadata_parent, metadata_name):
                    metadata_fd = os.open(metadata_name, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW,
                                          dir_fd=metadata_parent)
                    try:
                        info = os.fstat(metadata_fd)
                        if info.st_uid != os.getuid() or info.st_mode & 0o022:
                            raise StoreError("Repository metadata must be owner-controlled")
                    finally:
                        os.close(metadata_fd)
            yield working, fd
        finally:
            os.close(fd)


def _origin(value):
    """Accept only portable URL forms without embedded authentication secrets."""
    if not isinstance(value, str) or not value or len(value) > 2048 or any(ord(c) < 33 for c in value):
        return None
    if re.fullmatch(r"[a-zA-Z0-9_.-]+@[a-zA-Z0-9.-]+:[a-zA-Z0-9_./~-]+", value):
        return value
    try:
        parts = urlsplit(value)
        if (parts.scheme not in {"https", "http", "ssh", "git"} or not parts.hostname
                or parts.password is not None or parts.query or parts.fragment
                or (parts.scheme != "ssh" and parts.username is not None)):
            return None
    except ValueError:
        return None
    return value


def _checksum(path):
    digest = hashlib.sha256()
    size = 0
    with open_regular(path) as stream:
        info = os.fstat(stream.fileno())
        if info.st_nlink != 1 or info.st_uid != os.getuid() or info.st_mode & 0o022:
            raise StoreError("Repository bundle must be an owner-controlled ordinary file")
        while chunk := stream.read(1024 * 1024):
            size += len(chunk)
            if size > MAX_BUNDLE_BYTES:
                raise StoreError("Repository bundle exceeds the migration limit")
            digest.update(chunk)
    if size == 0:
        raise StoreError("Repository bundle is empty")
    return digest.hexdigest(), size


def _gap(code, role, count=1):
    return {"code": code, "group": "persona-" + role, "count": count}


def prepare_repositories(repo_sources, staging_dir):
    """Prepare sensitive bundle entries in a NEW private outside-Git tree.

    Dirty and untracked files are reported, never silently included or changed.
    Empty repositories are reported as gaps. No network requests are possible.
    """
    if not isinstance(repo_sources, dict) or len(repo_sources) > MAX_REPOSITORIES:
        raise StoreError("Expected a bounded mapping of repository roles to paths")
    for role in repo_sources:
        _role(role)
        if role not in CAPTURE_ROLES:
            raise StoreError("Unsupported capture role; use a supported work/agent source")
    destination = backup._checked_path(staging_dir, list(repo_sources.values()))
    repositories, gaps = [], []
    try:
        with backup._new_tree(destination) as staging_fd:
            os.mkdir("repositories", mode=0o700, dir_fd=staging_fd)
            bundles_fd = os.open("repositories", os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW,
                                 dir_fd=staging_fd)
            try:
                for role, source in sorted(repo_sources.items()):
                    with _repository(source) as (working, source_fd):
                        def git(*args, allowed=(0,)):
                            return _git(working, *args, pass_fds=(source_fd, bundles_fd), allowed=allowed)

                        head, code = git("rev-parse", "--verify", "HEAD", allowed=(0, 128))
                        if code:
                            gaps.append(_gap("empty-repository", role))
                            continue
                        commit = head.decode().strip()
                        if not _SHA.fullmatch(commit):
                            raise StoreError("Repository HEAD has an unsupported object identifier")
                        refs, _ = git("for-each-ref", "--format=%(refname) %(objectname)")
                        branch, code = git("symbolic-ref", "--quiet", "--short", "HEAD", allowed=(0, 1))
                        branch = None if code else branch.decode().strip()
                        dirty, _ = git("diff", "--no-ext-diff", "--name-only", "-z", "HEAD")
                        untracked, _ = git("ls-files", "--others", "--exclude-standard", "-z")
                        dirty_count, untracked_count = dirty.count(b"\0"), untracked.count(b"\0")
                        if dirty_count:
                            gaps.append(_gap("uncommitted-files-not-captured", role, dirty_count))
                        if untracked_count:
                            gaps.append(_gap("untracked-files-not-captured", role, untracked_count))
                        tree, _ = git("ls-tree", "-r", "-z", "HEAD")
                        submodules = sum(entry.startswith(b"160000 ") for entry in tree.split(b"\0"))
                        if submodules:
                            gaps.append(_gap("submodule-content-not-captured", role, submodules))
                        raw_origin, origin_code = git("config", "--get", "remote.origin.url", allowed=(0, 1))
                        origin = _origin(raw_origin.decode().strip()) if not origin_code else None
                        if not origin_code and origin is None:
                            gaps.append(_gap("nonportable-or-credentialed-origin-omitted", role))
                        name = role + ".bundle"
                        target = f"/proc/self/fd/{bundles_fd}/{name}"
                        git("bundle", "create", target, "--all", "HEAD")
                        os.chmod(name, 0o600, dir_fd=bundles_fd, follow_symlinks=False)
                        child = os.open(name, os.O_RDONLY | os.O_NOFOLLOW, dir_fd=bundles_fd)
                        try:
                            digest = hashlib.sha256()
                            size = 0
                            while chunk := os.read(child, 1024 * 1024):
                                size += len(chunk)
                                if size > MAX_BUNDLE_BYTES:
                                    raise StoreError("Repository bundle exceeds the migration limit")
                                digest.update(chunk)
                            os.fsync(child)
                        finally:
                            os.close(child)
                        after_head, _ = git("rev-parse", "--verify", "HEAD")
                        after_refs, _ = git("for-each-ref", "--format=%(refname) %(objectname)")
                        if head != after_head or refs != after_refs:
                            raise StoreError("Repository changed during capture; retry after writes finish")
                        repositories.append({"role": role,
                                             "kind": "persona",
                                             "origin": origin, "commit": commit,
                                             "branch": branch, "dirty_count": dirty_count,
                                             "untracked_count": untracked_count, "bytes": size,
                                             "bundle": "repositories/" + name,
                                             "sha256": digest.hexdigest()})
                index = {"format": _FORMAT, "repositories": repositories, "gaps": gaps}
                backup._write(bundles_fd, "index.json", (json.dumps(index, indent=2) + "\n").encode())
                os.fsync(bundles_fd)
            finally:
                os.close(bundles_fd)
        entries = [{"source": str(destination / item["bundle"]), "path": item["bundle"],
                    "sensitivity": "sensitive", "group": "persona-" + item["role"]}
                   for item in repositories]
        entries.append({"source": str(destination / "repositories/index.json"),
                        "path": "repositories/index.json", "sensitivity": "sensitive",
                        "group": "persona-repositories"})
        return {"entries": entries, "repositories": repositories, "gaps": gaps}
    except (OSError, ValueError, UnicodeError, subprocess.SubprocessError):
        raise StoreError("Repository capture paths or metadata are unsafe or unavailable") from None


def _index(recovery_root):
    root = safe_path(recovery_root)
    index = read_json(root / "repositories/index.json", max_bytes=1024 * 1024)
    if (not isinstance(index, dict) or set(index) != {"format", "repositories", "gaps"}
            or index["format"] != _FORMAT or not isinstance(index["repositories"], list)
            or len(index["repositories"]) > MAX_REPOSITORIES or not isinstance(index["gaps"], list)):
        raise StoreError("Unsupported repository recovery index")
    seen = set()
    fields = {"role", "kind", "origin", "commit", "branch", "dirty_count", "untracked_count",
              "bytes", "bundle", "sha256"}
    for item in index["repositories"]:
        if not isinstance(item, dict) or set(item) != fields:
            raise StoreError("Invalid repository recovery entry")
        role = _role(item["role"])
        if role in seen or item["bundle"] != "repositories/" + role + ".bundle":
            raise StoreError("Duplicate or unsafe repository recovery path")
        seen.add(role)
        if (item["kind"] not in {"persona", "tooling"}
                or not isinstance(item["commit"], str) or not _SHA.fullmatch(item["commit"])
                or not isinstance(item["sha256"], str) or not _DIGEST.fullmatch(item["sha256"])
                or any(type(item[name]) is not int or item[name] < 0
                       for name in ("dirty_count", "untracked_count", "bytes"))
                or not 0 < item["bytes"] <= MAX_BUNDLE_BYTES
                or (item["origin"] is not None and _origin(item["origin"]) != item["origin"])
                or (item["branch"] is not None and (not isinstance(item["branch"], str)
                    or len(item["branch"]) > 1024 or item["branch"].startswith("-")))):
            raise StoreError("Invalid repository recovery metadata")
        digest, size = _checksum(root / item["bundle"])
        if digest != item["sha256"] or size != item["bytes"]:
            raise StoreError("Repository bundle checksum or size does not match")
    return root, index


def restore_repositories(recovery_root, destination):
    """Restore committed persona repositories offline into a NEW private root.

    Does not activate skills/configuration, execute hooks or install software.
    Every branch, tag and other bundled ref is restored; HEAD is materialized.
    Existing destinations are never replaced, including on partial failure.
    """
    destination = backup._checked_path(destination, [recovery_root])
    try:
        root, index = _index(recovery_root)
        restored = []
        with backup._new_tree(destination) as staging_fd:
            working = Path(f"/proc/self/fd/{staging_fd}")
            for item in index["repositories"]:
                role = item["role"]
                os.mkdir(role, mode=0o700, dir_fd=staging_fd)
                repo = working / role
                def git(*args, allowed=(0,)):
                    return _git(repo, *args, pass_fds=(staging_fd,), allowed=allowed)

                git("init", "--quiet", "--initial-branch=restored")
                if item["branch"] is not None:
                    git("check-ref-format", "--branch", item["branch"])
                bundle = str(root / item["bundle"])
                git("bundle", "verify", bundle)
                git("fetch", "--quiet", "--no-tags", "--no-write-fetch-head", "--update-head-ok", bundle,
                    "+refs/*:refs/*", "HEAD")
                if item["branch"] is None:
                    git("checkout", "--quiet", "--detach", item["commit"])
                else:
                    found, _ = git("rev-parse", "--verify", "refs/heads/" + item["branch"])
                    if found.decode().strip() != item["commit"]:
                        raise StoreError("Repository branch does not match the captured commit")
                    git("symbolic-ref", "HEAD", "refs/heads/" + item["branch"])
                    git("reset", "--quiet", "--hard", item["commit"])
                if item["origin"] is not None:
                    git("remote", "add", "origin", item["origin"])
                restored.append({"role": role, "path": str(destination / role),
                                 "commit": item["commit"], "branch": item["branch"]})
        return {"destination": str(destination), "repositories": restored,
                "gaps": index["gaps"], "activated": False, "network_used": False}
    except (OSError, ValueError, UnicodeError, subprocess.SubprocessError):
        raise StoreError("Repository restore paths or metadata are unsafe or unavailable") from None
