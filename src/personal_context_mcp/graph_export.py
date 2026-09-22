"""Prepare a linked OKF export without mutating the source checkout.

Sensitive payloads remain sensitive. Only ordinary conversations participate in
the Git-visible graph. The mixed host index is projected to individually checked
metadata for those already ordinary conversations, never published wholesale.
"""

import json
import os
from pathlib import Path
import tempfile

from .store_layout import EXPORT_DIR
from . import migration_bundle as boundary
from . import selective_export as transport
from .memory_io import open_regular, safe_path, write_private
from .memory_store import _outside_git, AgeCipher
from .sensitivity import classify_bytes


def _json(data):
    return json.loads(data.decode("utf-8"))


def _ordinary(value):
    return classify_bytes(json.dumps(value, ensure_ascii=False).encode())["sensitivity"] == "ordinary"


def ordinary_continuity(files, index):
    """Project host metadata only for conversations already ordinary in Git.

    Each projected row is rechecked, including its title and associations. This
    does not change the sensitivity of the original mixed metadata file.
    """
    if not isinstance(index, dict) or index.get("schema") != "personal-context-host-continuity/v1":
        return None
    identities = set()
    for path, data in files.items():
        if path.startswith("_system/sources/conversations/") and path.endswith(".json"):
            document = _json(data)
            if document.get("schema") != "personal-context-visible-conversation/v1":
                continue
            identity = document.get("metadata", {}).get("id")
            if isinstance(identity, str):
                identities.add(identity)
    threads = []
    seen = set()
    fields = ("id", "title", "cwd", "project_id", "archived", "created_at", "updated_at")
    for row in index.get("threads", []):
        if not isinstance(row, dict) or row.get("id") not in identities:
            continue
        if row["id"] in seen:
            raise ValueError("Ambiguous host conversation metadata")
        seen.add(row["id"])
        # A private marker anywhere in the source row also gates the projection.
        if not _ordinary(row):
            continue
        threads.append({key: row[key] for key in fields if key in row})
    host = _json(files.get("_system/catalog/host-projects.json", b"{}"))
    known = {row["host_project_id"] for row in host.get("projects", [])
             if isinstance(row, dict) and isinstance(row.get("host_project_id"), str)}
    projects = [{key: row[key] for key in ("id", "name", "position") if key in row}
                for row in index.get("projects", [])
                if isinstance(row, dict) and row.get("id") in known and _ordinary(row)]
    project_ids = {row["id"] for row in projects}
    roots = [{key: row[key] for key in ("project_id", "position", "path") if key in row}
             for row in index.get("project_roots", [])
             if isinstance(row, dict) and row.get("project_id") in project_ids and _ordinary(row)]
    return {"schema": "personal-context-host-continuity/v1", "threads": threads,
            "projects": projects, "project_roots": roots}


def _supplement(repository, files, protected):
    """Include authored OKF notes; never crawl Git metadata or legacy archives."""
    total = sum(len(data) for data in files.values())
    for base, folders, names in os.walk(repository, followlinks=False):
        relative = Path(base).relative_to(repository)
        folders[:] = sorted(name for name in folders if name != ".git" and
                            (relative / name).as_posix() not in
                            {EXPORT_DIR, "_system/snapshots", "_system/recovery"})
        for name in folders:
            if (Path(base) / name).is_symlink():
                raise ValueError("Knowledge tree contains a symlink")
        for name in sorted(names):
            path = (relative / name).as_posix()
            if not name.endswith(".md") or path in files or path in protected:
                continue
            with open_regular(repository / path) as stream:
                before = os.fstat(stream.fileno())
                boundary._permissions(before)
                data = stream.read(transport.MAX_FILE_BYTES + 1)
                after = os.fstat(stream.fileno())
            if boundary._signature(before) != boundary._signature(after):
                raise ValueError("Knowledge file changed during read")
            total += len(data)
            if len(data) > transport.MAX_FILE_BYTES or total > boundary.MAX_TOTAL_BYTES or len(files) >= boundary.MAX_FILES:
                raise ValueError("Knowledge graph source exceeds limits")
            if classify_bytes(data)["sensitivity"] != "ordinary":
                raise ValueError("An authored knowledge note needs sensitivity review before graph export")
            files[path] = data


