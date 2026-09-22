"""Organise existing canonical Projects without inventing work or ownership.

The pure transformation preserves concept identity and authored content. Only
explicit Project types become project hubs; historical References move beneath
a hub only when their exact repository bindings establish one unambiguous owner.
The export entry point publishes a new candidate and never changes its source.
"""

import json
from pathlib import PurePosixPath
import posixpath
from urllib.parse import unquote, urlsplit

from .store_layout import REQUIREMENT_PATH
from . import migration_bundle as boundary
from .canonical_context import catalog_document, parse_note, project_record, render_note, validate_files
from .context_links import rewrite_links
from .memory_io import safe_path


CAPABILITY = "project-folders-v1"


def _fail(code):
    raise ValueError(code)


def _notes(files):
    notes = {}
    for path, data in files.items():
        if path.endswith(".md") and PurePosixPath(path).name not in ("index.md", "log.md"):
            notes[path] = parse_note(data)[0]
    return notes


def _source_owner(metadata, projects, repositories):
    """Return a unique declared owner, or leave unassigned evidence untouched."""
    observation = metadata.get("pc_host_observation")
    if not isinstance(observation, dict) or not isinstance(observation.get("repositories"), list):
        return None
    owners = set()
    for host in observation["repositories"]:
        if not isinstance(host, dict) or not isinstance(host.get("repositories"), list):
            return None
        for binding in host["repositories"]:
            if not isinstance(binding, dict):
                return None
            if binding.get("kind") != "project":
                continue
            repository_id, project_id = binding.get("repository_id"), binding.get("project_id")
            if not isinstance(repository_id, str) or not isinstance(project_id, str):
                return None
            repository = repositories.get(repository_id)
            project = projects.get(project_id)
            if (repository is None or project is None or repository.get("kind") != "project"
                    or repository.get("project_id") != project_id
                    or repository_id not in project_record(project["metadata"])["repository_ids"]):
                return None
            owners.add(project_id)
    return next(iter(owners)) if len(owners) == 1 else None


def _has_context_link(path, body):
    from .canonical_context import _links
    wanted = posixpath.dirname(path) + "/context/index.md"
    for raw, _source in _links({}, body):
        parsed = urlsplit(raw)
        if parsed.scheme or parsed.netloc or not parsed.path:
            continue
        link = unquote(parsed.path)
        target = posixpath.normpath(link.lstrip("/") if link.startswith("/") else
                                  posixpath.join(posixpath.dirname(path), link))
        if target == wanted:
            return True
    return False


