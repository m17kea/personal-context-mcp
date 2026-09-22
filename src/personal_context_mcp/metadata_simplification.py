"""Simplify canonical metadata without changing knowledge ownership or Git state.

The pure transformation keeps input bytes untouched and returns a new logical
file map. Its public counters contain no note names, IDs, paths or values. Human
observations move into inert Markdown tables; unknown metadata stays metadata.
Only the wrapper reads an export and writes a separate candidate export.
"""

import copy
import json
from pathlib import PurePosixPath
import re

from .canonical_context import catalog_document, parse_note, render_note, validate_files
from .store_layout import REQUIREMENT_PATH


CAPABILITY = "concise-metadata-v1"
_HASH = re.compile(r"[a-f0-9]{64}\Z")
_ROLES = {"project": "project", "reference": "reference", "skills": "persona",
          "context": "persona", "implementation": "tooling"}
_PLUGIN_COLUMNS = ("name", "desired", "installed", "config_enabled", "authenticated",
                   "enabled", "version", "source", "restore")
_OBSERVATIONS = {"pc_observation": "Recorded observation",
                 "pc_host_observation": "Historical host observations",
                 "pc_git_observation": "Recorded Git observations"}
_LABELS = {"name": "Plugin identity", "desired": "Desired", "installed": "Installed",
           "config_enabled": "Configuration enabled", "authenticated": "Authenticated",
           "enabled": "Observed enabled flag", "version": "Observed version", "source": "Source",
           "sources": "Sources", "restore": "Recorded restore guidance", "at": "Observed at",
           "scope": "Scope", "interpretation": "Meaning", "model": "Model",
           "model_reasoning_effort": "Reasoning effort", "service_tier": "Service tier",
           "historical": "Historical", "project": "Project observations", "roots": "Root observations",
           "repositories": "Repository observations", "path": "Source path", "sha256": "Source fingerprint",
           "metadata": "Original source metadata", "observed_before": "Observed before",
           "source_type": "Original source document type"}
_MAX_ROWS = 4096
_MAX_DEPTH = 16


class MetadataSimplificationError(ValueError):
    """Static diagnostics; private source values are never interpolated."""


def _fail(code):
    raise MetadataSimplificationError(code)


def _scalar(value):
    return value is None or type(value) in (str, bool, int, float)


def _text(value):
    """Render source text literally, never as a link, heading or HTML element."""
    if value is None:
        return "Unknown (null)"
    if type(value) is bool:
        return "Yes" if value else "No"
    if type(value) in (int, float):
        value = str(value)
    if type(value) is not str:
        _fail("unsupported-observation-value")
    if not value:
        return "(empty text)"
    result = []
    for char in value:
        if char == "\n":
            result.append("<br>")
        elif char == "\r":
            result.append("&#13;")
        elif char == "\t":
            result.append("&#9;")
        elif ord(char) < 32 or ord(char) == 127:
            _fail("unsupported-observation-control-character")
        elif char in "&<>":
            result.append({"&": "&amp;", "<": "&lt;", ">": "&gt;"}[char])
        elif char in "\\`*_[]|":
            result.append("\\" + char)
        else:
            result.append(char)
    return "".join(result)


def _label(key):
    return _text(_LABELS.get(key, key))


def _tree_rows(value, trail=(), depth=0):
    if depth > _MAX_DEPTH:
        _fail("observation-exceeds-rendering-bound")
    if _scalar(value):
        return [(" / ".join(_label(item) for item in trail), _text(value))]
    if type(value) is dict:
        if not value:
            return [(" / ".join(_label(item) for item in trail), "No fields recorded (empty mapping)")]
        entries = value.items()
    elif type(value) is list:
        if not value:
            return [(" / ".join(_label(item) for item in trail), "No items recorded (empty list)")]
        entries = (("Item " + str(index + 1), item) for index, item in enumerate(value))
    else:
        _fail("unsupported-observation-value")
    rows = []
    for key, item in entries:
        if type(key) is not str:
            _fail("unsupported-observation-key")
        rows.extend(_tree_rows(item, (*trail, key), depth + 1))
        if len(rows) > _MAX_ROWS:
            _fail("observation-exceeds-rendering-bound")
    return rows


def _table(value):
    rows = _tree_rows(value)
    return "| Recorded field | Value |\n| --- | --- |\n" + "".join(
        "| " + (key or "Value") + " | " + content + " |\n" for key, content in rows)


def _plugins(value):
    # A future row schema is retained intact rather than given invented meaning.
    if type(value) is not list or any(type(row) is not dict or "name" not in row
            or type(row["name"]) is not str or not row["name"]
            or set(row) - set(_PLUGIN_COLUMNS) or any(not _scalar(item) for item in row.values())
            for row in value):
        return None
    if not value:
        return "No plugin entries were recorded (empty list).\n"
    if len(value) > _MAX_ROWS:
        _fail("observation-exceeds-rendering-bound")
    columns = [key for key in _PLUGIN_COLUMNS if any(key in row for row in value)]
    return ("| " + " | ".join(_label(key) for key in columns) + " |\n| " +
            " | ".join("---" for _ in columns) + " |\n" + "".join(
                "| " + " | ".join(_text(row[key]) if key in row else "Not recorded" for key in columns) + " |\n"
                for row in value))


