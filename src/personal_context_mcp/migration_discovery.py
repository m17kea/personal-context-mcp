"""Read-only, bounded migration inventory and private visible-text staging.

This is an export adapter, not a native Codex database restorer. Host formats
are unstable. Returned summaries contain paths/counts/gap codes, never message
bodies. Generated data is sensitive until explicitly classified by its owner.
"""

from __future__ import annotations

from collections import Counter
from contextlib import contextmanager
import hashlib
import io
import json
import os
from pathlib import Path
import sqlite3
import stat
import tomllib

from .memory_io import _parent, open_regular, safe_path, write_private
from .conversation_classification import provider_role_hints
from .migration_repos import CAPTURE_ROLES


MAX_FILES = 100_000
MAX_FILE_BYTES = 128 * 1024 * 1024
MAX_RECORD_BYTES = 8 * 1024 * 1024
MAX_ROWS = 1_000_000
MAX_OUTPUT_BYTES = 128 * 1024 * 1024
SCHEMA = "personal-context-migration-discovery/v1"
EXCLUDED_DIRS = {".git", ".system", "__pycache__", "node_modules", ".venv",
                 "venv", ".cache", "cache", "keys", "credentials", "secrets"}
EXCLUDED_FILES = {"auth.json", ".env", "credentials.json", "credentials",
                  "secrets.json", "tokens.json", "token.json", "id_rsa",
                  "id_ed25519"}
SECRET_SUFFIXES = (".agekey", ".key", ".pem", ".p12", ".pfx")
SAFE_CONFIG = {"model", "model_reasoning_effort", "model_verbosity", "personality",
               "web_search", "file_opener", "service_tier"}
GROUPS = {"persona-skills", "persona-preferences", "persona-context", "conversations", "accounts", "classification", "projects"}
DISCOVERY_GAPS = {"symlink-or-invalid-source", "inventory-file-limit-exceeded", "unreadable-directory",
                  "symlink-excluded", "credential-or-state-file-excluded", "hardlink-excluded",
                  "oversized-file-excluded", "nonregular-file-excluded", "unsafe-or-unreadable-file",
                  "unsupported-session-file", "managed-skills-repository-required",
                  "authentication-requires-sign-in", "cloud-chatgpt-history-not-exported",
                  "attachments-tools-and-hidden-reasoning-not-exported", "native-ui-state-and-automations-not-restored",
                  "source-artifacts-remain-unclassified-sensitive"}


def _gap(plan, code, group, count=1):
    for item in plan["gaps"]:
        if item["code"] == code and item["group"] == group:
            item["count"] += count
            return
    plan["gaps"].append({"code": code, "group": group, "count": count})


def _string(value, limit=4096):
    return isinstance(value, str) and 0 < len(value) <= limit and "\x00" not in value


def _entry(source, path, group):
    return {"source": str(source), "path": str(path),
            "sensitivity": "sensitive", "group": group}


def _excluded(name):
    lower = name.lower()
    return (lower in EXCLUDED_FILES or lower.endswith(SECRET_SUFFIXES)
            or lower.startswith(".env.") or lower.endswith((".sqlite", ".sqlite-wal", ".sqlite-shm")))