def graph_export(repository, destination, cipher=None, public_root=None, reviewed_concepts=None,
                 consolidate_conversations=False, nest_conversations=False,
                 conversation_renames=None, conversation_files=None):
    """Produce a NEW linked selective export; never rename a live source file."""
    from .knowledge_graph import build_graph
    from .context_links import rewrite_links
    from .graph_review import REVIEW_PATH, read_review
    from .conversation_renames import RENAME_PATH
    repository, destination = safe_path(repository), safe_path(destination)
    boundary._destination(destination, cipher, public_root, bundle=repository)
    transport.verify_export(repository, cipher)
    files, protected, groups = {}, {}, {}
    with transport._root(repository) as root:
        index = transport._index(root, transport._manifest(root), cipher)
        for record in index["files"]:
            data = transport._contents(root, record, cipher)
            (files if record["sensitivity"] == "ordinary" else protected)[record["path"]] = data
            groups[record["path"]] = record["group"]
    from .canonical_context import is_canonical
    if is_canonical({**files, **protected}):
        if (reviewed_concepts is not None or consolidate_conversations or nest_conversations
                or conversation_renames is not None or conversation_files is not None):
            raise ValueError("Canonical context does not accept legacy graph review or conversation flags")
        # Canonical notes already own their identities, links and repository
        # records. Never run legacy reconstruction or supplement unindexed notes.
        from .canonical_migration import reexport
        return reexport(repository, destination, cipher, public_root)
    _supplement(repository, files, protected)
    registry_path = "_system/graph/registry.json"
    existing = _json(files[registry_path]) if registry_path in files else None
    continuity_path = "_system/sources/codex-index.json"
    continuity_data = protected.get(continuity_path, files.get(continuity_path))
    continuity = ordinary_continuity(files, _json(continuity_data)) if continuity_data else None
    if continuity is not None:
        files["_system/graph/continuity.json"] = (json.dumps(continuity, ensure_ascii=False, indent=2) + "\n").encode()
    reviewed = None
    if reviewed_concepts is not None:
        # A new review is an explicit input, never inferred from imported text
        # or automatically replayed from a retained provenance document.
        with open_regular(safe_path(reviewed_concepts)) as stream:
            before = os.fstat(stream.fileno())
            boundary._permissions(before)
            data = stream.read(transport.MAX_FILE_BYTES + 1)
            after = os.fstat(stream.fileno())
        if boundary._signature(before) != boundary._signature(after) or len(data) > transport.MAX_FILE_BYTES:
            raise ValueError("Reviewed concepts changed during read or exceed their bound")
        reviewed = read_review(data)
        if not _ordinary(reviewed) or REVIEW_PATH in protected:
            raise ValueError("Reviewed concepts require sensitivity review")
        if REVIEW_PATH in files and read_review(files[REVIEW_PATH]) != reviewed:
            raise ValueError("A different retained review requires explicit reconciliation")
        files[REVIEW_PATH] = data
    def explicit_document(path):
        with open_regular(safe_path(path)) as stream:
            before = os.fstat(stream.fileno())
            boundary._permissions(before)
            data = stream.read(transport.MAX_FILE_BYTES + 1)
            after = os.fstat(stream.fileno())
        if boundary._signature(before) != boundary._signature(after) or len(data) > transport.MAX_FILE_BYTES:
            raise ValueError("Explicit graph input changed during read or exceeds its bound")
        document = read_review(data)
        if not _ordinary(document):
            raise ValueError("Explicit graph input requires sensitivity review")
        return data, document
    renames = None
    if conversation_renames is not None:
        data, renames = explicit_document(conversation_renames)
        if RENAME_PATH in protected or (RENAME_PATH in files and read_review(files[RENAME_PATH]) != renames):
            raise ValueError("A different retained conversation rename requires explicit reconciliation")
        files[RENAME_PATH] = data
    result = build_graph(files, protected_paths=set(protected), continuity=continuity, existing=existing,
                         reviewed=reviewed, consolidate=consolidate_conversations,
                         nest_conversations=nest_conversations, conversation_renames=renames)
    captured = 0
    if conversation_files is not None:
        from .conversation_files import attach_files
        _, document = explicit_document(conversation_files)
        if (not isinstance(document, dict) or set(document) != {"format", "files"}
                or document["format"] != "personal-context-conversation-file-bindings/v1"
                or not isinstance(document["files"], list)):
            raise ValueError("Invalid conversation file bindings document")
        bindings = []
        for row in document["files"]:
            if not isinstance(row, dict) or not isinstance(row.get("source_path"), str):
                raise ValueError("Invalid conversation file binding")
            bindings.append(dict(row, source_path=result["moves"].get(row["source_path"], row["source_path"])))
        attached = attach_files(result["files"], result["registry"], bindings)
        captured = attached["added"]
        first_moves = result["moves"]
        result = build_graph(attached["files"], protected_paths=set(protected), continuity=continuity,
                             existing=attached["registry"])
        result["moves"] = {**first_moves, **result["moves"]}
    linked = result["files"]
    if any(path in protected for path in linked):
        raise ValueError("Generated graph overlaps protected context")
    migrations = dict((existing or {}).get("path_migrations", {}))
    # Earlier aliases must follow the current relocation. Keep their original
    # source keys so old citations continue to resolve directly to the new path.
    # Exact file mappings take priority over the registered directory mappings.
    def relocated(path):
        if path in result["moves"]:
            return result["moves"][path]
        for old, new in sorted(result["moves"].items(), key=lambda item: len(item[0]), reverse=True):
            if not old.endswith("/") and path.startswith(old + "/"):
                return new + path[len(old):]
        return path
    migrations = {old: relocated(new) for old, new in migrations.items()}
    for old, new in result["moves"].items():
        if old in migrations and migrations[old] != new:
            raise ValueError("An earlier path migration needs explicit reconciliation")
        migrations[old] = new
    result["registry"]["path_migrations"] = dict(sorted(migrations.items()))
    linked[registry_path] = (json.dumps(result["registry"], ensure_ascii=False, indent=2, sort_keys=True) + "\n").encode()
    # Recheck new or changed visible bytes, including filenames and relationships.
    for path, data in linked.items():
        boundary._logical_path(path)
        if files.get(path) != data and classify_bytes(data)["sensitivity"] != "ordinary":
            raise ValueError("Generated graph requires sensitivity review")
        if not _ordinary(path):
            raise ValueError("Generated graph path requires sensitivity review")
    inverse = {new: old for old, new in result["moves"].items()}
    with tempfile.TemporaryDirectory(prefix="personal-context-graph-") as scratch:
        _outside_git(Path(scratch))
        entries = []
        for path, data in sorted(linked.items()):
            source = Path(scratch) / str(len(entries))
            write_private(source, data)
            entries.append({"source": source, "path": path, "sensitivity": "ordinary",
                            "group": groups.get(inverse.get(path, path), "knowledge-graph")})
        for path, data in sorted(protected.items()):
            if path.endswith(".md"):
                data = rewrite_links(data, path, path, result["moves"])
            source = Path(scratch) / str(len(entries))
            write_private(source, data)
            entries.append({"source": source, "path": path, "sensitivity": "sensitive", "group": groups[path]})
        report = transport.export_files(entries, destination, cipher, public_root)
    return {**report, **result["summary"], "renamed_paths": len(result["moves"]),
            "captured_files": captured,
            "source_modified": False, "published": False}


