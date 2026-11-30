"""Validate the canonical OKF store without reading a filesystem or mutating data.

Canonical Markdown owns durable repository/project state. Protected plaintext may
be supplied in memory for the same validation; reports never include its metadata.
This module does not classify content, decrypt it, write files or execute links.
"""

from collections.abc import Mapping
import copy
import json
from pathlib import PurePosixPath
import posixpath
import re
from urllib.parse import unquote, urlsplit

import yaml

from .store_layout import REQUIREMENT_PATH


SECTIONS = ("persona", "agents", "projects", "repositories", "tasks", "decisions", "conversations")
DISTILLED_SECTIONS = tuple(section for section in SECTIONS if section != "conversations")
OWNER_SECTIONS = tuple(section for section in DISTILLED_SECTIONS if section != "decisions")
MAX_NOTE_BYTES = 2 * 1024 * 1024
MAX_METADATA_BYTES = 256 * 1024
MAX_FILES = 10000
_ID = re.compile(r"[A-Za-z0-9][A-Za-z0-9._:-]{0,255}\Z")
_REPO_ID = re.compile(r"repo-[a-f0-9]{64}\Z")
_PROJECT_ID = re.compile(r"[a-z0-9][a-z0-9-]{0,79}\Z")
_SHA = re.compile(r"(?:[a-f0-9]{40}|[a-f0-9]{64})\Z")
_NAME = re.compile(r"[a-z0-9]+(?:-[a-z0-9]+)*\Z")
_RANDOM = re.compile(r"(?:^|-)(?:[a-f0-9]{12,}|(?=[a-f0-9]{8,}(?:-|$))(?=[^-]*[0-9])(?=[^-]*[a-f])[a-f0-9]+)(?:-|$)")
_UUID = re.compile(r"[a-f0-9]{8}-[a-f0-9]{4}-[a-f0-9]{4}-[a-f0-9]{4}-[a-f0-9]{12}")
_REPOSITORY_FIELDS = {"id", "kind", "role", "origin", "name", "commit", "branch", "project_id", "dirty_count", "untracked_count"}
REPOSITORY_KINDS = {"project": "project", "reference": "reference", "skills": "persona", "context": "persona", "implementation": "tooling"}
_TYPE_SECTIONS = {"Repository": "repositories", "Project": "projects", "Task": "tasks", "Conversation": "conversations", "Decision": "decisions"}
_ROOT_FILES = {"index.md", "README.md", "AGENTS.md", "log.md", ".gitignore"}
_METADATA_FILES = {REQUIREMENT_PATH, ".metadata/README.md", ".metadata/index.md"}


class CanonicalContextError(ValueError):
    """Only a stable public diagnostic code; never source text or metadata."""

    def __init__(self, code):
        self.code = code
        super().__init__(code)


class _Loader(yaml.SafeLoader):
    def __init__(self, stream):
        super().__init__(stream)
        self._level = 0

    def compose_node(self, parent, index):
        if self.check_event(yaml.AliasEvent):
            raise CanonicalContextError("yaml-alias-not-supported")
        self._level += 1
        try:
            if self._level > 40:
                raise CanonicalContextError("metadata-too-deep")
            return super().compose_node(parent, index)
        finally:
            self._level -= 1


def _mapping(loader, node, deep=False):
    result = {}
    for key_node, value_node in node.value:
        key = loader.construct_object(key_node, deep=True)
        if type(key) is not str or key in result:
            raise CanonicalContextError("duplicate-or-invalid-metadata-key")
        result[key] = loader.construct_object(value_node, deep=True)
    return result


# Dates stay portable strings, and unknown metadata is not silently converted to
# process-specific Python date objects. Never mutate PyYAML's global resolvers.
_Loader.yaml_implicit_resolvers = {
    key: [(tag, expression) for tag, expression in entries
          if tag != "tag:yaml.org,2002:timestamp"]
    for key, entries in yaml.SafeLoader.yaml_implicit_resolvers.items()
}
_Loader.add_constructor(yaml.resolver.BaseResolver.DEFAULT_MAPPING_TAG, _mapping)


def _plain(value, level=0):
    if level > 40:
        return False
    if value is None or type(value) in (str, bool, int):
        return True
    if type(value) is float:
        return value == value and value not in (float("inf"), float("-inf"))
    if type(value) is list:
        return all(_plain(item, level + 1) for item in value)
    if type(value) is dict:
        return all(type(key) is str and _plain(item, level + 1) for key, item in value.items())
    return False