def organise_files(files, *, protected_paths=()):
    """Return a validated new logical map; never mutate input bytes or metadata."""
    files = dict(files)
    protected = set(protected_paths)
    if not protected.issubset(files) or not validate_files(files, protected_paths=protected)["valid"]:
        _fail("project-layout-requires-valid-canonical-context")
    catalog = catalog_document(files)
    notes = _notes(files)
    projects, moves = {}, {}
    for path, metadata in notes.items():
        if metadata.get("type") != "Project":
            continue
        parts = PurePosixPath(path).parts
        if len(parts) == 2 and parts[0] == "projects":
            folder = "projects/" + PurePosixPath(path).stem
            target = folder + "/project.md"
            moves[path] = target
        elif len(parts) == 3 and parts[0] == "projects" and parts[2] == "project.md":
            folder, target = "projects/" + parts[1], path
        else:
            _fail("project-hub-location-needs-explicit-review")
        identity = project_record(metadata)["id"]
        projects[identity] = {"path": path, "target": target, "folder": folder, "metadata": metadata}
    repositories = {row["id"]: row for row in catalog["repositories"]}
    assigned = {}
    for path, metadata in notes.items():
        if metadata.get("type") != "Reference" or len(PurePosixPath(path).parts) != 2 or not path.startswith("projects/"):
            continue
        owner = _source_owner(metadata, projects, repositories)
        if owner is None:
            continue
        if metadata.get("pc_project_id", owner) != owner:
            _fail("source-context-has-conflicting-project-ownership")
        moves[path] = projects[owner]["folder"] + "/context/" + PurePosixPath(path).name
        assigned[path] = owner
    targets = [moves.get(path, path) for path in files]
    if len(set(targets)) != len(targets):
        _fail("project-layout-destination-collision")
    # A proposed file must not occupy a directory containing existing records.
    names = set(targets)
    if any(any(parent.as_posix() in names for parent in PurePosixPath(path).parents
               if parent.as_posix() != ".") for path in names):
        _fail("project-layout-file-directory-collision")
    output = {}
    output_protected = {moves.get(path, path) for path in protected}
    for old, data in files.items():
        path = moves.get(old, old)
        if old.endswith(".md"):
            data = rewrite_links(data, old, path, moves)
            if data.startswith((b"---\n", b"---\r\n", b"\xef\xbb\xbf---")):
                metadata, body = parse_note(data)
                changed = False
                for relation in metadata.get("pc_relations", []):
                    if relation["target"] in moves:
                        relation["target"] = moves[relation["target"]]
                        changed = True
                if old in assigned:
                    metadata["pc_project_id"] = assigned[old]
                    changed = True
                if changed:
                    data = render_note(metadata, body)
        output[path] = data
    for project in projects.values():
        folder = project["folder"]
        metadata, body = parse_note(output[project["target"]])
        if not _has_context_link(project["target"], body):
            body += ("\n" if body.endswith("\n") else "\n\n") + "[Project context](context/index.md)\n"
            output[project["target"]] = render_note(metadata, body)
        output.setdefault(folder + "/index.md", (
            "# Project\n\n[Project goals and design](project.md)\n\n"
            "[Project context](context/index.md)\n\n[All projects](../index.md)\n").encode())
        output.setdefault(folder + "/context/index.md", (
            "# Project context\n\nKeep sourced notes, evidence and project-wide or repo-free knowledge here, "
            "including after repositories are added. Repository-specific implementation decisions belong "
            "in that repository's OKF. The project note owns the goals and repository membership.\n\n"
            "[Project goals and design](../project.md)\n\n[Project folder](../index.md)\n").encode())
    requirement = json.loads(output[REQUIREMENT_PATH])
    if CAPABILITY not in requirement["required_capabilities"]:
        requirement["required_capabilities"].append(CAPABILITY)
        output[REQUIREMENT_PATH] = (json.dumps(requirement, indent=2) + "\n").encode()
    validation = validate_files(output, protected_paths=output_protected)
    if not validation["valid"]:
        _fail("organised-project-context-does-not-conform")
    # New navigation can disclose a protected project path even with a generic
    # label. Close protection across both generated and existing references.
    from .section_export import _records, _propagate_records
    records = _records(output)
    for record in records:
        if record["path"] in output_protected and record["sensitivity"] == "ordinary":
            record["sensitivity"] = "sensitive"
    _propagate_records(records, output)
    if any(record["sensitivity"] == "exclude" for record in records):
        _fail("project-context-contains-excluded-credentials")
    output_protected.update(record["path"] for record in records if record["sensitivity"] == "sensitive")
    validation = validate_files(output, protected_paths=output_protected)
    if not validation["valid"] or catalog_document(output) != catalog:
        _fail("project-layout-changed-canonical-ownership")
    return {"files": output, "protected_paths": output_protected,
            "moves": moves, "validation": validation}


def prepare_layout(repository, destination, cipher=None, public_root=None):
    """Write a new selective export; source, Git and native chats stay intact."""
    from .canonical_migration import _load, _export
    repository, destination = safe_path(repository), safe_path(destination)
    boundary._destination(destination, cipher, public_root, bundle=repository)
    files, protected = _load(repository, cipher)
    organised = organise_files(files, protected_paths=protected)
    summary = _export(organised["files"], organised["protected_paths"], destination, cipher, public_root)
    return {**summary, "layout": CAPABILITY, "moved_records": len(organised["moves"]),
            "source_modified": False, "published": False, "validation": organised["validation"]}
