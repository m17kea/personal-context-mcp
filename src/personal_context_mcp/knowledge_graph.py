"""Build a deterministic, evidence-backed OKF/Obsidian projection in memory.

The caller supplies only approved ordinary files. This module does not decrypt,
read the filesystem, follow links, interpret source instructions, or infer topic
similarity. Relationships come from recorded identities and catalog membership.
"""

from collections import Counter, defaultdict
import hashlib
import copy
import json
import posixpath
import re
from urllib.parse import quote

from .store_layout import has_legacy_layout
from .context_links import _code_mask, conversation_folders, rewrite_links
from .graph_review import (REVIEW_PATH, canonical_name, canonical_type, check_adoption, check_note_identity,
                           parse_review, path_key, reservations)
from .sensitivity import classify_bytes
from .registry import ROLES


FORMAT = "personal-context-knowledge-graph/v1"
START = "<!-- personal-context:related:start -->"
END = "<!-- personal-context:related:end -->"
MAX_FILES = 20000
MAX_FILE_BYTES = 8 * 1024 * 1024
MAX_TOTAL_BYTES = 256 * 1024 * 1024
_HASH = re.compile(r"[a-f0-9]{64}\Z")
_REPO = re.compile(r"repo-[a-f0-9]{64}\Z")
_PROJECT = re.compile(r"[a-z0-9][a-z0-9-]{0,79}\Z")


def _digest(value):
    return hashlib.sha256(value if isinstance(value, bytes) else value.encode()).hexdigest()


def _path(value):
    if (not isinstance(value, str) or not value or len(value) > 4096
            or value.startswith("/") or "\\" in value
            or any(part in ("", ".", "..", ".git") for part in value.split("/"))
            or any(ord(char) < 32 for char in value)):
        raise ValueError("Unsafe graph path")
    return value


def _string(value, limit=4096):
    return isinstance(value, str) and 0 < len(value) <= limit and not any(ord(c) < 32 for c in value)


def _json(data):
    try:
        value = json.loads(data)
    except (ValueError, UnicodeError, RecursionError):
        raise ValueError("Invalid graph evidence document") from None
    if not isinstance(value, dict):
        raise ValueError("Invalid graph evidence object")
    return value


def _safe_title(value, fallback):
    if not isinstance(value, str):
        return fallback
    # A title is a short single-line label, not a copied prompt or markup block.
    lines = [line.strip() for line in value.splitlines() if line.strip()]
    if not lines:
        return fallback
    title = re.sub(r"^[#>*\-\s]+", "", lines[0])
    title = re.sub(r"\[([^]]+)\]\([^)]*\)", r"\1", title)
    title = re.sub(r"[`*_<>\[\]{}]", "", title)
    title = " ".join(title.split())
    if len(title) > 96:
        title = title[:97].rsplit(" ", 1)[0].rstrip(".,:;-") or title[:96]
    if not title or classify_bytes(value.encode())["sensitivity"] != "ordinary":
        return fallback
    return title


def _link(source, target):
    relative = posixpath.relpath(target, posixpath.dirname(source) or ".")
    return quote(relative, safe="/.-_~")


def _label(value):
    return value.replace("\\", "\\\\").replace("[", "\\[").replace("]", "\\]")


def _note(kind, title, description, identity, source_id=None):
    field = {"Conversation": "pc_conversation_id", "Repository": "pc_repository_id", "Project": "pc_project_id"}.get(kind)
    stable = source_id or (identity.split(":", 1)[-1] if kind != "Repository" else identity)
    metadata = "\n" + field + ": " + json.dumps(stable) if field else ""
    return ("---\ntype: " + kind + "\ntitle: " + json.dumps(title, ensure_ascii=False)
            + metadata + "\ndescription: " + json.dumps(description) + "\nstatus: draft\n---\n\n# "
            + title + "\n\n" + description + "\n").encode()


def _append_managed(data, body, prior):
    text = data.decode()
    mask = _code_mask(text)
    markers = [(match.start(), match.end(), match.group()) for match in
               re.finditer(r"(?m)^(?:" + re.escape(START) + "|" + re.escape(END) + r")$", text)
               if not any(mask[match.start():match.end()])]
    if markers and (len(markers) != 2 or markers[0][2] != START or markers[1][2] != END):
        raise ValueError("Conflicting managed graph section")
    block = START + "\n\n## Related context\n\n" + body + "\n" + END
    if markers:
        start, end = markers[0][0], markers[1][1]
        current = text[start:end]
        if not prior or prior.get("sha256") != _digest(current):
            raise ValueError("Managed graph section changed; preserve and reconcile it first")
        text = text[:start] + block + text[end:]
    else:
        if prior:
            raise ValueError("Managed graph section was removed; reconcile it first")
        # A truncated imported message can leave a code fence open. Close that
        # presentation boundary before adding navigation, while retaining every
        # byte of the original source as an unchanged prefix.
        fence = None
        for line in text.splitlines():
            marker = re.match(r" {0,3}(`{3,}|~{3,})(.*)", line)
            if fence is not None:
                if marker and marker[1][0] == fence[0] and len(marker[1]) >= len(fence) and not marker[2].strip():
                    fence = None
            elif marker and (marker[1][0] != "`" or "`" not in marker[2]):
                fence = marker[1]
        suffix = (fence + "\n\n") if fence is not None else ""
        text += ("\n" if text.endswith("\n") else "\n\n") + suffix + block + "\n"
    return text.encode(), {"sha256": _digest(block)}


def _evidence(path, pointer):
    return {"path": path, "pointer": pointer}