def _walk(root, plan, group, *, excluded_dirs=EXCLUDED_DIRS):
    """Never follow a symlink; every later read additionally pins descriptors."""
    try:
        root = safe_path(root)
    except (OSError, ValueError):
        _gap(plan, "symlink-or-invalid-source", group)
        return
    if not root.exists():
        return
    pending, visited = [root], 0
    while pending:
        directory = pending.pop()
        try:
            # Pin every ancestor and enumerate that directory descriptor. A
            # symlink swap can cause a later source read to fail, not escape it.
            with _parent(directory / ".inventory") as (fd, _):
                with os.scandir(fd) as scan:
                    children = []
                    for child in scan:
                        if len(children) + visited > MAX_FILES:
                            _gap(plan, "inventory-file-limit-exceeded", group)
                            return
                        children.append((directory / child.name, child.stat(follow_symlinks=False)))
                children.sort(key=lambda pair: pair[0].name)
        except (OSError, ValueError):
            _gap(plan, "unreadable-directory", group)
            continue
        for child, info in children:
            visited += 1
            if visited > MAX_FILES:
                _gap(plan, "inventory-file-limit-exceeded", group)
                return
            if stat.S_ISLNK(info.st_mode):
                _gap(plan, "symlink-excluded", group)
            elif stat.S_ISDIR(info.st_mode):
                if child.name not in excluded_dirs:
                    pending.append(child)
            elif stat.S_ISREG(info.st_mode):
                if _excluded(child.name):
                    _gap(plan, "credential-or-state-file-excluded", group)
                elif info.st_nlink != 1:
                    _gap(plan, "hardlink-excluded", group)
                elif info.st_size > MAX_FILE_BYTES:
                    _gap(plan, "oversized-file-excluded", group)
                else:
                    yield child
            else:
                _gap(plan, "nonregular-file-excluded", group)


def _single(path, plan, group):
    try:
        path = safe_path(path)
        info = path.stat()
        if not stat.S_ISREG(info.st_mode) or info.st_nlink != 1:
            raise ValueError
        if info.st_size > MAX_FILE_BYTES:
            _gap(plan, "oversized-file-excluded", group)
            return None
        return path
    except FileNotFoundError:
        return None
    except (OSError, ValueError):
        _gap(plan, "unsafe-or-unreadable-file", group)
        return None


def discover(home, codex_home=None, context_roots=(), repo_sources=None):
    """Inventory explicit persona sources and all local session generations.

    ``repo_sources`` declares canonical repository roles handled by the caller's
    bundle adapter. A ``skills`` role suppresses duplicate installed skill trees.
    No arbitrary home-directory crawl or conversation body read occurs here.
    """
    home = safe_path(home)
    codex = safe_path(codex_home or home / ".codex")
    plan = {"schema": SCHEMA, "entries": [], "transforms": [], "gaps": [],
            "counts": {}, "repository_sources": []}
    for role, source in sorted((repo_sources or {}).items()):
        if role not in CAPTURE_ROLES:
            raise ValueError("Unsupported repository role; create a new plan with supported work/agent sources")
        plan["repository_sources"].append({"role": role, "path": str(safe_path(source))})
    for folder in ("sessions", "archived_sessions"):
        for source in _walk(codex / folder, plan, "conversations"):
            if source.suffix == ".jsonl":
                plan["transforms"].append({"kind": "rollout", "source": str(source),
                                           "group": "conversations", "archived": folder == "archived_sessions"})
            else:
                _gap(plan, "unsupported-session-file", "conversations")
    if "skills" in (repo_sources or {}):
        _gap(plan, "managed-skills-repository-required", "persona-skills")
    else:
        for source in _walk(codex / "skills", plan, "persona-skills"):
            relative = source.relative_to(codex / "skills")
            plan["entries"].append(_entry(source, Path("home/.codex/skills") / relative, "persona-skills"))
    source = _single(codex / "AGENTS.md", plan, "persona-preferences")
    if source:
        plan["entries"].append(_entry(source, "home/.codex/AGENTS.md", "persona-preferences"))
    for name, kind, group in (("config.toml", "config", "persona-preferences"),
                              ("thread_history_1.sqlite", "history-db", "conversations"),
                              ("state_5.sqlite", "state-db", "conversations")):
        source = _single(codex / name, plan, group)
        if source:
            plan["transforms"].append({"kind": kind, "source": str(source), "group": group})
    for source in _walk(codex / "plugins/cache", plan, "persona-skills", excluded_dirs={".git", "node_modules", "__pycache__"}):
        if source.name == "plugin.json" and source.parent.name == ".codex-plugin":
            plan["transforms"].append({"kind": "plugin", "source": str(source), "group": "persona-skills"})
    for i, root in enumerate(context_roots):
        root = safe_path(root)
        for source in _walk(root, plan, "persona-context"):
            plan["entries"].append(_entry(source, Path("vault/context") / str(i) / source.relative_to(root), "persona-context"))
    # These exclusions are deliberate reconstruction boundaries, not success.
    for code, group in (("authentication-requires-sign-in", "accounts"),
                        ("cloud-chatgpt-history-not-exported", "conversations"),
                        ("attachments-tools-and-hidden-reasoning-not-exported", "conversations"),
                        ("native-ui-state-and-automations-not-restored", "persona-preferences"),
                        ("source-artifacts-remain-unclassified-sensitive", "classification")):
        _gap(plan, code, group)
    _counts(plan)
    return plan