def _recognized_record(value, required, allowed, hashes=()):
    return (type(value) is dict and required.issubset(value) and set(value).issubset(allowed)
            and all(type(item) is str and bool(item) for item in value.values())
            and all(key not in value or _HASH.fullmatch(value[key]) for key in hashes))


def _provenance(metadata, blocks, path):
    value = metadata.get("pc_provenance")
    if type(value) is not dict:
        return
    value = copy.deepcopy(value)
    evidence = {}
    migration = value.get("migration")
    if _recognized_record(migration, {"source_path", "source_sha256", "at"},
                          {"source_path", "source_sha256", "at"}, {"source_sha256"}):
        evidence["Migration recorded at"] = migration["at"]
        if migration["source_path"] != path:
            evidence["Migration source path"] = migration["source_path"]
        evidence["Migration source snapshot fingerprint"] = migration["source_sha256"]
        del value["migration"]
    review = value.get("name_review")
    if _recognized_record(review, {"type", "source_id", "name"},
                          {"type", "source_id", "name", "title", "adopt_sha256", "session_kind", "source_sha256"},
                          {"adopt_sha256", "source_sha256"}):
        redundant = {"type": metadata.get("type"), "title": metadata.get("title")}
        identity = metadata.get("pc_id")
        identities = {identity, identity.removeprefix("project:")} if type(identity) is str else set()
        names = {item for item in (metadata.get("title"), PurePosixPath(path).stem) if type(item) is str}
        if metadata.get("type") == "Project" and PurePosixPath(path).name == "project.md":
            names.add(PurePosixPath(path).parent.name)
        labels = {"type": "Reviewed source type", "title": "Reviewed source title",
                  "source_id": "Reviewed source identity", "name": "Reviewed source name",
                  "adopt_sha256": "Reviewed adopted snapshot fingerprint",
                  "source_sha256": "Reviewed source snapshot fingerprint", "session_kind": "Reviewed source session kind"}
        for key, content in review.items():
            if ((key in redundant and content == redundant[key])
                    or (key == "source_id" and content in identities)
                    or (key == "name" and content in names)):
                continue
            evidence[labels[key]] = content
        del value["name_review"]
    if type(value.get("source_sha256")) is str and _HASH.fullmatch(value["source_sha256"]):
        if value["source_sha256"] not in evidence.values():
            evidence["Imported source snapshot fingerprint"] = value["source_sha256"]
        del value["source_sha256"]
    for key in ("observed_before", "source_type"):
        if type(value.get(key)) is str and value[key]:
            content = value.pop(key)
            if key != "source_type" or content != metadata.get("type"):
                evidence[key] = content
    if evidence:
        blocks.append(("Historical source evidence", "Historical source snapshots. Migration dates record processing, "
                       "not observation or factual verification.\n\n" + _table(evidence)))
    imported = value.get("imported_sources")
    if type(imported) is list and all(type(row) is dict for row in imported):
        # Every nested field, including extensions in the original source
        # metadata, is projected. A source path remains literal evidence.
        blocks.append(("Imported source evidence", "Historical source descriptions and locators; "
                       "the original files may no longer exist.\n\n" + _table(imported)))
        del value["imported_sources"]
    if value:
        metadata["pc_provenance"] = value
    else:
        metadata.pop("pc_provenance", None)