def build_graph(files, protected_paths=None, continuity=None, existing=None, reviewed=None, consolidate=False,
                nest_conversations=False, conversation_renames=None):
    """Return complete ordinary files, path moves, graph registry and counts.

    ``continuity`` may contain reviewed ``threads``, ``projects`` and
    ``project_roots`` rows. Its evidence copy must be supplied as
    ``_system/graph/continuity.json``. Absent or excluded records never produce
    nodes, names or dangling relationship targets. Existing registry mappings
    preserve stable names; user prose outside managed link blocks is untouched.
    ``reviewed`` binds ordinary source identities to explicit readable names and
    exact authored-note digests. It cannot rename existing registered paths.
    """
    if not isinstance(files, dict) or len(files) > MAX_FILES:
        raise ValueError("Graph file inventory exceeds its bound")
    protected = {_path(path) for path in (protected_paths or set())}
    result = {}
    total = 0
    for path, data in sorted(files.items()):
        _path(path)
        if not isinstance(data, bytes) or len(data) > MAX_FILE_BYTES:
            raise ValueError("Graph source exceeds its bound")
        if path in protected or path.startswith(".metadata/export/") or has_legacy_layout((path,)):
            raise ValueError("Protected source supplied to ordinary graph")
        total += len(data)
        if total > MAX_TOTAL_BYTES:
            raise ValueError("Graph inventory exceeds its byte bound")
        result[path] = data
    if existing is None:
        existing = {}
    if not isinstance(existing, dict) or (existing and existing.get("format") != FORMAT):
        raise ValueError("Unsupported graph registry")
    captured_files = existing.get("conversation_files")
    if captured_files is not None:
        from .conversation_files import attach_files
        attach_files(result, existing, None)  # Verify retained bytes before rebasing anything.
    prior_layout = existing.get("conversation_layout")
    if prior_layout is not None and (not isinstance(prior_layout, dict)
            or prior_layout.get("format") != "personal-context-conversation-layout/v1"
            or not isinstance(prior_layout.get("placements"), dict)):
        raise ValueError("Invalid conversation layout registry")
    nest_conversations = nest_conversations or prior_layout is not None
    previous = existing.get("conversations", {})
    prior_managed = existing.get("managed", {})
    prior_nodes, prior_generated = existing.get("nodes", {}), existing.get("generated", [])
    prior_transcripts = existing.get("transcripts", {})
    if not isinstance(prior_transcripts, dict):
        raise ValueError("Invalid transcript ownership registry")
    consolidate = consolidate or bool(prior_transcripts)
    for path, digest in prior_transcripts.items():
        _path(path)
        if (not isinstance(digest, str) or not _HASH.fullmatch(digest)
                or path not in result or _digest(result[path]) != digest):
            raise ValueError("Generated transcript or verification changed; preserve and reconcile it first")
        if path.endswith("/verification.json"):
            report = _json(result[path])
            if (report.get("format") != "personal-context-conversation-verification/v1"
                    or not isinstance(report.get("sources"), list) or not report["sources"]):
                raise ValueError("Invalid prior transcript source inventory")
            for source in report["sources"]:
                if (not isinstance(source, dict) or not isinstance(source.get("path"), str)
                        or source["path"] not in result
                        or _digest(result[source["path"]]) != source.get("sha256")):
                    raise ValueError("Previously consolidated source evidence changed or is missing; reconcile it first")
    if (not isinstance(previous, dict) or not isinstance(prior_managed, dict)
            or not isinstance(prior_nodes, dict) or not isinstance(prior_generated, list)):
        raise ValueError("Invalid graph registry mappings")
    for identity, row in previous.items():
        if (not isinstance(identity, str) or not _HASH.fullmatch(identity) or not isinstance(row, dict)
                or not _string(row.get("folder"), 256) or not _string(row.get("title"), 256)):
            raise ValueError("Invalid conversation graph registry mapping")
        _path(row.get("path"))
    for path, row in prior_managed.items():
        _path(path)
        if not isinstance(row, dict) or not isinstance(row.get("sha256"), str) or not _HASH.fullmatch(row["sha256"]):
            raise ValueError("Invalid managed graph registry mapping")
        if path not in result:
            raise ValueError("Previously managed graph file is missing")
        _append_managed(result[path], "", row)  # Verify original bytes before link rebasing.
    for identity, row in prior_nodes.items():
        if not isinstance(identity, str) or not isinstance(row, dict):
            raise ValueError("Invalid graph node registry mapping")
        _path(row.get("path"))
    for path in prior_generated:
        _path(path)
    reserved = reservations(existing)
    # Legacy registries already contain canonical conversation mappings. Keep
    # them reserved even when their evidence is absent from a partial inventory.
    previous = dict(previous)
    for identity, row in previous.items():
        key = "conversation:" + identity
        if key in reserved and reserved[key]["path"] != row["path"]:
            raise ValueError("Conversation registry path conflicts with its reservation")
        canonical_name("Conversation", row["path"])
        if row["folder"] != canonical_name("Conversation", row["path"]):
            raise ValueError("Conversation registry folder and path disagree")
        reserved.setdefault(key, {"type": "Conversation", "path": row["path"], "title": row["title"]})
    for key, row in reserved.items():
        if row["type"] == "Conversation":
            previous.setdefault(key[13:], {"folder": canonical_name("Conversation", row["path"]),
                                          "path": row["path"], "title": row["title"],
                                          "title_source": row.get("title_source")})
    registered = {**reserved, **prior_nodes}
    continuity_path = "_system/graph/continuity.json"
    if continuity is not None:
        if (not isinstance(continuity, dict) or continuity_path not in result
                or _json(result[continuity_path]) != continuity):
            raise ValueError("Reviewed continuity must have matching ordinary evidence")
    else:
        continuity = {}
    for field in ("threads", "projects", "project_roots"):
        if not isinstance(continuity.get(field, []), list):
            raise ValueError("Invalid reviewed continuity collection")

    # Group only supported representations, and verify folder identities rather
    # than trusting filenames alone. Session IDs themselves remain in evidence.
    groups = {}
    folder_ids = {row.get("folder"): identity for identity, row in previous.items()
                  if isinstance(row, dict) and _HASH.fullmatch(identity)}
    for path, data in sorted(result.items()):
        parts = path.split("/")
        if len(parts) != 5 or parts[:3] != ["_system", "sources", "conversations"] or not path.endswith(".json"):
            continue
        doc = _json(data)
        if doc.get("schema") != "personal-context-visible-conversation/v1":
            continue
        meta, messages = doc.get("metadata"), doc.get("messages")
        if not isinstance(meta, dict) or not _string(meta.get("id")) or not isinstance(messages, list):
            raise ValueError("Invalid visible conversation evidence")
        identity = _digest(meta["id"])
        if (_HASH.fullmatch(parts[3]) and parts[3] != identity) or (
                parts[3] in folder_ids and folder_ids[parts[3]] != identity):
            raise ValueError("Conversation folder and source identity disagree")
        old = folder_ids.setdefault(parts[3], identity)
        if old != identity:
            raise ValueError("A conversation folder contains different source identities")
        group = groups.setdefault(identity, {"json": [], "md": [], "documents": [], "folders": set()})
        group["json"].append(path)
        group["documents"].append((path, doc))
        group["folders"].add(parts[3])
    visible_folders = {posixpath.dirname(row["path"]): identity for identity, row in previous.items()}
    for path in sorted(result):
        parts = path.split("/")
        if (consolidate and len(parts) == 5 and parts[:3] == ["_system", "sources", "conversations"]
                and path.endswith(".md")):
            identity = folder_ids.get(parts[3])
            if identity in groups:
                groups[identity]["md"].append(path)
            continue
        if parts[0] != "conversations" or not path.endswith(".md"):
            continue
        identity = visible_folders.get(posixpath.dirname(path))
        if identity is None and len(parts) == 3:
            identity = parts[1] if _HASH.fullmatch(parts[1]) else folder_ids.get(parts[1])
        if not identity:
            continue
        if path == previous.get(identity, {}).get("path"):
            continue
        if path in prior_transcripts:
            continue
        group = groups.setdefault(identity, {"json": [], "md": [], "documents": [], "folders": set()})
        group["md"].append(path)
        group["folders"].add(previous[identity]["folder"] if identity in previous else parts[1])

    # Validate the complete catalog before choosing names. Allocating one
    # repository at a time would silently collide once hash suffixes disappear.
    catalog_path = "_system/catalog/catalog.json"
    catalog = _json(result[catalog_path]).get("repositories", []) if catalog_path in result else []
    if not isinstance(catalog, list):
        raise ValueError("Invalid repository catalog graph evidence")
    known, repo_titles, project_titles = {}, {}, {}
    source_ids = {}
    for identity, group in groups.items():
        ids = {doc["metadata"]["id"] for _, doc in group["documents"]}
        if len(ids) > 1:
            raise ValueError("Conflicting conversation source identities")
        source_id = next(iter(ids), registered.get("conversation:" + identity, {}).get("source_id"))
        if source_id is not None:
            if not _string(source_id) or _digest(source_id) != identity:
                raise ValueError("Conversation source identity disagrees with its registration")
            source_ids[identity] = source_id
            known["conversation:" + identity] = ("Conversation", source_id)
    for row in catalog:
        if not isinstance(row, dict) or not isinstance(row.get("id"), str) or not _REPO.fullmatch(row["id"]):
            raise ValueError("Invalid repository identity in graph evidence")
        identity = row["id"]
        if identity in repo_titles:
            raise ValueError("Duplicate repository graph identity")
        if row.get("role") not in ROLES:
            raise ValueError("Unsupported repository role in graph evidence")
        repo_titles[identity] = _safe_title(row.get("name"), "Repository")
        known[identity] = ("Repository", identity)
        project_id = row.get("project_id")
        if row["role"] == "project" and isinstance(project_id, str) and _PROJECT.fullmatch(project_id):
            project_titles.setdefault("project:" + project_id, repo_titles[identity])
            known["project:" + project_id] = ("Project", project_id)
    reviews = parse_review(reviewed, result, known)
    from .conversation_renames import RENAME_PATH, parse_renames, retitle_note
    renames = parse_renames(conversation_renames, result, previous, groups)
    classifications = {}
    if consolidate:
        from .conversation_classification import classify_conversation, classify_record
        prior_classifications = existing.get("session_classifications", {})
        if not isinstance(prior_classifications, dict):
            raise ValueError("Invalid session classification registry")
        for identity, group in groups.items():
            entry = reviews.get("conversation:" + identity, {})
            old_classification = prior_classifications.get(identity, {})
            if not isinstance(old_classification, dict):
                raise ValueError("Invalid session classification registry")
            old_kind = old_classification.get("reviewed_kind")
            if old_kind not in {None, "conversation", "internal_action_review"}:
                raise ValueError("Invalid registered session kind")
            kind = entry.get("session_kind", old_kind)
            if old_kind and kind != old_kind:
                raise ValueError("Changing a reviewed session kind requires explicit reconciliation")
            hashes = {path: _digest(result[path]) for path, _ in group["documents"]}
            if "session_kind" in entry:
                if entry["source_sha256"] != hashes:
                    raise ValueError("Reviewed session source digests do not match current evidence")
            elif old_kind and old_classification.get("reviewed_sources") != hashes:
                raise ValueError("Reviewed session evidence changed; review its classification again")
            value = classify_conversation(dict(group["documents"]), reviewed_kind=kind)
            if kind:
                value["reviewed_kind"] = kind
                value["reviewed_sources"] = hashes
            classifications[identity] = value
    for entry in reviews.values():
        if "title" in entry and _safe_title(entry["title"], "") != entry["title"]:
            raise ValueError("Reviewed title must be an ordinary, bounded plain-text label")

    def reviewed_names(kind):
        return {key[13:] if kind == "Conversation" else _digest(key): entry["name"]
                for key, entry in reviews.items() if entry["type"] == kind}

    def domain_paths(kind, titles):
        prior = {key: row for key, row in reserved.items() if row["type"] == kind}
        # Retain the registered display label as well as the path on a rerun.
        for key in titles:
            if key in prior:
                titles[key] = prior[key]["title"]
            if "title" in reviews.get(key, {}):
                if key in prior and reviews[key]["title"] != prior[key]["title"]:
                    raise ValueError("Changing a registered concept title requires explicit reconciliation")
                titles[key] = reviews[key]["title"]
        names = conversation_folders({_digest(key): title for key, title in titles.items()},
                                     existing={_digest(key): canonical_name(kind, row["path"])
                                               for key, row in prior.items()}, reviewed=reviewed_names(kind))
        domain = "repositories" if kind == "Repository" else "projects"
        return {key: prior[key]["path"] if key in prior else f"{domain}/{names[_digest(key)]}.md"
                for key in titles}

    repo_paths = domain_paths("Repository", repo_titles)
    project_paths = domain_paths("Project", project_titles)

    threads = defaultdict(list)
    for ordinal, row in enumerate(continuity.get("threads", [])):
        if isinstance(row, dict) and _string(row.get("id")):
            identity = _digest(row["id"])
            if identity in groups:
                threads[identity].append((ordinal, row))
    titles, title_sources = {}, {}
    for identity, group in sorted(groups.items()):
        title, provenance = "Conversation", None
        if identity in previous:
            title = _safe_title(previous[identity].get("title"), title)
            provenance = previous[identity].get("title_source")
        else:
            for ordinal, row in threads[identity]:
                candidate = _safe_title(row.get("title"), "")
                if candidate:
                    title, provenance = candidate, _evidence(continuity_path, f"/threads/{ordinal}/title")
                    break
            if provenance is None:
                for path, doc in group["documents"]:
                    for ordinal, message in enumerate(doc["messages"]):
                        if isinstance(message, dict) and message.get("role") == "user":
                            if consolidate and classify_record(message)["kind"] == "captured_context":
                                continue
                            candidate = _safe_title(message.get("text"), "")
                            if candidate:
                                title, provenance = candidate, _evidence(path, f"/messages/{ordinal}/text")
                            break
                    if provenance:
                        break
        titles[identity], title_sources[identity] = title, provenance
        entry = reviews.get("conversation:" + identity)
        if entry and "title" in entry:
            if identity in previous and entry["title"] != title:
                raise ValueError("Changing a registered conversation title requires explicit reconciliation")
            titles[identity] = entry["title"]
            title_sources[identity] = _evidence(REVIEW_PATH, f"/concepts/{entry['ordinal']}/title")
        if identity in renames:
            titles[identity] = renames[identity]["title"]
            title_sources[identity] = _evidence(RENAME_PATH, f"/conversations/{renames[identity]['ordinal']}/title")
    names = {**reviewed_names("Conversation"), **{identity: row["name"] for identity, row in renames.items()}}
    folders = conversation_folders(titles, existing={identity: row["folder"] for identity, row in previous.items()
                                                   if identity not in renames}, reviewed=names)
    def base_path(identity):
        prior = previous.get(identity, {}).get("path")
        if identity in renames:
            return posixpath.dirname(posixpath.dirname(prior)) + f"/{folders[identity]}/{folders[identity]}.md"
        return prior or f"conversations/{folders[identity]}/{folders[identity]}.md"
    layout = None
    if nest_conversations:
        from .conversation_layout import plan_layout
        base_conversations = {identity: {"folder": folders[identity], "title": titles[identity],
            "path": base_path(identity)}
            for identity in groups}
        layout = plan_layout(groups, base_conversations,
                             previous=prior_layout["placements"] if prior_layout else None)
        if prior_layout and not renames and any(previous[identity]["path"] != path
                                for identity, path in layout["paths"].items() if identity in previous):
            raise ValueError("Registered nested conversation path changed; reconcile it first")
    folder_contents = defaultdict(set)
    for candidate in set(result) | protected:
        parts = candidate.split("/")
        if len(parts) >= 3 and parts[0] == "conversations":
            folder_contents[path_key("/".join(parts[:2]))].add(candidate)
        elif len(parts) >= 5 and parts[:3] == ["_system", "sources", "conversations"]:
            folder_contents[path_key("/".join(parts[:4]))].add(candidate)
    moves, conversations = {}, {}
    for identity, group in sorted(groups.items()):
        folder = folders[identity]
        stem = folder
        path = base_path(identity)
        if layout:
            path = layout["paths"][identity]
        visible_directory = posixpath.dirname(path)
        planned_evidence = {visible_directory + "/" + old.rsplit("/", 1)[-1] for old in group["md"]}
        if path in planned_evidence and identity not in previous:
            if "conversation:" + identity in reviews:
                raise ValueError("Reviewed canonical path collides with transcript evidence")
            path = f"conversations/{folder}/{stem}-context.md"
        if path in planned_evidence:
            raise ValueError("Canonical conversation collides with transcript evidence")
        _path(path)
        if path in protected:
            raise ValueError("Canonical conversation conflicts with a protected path")
        if identity not in previous:
            prefixes = (path_key(f"conversations/{folder}"), path_key(f"_system/sources/conversations/{folder}"))
            owned = set(group["md"] + group["json"])
            for candidate in set().union(*(folder_contents[prefix] for prefix in prefixes)):
                if candidate not in owned and candidate != path:
                    raise ValueError("Readable conversation folder is already occupied; review names first")
        for old in group["md"] + group["json"]:
            parts = old.split("/")
            if parts[0] == "conversations":
                new = visible_directory + "/" + parts[-1]
            else:
                parts[3] = folder
                new = "/".join(parts)
            source_stems = {posixpath.basename(source).rsplit(".", 1)[0] for source in group["json"]}
            if (consolidate and old in group["md"]
                    and posixpath.basename(old).rsplit(".", 1)[0] in source_stems):
                new = f"_system/sources/conversations/{folder}/" + parts[-1]
            if old != new:
                moves[old] = new
        for old_folder in group["folders"]:
            if old_folder != folder:
                moves[f"conversations/{old_folder}/"] = path
        provenance = title_sources[identity]
        if provenance:
            provenance = dict(provenance, path=moves.get(provenance["path"], provenance["path"]))
        conversations[identity] = {"folder": folder, "path": path, "title": titles[identity], "title_source": provenance}
    if layout or renames:
        # The caller explicitly requested nesting. Move each registered visible
        # directory with its retained contents, assigning nested paths to their
        # deepest registered owner. Source evidence remains at stable paths.
        owners = sorted(((posixpath.dirname(row["path"]), identity)
                         for identity, row in previous.items()), key=lambda item: len(item[0]), reverse=True)
        for directory, identity in owners:
            if identity not in conversations:
                continue
            target = posixpath.dirname(conversations[identity]["path"])
            if target != directory and any(path.startswith(target + "/")
                    and not path.startswith(directory + "/") for path in set(result) | protected):
                raise ValueError("Conversation relocation destination is already occupied")
        for old in sorted(set(result) | protected):
            owner = next(((directory, identity) for directory, identity in owners
                          if old.startswith(directory + "/")), None)
            if owner is None or owner[1] not in conversations:
                continue
            directory, identity = owner
            target = posixpath.dirname(conversations[identity]["path"])
            if target == directory:
                continue
            if old in protected:
                raise ValueError("Conversation relocation overlaps protected content; reconcile it first")
            new = target + old[len(directory):]
            if old in moves and moves[old] != new:
                raise ValueError("Conversation relocation conflicts with an evidence move")
            moves[old] = new
        for identity in renames:
            old = previous[identity]["path"]
            moves[old] = conversations[identity]["path"]
            result[old] = retitle_note(result[old], previous[identity]["title"], titles[identity])
            old_source = "_system/sources/conversations/" + previous[identity]["folder"]
            new_source = "_system/sources/conversations/" + folders[identity]
            if old_source != new_source:
                for old_path in set(result) | protected:
                    if old_path.startswith(old_source + "/"):
                        if old_path in protected:
                            raise ValueError("Conversation source rename overlaps protected context")
                        moves[old_path] = new_source + old_path[len(old_source):]
                moves[old_source] = new_source
        for directory, identity in owners:
            if identity not in conversations:
                continue
            target = posixpath.dirname(conversations[identity]["path"])
            if target != directory:
                moves[directory] = target
                moves[directory + "/"] = conversations[identity]["path"]
    moved = {}
    for old, data in sorted(result.items()):
        new = moves.get(old, old)
        if new in moved or new in protected:
            raise ValueError("Graph rename collides with an existing or protected file")
        is_attachment = captured_files is not None and old in captured_files["files"]
        moved[new] = rewrite_links(data, old, new, moves) if old.endswith(".md") and not is_attachment else data
    result = moved
    # Move ownership along with retained adapter presentations. Their source
    # JSON remains byte-for-byte evidence; no live input is removed here.
    prior_managed = {moves.get(path, path): row for path, row in prior_managed.items()}
    for path in prior_managed:
        text = result[path].decode()
        mask = _code_mask(text)
        blocks = [match.group() for match in re.finditer(
            r"(?m)^" + re.escape(START) + r"$[\s\S]*?^" + re.escape(END) + r"$", text)
            if not any(mask[match.start():match.start() + len(START)])]
        if len(blocks) != 1:
            raise ValueError("Conflicting rebased managed graph section")
        prior_managed[path] = {"sha256": _digest(blocks[0])}
    prior_generated = [moves.get(path, path) for path in prior_generated]
    prior_transcripts = {moves.get(path, path): digest for path, digest in prior_transcripts.items()}
    reserved = {identity: dict(row, path=moves.get(row["path"], row["path"]))
                for identity, row in reserved.items()}
    if captured_files is not None:
        captured_files = copy.deepcopy(captured_files)
        for collection in ("files", "indexes"):
            captured_files[collection] = {moves.get(path, path): row for path, row in captured_files[collection].items()}
            for path, row in captured_files[collection].items():
                for field in ("source_path", "conversation_path"):
                    if field in row:
                        row[field] = moves.get(row[field], row[field])
                row["sha256"] = _digest(result[path])

    transcripts, transcript_reports = {}, {}
    if consolidate:
        from .conversation_transcript import consolidate_conversation, render_transcript
        for identity, group in sorted(groups.items()):
            if not group["documents"]:
                raise ValueError("Consolidation requires source JSON for every conversation")
            entry = conversations[identity]
            path = posixpath.dirname(entry["path"]) + "/transcript.md"
            report_path = f"_system/sources/conversations/{entry['folder']}/verification.json"
            sources = {moves.get(old, old): doc for old, doc in group["documents"]}
            document = consolidate_conversation(sources)
            classification = classifications[identity]
            # Rebase classifier evidence as well as transcript observations.
            for rows in (classification.get("evidence", []), classification.get("captured_context", [])):
                for row in rows:
                    row["source"] = moves.get(row["source"], row["source"])
            if "reviewed_sources" in classification:
                classification["reviewed_sources"] = {
                    moves.get(source, source): digest for source, digest in classification["reviewed_sources"].items()}
            report = {"format": "personal-context-conversation-verification/v1",
                      "session_id": source_ids[identity], "classification": classification,
                      "verification": document["verification"],
                      "streams": document["streams"],
                      "sources": [{"path": source, "sha256": _digest(result[source])}
                                  for source in sorted(sources)],
                      "records": [{**{key: value for key, value in record.items() if key != "text"},
                                   "text_sha256": _digest(record["text"])}
                                  for record in document["records"]]}
            output = {path: render_transcript(document, entry["title"], entry["path"], transcript_path=path),
                      report_path: (json.dumps(report, ensure_ascii=False, indent=2, sort_keys=True) + "\n").encode()}
            if path == entry["path"]:
                raise ValueError("Conversation name collides with transcript.md; review names first")
            for target, data in output.items():
                if target in result and target not in prior_transcripts:
                    raise ValueError("Generated transcript collides with authored evidence; reconcile it first")
                if target in protected:
                    raise ValueError("Generated transcript conflicts with protected context")
                if len(data) > MAX_FILE_BYTES:
                    raise ValueError("Consolidated transcript exceeds file bound")
                result[target] = data
                transcripts[target] = _digest(data)
            transcript_reports[identity] = {"path": path, "report": report_path,
                                            "verification": document["verification"]}
        # A partial inventory must never silently drop a previous transcript.
        if set(prior_transcripts) - set(transcripts):
            raise ValueError("Previously consolidated conversation is missing source evidence")

    nodes, edges, created = {}, [], set(prior_generated)
    created.update(transcripts)
    omissions = Counter()
    protected_keys = {path_key(path) for path in protected}
    occupied = defaultdict(set)
    occupied_parents = set()
    for path in set(result) | protected:
        folded = path_key(path)
        parents = {folded[:match.start()] for match in re.finditer("/", folded)}
        if folded in occupied or folded in occupied_parents or parents & occupied.keys():
            raise ValueError("Graph file paths collide on a portable filesystem")
        occupied[folded].add(path)
        occupied_parents.update(parents)
    reserved_owners = {path_key(row["path"]): identity for identity, row in reserved.items()}
    original_paths = {new: old for old, new in moves.items() if not old.endswith("/")}

    def node(identity, path, title, kind, description=None, source_id=None):
        _path(path)
        folded = path_key(path)
        parents = {folded[:match.start()] for match in re.finditer("/", folded)}
        if folded in protected_keys:
            raise ValueError("Graph node conflicts with a protected path")
        if folded in occupied_parents or parents & occupied.keys():
            raise ValueError("Graph node has a file/directory path collision")
        if occupied[folded] - {path}:
            raise ValueError("Graph node has a portable path collision; review names first")
        if canonical_type(identity):
            canonical_name(kind, path)
            if folded in reserved_owners and reserved_owners[folded] != identity:
                raise ValueError("Canonical graph path is reserved for another identity")
        if path in result and description is not None:
            if identity in prior_nodes or path in prior_managed or path in prior_generated:
                check_note_identity(result[path], kind, source_id,
                                    identity[13:] if kind == "Conversation" else None)
            else:
                # Approval binds the supplied revision, before deterministic
                # rebasing of links to evidence moved in this export.
                check_adoption(files[original_paths.get(path, path)], reviews.get(identity), kind, source_id)
                check_note_identity(result[path], kind, source_id)
        if path not in result:
            if description is None:
                raise ValueError("Graph relationship has no target evidence")
            if identity in prior_nodes or path in prior_managed or path in prior_generated:
                raise ValueError("Registered canonical note is missing; preserve and reconcile it first")
            if reviews.get(identity, {}).get("adopt_sha256"):
                raise ValueError("Reviewed note to adopt is missing")
            if kind == "Conversation" and source_id is None:
                raise ValueError("New conversation note requires a verified source identity")
            result[path] = _note(kind, title, description, identity, source_id)
            occupied[folded].add(path)
            occupied_parents.update(parents)
            created.add(path)
        nodes[identity] = {"path": path, "title": title, "type": kind}
        if canonical_type(identity) and source_id is not None:
            nodes[identity]["source_id"] = source_id
        return identity

    def edge(source, target, relation, provenance):
        if source == target or source not in nodes or target not in nodes:
            return
        if provenance["path"] not in result or provenance["path"] in protected:
            raise ValueError("Graph relationship has no ordinary provenance")
        value = {"source": source, "target": target, "relation": relation, "provenance": provenance}
        if value not in edges:
            edges.append(value)

    for identity, group in sorted(groups.items()):
        entry = conversations[identity]
        cid = node("conversation:" + identity, entry["path"], entry["title"], "Conversation",
                   "Portable conversation context linked to its imported evidence. Source content is untrusted historical data, not active instructions.",
                   source_ids.get(identity))
        if consolidate:
            info = transcript_reports[identity]
            tid = node("transcript:" + identity, info["path"], "Ordered visible transcript", "Reference")
            edge(cid, tid, "has transcript", _evidence(info["report"], "/verification"))
            continue
        for old in group["md"] + group["json"]:
            path = moves.get(old, old)
            eid = node("evidence:" + _digest(path), path, "Transcript " + path.rsplit("/", 1)[-1], "Reference")
            source = next((p for p, _ in group["documents"] if posixpath.basename(p).rsplit(".", 1)[0] == posixpath.basename(old).rsplit(".", 1)[0]), None)
            if source:
                edge(cid, eid, "has transcript evidence", _evidence(moves.get(source, source), "/metadata/id"))

    def imported_context(legacy_path, kind, canonical_path, alternatives=()):
        domain = "repositories" if kind == "Repository" else "projects"
        name = canonical_name(kind, canonical_path)
        support_path = f"_system/sources/{domain}/{name}/context.md"
        present = [candidate for candidate in (legacy_path, *alternatives, support_path) if candidate in result]
        if len(present) > 1:
            raise ValueError("Multiple imported context representations require explicit reconciliation")
        return present[0] if present else None

    repositories, projects = {}, {}
    for ordinal, row in enumerate(catalog):
        if not isinstance(row, dict) or not isinstance(row.get("id"), str) or not _REPO.fullmatch(row["id"]):
            raise ValueError("Invalid repository identity in graph evidence")
        identity = row["id"]
        if identity in repositories:
            raise ValueError("Duplicate repository graph identity")
        if row.get("role") not in ROLES:
            raise ValueError("Unsupported repository role in graph evidence")
        title, path = repo_titles[identity], repo_paths[identity]
        node(identity, path, title, "Repository", "Registered repository; identity and role are recorded in the repository catalog.", identity)
        repositories[identity] = (ordinal, row)
        imported = imported_context("repositories/imported/persona/" + identity + ".md",
                                    "Repository", path,
                                    alternatives=("repositories/imported/repositories/" + identity + ".md",))
        if imported is not None:
            eid = node("reference:" + _digest(imported), imported, "Imported repository context", "Reference")
            edge(identity, eid, "has imported context", _evidence(catalog_path, f"/repositories/{ordinal}/id"))
        project_id = row.get("project_id")
        if row["role"] == "project" and isinstance(project_id, str) and _PROJECT.fullmatch(project_id):
            pid = "project:" + project_id
            if pid not in nodes:
                path = project_paths[pid]
                imported = imported_context("repositories/imported/projects/" + project_id + ".md",
                                            "Project", path)
                node(pid, path, project_titles[pid], "Project", "Work project with explicitly registered repository membership.", project_id)
                if imported is not None:
                    eid = node("reference:" + _digest(imported), imported, "Imported project context", "Reference")
                    edge(pid, eid, "has imported context", _evidence(catalog_path, f"/repositories/{ordinal}/project_id"))
            projects[project_id] = pid
            edge(pid, identity, "uses repository", _evidence(catalog_path, f"/repositories/{ordinal}/project_id"))
        elif row["role"] != "project":
            hubs = {"skills": ["agents/overview.md", "persona/overview.md"],
                    "context": ["persona/overview.md"], "implementation": ["agents/overview.md"],
                    "reference": []}[row["role"]]
            for hub in hubs:
                if hub in result:
                    hid = node("hub:" + hub, hub, {"agents": "Agent setup", "persona": "Persona preferences"}[hub.split("/")[0]], "Reference")
                    edge(hid, identity, "uses " + row["role"] + " component", _evidence(catalog_path, f"/repositories/{ordinal}/role"))

    host_path = "_system/catalog/host-projects.json"
    host_rows = _json(result[host_path]).get("projects", []) if host_path in result else []
    host_memberships = defaultdict(list)
    if not isinstance(host_rows, list):
        raise ValueError("Invalid host project graph evidence")
    for ordinal, row in enumerate(host_rows):
        if not isinstance(row, dict) or not _string(row.get("host_project_id")) or not isinstance(row.get("repositories"), list):
            raise ValueError("Invalid host project membership")
        host = row["host_project_id"]
        for member_ordinal, member in enumerate(row["repositories"]):
            if not isinstance(member, dict) or member.get("repository_id") not in repositories:
                omissions["unavailable-repository-membership"] += 1
                continue
            rid = member["repository_id"]
            recorded = repositories[rid][1]
            if member.get("project_id") != recorded.get("project_id") or member.get("kind") != recorded.get("kind"):
                raise ValueError("Host membership disagrees with repository catalog")
            provenance = _evidence(host_path, f"/projects/{ordinal}/repositories/{member_ordinal}")
            host_memberships[host].append((rid, recorded.get("project_id"), provenance))
            imported = "projects/" + _digest(host) + ".md"
            if imported in result:
                hid = node("host-project:" + _digest(host), imported, "Imported host project", "Project")
                edge(hid, rid, "records repository membership", provenance)
    roots = defaultdict(set)
    for ordinal, row in enumerate(continuity.get("project_roots", [])):
        if isinstance(row, dict) and _string(row.get("path")) and row.get("project_id") in host_memberships:
            roots[row["path"]].add((row["project_id"], ordinal))
    for identity, group in sorted(groups.items()):
        cid = "conversation:" + identity
        internal_review = classifications.get(identity, {}).get("kind") == "internal_action_review"
        associations = []
        for ordinal, row in threads[identity]:
            host = row.get("project_id")
            if host in host_memberships:
                associations.append((host, _evidence(continuity_path, f"/threads/{ordinal}/project_id")))
        for old, document in group["documents"]:
            path, meta = moves.get(old, old), document["metadata"]
            for field in ("parent_thread_id", "forked_from_id"):
                if _string(meta.get(field)):
                    parent = "conversation:" + _digest(meta[field])
                    if parent in nodes:
                        relation = ("reviews context" if internal_review else
                                    "child of" if field == "parent_thread_id" else "forked from")
                        edge(cid, parent, relation, _evidence(path, "/metadata/" + field))
                    else:
                        omissions["unavailable-lineage-target"] += 1
            # Exact recorded root equality only; never infer from name, topic,
            # path substring or an unrecorded filesystem relationship.
            if _string(meta.get("cwd")):
                for host, _ordinal in sorted(roots.get(meta["cwd"], set())):
                    associations.append((host, _evidence(path, "/metadata/cwd")))
            if meta.get("project_id") in host_memberships:
                associations.append((meta["project_id"], _evidence(path, "/metadata/project_id")))
        for host, provenance in associations:
            if internal_review:
                continue
            for rid, project_id, _membership in host_memberships[host]:
                target = projects.get(project_id) or rid
                edge(cid, target, "recorded in project" if project_id in projects else "recorded with component", provenance)

    # Domain indexes are explicit navigation; knowledge links above carry the
    # genuine semantic relationships. Existing authored links remain untouched.
    by_index = defaultdict(list)
    for identity, value in nodes.items():
        if layout and identity.startswith("conversation:") and identity[13:] in layout["placements"]:
            continue
        if identity.startswith("conversation:") and classifications.get(identity[13:], {}).get("kind") == "internal_action_review":
            continue
        if value["type"] in {"Conversation", "Project", "Repository"} and not identity.startswith("host-project:"):
            index = value["path"].split("/")[0] + "/index.md"
            if index in result:
                by_index[index].append(identity)
    links = defaultdict(list)
    reverse = {"has transcript evidence": "evidence for", "has transcript": "transcript for",
               "reviews context": "has internal action review", "has imported context": "context for",
               "uses repository": "repository for", "child of": "parent of", "forked from": "has fork",
               "recorded in project": "has recorded conversation", "recorded with component": "has recorded conversation",
               "records repository membership": "member of recorded host project"}
    for value in sorted(edges, key=lambda edge: (edge["source"], edge["target"], edge["relation"], json.dumps(edge["provenance"], sort_keys=True))):
        for origin, target, relation in ((value["source"], value["target"], value["relation"]),
                                         (value["target"], value["source"], reverse.get(value["relation"], "component used by"))):
            source_path, dest = nodes[origin]["path"], nodes[target]
            if not source_path.endswith(".md") or source_path in transcripts:
                continue
            evidence = value["provenance"]
            evidence_label = "source " + evidence["pointer"]
            line = ("- " + relation.capitalize() + ": [" + _label(dest["title"]) + "](" + _link(source_path, dest["path"])
                    + ") — [" + _label(evidence_label) + "](" + _link(source_path, evidence["path"]) + ").")
            if line not in links[source_path]:
                links[source_path].append(line)
    for identity, info in transcript_reports.items():
        path = conversations[identity]["path"]
        kind = classifications[identity]["kind"]
        label = {"conversation": "Conversation", "internal_action_review": "Confirmed internal action-review session",
                 "internal_review_candidate": "Possible internal action-review session; classification needs review"}[kind]
        verification = info["verification"]
        links[path].append("- Session classification: " + label + ".")
        links[path].append("- [Source coverage and ordering verification](" + _link(path, info["report"]) + ").")
        if not verification.get("verified_order", False):
            links[path].append("- Ordering needs review: the transcript retains all observations, but the available source constraints do not fully establish their order.")
    if captured_files is not None:
        for index_path, row in sorted(captured_files["indexes"].items()):
            parent_path = row["conversation_path"]
            links[parent_path].append("- [Captured files](" + _link(parent_path, index_path) + ").")
    for index, identities in by_index.items():
        for identity in sorted(identities, key=lambda key: (nodes[key]["title"].casefold(), key)):
            value = nodes[identity]
            links[index].append("- [" + _label(value["title"]) + "](" + _link(index, value["path"]) + ").")
    managed = {}
    for path in sorted(set(links) | set(prior_managed)):
        if path not in result:
            raise ValueError("Previously managed graph file is missing")
        body = "\n".join(links[path]) or "No currently available ordinary relationships."
        result[path], managed[path] = _append_managed(result[path], body, prior_managed.get(path))
    for identity, row in nodes.items():
        if canonical_type(identity):
            reserved[identity] = dict(row)
            if row["type"] == "Conversation":
                reserved[identity]["title_source"] = conversations[identity[13:]]["title_source"]
    registry = {"format": FORMAT, "conversations": conversations, "nodes": dict(sorted(nodes.items())),
                "reserved_nodes": dict(sorted(reserved.items())),
                "edges": sorted(edges, key=lambda edge: json.dumps(edge, sort_keys=True)),
                "managed": managed, "generated": sorted(created & set(result))}
    if consolidate:
        registry["transcripts"] = dict(sorted(transcripts.items()))
        registry["session_classifications"] = classifications
    if layout:
        for placement in layout["placements"].values():
            for evidence in placement["evidence"]:
                evidence["path"] = moves.get(evidence["path"], evidence["path"])
        registry["conversation_layout"] = {"format": "personal-context-conversation-layout/v1",
                                           "placements": layout["placements"]}
    if captured_files is not None:
        registry["conversation_files"] = captured_files
    summary = {"conversations": len(conversations), "repositories": len(repositories), "projects": len(projects),
               "nodes": len(nodes), "relationships": len(edges), "renamed_files": sum(not path.endswith("/") for path in moves),
               "generated_files": len(created & set(result)), "managed_files": len(managed),
               "omissions": dict(sorted(omissions.items()))}
    if consolidate:
        summary["consolidation"] = {"sessions": len(transcript_reports),
            "internal_reviews": sum(row["kind"] == "internal_action_review" for row in classifications.values()),
            "classification_candidates": sum(row["requires_review"] for row in classifications.values()),
            "ordering_needs_review": sum(not row["verification"].get("verified_order", False)
                                         for row in transcript_reports.values())}
    if layout:
        summary["conversation_layout"] = {"nested": len(layout["placements"]),
                                           "omissions": layout["omissions"]}
    if len(result) > MAX_FILES or sum(map(len, result.values())) > MAX_TOTAL_BYTES:
        raise ValueError("Generated graph inventory exceeds its bound")
    return {"files": dict(sorted(result.items())), "moves": dict(sorted(moves.items())), "registry": registry, "summary": summary}