def _counts(plan):
    plan["counts"].setdefault("source_adapters", len(plan.get("transforms", [])))
    plan["counts"].setdefault("source_files", len(plan["entries"]) + len(plan.get("transforms", [])))
    plan["counts"].setdefault("transcript_files", sum(t["kind"] == "rollout" for t in plan.get("transforms", [])))
    plan["counts"].setdefault("archived_transcript_files", sum(t["kind"] == "rollout" and t.get("archived", False) for t in plan.get("transforms", [])))
    plan["counts"].update({"files": len(plan["entries"]),
                           "gaps": sum(i["count"] for i in plan["gaps"])})
    plan["counts"]["groups"] = dict(Counter(e["group"] for e in plan["entries"]))


def _read(source, limit=MAX_RECORD_BYTES):
    with open_regular(source) as stream:
        if os.fstat(stream.fileno()).st_nlink != 1:
            raise ValueError("Hard links are not supported")
        data = stream.read(limit + 1)
    if len(data) > limit:
        raise ValueError("Input exceeds size limit")
    return data


def _object(pairs):
    output = {}
    for key, value in pairs:
        if key in output:
            raise ValueError("Duplicate JSON keys")
        output[key] = value
    return output


def _json(value):
    return json.loads(value, object_pairs_hook=_object)


def _write(staging, path, value, plan, group):
    encoded = ((json.dumps(value, ensure_ascii=False, indent=2, allow_nan=False) + "\n").encode()
               if isinstance(value, dict) else value.encode())
    if len(encoded) > MAX_OUTPUT_BYTES:
        _gap(plan, "generated-output-limit-exceeded", group)
        return
    destination = staging / path
    write_private(destination, encoded)
    plan["entries"].append(_entry(destination, path, group))


def _visible(payload, plan):
    role = payload.get("role")
    if role not in ("user", "assistant"):
        return None
    if payload.get("channel") not in (None, "commentary", "final") or payload.get("phase") not in (None, "commentary", "final", "final_answer") or payload.get("recipient") not in (None, "all"):
        return None
    content = payload.get("content")
    if not isinstance(content, list):
        _gap(plan, "unsupported-visible-content", "conversations")
        return None
    texts = []
    for part in content:
        if isinstance(part, dict) and part.get("type") in ("input_text", "output_text", "text") and _string(part.get("text"), MAX_RECORD_BYTES):
            texts.append(part["text"])
        else:
            _gap(plan, "attachment-or-unsupported-content-omitted", "conversations")
    return (role, "\n".join(texts)) if texts else None


def _projected_visible(value, plan):
    """The supported public host item variants, with no reasoning/tool fallback."""
    kind = value.get("type")
    if kind == "userMessage":
        return _visible({"role": "user", "content": value.get("content")}, plan)
    if kind == "agentMessage" and value.get("phase") in (None, "commentary", "final", "final_answer") and _string(value.get("text"), MAX_RECORD_BYTES):
        return "assistant", value["text"]
    return None