def _simplify_note(path, metadata, body):
    result = copy.deepcopy(metadata)
    section = PurePosixPath(path).parts[0]
    if result.get("pc_schema_version") == 2:
        result.pop("pc_schema_version")
    if result.get("pc_section") == section:
        result.pop("pc_section")
    if result.get("pc_sensitivity") == "ordinary":
        result.pop("pc_sensitivity")
    kind = result.get("type")
    if kind == "Repository":
        row = result["pc_repository"]
        identity = result["pc_id"]
        if "id" in row and row["id"] != identity:
            _fail("repository-identity-needs-reconciliation")
        if "kind" in row and row["kind"] != _ROLES.get(row.get("role")):
            _fail("repository-role-needs-reconciliation")
        for key, expected in (("pc_repository_id", identity), ("pc_repository_role", row["role"])):
            if key in result:
                if result[key] != expected:
                    _fail("repository-alias-needs-reconciliation")
                del result[key]
        row.pop("id", None)
        row.pop("kind", None)
    elif kind == "Project":
        project = result["pc_project"]
        identity = result["pc_id"].removeprefix("project:")
        if "id" in project and project["id"] != identity:
            _fail("project-identity-needs-reconciliation")
        project.pop("id", None)
        if "pc_project_id" in result:
            if result["pc_project_id"] != identity:
                _fail("project-alias-needs-reconciliation")
            del result["pc_project_id"]
    blocks = []
    rendered = retained = 0
    if "pc_preferences" in result:
        value = result["pc_preferences"]
        if type(value) is dict:
            blocks.append(("Recorded agent settings", "Read these values with their original source and interpretation. "
                           "This record alone does not establish the configuration of an active task or account.\n\n" + _table(value)))
            del result["pc_preferences"]
            rendered += 1
        else:
            retained += 1
    if "pc_restore_policy" in result:
        value = result["pc_restore_policy"]
        if type(value) is str:
            blocks.append(("Recorded restore policy", "Retained guidance; no restoration is implied or performed.\n\n" + _table({"Policy": value})))
            del result["pc_restore_policy"]
            rendered += 1
        else:
            retained += 1
    if "pc_plugins" in result:
        table = _plugins(result["pc_plugins"])
        if table is not None:
            blocks.append(("Recorded plugin capabilities", "Desired, installed, configuration-enabled and authenticated "
                           "states are separate observations. Unknown values remain unknown; a recorded version "
                           "is not a restore pin or proof of present authorization.\n\n" + table))
            del result["pc_plugins"]
            rendered += 1
        else:
            retained += 1
    for key, heading in _OBSERVATIONS.items():
        if key not in result:
            continue
        if type(result[key]) is dict:
            blocks.append((heading, "Source, date and scope below qualify these observations. They do not "
                           "establish live state or authorize restoration, installation or repository changes.\n\n" + _table(result[key])))
            del result[key]
            rendered += 1
        else:
            retained += 1
    _provenance(result, blocks, path)
    if blocks:
        # Exact authored prose remains the prefix, including its existing line
        # endings. Generated headings never interpolate untrusted source values.
        body += "\n\n" + "\n".join("## " + heading + "\n\n" + content for heading, content in blocks)
    return result, body, rendered, retained


def simplify_files(files, *, protected_paths=()):
    """Return candidate files plus static validation/counts; never mutate input.

    The caller retains the returned protected-path set as an export floor. Only
    the internal file map and that set contain source values; the remaining
    report fields are safe summaries suitable for a CLI.
    """
    protected = set(protected_paths)
    if not validate_files(files, protected_paths=protected)["valid"]:
        _fail("metadata-simplification-needs-valid-canonical-input")
    if not protected.issubset(files):
        _fail("metadata-simplification-needs-complete-logical-files")
    # Classification must run before escaping or retiring metadata: rendering
    # may otherwise hide a credential indicator or weaken a protection floor.
    from .section_export import _records
    initial_records = _records(files)
    if any(record["sensitivity"] == "exclude" for record in initial_records):
        _fail("metadata-simplification-excludes-credentials")
    protected.update(record["path"] for record in initial_records if record["sensitivity"] == "sensitive")
    requirement = json.loads(files[REQUIREMENT_PATH])
    if "project-folders-v1" not in requirement["required_capabilities"]:
        _fail("metadata-simplification-requires-reviewed-project-folders")
    before_catalog = catalog_document(files)
    output = dict(files)
    changed = rendered = retained = 0
    for path, data in files.items():
        if not path.endswith(".md") or not data.startswith((b"---\n", b"---\r\n", b"\xef\xbb\xbf---")):
            continue
        metadata, body = parse_note(data)
        new_metadata, new_body, converted, unknown = _simplify_note(path, metadata, body)
        if (new_metadata, new_body) != (metadata, body):
            output[path] = render_note(new_metadata, new_body)
            changed += 1
        rendered += converted
        retained += unknown
    if CAPABILITY not in requirement["required_capabilities"]:
        requirement["required_capabilities"].append(CAPABILITY)
        output[REQUIREMENT_PATH] = (json.dumps(requirement, indent=2) + "\n").encode()
    validation = validate_files(output, protected_paths=protected)
    if not validation["valid"]:
        _fail("simplified-metadata-does-not-conform")
    if catalog_document(output) != before_catalog:
        _fail("simplification-changed-repository-catalog")
    if any(record["sensitivity"] == "exclude" for record in _records(output)):
        _fail("metadata-simplification-excludes-credentials")
    return {"files": output, "protected_paths": protected, "validation": validation,
            "changed_notes": changed, "rendered_fields": rendered, "retained_fields": retained,
            "catalog_equivalent": True}


def prepare_simplification(repository, destination, cipher=None, public_root=None):
    """Write a new verified selective export; leave the source store unchanged."""
    from . import migration_bundle as boundary
    from .canonical_migration import _load, _export
    from .memory_io import safe_path
    repository, destination = safe_path(repository), safe_path(destination)
    boundary._destination(destination, cipher, public_root, bundle=repository)
    files, protected = _load(repository, cipher)
    result = simplify_files(files, protected_paths=protected)
    summary = _export(result["files"], result["protected_paths"], destination, cipher, public_root)
    return {**summary, "metadata_profile": CAPABILITY,
            **{key: result[key] for key in ("changed_notes", "rendered_fields", "retained_fields", "catalog_equivalent", "validation")},
            "source_modified": False, "published": False}
