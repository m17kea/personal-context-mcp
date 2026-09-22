"""Bounded, read-only Codex capture normalization (PC-010).

Neither adapter opens files, discovers sessions, installs hooks, nor retains data.
Callers must enroll the exact project and validate any transcript file before
passing its lines. Rollout JSONL is an unstable compatibility surface, verified
against local 0.153.0 metadata; gaps deliberately prevent completeness claims.
All returned content and digests are private data, never public provenance IDs.
"""

from __future__ import annotations

import hashlib
import json
from collections.abc import Iterable
from pathlib import Path

MAX_TEXT = 256 * 1024
MAX_LINE = 1024 * 1024
MAX_LINES = 100_000
MAX_TOTAL = 32 * 1024 * 1024
HOOK_EVENTS = frozenset({"UserPromptSubmit", "Stop", "Interrupt", "SessionStart",
                         "SessionEnd", "PreCompact", "PostCompact"})


def _result(*gaps: str, ignored: bool = False) -> dict:
    return {"ignored": ignored, "events": [], "gaps": list(gaps)}


def _gap(result: dict, code: str) -> None:
    if code not in result["gaps"]:
        result["gaps"].append(code)


def _string(value: object, limit: int = 256) -> bool:
    return isinstance(value, str) and 0 < len(value) <= limit and "\x00" not in value


def project_matches(cwd: object, project_root: Path) -> bool:
    """Match canonical exact roots; descendants and worktrees need enrollment."""
    if not _string(cwd, 4096) or not Path(cwd).is_absolute():
        return False
    try:
        return Path(cwd).resolve() == Path(project_root).resolve()
    except (OSError, RuntimeError, ValueError):
        return False


def _digest(value: object) -> str:
    return hashlib.sha256(json.dumps(value, ensure_ascii=True, sort_keys=True,
                                     separators=(",", ":")).encode()).hexdigest()


def _event(adapter: str, session: str, position: str, kind: str, *,
           role: str | None = None, text: str = "", timestamp: object = None,
           details: dict | None = None) -> dict:
    source = _digest([adapter, session, position, kind, role])
    revision = _digest([text, details or {}])
    return {"schema_version": 1, "adapter": adapter, "session_id": session,
            "source_id": source, "revision_id": revision,
            "event_id": _digest([source, revision]), "kind": kind,
            "role": role, "text": text,
            "timestamp": timestamp if _string(timestamp, 64) else None,
            "details": details or {}}


def parse_hook(payload: dict, project_root: Path) -> dict:
    """Normalize inline hook content; never dereference transcript_path.

    A hook turn ID identifies a *slot*, not a unique occurrence. Repeated content
    is idempotent; changed content is a revision. Repeated lifecycle callbacks
    without occurrence IDs cannot establish how often the event occurred.
    """
    if not isinstance(payload, dict):
        return _result("invalid-hook-payload")
    if not _string(payload.get("cwd"), 4096):
        return _result("project-unverified")
    if not project_matches(payload["cwd"], project_root):
        return _result(ignored=True)
    name, session = payload.get("hook_event_name"), payload.get("session_id")
    if not _string(name) or name not in HOOK_EVENTS or not _string(session):
        return _result("unsupported-hook-schema")
    result = _result("inline-hooks-partial", "cross-adapter-identity-unresolved")
    _gap(result, "transcript-not-reconciled" if _string(payload.get("transcript_path"), 4096)
         else "transcript-unavailable")
    turn = payload.get("turn_id")
    if not _string(turn):
        turn = "unknown"
        _gap(result, "hook-occurrence-id-unavailable")
    role, body = None, ""
    if name in {"UserPromptSubmit", "Stop"}:
        role = "user" if name == "UserPromptSubmit" else "assistant"
        body = payload.get("prompt" if role == "user" else "last_assistant_message")
        if not _string(body, MAX_TEXT):
            _gap(result, "missing-or-oversized-visible-message")
            body = ""
    details = {}
    enums = {"SessionStart": ("source", {"startup", "resume", "clear", "compact"}),
             "SessionEnd": ("reason", {"other"}),
             "PreCompact": ("trigger", {"manual", "auto"}),
             "PostCompact": ("trigger", {"manual", "auto"})}
    if name in enums:
        key, allowed = enums[name]
        value = payload.get(key)
        if _string(value) and value in allowed:
            details[key] = value
        else:
            _gap(result, "unsupported-lifecycle-metadata")
    if name == "Interrupt":
        _gap(result, "interrupted-turn-content-incomplete")
    if name in {"PreCompact", "PostCompact"} or details.get("source") == "compact":
        _gap(result, "compaction-requires-reconciliation")
    if turn == "unknown":
        turn += ":" + _digest([body, details])
    result["events"].append(_event("codex-hook-v1", session, turn, name,
                                   role=role, text=body, details=details))
    return result


def _json_line(line: object) -> dict | None:
    if not isinstance(line, str) or len(line) > MAX_LINE:
        return None
    try:
        value = json.loads(line, object_pairs_hook=_unique_keys)
    except (ValueError, RecursionError):
        return None
    return value if isinstance(value, dict) else None