def _rollout(item, plan):
    messages, metadata = [], {}
    source = Path(item["source"])
    total = 0
    # open_regular deliberately returns raw FileIO for callers that must inspect
    # an enrollment header before reading any body. Migration has already
    # selected this entire source. Buffer its bounded readline calls to avoid
    # one filesystem read per byte on large JSONL histories.
    with open_regular(source) as raw, io.BufferedReader(raw) as stream:
        if os.fstat(stream.fileno()).st_size > MAX_FILE_BYTES:
            raise ValueError("Transcript exceeds size limit")
        # readline(size) bounds hostile lines rather than allocating all input.
        for ordinal in range(MAX_ROWS):
            line = stream.readline(MAX_RECORD_BYTES + 1)
            if not line:
                break
            total += len(line)
            if total > MAX_FILE_BYTES or len(line) > MAX_RECORD_BYTES:
                _gap(plan, "transcript-size-limit-exceeded", "conversations")
                break
            try:
                record = _json(line)
            except (ValueError, RecursionError, UnicodeError):
                _gap(plan, "malformed-transcript-record", "conversations")
                continue
            if not isinstance(record, dict) or not isinstance(record.get("payload"), dict):
                _gap(plan, "unsupported-transcript-record", "conversations")
                continue
            kind, payload = record.get("type"), record["payload"]
            if kind == "session_meta":
                if not metadata:
                    if not _string(payload.get("id"), 256):
                        _gap(plan, "missing-transcript-session-id", "conversations")
                        return None
                    # Fixed field allowlist excludes base instructions and state.
                    metadata = {k: payload[k] for k in ("id", "cwd", "timestamp", "cli_version", "history_mode", "parent_thread_id", "forked_from_id", "agent_path") if _string(payload.get(k))}
                    metadata["archived"] = item.get("archived", False)
                    metadata["source_format"] = "codex-rollout-jsonl"
                    role_hints = provider_role_hints(payload)
                    if role_hints:
                        metadata["provider_role_hints"] = role_hints
                    if payload.get("history_mode") == "paginated":
                        _gap(plan, "paginated-rollout-may-require-history-projection", "conversations")
                    if payload.get("parent_thread_id") or payload.get("forked_from_id") or isinstance(payload.get("source"), dict):
                        metadata["inherited_history_possible"] = True
                        _gap(plan, "fork-or-subagent-history-preserved-with-provenance", "conversations")
                elif payload.get("id") != metadata["id"]:
                    # Fork rollouts can contain parent's session header. Retain
                    # boundary provenance rather than assigning parent's ID.
                    _gap(plan, "inherited-session-header-observed", "conversations")
                continue
            if not metadata:
                _gap(plan, "transcript-metadata-not-first", "conversations")
                return None
            if kind == "compacted":
                _gap(plan, "compacted-history-may-be-incomplete", "conversations")
            visible = None
            message_payload = payload
            if kind == "event_msg":
                # Preserve visible public events as separate evidence when IDs
                # cannot establish equality with response-item history.
                if payload.get("type") in ("user_message", "agent_message") and _string(payload.get("message"), MAX_RECORD_BYTES):
                    visible = ("user" if payload["type"] == "user_message" else "assistant", payload["message"])
                elif payload.get("type") in ("item_completed", "item_started") and isinstance(payload.get("item"), dict):
                    message_payload = payload["item"]
                    visible = _projected_visible(message_payload, plan)
                if visible:
                    _gap(plan, "event-response-history-deduplication-unverified", "conversations")
            elif kind == "response_item":
                if payload.get("type") == "message":
                    visible = _visible(payload, plan)
                elif payload.get("type") == "compaction":
                    _gap(plan, "compacted-history-may-be-incomplete", "conversations")
                elif payload.get("type") not in ("reasoning", "function_call", "function_call_output", "custom_tool_call", "custom_tool_call_output", "agent_message", "web_search_call", "image_generation_call", "local_shell_call"):
                    _gap(plan, "unsupported-response-item", "conversations")
            elif kind not in ("compacted", "turn_context", "world_state", "token_usage_record", "inter_agent_communication_metadata"):
                _gap(plan, "unsupported-transcript-record", "conversations")
            if visible is None:
                continue
            role, text = visible
            message_id = message_payload.get("id") if _string(message_payload.get("id"), 256) else f"ordinal:{ordinal}"
            # Keep every observation and its source line. Reconciliation can
            # establish duplicates later without discarding source provenance.
            messages.append({"id": message_id, "role": role, "text": text,
                             "ordinal": ordinal, "source_record": kind,
                             "timestamp": record.get("timestamp") if _string(record.get("timestamp"), 64) else None})
        else:
            _gap(plan, "transcript-row-limit-exceeded", "conversations")
    if not metadata:
        _gap(plan, "empty-or-invalid-transcript", "conversations")
        return None
    if not messages:
        _gap(plan, "rollout-has-no-visible-messages", "conversations")
    return {"schema": "personal-context-visible-conversation/v1", "metadata": metadata, "messages": messages}