def parse_note(data):
    """Parse typed-note frontmatter safely, preserving unknown portable fields."""
    if type(data) is not bytes or len(data) > MAX_NOTE_BYTES:
        raise CanonicalContextError("invalid-note-size-or-type")
    try:
        text = data.decode("utf-8-sig")
    except UnicodeError:
        raise CanonicalContextError("invalid-note-encoding") from None
    if "\x00" in text:
        raise CanonicalContextError("invalid-note-encoding")
    lines = text.splitlines(keepends=True)
    if not lines or lines[0].rstrip("\r\n") != "---":
        raise CanonicalContextError("missing-frontmatter")
    end = next((i for i, line in enumerate(lines[1:], 1) if line.rstrip("\r\n") == "---"), None)
    if end is None:
        raise CanonicalContextError("unclosed-frontmatter")
    header = "".join(lines[1:end])
    if len(header.encode()) > MAX_METADATA_BYTES:
        raise CanonicalContextError("metadata-too-large")
    try:
        metadata = yaml.load(header, Loader=_Loader)
    except CanonicalContextError:
        raise
    except (yaml.YAMLError, ValueError, TypeError, RecursionError):
        raise CanonicalContextError("invalid-yaml") from None
    if type(metadata) is not dict or not _plain(metadata):
        raise CanonicalContextError("unsupported-metadata-type")
    return metadata, "".join(lines[end + 1:])


class _Dumper(yaml.SafeDumper):
    def ignore_aliases(self, data):
        return True


def render_note(metadata, body):
    """Render metadata without dropping unknown fields or rewriting the body."""
    if type(metadata) is not dict or not _plain(metadata) or type(body) is not str:
        raise CanonicalContextError("unsupported-metadata-type")
    try:
        header = yaml.dump(metadata, Dumper=_Dumper, sort_keys=False, allow_unicode=True)
        result = ("---\n" + header + "---\n" + body).encode()
    except (yaml.YAMLError, UnicodeError, ValueError, TypeError, RecursionError):
        raise CanonicalContextError("invalid-note-encoding") from None
    if len(header.encode()) > MAX_METADATA_BYTES or len(result) > MAX_NOTE_BYTES:
        raise CanonicalContextError("invalid-note-size-or-type")
    # This also detects values whose serialization would violate the input rules.
    parse_note(result)
    return result


def _json(data):
    def pairs(items):
        value = {}
        for key, item in items:
            if key in value:
                raise CanonicalContextError("duplicate-json-key")
            value[key] = item
        return value
    if type(data) is not bytes or len(data) > MAX_METADATA_BYTES:
        raise CanonicalContextError("invalid-plugin-requirement")
    try:
        return json.loads(data, object_pairs_hook=pairs)
    except (ValueError, UnicodeError, TypeError, RecursionError):
        raise CanonicalContextError("invalid-plugin-requirement") from None


def is_canonical(files):
    """Detect the declared profile; this does not validate its contents."""
    try:
        requirement = _json(files[REQUIREMENT_PATH])
        return (type(requirement) is dict
                and requirement.get("format") == "personal-context-plugin-requirement/v1"
                and requirement.get("plugin") == "personal-context"
                and type(requirement.get("required_capabilities")) is list
                and "canonical-okf-v1" in requirement["required_capabilities"])
    except (CanonicalContextError, KeyError, TypeError):
        return False


def active_sections(files):
    """Return the explicitly declared section set, retaining legacy compatibility."""
    if is_canonical(files):
        requirement = _json(files[REQUIREMENT_PATH])
        if "owned-decisions-v1" in requirement["required_capabilities"]:
            return OWNER_SECTIONS
        if "distilled-context-v1" in requirement["required_capabilities"]:
            return DISTILLED_SECTIONS
    return SECTIONS


def concise_profile(files):
    """The bundle contract opts into derived note fields, never missing fields alone."""
    return is_canonical(files) and "concise-metadata-v1" in _json(files[REQUIREMENT_PATH])["required_capabilities"]


def _path(value):
    return (type(value) is str and bool(value) and len(value) <= 1024
            and "\\" not in value and not value.startswith("/")
            and all(part not in ("", ".", "..") for part in value.split("/"))
            and not any(ord(char) < 32 or ord(char) == 127 for char in value))