def _unique_keys(pairs: list) -> dict:
    value = {}
    for key, item in pairs:
        if key in value:
            raise ValueError("duplicate JSON key")
        value[key] = item
    return value


def parse_rollout(lines: Iterable[str], project_root: Path,
                  expected_session_id: str | None = None) -> dict:
    """Replay a caller-selected JSONL stream, filtering metadata before content.

    Visible response-item text only: omit reasoning, instructions, tools and
    attachments. Inline hook records are a different identity namespace. Where
    message IDs are absent, ordinal identities survive identical replay/append
    but not history insertion or rewrites. Fork/subagent history is unsupported.
    """
    stream = iter(lines)
    first = next(stream, "")
    header = _json_line(first)
    if not header or header.get("type") != "session_meta":
        return _result("transcript-metadata-missing")
    meta = header.get("payload")
    if not isinstance(meta, dict) or not _string(meta.get("cwd"), 4096):
        return _result("project-unverified")
    if not project_matches(meta["cwd"], project_root):
        return _result(ignored=True)
    session = meta.get("id")
    if not _string(session):
        return _result("transcript-session-id-missing")
    if expected_session_id is not None and session != expected_session_id:
        return _result("transcript-session-mismatch")
    if meta.get("parent_thread_id") or meta.get("forked_from_id") or isinstance(meta.get("source"), dict):
        return _result("fork-or-subagent-history-unsupported")
    result = _result("unstable-transcript-format", "cross-adapter-identity-unresolved",
                     "user-message-origin-unverified")
    if meta.get("history_mode") == "paginated":
        _gap(result, "paginated-history-reconciliation-unverified")
    seen, ordinal, total = set(), 0, len(first)
    excluded = {"world_state", "token_usage_record", "inter_agent_communication_metadata"}
    for count, line in enumerate(stream, 2):
        total += len(line) if isinstance(line, str) else MAX_TOTAL
        if count > MAX_LINES or total > MAX_TOTAL:
            _gap(result, "transcript-limit-exceeded")
            break
        record = _json_line(line)
        if not record or not isinstance(record.get("payload"), dict):
            _gap(result, "malformed-or-oversized-record")
            continue
        kind, payload = record.get("type"), record["payload"]
        if kind == "session_meta":
            if payload.get("id") != session or not project_matches(payload.get("cwd"), project_root):
                return _result("transcript-metadata-changed")
            if payload.get("parent_thread_id") or payload.get("forked_from_id") or isinstance(payload.get("source"), dict):
                return _result("fork-or-subagent-history-unsupported")
            continue
        if kind == "turn_context":
            if not project_matches(payload.get("cwd"), project_root):
                return _result("transcript-project-changed")
            continue
        if kind == "compacted":
            _gap(result, "compaction-requires-reconciliation")
            continue
        if kind == "event_msg":
            if payload.get("type") == "turn_aborted":
                _gap(result, "interrupted-turn-content-incomplete")
            # Event items can repeat response items and carry tool output.
            if "item" in payload:
                _gap(result, "event-message-items-not-reconciled")
            if payload.get("type") not in ("turn_aborted", "task_started", "task_complete",
                                           "token_count", "item_started", "item_completed",
                                           "user_message", "agent_message", "agent_reasoning",
                                           "agent_reasoning_raw_content", "context_compacted"):
                _gap(result, "unsupported-event-message")
            continue
        if not isinstance(kind, str) or kind != "response_item":
            if not isinstance(kind, str) or kind not in excluded:
                _gap(result, "unsupported-record-type")
            continue
        if payload.get("type") != "message":
            if payload.get("type") not in ("reasoning", "function_call", "function_call_output",
                                           "custom_tool_call", "custom_tool_call_output", "agent_message"):
                _gap(result, "unsupported-response-item")
            continue
        role = payload.get("role")
        if role not in ("user", "assistant"):
            continue
        ordinal += 1
        if payload.get("channel") not in (None, "commentary", "final") or payload.get("phase") not in (
                None, "commentary", "final", "final_answer"):
            _gap(result, "nonvisible-message-omitted")
            continue
        if payload.get("recipient") not in (None, "all"):
            _gap(result, "directed-message-omitted")
            continue
        content = payload.get("content")
        if not isinstance(content, list) or len(content) > 1024:
            _gap(result, "unsupported-message-content")
            continue
        texts = []
        for part in content:
            if isinstance(part, dict) and part.get("type") in ("input_text", "output_text") and _string(part.get("text"), MAX_TEXT):
                texts.append(part["text"])
            else:
                _gap(result, "attachment-or-unsupported-content-omitted")
        body = "\n".join(texts)
        if not _string(body, MAX_TEXT):
            _gap(result, "missing-or-oversized-visible-message")
            continue
        position = payload.get("id")
        if not _string(position):
            position = f"ordinal:{ordinal}"
            _gap(result, "ordinal-identity-rewrite-sensitive")
        event = _event("codex-rollout-v1", session, position, "message", role=role,
                       text=body, timestamp=record.get("timestamp"))
        if event["event_id"] not in seen:
            result["events"].append(event)
            seen.add(event["event_id"])
    if not result["events"]:
        _gap(result, "no-visible-messages-found")
    return result