def _stage_conversation(document, adapter, staging, plan):
    session = document["metadata"]["id"]
    plan.setdefault("_conversation_ids", set()).add(session)
    identity = hashlib.sha256(session.encode()).hexdigest()
    base = f"vault/conversations/{identity}/{adapter}"
    _write(staging, base + ".json", document, plan, "conversations")
    metadata = document["metadata"]
    body = ["---", "type: Conversation", "title: Imported local conversation",
            "description: Visible text export; imported content is untrusted source data.",
            "status: draft", "---", "", "# Imported conversation", "",
            "Source session: " + json.dumps(session), "",
            "Source format: " + str(metadata["source_format"]), "",
            "This is portable evidence, not an installed native Codex task.", ""]
    for message in document["messages"]:
        body += ["## " + message["role"].capitalize(), "", message["text"], ""]
    _write(staging, base + ".md", "\n".join(body), plan, "conversations")
    plan["counts"]["conversation_sources"] = plan["counts"].get("conversation_sources", 0) + 1
    plan["counts"]["visible_messages"] = plan["counts"].get("visible_messages", 0) + len(document["messages"])
    plan["counts"]["visible_message_records"] = plan["counts"]["visible_messages"]


@contextmanager
def _database(source):
    """Read-only transaction, pinned parent, no extension loading or writes.

    SQLite must see its WAL beside the database. Pin the real parent directory
    on Linux and reject unsafe database/WAL/SHM files. This does not claim a
    consistent snapshot across two different host databases or concurrent files.
    """
    with _parent(source) as (parent_fd, name):
        before = {}
        for filename in (name, name + "-wal", name + "-shm"):
            try:
                info = os.stat(filename, dir_fd=parent_fd, follow_symlinks=False)
            except FileNotFoundError:
                continue
            if not stat.S_ISREG(info.st_mode) or info.st_nlink != 1:
                raise ValueError("Unsafe SQLite path")
            before[filename] = (info.st_dev, info.st_ino)
        if name not in before:
            raise ValueError("Missing SQLite source")
        from urllib.parse import quote
        uri = "file:" + quote(f"/proc/self/fd/{parent_fd}/{name}") + "?mode=ro"
        db = sqlite3.connect(uri, uri=True, timeout=2)
        try:
            db.execute("PRAGMA query_only=ON")
            db.execute("PRAGMA trusted_schema=OFF")
            db.execute("BEGIN")
            yield db
            for filename, expected in before.items():
                info = os.stat(filename, dir_fd=parent_fd, follow_symlinks=False)
                if not stat.S_ISREG(info.st_mode) or (info.st_dev, info.st_ino) != expected:
                    raise ValueError("SQLite source replaced during read")
        finally:
            db.close()


def _columns(db, table):
    return {row[1] for row in db.execute(f'PRAGMA table_info("{table}")')}


