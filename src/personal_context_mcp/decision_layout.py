"""Move reviewed Decisions to their owners without making a second authority.

Review data is private, inert input. This transformation preserves stable IDs,
unknown metadata and sensitivity, and writes only a separate candidate export.
"""

import hashlib
import json
from pathlib import PurePosixPath
import posixpath
import re

from .store_layout import REQUIREMENT_PATH
from .canonical_context import catalog_document, parse_note, render_note, validate_files, _source_locator
from .context_links import rewrite_links, _rewrite_target
from .memory_io import read_json, safe_path
from .memory_store import _outside_git

CAPABILITY = "owned-decisions-v1"
REVIEW_FORMAT = "personal-context-decision-layout-review/v1"
INDEX = "decisions/index.md"
_REQUIRED = {"canonical-okf-v1", "project-folders-v1", "distilled-context-v1"}
_BOILERPLATE = {
    "# Decisions",
    "Canonical records maintained through the Personal Context plugin.",
    "Sensitive records are available in the separate private Markdown vault.",
    "[Personal Context](../index.md)",
}


def _fail(code):
    raise ValueError(code)


def _hash(data):
    return hashlib.sha256(data).hexdigest()


def _path(path):
    return (type(path) is str and bool(path) and not path.startswith("/")
            and "\\" not in path and all(part not in {"", ".", ".."} for part in path.split("/"))
            and not any(ord(char) < 32 or ord(char) == 127 for char in path))


def _review_hash(files, path, digest):
    if (not _path(path) or type(digest) is not str or not re.fullmatch(r"[a-f0-9]{64}", digest)
            or path not in files or _hash(files[path]) != digest):
        _fail("decision-layout-review-is-stale-or-invalid")


def _empty_navigation(data, moves):
    """Only known generated prose and links to the relocated records are retired."""
    try:
        lines = data.decode("utf-8").splitlines()
    except UnicodeError:
        return False
    if not lines or lines[0] != "# Decisions":
        return False
    for line in lines:
        if not line.strip() or line in _BOILERPLATE:
            continue
        match = re.fullmatch(r"- \[[^\[\]\r\n]+\]\(([^\s()]+)\)", line)
        if not match or posixpath.normpath(posixpath.join("decisions", match[1])) not in moves:
            return False
    return True