def _readable(path):
    parts = PurePosixPath(path).parts[1:]
    for part in parts:
        name = part[:-3] if part.endswith(".md") else part
        if (len(name) > 96 or not _NAME.fullmatch(name)
                or _RANDOM.search(name) or _UUID.search(name)):
            return False
    return True


def _repository(row):
    from .migration_repos import _origin
    roles = REPOSITORY_KINDS
    if type(row) is not dict or set(row) != _REPOSITORY_FIELDS:
        return False
    if (type(row["id"]) is not str or not _REPO_ID.fullmatch(row["id"])
            or type(row["role"]) is not str or row["role"] not in roles
            or row["kind"] != roles[row["role"]]
            or type(row["name"]) is not str or not 1 <= len(row["name"]) <= 256
            or (row["origin"] is not None and _origin(row["origin"]) != row["origin"])
            or (row["commit"] is not None and (type(row["commit"]) is not str or not _SHA.fullmatch(row["commit"])))
            or (row["branch"] is not None and (type(row["branch"]) is not str or len(row["branch"]) > 1024))
            or any(type(row[key]) is not int or row[key] < 0 for key in ("dirty_count", "untracked_count"))):
        return False
    return (type(row["project_id"]) is str and bool(_PROJECT_ID.fullmatch(row["project_id"]))
            if row["role"] == "project" else row["project_id"] is None)


def repository_record(metadata):
    """Return a detached complete catalog row from explicit or concise metadata."""
    row = metadata.get("pc_repository") if type(metadata) is dict else None
    if (type(row) is not dict or not (_REPOSITORY_FIELDS - {"id", "kind"}).issubset(row)
            or not set(row).issubset(_REPOSITORY_FIELDS)
            or type(row.get("role")) is not str or row["role"] not in REPOSITORY_KINDS):
        raise CanonicalContextError("invalid-repository-record")
    identity, kind = metadata.get("pc_id"), REPOSITORY_KINDS[row["role"]]
    if "kind" in row and row["kind"] != kind:
        raise CanonicalContextError("invalid-repository-record")
    if (("id" in row and row["id"] != identity)
            or ("pc_repository_id" in metadata and metadata["pc_repository_id"] != identity)
            or ("pc_repository_role" in metadata and metadata["pc_repository_role"] != row["role"])):
        raise CanonicalContextError("repository-identity-mismatch")
    result = {**copy.deepcopy(row), "id": identity, "kind": kind}
    if not _repository(result):
        raise CanonicalContextError("invalid-repository-record")
    return result


def project_record(metadata):
    """Return a detached Project record; pc_id owns its portable Project ID."""
    project = metadata.get("pc_project") if type(metadata) is dict else None
    identity = metadata.get("pc_id") if type(metadata) is dict else None
    if (type(project) is not dict or type(identity) is not str or not identity.startswith("project:")
            or not _PROJECT_ID.fullmatch(identity[8:])
            or type(project.get("repository_ids")) is not list
            or any(type(value) is not str or not _REPO_ID.fullmatch(value) for value in project["repository_ids"])
            or len(set(project["repository_ids"])) != len(project["repository_ids"])):
        raise CanonicalContextError("invalid-project-record")
    identifier = identity[8:]
    if (("id" in project and project["id"] != identifier)
            or ("pc_project_id" in metadata and metadata["pc_project_id"] != identifier)):
        raise CanonicalContextError("project-identity-mismatch")
    return {**copy.deepcopy(project), "id": identifier}


def _prose(body):
    """Discard fenced examples and inline code before interpreting links."""
    output, fence = [], None
    for line in body.splitlines():
        match = re.match(r"^ {0,3}(`{3,}|~{3,})", line)
        if fence:
            if match and match[1][0] == fence[0] and len(match[1]) >= fence[1] and not line[match.end():].strip():
                fence = None
            continue
        if match:
            fence = (match[1][0], len(match[1]))
            continue
        if line.startswith("    ") or line.startswith("\t"):
            continue
        output.append(line)
    return re.sub(r"(`+)[^\n]*?\1", "", "\n".join(output))