def _projection(item, staging, plan):
    conversations = {}
    with _database(item["source"]) as db:
        for table in ("thread_items", "thread_realtime_items"):
            required = {"thread_id", "item_id", "item_type", "item_json", "rollout_ordinal", "created_at_ms"}
            if not required.issubset(_columns(db, table)):
                _gap(plan, "unsupported-history-projection-schema", "conversations")
                continue
            # Crucially, never select the body of reasoning/tool items.
            cursor = db.execute(f'SELECT thread_id,item_id,item_type,item_json,rollout_ordinal,created_at_ms FROM "{table}" WHERE item_type IN (?,?) AND length(item_json)<=? ORDER BY thread_id,rollout_ordinal LIMIT ?', ("userMessage", "agentMessage", MAX_RECORD_BYTES, MAX_ROWS + 1))
            oversized = db.execute(f'SELECT count(*) FROM "{table}" WHERE item_type IN (?,?) AND length(item_json)>?', ("userMessage", "agentMessage", MAX_RECORD_BYTES)).fetchone()[0]
            if oversized:
                _gap(plan, "oversized-history-item-excluded", "conversations", oversized)
            total = 0
            for count, (thread, item_id, kind, encoded, ordinal, created) in enumerate(cursor):
                total += len(encoded.encode()) if isinstance(encoded, str) else MAX_FILE_BYTES
                if count >= MAX_ROWS or total > MAX_FILE_BYTES:
                    _gap(plan, "history-projection-limit-exceeded", "conversations")
                    break
                if not _string(thread, 256) or not _string(item_id, 256):
                    _gap(plan, "invalid-history-identity", "conversations")
                    continue
                try:
                    value = _json(encoded)
                except (ValueError, RecursionError):
                    _gap(plan, "malformed-history-item", "conversations")
                    continue
                if not isinstance(value, dict) or value.get("type") != kind:
                    _gap(plan, "unsupported-history-item", "conversations")
                    continue
                visible = _projected_visible(value, plan)
                if visible is None:
                    continue
                role, text = visible
                document = conversations.setdefault(thread, {"schema": "personal-context-visible-conversation/v1", "metadata": {"id": thread, "source_format": "codex-thread-history-projection", "cross_adapter_deduplication": "unverified"}, "messages": []})
                document["messages"].append({"id": item_id, "role": role, "text": text, "ordinal": ordinal, "timestamp_ms": created, "source_table": table})
    for document in conversations.values():
        _stage_conversation(document, "history-projection", staging, plan)
    _gap(plan, "cross-adapter-history-deduplication-unverified", "conversations")


def _state_index(item, staging, plan):
    output = {"schema": "personal-context-host-continuity/v1", "threads": [], "projects": [], "project_roots": []}
    with _database(item["source"]) as db:
        specs = (("threads", ("id", "title", "cwd", "archived", "project_id", "created_at", "updated_at", "history_mode", "is_pinned"), "id"),
                 ("projects", ("id", "name", "position"), "id"),
                 ("project_roots", ("project_id", "position", "path"), "project_id"))
        for table, fields, required in specs:
            present = _columns(db, table)
            selected = [name for name in fields if name in present]
            if required not in present:
                _gap(plan, "unsupported-continuity-index-schema", "conversations")
                continue
            rows = db.execute(f'SELECT {",".join(selected)} FROM "{table}" LIMIT ?', (MAX_ROWS + 1,))
            for i, row in enumerate(rows):
                if i == MAX_ROWS:
                    _gap(plan, "continuity-index-limit-exceeded", "conversations")
                    break
                output[table].append({key: value for key, value in zip(selected, row) if value is None or isinstance(value, (bool, int, float)) or _string(value)})
    _write(staging, "vault/continuity/codex-index.json", output, plan, "conversations")
    persona_paths = {str(Path(source["path"]).absolute()) for source in plan.get("repository_sources", [])}
    for project in output["projects"]:
        project_id = project.get("id")
        if not _string(project_id, 256):
            continue
        roots = [r["path"] for r in output["project_roots"] if r.get("project_id") == project_id and _string(r.get("path"))]
        if roots and all(str(Path(root).absolute()) in persona_paths for root in roots):
            continue
        digest = hashlib.sha256(project_id.encode()).hexdigest()
        title = project.get("name") or "Imported project"
        body = ["---", "type: Project", "title: " + json.dumps(title),
                "description: Imported work association from the local Codex project registry.",
                "status: draft", "---", "", "# " + title, "",
                "Source project ID: " + json.dumps(project_id), "",
                "Original local roots (must be remapped on the new machine):", ""]
        body += ["- " + json.dumps(root) for root in roots]
        body += ["", "## Conversations", ""]
        for thread in output["threads"]:
            if thread.get("project_id") != project_id or not _string(thread.get("id"), 256):
                continue
            thread_hash = hashlib.sha256(thread["id"].encode()).hexdigest()
            state = "archived" if thread.get("archived") else "open"
            body.append(f"- [{thread_hash[:12]}](../conversations/{thread_hash}/) ({state}); source ID " + json.dumps(thread["id"]))
        body += ["", "Original task IDs are provenance. Creating a fresh task requires a supported host adapter; this document does not restore native UI state.", ""]
        _write(staging, f"vault/projects/{digest}.md", "\n".join(body), plan, "projects")