def organise_files(files, *, protected_paths=(), review=None):
    """Prepare a complete reviewed move; leave input mappings and bytes intact."""
    files = dict(files)
    protected = set(protected_paths)
    if not protected.issubset(files) or not validate_files(files, protected_paths=protected)["valid"]:
        _fail("decision-layout-requires-valid-canonical-context")
    requirement = json.loads(files[REQUIREMENT_PATH])
    capabilities = set(requirement["required_capabilities"])
    if CAPABILITY in capabilities:
        if review is not None:
            _fail("decision-layout-already-applied-review-is-obsolete")
        return {"files": files, "protected_paths": protected, "moves": {}, "removed": [],
                "validation": validate_files(files, protected_paths=protected)}
    if not _REQUIRED.issubset(capabilities):
        _fail("decision-layout-requires-project-folders-and-distilled-context")
    if (type(review) is not dict or set(review) != {"format", "moves", "replacements", "retire"}
            or review["format"] != REVIEW_FORMAT
            or any(type(review[field]) is not dict for field in ("moves", "replacements", "retire"))):
        _fail("decision-layout-needs-exact-private-review")
    moves, bindings = {}, {}
    for old, row in review["moves"].items():
        if (type(row) is not dict or not {"destination", "sha256"}.issubset(row)
                or set(row) - {"destination", "sha256", "project_id", "task_id"}):
            _fail("invalid-decision-move")
        _review_hash(files, old, row["sha256"])
        target = row["destination"]
        if (not old.startswith("decisions/") or PurePosixPath(old).name in {"index.md", "log.md"}
                or not _path(target) or not target.endswith(".md")
                or target.split("/")[0] not in {"persona", "agents", "projects", "tasks"}
                or PurePosixPath(target).name in {"index.md", "log.md"}):
            _fail("invalid-decision-owner-destination")
        metadata, _body = parse_note(files[old])
        if metadata.get("type") != "Decision":
            _fail("non-decision-content-needs-separate-curation")
        section = target.split("/")[0]
        expected = {"project_id"} if section == "projects" else {"task_id"} if section == "tasks" else set()
        if set(row) - {"destination", "sha256"} != expected:
            _fail("decision-needs-explicit-owner-binding")
        for name in expected:
            if type(row[name]) is not str or not row[name] or metadata.get("pc_" + name, row[name]) != row[name]:
                _fail("decision-owner-binding-conflicts")
        if any("pc_" + name in metadata for name in {"project_id", "task_id"} - expected):
            _fail("decision-owner-binding-conflicts")
        moves[old] = target
        bindings[old] = {"pc_" + name: row[name] for name in expected}
    if set(review["retire"]) != {INDEX}:
        _fail("decision-layout-only-retires-section-navigation")
    _review_hash(files, INDEX, review["retire"][INDEX])
    if not _empty_navigation(files[INDEX], moves):
        _fail("decision-index-contains-authored-or-unresolved-content")
    if {path for path in files if path.startswith("decisions/")} != set(moves) | {INDEX}:
        _fail("every-retained-decision-needs-an-explicit-owner")
    targets = [moves.get(path, path) for path in files if path != INDEX]
    if len(set(targets)) != len(targets):
        _fail("decision-layout-destination-collision")
    names = set(targets)
    if any(any(parent.as_posix() in names for parent in PurePosixPath(path).parents
               if parent.as_posix() != ".") for path in names):
        _fail("decision-layout-file-directory-collision")

    edited = dict(files)
    for old, row in review["replacements"].items():
        if type(row) is not dict or "sha256" not in row:
            _fail("invalid-decision-layout-replacement")
        _review_hash(files, old, row["sha256"])
        if old == INDEX or not old.endswith(".md"):
            _fail("decision-layout-replacement-outside-notes")
        if PurePosixPath(old).name == "index.md":
            if set(row) != {"sha256", "text"} or type(row["text"]) is not str:
                _fail("invalid-decision-navigation-replacement")
            edited[old] = row["text"].encode("utf-8")
        else:
            if old not in moves or set(row) != {"sha256", "body"} or type(row["body"]) is not str:
                _fail("invalid-decision-body-replacement")
            metadata, _body = parse_note(files[old])
            edited[old] = render_note(metadata, row["body"])
    output = {}
    target_moves = sorted(((old, new, False) for old, new in moves.items()),
                          key=lambda item: len(item[0]), reverse=True)
    for old, data in edited.items():
        if old == INDEX:
            continue
        path = moves.get(old, old)
        if old.endswith(".md"):
            original_data = data
            data = rewrite_links(data, old, path, moves)
            if data.startswith((b"---\n", b"---\r\n", b"\xef\xbb\xbf---")):
                rewritten_metadata, body = parse_note(data)
                # A field named resource in opaque/historical metadata is not
                # an active source link. Rebase only the declared sources.
                metadata, _old_body = parse_note(original_data)
                sources = metadata.get("sources", [])
                if type(sources) is list:
                    for source in sources:
                        if (type(source) is dict and type(source.get("resource")) is str
                                and _source_locator(source["resource"])):
                            source["resource"] = _rewrite_target(
                                source["resource"], old, path, target_moves, resource=True)
                changed = metadata != rewritten_metadata
                if old in moves:
                    if "pc_section" in metadata:
                        metadata["pc_section"] = path.split("/")[0]
                    metadata.update(bindings[old])
                    changed = True
                for relation in metadata.get("pc_relations", []):
                    if relation["target"] in moves:
                        relation["target"] = moves[relation["target"]]
                        changed = True
                previous = metadata.get("pc_implementation_superseded_by")
                if type(previous) is str and previous in moves:
                    metadata["pc_implementation_superseded_by"] = moves[previous]
                    changed = True
                if changed:
                    data = render_note(metadata, body)
        output[path] = data
    requirement["required_capabilities"].append(CAPABILITY)
    output[REQUIREMENT_PATH] = (json.dumps(requirement, indent=2) + "\n").encode()
    output_protected = {moves.get(path, path) for path in protected if path != INDEX}
    validation = validate_files(output, protected_paths=output_protected)
    if not validation["valid"] or catalog_document(output) != catalog_document(files):
        _fail("owned-decision-context-does-not-conform")
    # Apply the same sensitivity closure as a normal section export. Navigation
    # linking to protected records is protected too; credentials cannot be added.
    from .section_export import _records, _propagate_records
    records = _records(output)
    for record in records:
        if record["path"] in output_protected and record["sensitivity"] == "ordinary":
            record["sensitivity"] = "sensitive"
    _propagate_records(records, output)
    if any(record["sensitivity"] == "exclude" for record in records):
        _fail("decision-context-contains-excluded-credentials")
    output_protected.update(record["path"] for record in records if record["sensitivity"] == "sensitive")
    return {"files": output, "protected_paths": output_protected, "moves": moves, "removed": [INDEX],
            "validation": validate_files(output, protected_paths=output_protected)}


def prepare_layout(repository, destination, cipher=None, public_root=None, review=None):
    """Publish a separate selective export; never overwrite source or Git state."""
    from .canonical_migration import _load, _export
    from .migration_bundle import _destination
    repository, destination = safe_path(repository), safe_path(destination)
    _destination(destination, cipher, public_root, bundle=repository)
    files, protected = _load(repository, cipher)
    document = None
    if review is not None:
        review = safe_path(review)
        _outside_git(review)
        document = read_json(review, private=True, max_bytes=8 * 1024 * 1024)
    result = organise_files(files, protected_paths=protected, review=document)
    summary = _export(result["files"], result["protected_paths"], destination, cipher, public_root)
    return {**summary, "layout": CAPABILITY, "moved_records": len(result["moves"]),
            "source_modified": False, "published": False, "validation": result["validation"]}