def _links(metadata, body):
    prose = _prose(body)
    # Angle brackets allow readable Markdown targets containing escaped spaces.
    inline = r"(?<!\\)!?\[(?:\\.|[^\]\\])*\]\(\s*(?:<([^>\n]*)>|([^\s)]+))(?:\s+(?:\"[^\"]*\"|'[^']*'|\([^)]*\)))?\s*\)"
    for match in re.finditer(inline, prose):
        yield match[1] if match[1] is not None else match[2], False
    for match in re.finditer(r"(?m)^ {0,3}\[(?!\^)[^\]\n]+\]:\s*(?:<([^>\n]+)>|([^\s]+))", prose):
        yield match[1] if match[1] is not None else match[2], False
    sources = metadata.get("sources", [])
    if type(sources) is list:
        for source in sources:
            if type(source) is dict and type(source.get("resource")) is str:
                yield source["resource"], True


def _source_locator(target):
    """OKF source resources may describe an observation instead of naming a file.

    Interpret explicit locators as links. Historical prose can mention a former
    path without creating a live dependency on that retired representation.
    """
    value = target.strip()
    if (value.startswith(("/", "./", "../", "#", "?"))
            or re.match(r"[A-Za-z][A-Za-z0-9+.-]*:", value)):
        return True
    if any(character.isspace() for character in value):
        return False
    return "/" in value or bool(re.search(r"\.[A-Za-z0-9]{1,10}(?:[?#].*)?$", value))


def _link_exists(path, target, names, source=False):
    if source and not _source_locator(target):
        return True
    if source:
        target = target.strip()
    try:
        parts = urlsplit(target)
    except ValueError:
        return False
    if parts.scheme or parts.netloc:
        return parts.scheme.lower() not in {"file", "javascript", "vbscript", "data"}
    link = unquote(parts.path)
    if not link:
        return True
    if "\\" in link or any(ord(c) < 32 for c in link):
        return False
    relative = posixpath.normpath(posixpath.join(posixpath.dirname(path), link)) if not link.startswith("/") else posixpath.normpath(link.lstrip("/"))
    candidates = [relative]
    if source and not link.startswith("/"):
        candidates.append(posixpath.normpath(link))
    return any(_path(candidate) and (candidate in names or candidate.rstrip("/") + "/index.md" in names)
               for candidate in candidates)


