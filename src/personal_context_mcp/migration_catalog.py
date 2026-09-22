"""Seed a portable repository catalog from explicit sources and host metadata.

Only candidate paths recorded by the host are inspected: no home crawl, source
content collection, network access, checkout mutation or code execution. Absolute
machine bindings remain in temporary staging and are excluded from transport.
"""

from __future__ import annotations

from collections import Counter
import hashlib
import os
from pathlib import Path
import re
import stat

from .memory_io import _parent, open_regular, read_json, safe_path, write_private
from .memory_store import StoreError, _outside_git
from .migration_repos import _git
from . import registry as repository_registry
from .registry import ROLES, register_repository


MAX_CANDIDATES = 256
MAX_INDEX_BYTES = 16 * 1024 * 1024
MAX_SEED_FILES = 1000
MAX_SEED_BYTES = 16 * 1024 * 1024
_HOST_ID = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.:-]{0,255}\Z")


def _gap(result, code, count=1):
    for existing in result["gaps"]:
        if existing["code"] == code:
            existing["count"] += count
            return
    result["gaps"].append({"code": code, "group": "repository-catalog", "count": count})


def _path(value):
    if not isinstance(value, str) or not 0 < len(value) <= 4096 or "\x00" in value:
        raise ValueError("Invalid repository candidate")
    path = Path(value)
    if not path.is_absolute():
        raise ValueError("Repository candidates must be absolute")
    return safe_path(path)


def _root(path):
    """Resolve a recorded descendant with read-only Git, no recursive search."""
    path = _path(str(path))
    if not path.is_dir():
        raise ValueError("Repository candidate is absent")
    raw, _ = _git(path, "rev-parse", "--path-format=absolute", "--show-toplevel")
    return _path(raw.decode().strip())


def _host_id(value):
    return value if isinstance(value, str) and _HOST_ID.fullmatch(value) else None


def _project_id(host_id):
    return "host-project-" + hashlib.sha256(host_id.encode()).hexdigest()[:32]


def _index(prepared, result):
    entries = [entry for entry in prepared.get("entries", [])
               if isinstance(entry, dict) and entry.get("path") == "vault/continuity/codex-index.json"]
    if not entries:
        _gap(result, "host-project-index-unavailable")
        return {"project_roots": [], "threads": []}
    if len(entries) != 1:
        raise ValueError("Ambiguous host project index")
    try:
        index = read_json(entries[0]["source"], max_bytes=MAX_INDEX_BYTES, private=True)
    except (OSError, ValueError):
        _gap(result, "host-project-index-unreadable")
        return {"project_roots": [], "threads": []}
    if (not isinstance(index, dict) or index.get("schema") != "personal-context-host-continuity/v1"
            or not isinstance(index.get("project_roots"), list) or not isinstance(index.get("threads"), list)):
        _gap(result, "host-project-index-schema-unsupported")
        return {"project_roots": [], "threads": []}
    return index


def _seed_catalog(vault, destination):
    """Copy a locked, validated private catalog while preserving authored prose."""
    with repository_registry._locked(vault) as source:
        catalog = repository_registry._read_catalog(source)
        bindings = repository_registry._read_bindings(source)
        write_private(destination / "registry/catalog.json", catalog)
        write_private(destination / ".local/repository-bindings.json", bindings)
        notes = source / ".okf"
        if not notes.exists():
            return
        safe_path(notes)
        pending, total_bytes, total_files = [notes], 0, 0
        while pending:
            directory = pending.pop()
            with _parent(directory / ".inventory") as (fd, _):
                with os.scandir(fd) as scan:
                    children = []
                    for child in scan:
                        total_files += 1
                        if total_files > MAX_SEED_FILES:
                            raise StoreError("Persistent catalog exceeds the file limit")
                        children.append((directory / child.name, child.stat(follow_symlinks=False)))
            for path, info in children:
                if stat.S_ISLNK(info.st_mode):
                    raise StoreError("Persistent catalog cannot contain symlinks")
                if stat.S_ISDIR(info.st_mode):
                    pending.append(path)
                    continue
                if not stat.S_ISREG(info.st_mode) or info.st_nlink != 1:
                    raise StoreError("Persistent catalog requires ordinary files")
                if path.suffix != ".md":
                    # The seed scope is authored OKF Markdown, not arbitrary
                    # vault data, attachments or executable helper scripts.
                    continue
                with open_regular(path, private=True) as stream:
                    before = os.fstat(stream.fileno())
                    data = stream.read(min(repository_registry.MAX_CATALOG_BYTES,
                                           MAX_SEED_BYTES - total_bytes) + 1)
                    after = os.fstat(stream.fileno())
                total_bytes += len(data)
                if (len(data) > repository_registry.MAX_CATALOG_BYTES or total_bytes > MAX_SEED_BYTES
                        or (before.st_size, before.st_mtime_ns, before.st_ctime_ns)
                        != (after.st_size, after.st_mtime_ns, after.st_ctime_ns)):
                    raise StoreError("Persistent catalog changed or exceeds the byte limit")
                write_private(destination / path.relative_to(source), data)