def add_commands(actions):
    command = actions.add_parser("graph-export", help="Prepare readable names and source-backed Markdown relationships in a new export")
    command.add_argument("--repository", required=True)
    command.add_argument("--destination", required=True)
    command.add_argument("--public-root", required=True)
    command.add_argument("--reviewed-concepts", help="Explicit source-bound readable names and exact authored-note adoption review")
    command.add_argument("--consolidate-conversations", action="store_true",
                         help="Build one ordered visible transcript per session with verification and retained sources")
    command.add_argument("--nest-conversations", action="store_true",
                         help="Keep recorded guardian reviews and delegated agents inside their parent conversation")
    command.add_argument("--conversation-renames", help="Explicit source and note digest bound conversation renames")
    command.add_argument("--conversation-files", help="Explicit source and file digest bound pasted-file imports")
    keys = command.add_mutually_exclusive_group()
    keys.add_argument("--config")
    keys.add_argument("--identity")
    command.add_argument("--age-binary", default="age")


def run(args):
    cipher = None
    if args.config:
        from .memory import load_config
        cfg = load_config(args.config, require_project=False)
        cipher = AgeCipher(cfg["age_binary"], cfg["recipient"], identity=cfg["identity_file"])
    elif args.identity:
        recipient = transport.inspect_manifest(args.repository)["recipient"]
        cipher = AgeCipher(args.age_binary, recipient, identity=args.identity)
    return graph_export(args.repository, args.destination, cipher, args.public_root, args.reviewed_concepts,
                        args.consolidate_conversations, args.nest_conversations,
                        args.conversation_renames, args.conversation_files)
