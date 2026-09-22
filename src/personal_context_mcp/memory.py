"""Project enrollment, encrypted capture, and explicitly reviewed proposals.

This module never calls a model or follows instructions in captured content.
The CLI requires explicit private destinations and retention at enrollment.
"""

from datetime import datetime, timezone, timedelta
from contextlib import contextmanager
import hashlib
import json
import os
from pathlib import Path
import shlex
import sqlite3
import time
import stat
import subprocess
import sys
import uuid

from .capture import parse_hook, parse_rollout
from .memory_store import AgeCipher, EventStore
from .memory_io import (safe_path as _safe_path, outside_repositories as _outside_repositories,
                        write_private as _write_private, read_json as _read_json, open_regular,
                        _parent as _private_parent)
from .proposals import (validate_candidate, preview_proposal, content_sha256,
                        publish_reviewed)

MAX_INPUT = 16 * 1024 * 1024
FORMAT = "personal-context-memory/v1"
HOOK_EVENTS = ("UserPromptSubmit", "Stop", "Interrupt", "SessionStart",
               "SessionEnd", "PreCompact", "PostCompact")


def _now():
    return datetime.now(timezone.utc).isoformat()


def _json_object(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("Duplicate JSON field")
        result[key] = value
    return result


def _check_layout(config, identity, store):
    health = _safe_path(store.parent / (store.name + ".health"))
    for private_file in (config, identity):
        if (private_file in {store, health} or store in private_file.parents or
                health in private_file.parents or private_file in store.parents or
                private_file in health.parents):
            raise ValueError("Private config/key files must be separate from archive and health directories")
    if config == identity or config in identity.parents or identity in config.parents:
        raise ValueError("Config and identity must be separate files")
    if health.exists() and not health.is_dir():
        raise ValueError("Health path must be a directory")


def load_config(path, *, require_project=True):
    path = _safe_path(path)
    if path.stat().st_mode & 0o077:
        raise ValueError("Config must have mode 0600")
    cfg = _read_json(path, private=True)
    required = {"format", "project_root", "store_root", "age_binary", "recipient",
                "identity_file", "retention_days", "enabled", "transcript_roots"}
    if not isinstance(cfg, dict) or set(cfg) != required or cfg["format"] != FORMAT:
        raise ValueError("Unsupported memory configuration")
    project = _safe_path(cfg["project_root"])
    if require_project and (not project.is_dir() or not (project / ".git").exists()):
        raise ValueError("Enrolled project is not a Git root")
    _outside_repositories(path, project)
    store = _outside_repositories(cfg["store_root"], project)
    identity = _outside_repositories(cfg["identity_file"], project)
    _check_layout(path, identity, store)
    if type(cfg["enabled"]) is not bool:
        raise ValueError("Enabled must be boolean")
    days = cfg["retention_days"]
    if days is not None and (type(days) is not int or not 1 <= days <= 3650):
        raise ValueError("Invalid retention")
    if not isinstance(cfg["transcript_roots"], list):
        raise ValueError("Invalid transcript roots")
    for root in cfg["transcript_roots"]:
        _safe_path(root)
    return cfg


def enroll(*, config_path, project_root, store_root, identity_file, age_binary,
           keygen_binary, retention_days, transcript_roots):
    project = _safe_path(project_root)
    if not (project / ".git").exists():
        raise ValueError("Project must be an existing Git root")
    config_path = _outside_repositories(config_path, project)
    store_root = _outside_repositories(store_root, project)
    identity_file = _outside_repositories(identity_file, project)
    _check_layout(config_path, identity_file, store_root)
    if config_path.exists() or identity_file.exists() or store_root.exists():
        raise ValueError("Enrollment requires a new config, identity and archive")
    if retention_days is not None and (type(retention_days) is not int or not 1 <= retention_days <= 3650):
        raise ValueError("Invalid retention")
    roots = [str(_safe_path(p)) for p in transcript_roots]
    age_binary = _safe_path(age_binary)
    keygen_binary = _safe_path(keygen_binary)
    # age-keygen stdout is sensitive: capture only in memory, never log it.
    key = subprocess.run([str(_safe_path(keygen_binary))], capture_output=True,
                         check=True, timeout=10).stdout
    public = subprocess.run([str(_safe_path(keygen_binary)), "-y"], input=key,
                            capture_output=True, check=True, timeout=10).stdout.decode().strip()
    if not public.startswith("age1"):
        raise ValueError("Unexpected age recipient")
    cfg = {"format": FORMAT, "project_root": str(project), "store_root": str(store_root),
           "identity_file": str(identity_file), "age_binary": str(_safe_path(age_binary)),
           "recipient": public, "retention_days": retention_days, "enabled": True,
           "transcript_roots": roots}
    # Test with a unique temporary identity. The final identity and enabled config
    # are installed only after validation; never clean a competing archive.
    temporary_identity = identity_file.parent / (".pending-key-" + uuid.uuid4().hex)
    _write_private(temporary_identity, key)
    try:
        cipher = AgeCipher(cfg["age_binary"], public, identity=temporary_identity)
        probe = b"Personal Context synthetic enrollment self-check v1"
        if cipher.decrypt(cipher.encrypt(probe)) != probe:
            raise ValueError("Encryption restore verification failed")
        store_for(cfg).status()
        _write_private(identity_file, key)
        _write_private(config_path, cfg)
    finally:
        with _private_parent(temporary_identity, private=True) as (parent_fd, name):
            os.unlink(name, dir_fd=parent_fd)
    return {"enrolled": True, "capture_coverage": "awaiting_hooks", "retention_days": retention_days}


def store_for(cfg, *, decrypt=False):
    identity = cfg["identity_file"] if decrypt else None
    if decrypt:
        path = _safe_path(identity)
        if path.stat().st_mode & 0o077:
            raise ValueError("Identity must have mode 0600")
    cipher = AgeCipher(cfg["age_binary"], cfg["recipient"], identity=identity)
    return EventStore(cfg["store_root"], cipher, cfg["retention_days"],
                      project_root=cfg["project_root"])


def _health_root(cfg):
    store = _outside_repositories(cfg["store_root"], cfg["project_root"])
    return store.parent / (store.name + ".health")


@contextmanager
def operation(cfg, origin):
    """A content-free marker survives a killed or failed collector process."""
    path = _health_root(cfg) / (uuid.uuid4().hex + ".json")
    status = {"origin": origin, "started_at": _now(), "state": "started"}
    _write_private(path, status)
    try:
        yield status
    except Exception:
        status.update(state="failed", finished_at=_now(), error="capture-operation-failed")
        try:
            _write_private(path, status, replace=True)
        except Exception:
            pass  # The initial started marker still exposes incomplete capture.
        raise
    else:
        status.update(state="finished", finished_at=_now())
        _write_private(path, status, replace=True)


def health_status(cfg):
    root = _safe_path(_health_root(cfg))
    if not root.exists():
        return {"operations": 0, "failed": 0, "unfinished": 0, "latest": None}
    records = []
    for path in root.glob("*.json"):
        record = _read_json(path, private=True)
        if isinstance(record, dict) and record.get("origin") in {"hook", "replay", "reconcile"}:
            records.append(record)
    records.sort(key=lambda row: row.get("finished_at", row.get("started_at", "")))
    return {"operations": len(records), "failed": sum(r.get("state") == "failed" for r in records),
            "unfinished": sum(r.get("state") == "started" for r in records),
            "observed_gaps": sorted({gap for row in records for gap in row.get("report", {}).get("gaps", [])}),
            "latest": records[-1] if records else None}


def _archive_result(cfg, result, *, origin):
    if result["ignored"]:
        return {"ignored": True, "created": 0, "duplicate": 0, "gaps": result["gaps"]}
    store = store_for(cfg)
    report = {"ignored": False, "created": 0, "duplicate": 0,
              "gaps": sorted(set(result["gaps"])), "expired_skipped": 0}
    pending = []
    for event in result["events"]:
        # Replaying source history must not reset an expired source's lifetime.
        days = cfg["retention_days"]
        if days is not None and event.get("timestamp"):
            try:
                source_time = datetime.fromisoformat(event["timestamp"].replace("Z", "+00:00"))
                if source_time.tzinfo and source_time < datetime.now(timezone.utc) - timedelta(days=days):
                    report["expired_skipped"] += 1
                    continue
            except (ValueError, TypeError):
                report["gaps"].append("invalid_source_timestamp")
        pending.append(event)
    report.update(store.append_many(pending))
    # A private encrypted receipt records gaps even when no message could be read.
    receipt = {"event_id": uuid.uuid4().hex, "kind": "capture_receipt", "origin": origin,
               "timestamp": _now(), "report": report}
    store.append(receipt)
    store.prune()
    return report


def capture_hook(cfg, payload):
    if not cfg["enabled"]:
        return {"paused": True}
    result = parse_hook(payload, Path(cfg["project_root"]))
    if result["ignored"]:
        return {"ignored": True, "created": 0, "duplicate": 0, "gaps": result["gaps"]}
    with operation(cfg, "hook") as health:
        report = _archive_result(cfg, result, origin="hook")
        health["report"] = report
        return report


def replay(cfg, path, *, expected_session_id=None):
    if not cfg["enabled"]:
        return {"paused": True}
    with operation(cfg, "replay") as health:
        report = _replay(cfg, path, expected_session_id=expected_session_id)
        health["report"] = report
        return report


def _replay(cfg, path, *, expected_session_id=None):
    source = _safe_path(path)
    roots = [_safe_path(p) for p in cfg["transcript_roots"]]
    if not any(root == source.parent or root in source.parents for root in roots):
        raise ValueError("Transcript is outside enrolled source roots")
    if source.suffix != ".jsonl":
        return _archive_result(cfg, {"ignored": False, "events": [],
                               "gaps": ["unsupported_transcript_container"]}, origin="replay")
    with open_regular(source) as stream:
        # Verify the enrollment header before reading the remaining content.
        first = stream.readline(65537)
        if len(first) > 65536:
            raise ValueError("Transcript header is too large")
        try:
            header = json.loads(first, object_pairs_hook=_json_object)
            meta = header["payload"]
            matches = (header.get("type") == "session_meta" and isinstance(meta.get("cwd"), str) and
                       Path(meta["cwd"]).is_absolute() and
                       Path(meta["cwd"]).resolve() == Path(cfg["project_root"]).resolve())
            if expected_session_id is not None:
                matches = matches and meta.get("id") == expected_session_id
        except (KeyError, TypeError, ValueError):
            matches = False
        if not matches:
            return {"ignored": True, "created": 0, "duplicate": 0,
                    "gaps": ["transcript_identity_unverified"]}
        rest = stream.read(MAX_INPUT + 1)
    if len(rest) > MAX_INPUT:
        return _archive_result(cfg, {"ignored": False, "events": [],
                               "gaps": ["transcript_size_limit"]}, origin="replay")
    result = parse_rollout((first + rest).decode("utf-8").splitlines(),
                           Path(cfg["project_root"]), expected_session_id=expected_session_id)
    # Inline hooks preserve prompt/final-message continuity. Bound synchronous
    # reconciliation so the host timeout cannot hide an unbounded backlog.
    if len(result["events"]) > 250:
        result["gaps"].append("replay-backlog-exceeds-inline-limit")
        result["events"] = []
    return _archive_result(cfg, result, origin="replay")


def reconcile(cfg, history_db):
    """Version-specific read-only metadata lookup, filtered before content access."""
    if not cfg["enabled"]:
        return {"paused": True}
    path = _safe_path(history_db)
    with operation(cfg, "reconcile") as health:
        with sqlite3.connect(path.as_uri() + "?mode=ro", uri=True) as database:
            rows = database.execute("SELECT id, rollout_path FROM threads WHERE cwd = ?",
                                    (cfg["project_root"],)).fetchmany(101)
        if len(rows) > 100:
            raise ValueError("Project history exceeds the bounded spike limit")
        reports = [replay(cfg, transcript, expected_session_id=session) for session, transcript in rows]
        report = {"sources": len(reports), "created": sum(r.get("created", 0) for r in reports),
                  "duplicate": sum(r.get("duplicate", 0) for r in reports),
                  "gaps": sorted({g for r in reports for g in r.get("gaps", [])})}
        health["report"] = report
        return report


def record_proposal(cfg, candidate):
    candidate = validate_candidate(candidate)
    existing = {event["event_id"] for event in store_for(cfg, decrypt=True).read_events()
                if event.get("role") in {"user", "assistant"}}
    requested = {source for row in candidate["requirements"] for source in row["source_event_ids"]}
    if not requested <= existing:
        raise ValueError("Proposal references uncaptured source events")
    # Semantic distillation is performed by the reviewing user/assistant, not this function.
    event_id = "proposal-" + hashlib.sha256(json.dumps(candidate, sort_keys=True).encode()).hexdigest()
    event = {"event_id": event_id, "kind": "requirement_proposal", "timestamp": _now(),
             "candidate": candidate, "distillation": "explicitly_supplied_candidate"}
    outcome = store_for(cfg).append(event)
    return {"event_id": event_id, "outcome": outcome, "public_content_sha256": content_sha256(candidate)}


def get_proposal(cfg, event_id):
    events = store_for(cfg, decrypt=True).read_events()
    source_ids = {event["event_id"] for event in events if event.get("role") in {"user", "assistant"}}
    for event in events:
        if event.get("event_id") == event_id and event.get("kind") == "requirement_proposal":
            candidate = validate_candidate(event["candidate"])
            referenced = {source for row in candidate["requirements"] for source in row["source_event_ids"]}
            if not referenced <= source_ids:
                raise ValueError("Proposal evidence is no longer retained; reconcile before review or publication")
            return candidate
    raise ValueError("Proposal not found")


def hook_configuration(config_path, runner):
    command = " ".join(shlex.quote(str(x)) for x in
                       (sys.executable, _safe_path(runner), "--config", _safe_path(config_path)))
    return {"description": "Capture this enrolled project's visible chat into a local encrypted archive.",
            "hooks": {name: [{"hooks": [{"type": "command", "command": command,
                         "timeout": 3 if name in {"Interrupt", "SessionEnd"} else 15}]}]
                      for name in HOOK_EVENTS}}


def _backup_exclusions(cfg, config_path):
    return [_safe_path(cfg["project_root"]), _safe_path(cfg["store_root"]),
            _health_root(cfg), _safe_path(cfg["identity_file"]).parent,
            _safe_path(config_path).parent]


def _backup_destination(cfg, config_path, destination, *, git=False):
    path = (_safe_path(destination) if git else
            _outside_repositories(destination, cfg["project_root"]))
    for excluded in _backup_exclusions(cfg, config_path):
        if path.is_relative_to(excluded) or excluded.is_relative_to(path):
            raise ValueError("Backup destinations must be separate from project, active archive, config and key")
    return path


def _recovery_cipher(cfg):
    # Recovery must work without opening or creating the active archive.
    return AgeCipher(cfg["age_binary"], cfg["recipient"], identity=cfg["identity_file"])


def add_commands(commands):
    memory = commands.add_parser("memory", help="Private project capture and specification proposals")
    sub = memory.add_subparsers(dest="memory_command", required=True)
    init = sub.add_parser("init", help="Enroll a project with a new separate local encryption key")
    for name in ("config", "project-root", "store-root", "identity-file", "age-binary", "keygen-binary"):
        init.add_argument("--" + name, required=True)
    init.add_argument("--retention-days", type=int, required=True,
                      help="Positive days, or 0 to retain until explicitly deleted")
    init.add_argument("--transcript-root", action="append", default=[])
    for name in ("status", "capture-hook", "replay", "reconcile", "prune", "pause", "resume", "delete-events",
                 "events", "propose", "proposal-preview", "publish-proposal", "hook-config",
                 "backup", "backup-verify", "backup-restore", "backup-export-git", "backup-import-git"):
        command = sub.add_parser(name)
        command.add_argument("--config", required=True)
        if name in {"backup", "backup-restore", "backup-import-git"}:
            command.add_argument("--destination", required=True, help="New private directory outside Git")
        if name in {"backup-verify", "backup-restore", "backup-export-git"}:
            command.add_argument("--snapshot", required=True)
            command.add_argument("--expected-manifest-sha256",
                                 help="Compare with a digest saved through an independently trusted channel")
        if name == "backup-verify":
            command.add_argument("--decrypt", action="store_true",
                                 help="Also decrypt and validate every event in memory; no message text is printed")
        if name in {"backup-export-git", "backup-import-git"}:
            command.add_argument("--repository", required=True, help="Explicit private backup Git root")
        if name == "backup-import-git":
            command.add_argument("--snapshot-id", required=True, help="Expected 64-character manifest SHA256")
        if name == "replay":
            command.add_argument("--transcript", required=True)
            command.add_argument("--session-id")
        if name == "reconcile":
            command.add_argument("--history-db", required=True)
        if name == "delete-events":
            command.add_argument("--event-id", action="append", required=True)
            command.add_argument("--confirm-delete", action="store_true", required=True)
        if name == "propose":
            command.add_argument("--candidate", required=True, help="Private JSON candidate; not raw source")
        if name in {"proposal-preview", "publish-proposal"}:
            command.add_argument("--event-id", required=True)
        if name == "publish-proposal":
            command.add_argument("--reviewed", action="store_true", required=True)
            command.add_argument("--reviewed-content-sha256", required=True)
            command.add_argument("--base-spec-sha256", required=True)
        if name == "hook-config":
            command.add_argument("--runner", required=True)


def run(args):
    if args.memory_command == "init":
        return enroll(config_path=args.config, project_root=args.project_root,
                      store_root=args.store_root, identity_file=args.identity_file,
                      age_binary=args.age_binary, keygen_binary=args.keygen_binary,
                      retention_days=None if args.retention_days == 0 else args.retention_days,
                      transcript_roots=args.transcript_root)
    command = args.memory_command
    cfg = load_config(args.config, require_project=command not in {"backup-verify", "backup-restore"})
    if command == "status":
        return {**store_for(cfg).status(), "enabled": cfg["enabled"],
                "coverage": "partial; hook trust and source compatibility must be verified",
                "retention_days": cfg["retention_days"], "capture_health": health_status(cfg)}
    if command == "capture-hook":
        data = sys.stdin.buffer.read(MAX_INPUT + 1)
        if len(data) > MAX_INPUT:
            raise ValueError("Hook input too large")
        return capture_hook(cfg, json.loads(data))
    if command == "replay":
        return replay(cfg, args.transcript, expected_session_id=args.session_id)
    if command == "reconcile":
        return reconcile(cfg, args.history_db)
    if command == "delete-events":
        if cfg["enabled"]:
            raise ValueError("Pause capture before deletion; retained host sources can otherwise be replayed")
        return {"deleted": store_for(cfg).delete_events(args.event_id),
                "source_history_unchanged": True}
    if command == "prune":
        return {"removed": store_for(cfg).prune()}
    if command in {"pause", "resume"}:
        cfg["enabled"] = command == "resume"
        _write_private(args.config, cfg, replace=True)
        return {"enabled": cfg["enabled"]}
    if command == "events":
        return store_for(cfg, decrypt=True).read_events()
    if command == "propose":
        _outside_repositories(args.candidate, cfg["project_root"])
        return record_proposal(cfg, _read_json(args.candidate))
    if command == "hook-config":
        return hook_configuration(args.config, args.runner)
    if command == "backup":
        from .backup import create_backup
        destination = _backup_destination(cfg, args.config, args.destination)
        if not _safe_path(cfg["store_root"]).is_dir():
            raise ValueError("Active archive is missing; refusing to create an empty backup")
        return create_backup(store_for(cfg), destination,
                             {"recipient": cfg["recipient"], "retention_days": cfg["retention_days"],
                              "excluded_roots": _backup_exclusions(cfg, args.config)})
    if command == "backup-verify":
        from .backup import verify_backup
        report = verify_backup(args.snapshot, _recovery_cipher(cfg) if args.decrypt else None,
                               expected_manifest_sha256=args.expected_manifest_sha256)
        if report["recipient"] != cfg["recipient"]:
            raise ValueError("Snapshot belongs to another recipient")
        return report
    if command == "backup-restore":
        from .backup import restore_backup
        destination = _backup_destination(cfg, args.config, args.destination)
        return restore_backup(args.snapshot, destination, _recovery_cipher(cfg),
                              expected_manifest_sha256=args.expected_manifest_sha256)
    if command in {"backup-export-git", "backup-import-git"}:
        from .backup_git import export_git_backup, import_git_backup
        repository = _backup_destination(cfg, args.config, args.repository, git=True)
        if command == "backup-export-git":
            return export_git_backup(args.snapshot, repository, project_root=cfg["project_root"],
                                     cipher=_recovery_cipher(cfg),
                                     expected_manifest_sha256=args.expected_manifest_sha256)
        destination = _backup_destination(cfg, args.config, args.destination)
        return import_git_backup(repository, args.snapshot_id, destination,
                                 project_root=cfg["project_root"], cipher=_recovery_cipher(cfg))
    candidate = get_proposal(cfg, args.event_id)
    if command == "proposal-preview":
        return {"diff": preview_proposal(candidate), "content_sha256": content_sha256(candidate),
                "privacy_review": "Review every proposed line; hashes do not prove anonymisation."}
    if command == "publish-proposal":
        path = publish_reviewed(candidate, Path(cfg["project_root"]), args.base_spec_sha256,
                                args.reviewed_content_sha256)
        store_for(cfg).append({"event_id": "publication-" + uuid.uuid4().hex,
                              "kind": "publication_receipt", "timestamp": _now(),
                              "proposal_event_id": args.event_id,
                              "public_path": str(path.relative_to(cfg["project_root"])),
                              "reviewed_content_sha256": args.reviewed_content_sha256,
                              "base_spec_sha256": args.base_spec_sha256})
        return {"proposal_file": str(path), "authoritative_spec_changed": False}
    raise ValueError("Unknown memory command")