def stage_catalog(prepared, staging_dir, vault=None):
    """Create portable catalog artifacts for a prepared migration snapshot.

    Declared persona repositories are registered first so later work discovery
    preserves their roles. Host roots precede thread cwd fallbacks. Duplicate
    checkouts are consolidated by the registry's remote identity; source project
    associations live in a separate portable ID-only mapping.
    """
    if not isinstance(prepared, dict) or not isinstance(prepared.get("entries"), list):
        raise ValueError("Expected a prepared migration inventory")
    declared = prepared.get("repository_sources", [])
    if isinstance(declared, dict):
        declared = [{"role": role, "path": path} for role, path in declared.items()]
    if not isinstance(declared, list):
        raise ValueError("Invalid declared repository sources")
    for item in declared:
        if (not isinstance(item, dict) or not isinstance(item.get("role"), str)
                or item["role"] not in (*ROLES, "archive")):
            raise ValueError("Unsupported declared repository role; revise the work/agent inventory")
    destination = safe_path(staging_dir)
    _outside_git(destination)
    if vault is not None:
        vault = safe_path(vault)
        if destination == vault or destination.is_relative_to(vault) or vault.is_relative_to(destination):
            raise ValueError("Persistent catalog and staging paths must be separate")
    destination.mkdir(mode=0o700, parents=False, exist_ok=False)
    os.chmod(destination, 0o700)
    if vault is not None:
        _seed_catalog(vault, destination)
    result = {"entries": [], "gaps": [], "counts": {}}
    index = _index(prepared, result)
    candidates = []
    for item in declared:
        role = "context" if item.get("role") == "archive" else item.get("role")
        candidates.append((item.get("path"), role, None, True))
    for item in index["project_roots"]:
        if isinstance(item, dict):
            candidates.append((item.get("path"), "project", _host_id(item.get("project_id")), False))
    for item in index["threads"]:
        if isinstance(item, dict):
            candidates.append((item.get("cwd"), "project", _host_id(item.get("project_id")), False))
    roots, attempted, associations, receipts = {}, set(), {}, {}
    for value, role, host_project, explicit in candidates:
        if value is None:
            continue
        try:
            candidate = _path(value)
        except (OSError, ValueError, TypeError):
            _gap(result, "invalid-or-symlink-repository-candidate")
            continue
        key = (str(candidate), role if explicit else "discovered", host_project)
        if key in attempted:
            continue
        if len(attempted) >= MAX_CANDIDATES:
            _gap(result, "repository-candidate-limit-exceeded")
            break
        attempted.add(key)
        try:
            root = _root(candidate)
        except (OSError, ValueError, StoreError, UnicodeError):
            _gap(result, "repository-candidate-absent-or-unavailable")
            continue
        previous = roots.get(str(root))
        try:
            if previous:
                if explicit and previous["role"] != role:
                    _gap(result, "declared-repository-role-conflict")
                    continue
                receipt = previous
            else:
                project_id = _project_id(host_project) if role == "project" and host_project else None
                if role == "project":
                    try:
                        receipt = register_repository(root, destination, role=role, project_id=project_id)
                    except StoreError:
                        # A second checkout may share a registered persona or
                        # another host project's remote. Preserve its existing
                        # role/assignment instead of overriding that identity.
                        receipt = register_repository(root, destination, role=role)
                else:
                    receipt = register_repository(root, destination, role=role, project_id=project_id)
                roots[str(root)] = receipt
                receipts[receipt["repository_id"]] = receipt
        except (OSError, ValueError, StoreError, UnicodeError):
            _gap(result, "repository-registration-unavailable")
            continue
        if host_project:
            associations.setdefault(host_project, {})[receipt["repository_id"]] = {
                "repository_id": receipt["repository_id"], "kind": receipt["kind"],
                "project_id": receipt["project_id"]}
    # A valid empty catalog is useful even when every recorded path is absent.
    if not (destination / "registry/catalog.json").exists():
        write_private(destination / "registry/catalog.json", {"format": "personal-context-repository-catalog/v1", "repositories": []})
    if not (destination / ".okf/index.md").exists():
        write_private(destination / ".okf/index.md", b'---\nokf_version: "0.2"\n---\n# Repository context\n')
    links = {"schema": "personal-context-host-repository-links/v1", "projects": [
        {"host_project_id": project, "repositories": list(values.values())}
        for project, values in sorted(associations.items())]}
    write_private(destination / "registry/host-projects.json", links)
    # Only these registry-owned portable paths are transported. Bindings and
    # advisory locks stay local, even though the entire snapshot is private.
    portable = [destination / "registry/catalog.json", destination / "registry/host-projects.json"]
    portable.extend(sorted((destination / ".okf").rglob("*.md")))
    for source in portable:
        source = safe_path(source)
        result["entries"].append({"source": str(source),
                                  "path": str(Path("vault/catalog") / source.relative_to(destination)),
                                  "sensitivity": "sensitive", "group": "repository-catalog"})
    # Seed-only repositories remain part of the portable result even when this
    # host no longer has their checkout or no open task references them.
    final_catalog = repository_registry._read_catalog(destination)
    kinds = Counter(receipt["kind"] for receipt in final_catalog["repositories"])
    result["counts"] = {"candidate_paths": len(attempted), "repositories": len(final_catalog["repositories"]),
                         "work_repositories": kinds["project"], "persona_repositories": kinds["persona"],
                         "tooling_repositories": kinds["tooling"], "reference_repositories": kinds["reference"],
                         "host_project_associations": len(associations),
                         "portable_files": len(result["entries"])}
    return result