def validate_files(files, *, protected_paths=frozenset()):
    """Validate an in-memory logical store and return only counts/static errors."""
    current_sections = active_sections(files)
    errors, sections = [], {section: 0 for section in current_sections}
    protected = set(protected_paths)

    def error(path, code):
        item = {"path": ".metadata/export/[redacted]" if path in protected else path, "code": code}
        if item not in errors:
            errors.append(item)

    report = {"valid": False, "errors": errors, "sections": sections,
              "concepts": 0, "projects": 0, "repositories": 0}
    if not isinstance(files, Mapping) or len(files) > MAX_FILES:
        error(".", "invalid-file-mapping")
        return report
    paths = {path for path in files if _path(path)}
    names = paths | {path for path in protected if _path(path)}
    project_folders = owned_decisions = memory_routing = concise = ssh_backups = False
    if not is_canonical(files):
        error(REQUIREMENT_PATH, "missing-canonical-profile")
    else:
        requirement = _json(files[REQUIREMENT_PATH])
        project_folders = "project-folders-v1" in requirement["required_capabilities"]
        owned_decisions = "owned-decisions-v1" in requirement["required_capabilities"]
        memory_routing = "memory-routing-v1" in requirement["required_capabilities"]
        concise = "concise-metadata-v1" in requirement["required_capabilities"]
        ssh_backups = "ssh-key-backup-v1" in requirement["required_capabilities"]
        from .plugin_runtime import CAPABILITIES, OWNED_DECISION_PREREQUISITES
        if (set(requirement) != {"format", "plugin", "runtime_contract", "required_capabilities"}
                or type(requirement.get("runtime_contract")) is not int or requirement["runtime_contract"] != 1
                or any(type(value) is not str for value in requirement["required_capabilities"])
                or len(set(requirement["required_capabilities"])) != len(requirement["required_capabilities"])
                or not set(requirement["required_capabilities"]).issubset(CAPABILITIES)
                or (owned_decisions and not OWNED_DECISION_PREREQUISITES.issubset(requirement["required_capabilities"]))):
            error(REQUIREMENT_PATH, "unsupported-plugin-requirement")
    for section in current_sections:
        if section + "/index.md" not in paths:
            error(section + "/index.md", "missing-section-index")
    if "index.md" not in paths:
        error("index.md", "missing-root-index")
    identities, repositories, projects, notes = {}, {}, {}, {}
    retired_repositories = set()
    for path, data in files.items():
        if not _path(path):
            error("[invalid-path]", "invalid-path")
            continue
        parts = PurePosixPath(path).parts
        if path.startswith(".metadata/ssh-backups/"):
            from .ssh_backup import is_backup_path, validate_ciphertext
            if not ssh_backups or not is_backup_path(path):
                error(path, "unsupported-ssh-backup-path-or-capability")
            else:
                try:
                    validate_ciphertext(data)
                except (ValueError, TypeError):
                    error(path, "invalid-encrypted-ssh-backup")
            continue
        if parts[0] in SECTIONS and parts[0] not in current_sections:
            error(path, "retired-section-not-allowed")
            continue
        section = parts[0] if parts[0] in current_sections else None
        if section:
            if len(parts) < 2 or not path.endswith(".md"):
                error(path, "section-must-contain-markdown")
                continue
            if not _readable(path):
                error(path, "nonreadable-concept-path")
        elif not (path in _ROOT_FILES or path in _METADATA_FILES):
            error(path, "unsupported-store-path")
            continue
        if type(data) is not bytes:
            error(path, "invalid-file-content-type")
            continue
        if not path.endswith(".md"):
            continue
        if len(data) > MAX_NOTE_BYTES or b"\x00" in data:
            error(path, "invalid-note-size-or-type")
            continue
        index = parts[-1] in {"index.md", "log.md"}
        try:
            if index and not data.startswith((b"---\n", b"---\r\n", b"\xef\xbb\xbf---")):
                metadata, body = {}, data.decode("utf-8")
            else:
                metadata, body = parse_note(data)
        except (CanonicalContextError, UnicodeError) as exc:
            error(path, exc.code if isinstance(exc, CanonicalContextError) else "invalid-note-encoding")
            continue
        if path == "index.md" and metadata.get("okf_version") != "0.2":
            error(path, "unsupported-okf-version")
        if not index:
            if type(metadata.get("type")) is not str or not 1 <= len(metadata["type"].strip()) <= 100:
                error(path, "missing-concept-type")
        notes[path] = (metadata, body)
        if not section or index:
            continue
        sections[section] += 1
        report["concepts"] += 1
        identity = metadata.get("pc_id")
        if ((not concise or "pc_schema_version" in metadata)
                and (type(metadata.get("pc_schema_version")) is not int or metadata["pc_schema_version"] != 2)):
            error(path, "unsupported-concept-schema")
        if (not concise or "pc_section" in metadata) and metadata.get("pc_section") != section:
            error(path, "incorrect-concept-section")
        if type(identity) is not str or not _ID.fullmatch(identity):
            error(path, "invalid-concept-identity")
        elif identity in identities:
            error(path, "duplicate-concept-identity")
            error(identities[identity], "duplicate-concept-identity")
        else:
            identities[identity] = path
        if "pc_sensitivity" in metadata and metadata["pc_sensitivity"] not in ("ordinary", "sensitive"):
            error(path, "invalid-concept-sensitivity")
        kind = metadata.get("type")
        if type(kind) is not str:
            kind = None
        if owned_decisions and kind == "Decision":
            if section not in {"persona", "agents", "projects", "tasks"}:
                error(path, "incorrect-decision-owner-section")
        elif kind in _TYPE_SECTIONS and _TYPE_SECTIONS[kind] != section:
            error(path, "incorrect-type-section")
        if "pc_repository" in metadata and kind != "Repository":
            error(path, "repository-fields-on-other-type")
        if "pc_project" in metadata and kind != "Project":
            error(path, "project-fields-on-other-type")
        if "pc_retired" in metadata:
            if kind != "Repository" or type(metadata["pc_retired"]) is not bool:
                error(path, "invalid-repository-retirement")
            elif metadata["pc_retired"] and not memory_routing:
                error(path, "repository-retirement-needs-memory-routing-capability")
        if kind == "Repository":
            try:
                row = repository_record(metadata)
                if not concise:
                    if not _repository(metadata["pc_repository"]):
                        raise CanonicalContextError("invalid-repository-record")
                    if metadata.get("pc_repository_id") != row["id"]:
                        raise CanonicalContextError("repository-identity-mismatch")
                if row["id"] in repositories:
                    error(path, "duplicate-repository-identity")
                else:
                    repositories[row["id"]] = (path, row)
                    if metadata.get("pc_retired") is True:
                        retired_repositories.add(row["id"])
            except CanonicalContextError as exc:
                error(path, exc.code)
        if kind == "Project":
            try:
                project = project_record(metadata)
                if not concise and "id" not in metadata["pc_project"]:
                    raise CanonicalContextError("invalid-project-record")
                if project["id"] in projects:
                    error(path, "duplicate-project-identity")
                else:
                    projects[project["id"]] = (path, project)
            except CanonicalContextError as exc:
                error(path, exc.code)
    folder_owners = {}
    if project_folders:
        for identifier, (path, _project) in projects.items():
            parts = PurePosixPath(path).parts
            if len(parts) != 3 or parts[0] != "projects" or parts[-1] != "project.md":
                error(path, "project-requires-folder-hub")
                continue
            folder = "/".join(parts[:2])
            folder_owners[folder] = identifier
            for navigation in (folder + "/index.md", folder + "/context/index.md"):
                if navigation not in notes:
                    # Report the owning concept so protected titles stay hidden.
                    error(path, "missing-project-navigation")
    for path, (metadata, body) in notes.items():
        parts = PurePosixPath(path).parts
        if owned_decisions and metadata.get("type") == "Decision" and parts[-1] not in {"index.md", "log.md"}:
            if parts[0] == "projects":
                owner = folder_owners.get("/".join(parts[:2]))
                if (len(parts) < 4 or parts[2] != "context" or owner is None
                        or metadata.get("pc_project_id") != owner):
                    error(path, "decision-requires-project-owner")
            elif parts[0] == "tasks":
                task_id = metadata.get("pc_task_id")
                task_path = identities.get(task_id) if type(task_id) is str else None
                if task_path is None or notes[task_path][0].get("type") != "Task":
                    error(path, "decision-requires-task-owner")
        if (project_folders and len(parts) >= 4 and parts[0] == "projects"
                and parts[2] == "context" and "pc_project_id" in metadata):
            owner = folder_owners.get("/".join(parts[:2]))
            if owner is None or metadata["pc_project_id"] != owner:
                error(path, "project-context-membership-mismatch")
        relations = metadata.get("pc_relations", [])
        if type(relations) is not list or len(relations) > 256:
            error(path, "invalid-concept-relations")
        else:
            for relation in relations:
                if (type(relation) is not dict or not {"target", "relation"}.issubset(relation)
                        or type(relation["target"]) is not str or not _path(relation["target"])
                        or type(relation["relation"]) is not str or not 1 <= len(relation["relation"].strip()) <= 128
                        or any(ord(char) < 32 for char in relation["relation"])):
                    error(path, "invalid-concept-relations")
                    continue
                target = relation["target"]
                if (target not in notes or target.split("/")[0] not in SECTIONS
                        or PurePosixPath(target).name in {"index.md", "log.md"}):
                    error(path, "unresolved-concept-relation")
        for target, source in _links(metadata, body):
            if not _link_exists(path, target, names, source):
                error(path, "unresolved-or-unsafe-link")
    for identifier, (path, row) in repositories.items():
        if row["role"] == "project" and identifier not in retired_repositories:
            project = projects.get(row["project_id"])
            if project is None or identifier not in project[1]["repository_ids"]:
                error(path, "repository-project-membership-mismatch")
    for identifier, (path, project) in projects.items():
        for repo_id in project["repository_ids"]:
            repository = repositories.get(repo_id)
            if repo_id in retired_repositories:
                error(path, "retired-repository-in-project-membership")
            elif repository is None or repository[1]["project_id"] != identifier:
                error(path, "project-repository-membership-mismatch")
    report.update(valid=not errors, projects=len(projects), repositories=len(repositories))
    return report


def catalog_document(files):
    """Derive the operational adapter exclusively from validated canonical notes."""
    if not validate_files(files)["valid"]:
        raise CanonicalContextError("invalid-canonical-context")
    rows = []
    for path, content in files.items():
        if path.startswith("repositories/") and path.endswith(".md") and PurePosixPath(path).name not in {"index.md", "log.md"}:
            metadata, _ = parse_note(content)
            if metadata.get("type") == "Repository" and metadata.get("pc_retired") is not True:
                rows.append(repository_record(metadata))
    return {"format": "personal-context-repository-catalog/v1",
            "repositories": sorted(rows, key=lambda row: row["id"])}