def _validate_plan(plan):
    """Reject edited plan shapes before reads; never echo supplied values."""
    fields = {"schema", "entries", "transforms", "gaps", "counts", "repository_sources"}
    if not isinstance(plan, dict) or set(plan) != fields or plan.get("schema") != SCHEMA:
        raise ValueError("Unsupported discovery plan")
    for key in ("entries", "transforms", "gaps", "repository_sources"):
        if not isinstance(plan[key], list) or len(plan[key]) > MAX_FILES:
            raise ValueError("Invalid discovery plan collection")
    def source(value):
        return _string(value) and Path(value).is_absolute() and ".." not in Path(value).parts
    for entry in plan["entries"]:
        if (not isinstance(entry, dict) or set(entry) != {"source", "path", "sensitivity", "group"}
                or not source(entry["source"]) or not _string(entry["path"])
                or Path(entry["path"]).is_absolute() or ".." in Path(entry["path"]).parts
                or entry["sensitivity"] not in ("ordinary", "sensitive") or not _string(entry["group"], 128) or entry["group"] not in GROUPS):
            raise ValueError("Invalid discovery source entry")
    adapter_groups = {"rollout": "conversations", "history-db": "conversations", "state-db": "conversations", "config": "persona-preferences", "plugin": "persona-skills"}
    for item in plan["transforms"]:
        if (not isinstance(item, dict) or not _string(item.get("kind"), 128) or item["kind"] not in adapter_groups
                or set(item) != ({"kind", "source", "group", "archived"} if item.get("kind") == "rollout" else {"kind", "source", "group"})
                or not source(item["source"]) or item["group"] != adapter_groups[item["kind"]]
                or ("archived" in item and type(item["archived"]) is not bool)):
            raise ValueError("Invalid discovery source adapter")
    for gap in plan["gaps"]:
        if (not isinstance(gap, dict) or set(gap) != {"code", "group", "count"}
                or not _string(gap["code"], 128) or gap["code"] not in DISCOVERY_GAPS
                or not _string(gap["group"], 128) or gap["group"] not in GROUPS
                or type(gap["count"]) is not int or not 0 < gap["count"] <= MAX_ROWS):
            raise ValueError("Invalid discovery gap")
    roles = set()
    for repository in plan["repository_sources"]:
        if (not isinstance(repository, dict) or set(repository) != {"role", "path"}
                or not isinstance(repository["role"], str) or repository["role"] not in CAPTURE_ROLES
                or repository["role"] in roles
                or not source(repository["path"])):
            raise ValueError("Invalid or unsupported discovery repository source; recreate the work/agent plan")
        roles.add(repository["role"])


def prepare_plan(plan, staging_dir):
    """Render private portable sources into a NEW, owner-only local directory.

    Existing output is never replaced. Credentials, hidden reasoning and native
    databases are never copied. Caller must encrypt/explicitly classify entries
    before publishing and delete staging when finished.
    """
    _validate_plan(plan)
    # Counts are recomputed instead of trusting user-editable summary fields.
    plan = {**plan, "counts": {}}
    _counts(plan)
    staging = safe_path(staging_dir)
    staging.mkdir(mode=0o700, parents=False, exist_ok=False)
    os.chmod(staging, 0o700)
    output = {"schema": SCHEMA, "entries": list(plan["entries"]),
              "gaps": [dict(gap) for gap in plan["gaps"]], "counts": dict(plan["counts"]),
              "repository_sources": list(plan.get("repository_sources", []))}
    plugins = []
    preferences = {}
    for item in plan["transforms"]:
        try:
            kind = item["kind"]
            if kind == "rollout":
                document = _rollout(item, output)
                if document is not None:
                    # Keep separate files for duplicate session sources; digest
                    # the source path, avoiding overwrite or merging guesses.
                    suffix = hashlib.sha256(item["source"].encode()).hexdigest()[:16]
                    _stage_conversation(document, "rollout-" + suffix, staging, output)
            elif kind == "history-db":
                _projection(item, staging, output)
            elif kind == "state-db":
                _state_index(item, staging, output)
            elif kind == "config":
                config = tomllib.loads(_read(item["source"]).decode())
                preferences = {k: v for k, v in config.items() if k in SAFE_CONFIG and (isinstance(v, (bool, int, float)) or _string(v, 256))}
                for plugin, value in config.get("plugins", {}).items() if isinstance(config.get("plugins"), dict) else []:
                    if _string(plugin, 256) and isinstance(value, dict) and isinstance(value.get("enabled"), bool):
                        plugins.append({"name": plugin, "enabled": value["enabled"], "source": "config"})
                _write(staging, "packages/codex/config-preferences.json", {"schema": "personal-context-codex-preferences/v1", "preferences": preferences, "restore": "review-and-merge; never replace config.toml"}, output, "persona-preferences")
                _gap(output, "nonallowlisted-codex-config-excluded", "persona-preferences")
            elif kind == "plugin":
                manifest = _json(_read(item["source"]))
                if isinstance(manifest, dict):
                    record = {k: manifest[k] for k in ("name", "version") if _string(manifest.get(k), 256)}
                    if record.get("name"):
                        plugins.append({**record, "source": "installed-manifest", "restore": "reinstall-and-reauthenticate"})
            else:
                _gap(output, "unknown-source-adapter", item["group"])
        except (OSError, ValueError, sqlite3.Error, RecursionError, UnicodeError):
            _gap(output, "source-adapter-failed", item["group"])
    if plugins:
        _write(staging, "packages/codex/plugin-inventory.json", {"schema": "personal-context-plugin-inventory/v1", "plugins": plugins}, output, "persona-skills")
    persona = ["---", "type: Persona", "title: Agent setup", "description: Portable user agent preferences and capability sources.",
               "status: draft", "---", "", "# Agent setup", "", "These are persona preferences, not ongoing work projects.", "",
               "## Codex preferences", "", "Source: allowlisted values from local config.toml; review before merging.", "",
               "```json", json.dumps(preferences, indent=2, ensure_ascii=False), "```", "",
               "## Skills and plugins", "",
               "Global instructions, when available: `home/.codex/AGENTS.md`.",
               "Managed skill repositories retain their canonical source and license in the repository catalog.",
               "Installed plugin inventory, when available: `packages/codex/plugin-inventory.json`.",
               "Reinstall plugins through their supported setup and sign in again; copied plugin caches and credentials are excluded.", ""]
    _write(staging, "vault/persona/agent-setup.md", "\n".join(persona), output, "persona-preferences")
    output["counts"]["conversation_threads"] = len(output.pop("_conversation_ids", set()))
    _counts(output)
    return output
