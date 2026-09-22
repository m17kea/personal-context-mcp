"""Apply a bounded, explicitly reviewed set of canonical notes with recovery.

The complete proposed store is validated before mutation. The refresh engine
locks and rechecks the exact whole-store preimage, backs up changed files, and
uses recoverable individual replacements. This is not a whole-tree atomic commit;
uncooperative external writers must be paused. No export or Git operation runs.
"""

import json
import os
from pathlib import Path, PurePosixPath
import tempfile

from .store_layout import EXPORT_DIR
from . import context_refresh as refresh
from . import migration_bundle as boundary
from . import section_commands as section
from .canonical_context import SECTIONS, parse_note, validate_files
from .memory_io import open_regular, safe_path, write_private
from .memory_store import _outside_git


FORMAT = "personal-context-section-changes/v1"
MAX_CHANGES = 64
MAX_PLAN_BYTES = 128 * 1024


def _read(path, limit):
    with open_regular(path, private=True) as stream:
        before = os.fstat(stream.fileno())
        data = stream.read(limit + 1)
        if boundary._signature(before) != boundary._signature(os.fstat(stream.fileno())):
            section._fail("reviewed-input-changed-during-read")
    if len(data) > limit:
        section._fail("reviewed-input-exceeds-read-bound")
    return data


def _separate(path, root):
    return path != root and root not in path.parents and path not in root.parents


def _document(data):
    def pairs(items):
        result = {}
        for key, value in items:
            if key in result:
                section._fail("duplicate-change-plan-key")
            result[key] = value
        return result
    try:
        value = json.loads(data, object_pairs_hook=pairs)
    except (ValueError, UnicodeError, RecursionError):
        section._fail("invalid-section-change-plan")
    if (type(value) is not dict or set(value) != {"format", "changes"}
            or value["format"] != FORMAT or type(value["changes"]) is not list
            or not 1 <= len(value["changes"]) <= MAX_CHANGES):
        section._fail("invalid-section-change-plan")
    seen = set()
    for change in value["changes"]:
        if (type(change) is not dict or set(change) != {"path", "note", "expected_sha256"}
                or type(change["path"]) is not str or type(change["note"]) is not str):
            section._fail("invalid-section-note-change")
        path = change["path"]
        relative = PurePosixPath(path)
        if (relative.is_absolute() or len(relative.parts) < 2 or relative.parts[0] not in SECTIONS
                or relative.suffix != ".md" or relative.name in {"index.md", "log.md"}
                or str(relative) != path or not section._NAME.fullmatch(relative.stem)
                or any(not section._NAME.fullmatch(part) for part in relative.parts[1:-1])):
            section._fail("note-path-needs-section-and-readable-name")
        if path in seen:
            section._fail("duplicate-section-change-path")
        seen.add(path)
        digest = change["expected_sha256"]
        if digest is not None and (type(digest) is not str or not section._DIGEST.fullmatch(digest)):
            section._fail("invalid-expected-note-hash")
        if not Path(change["note"]).is_absolute():
            section._fail("reviewed-note-path-must-be-absolute")
    return value["changes"]


def _snapshot(root):
    # A fresh descriptor avoids stale directory enumeration on filesystems such
    # as Btrfs. The refresh engine separately checks root identities and locking.
    with refresh._root(root) as descriptor:
        return refresh._snapshot(descriptor, live=False)


def apply_notes(vault, plan_path, backup_root):
    """Validate and recoverably apply 1–64 complete notes to a private vault.

    Plan and note inputs must be private regular files outside Git and outside
    the editable vault. Each existing note needs its exact reviewed SHA256;
    ``None`` permits only a new note. Updates preserve identity, type and section.
    Backup is an explicit new directory outside the vault. Invalid/stale input
    fails before live writes; refresh failures retain a recoverable backup.
    """
    root, review, backup = map(safe_path, (vault, plan_path, backup_root))
    for path in (root, review, backup):
        _outside_git(path)
    if not _separate(review, root) or not _separate(backup, root):
        section._fail("review-and-backup-must-be-outside-vault")
    if backup.exists():
        section._fail("section-backup-must-be-new")
    plan_data = _read(review, MAX_PLAN_BYTES)
    changes = _document(plan_data)
    inputs = {review: plan_data}
    proposed = {}
    total = 0
    for change in changes:
        source = safe_path(change["note"])
        _outside_git(source)
        if not _separate(source, root):
            section._fail("reviewed-note-must-be-outside-vault")
        content = _read(source, section.MAX_FILE_BYTES)
        if source in inputs and inputs[source] != content:
            section._fail("reviewed-input-changed-during-read")
        inputs[source] = content
        total += len(content)
        if total > section.MAX_TOTAL_BYTES:
            section._fail("reviewed-input-exceeds-read-bound")
        metadata, _body = parse_note(content)
        if "pc_section" in metadata and metadata["pc_section"] != PurePosixPath(change["path"]).parts[0]:
            section._fail("note-section-disagrees-with-path")
        proposed[change["path"]] = (content, metadata)
    with tempfile.TemporaryDirectory(prefix="personal-context-section-apply-") as directory:
        # Refresh roots require an owned, non-writable-by-others immediate
        # parent; use a child of the private temporary directory, not /tmp.
        candidate = safe_path(Path(directory) / "candidate")
        _outside_git(candidate)
        candidate.mkdir(mode=0o700)
        if not _separate(candidate, root) or not _separate(candidate, backup):
            section._fail("section-staging-must-be-separate")
        with section._vault_lock(root) as (locked_root, _identity):
            if (locked_root / EXPORT_DIR).exists():
                section._fail("apply-requires-decrypted-editable-vault")
            original_snapshot = _snapshot(locked_root)
            files = section._inventory(locked_root, private=True)
            for change in changes:
                path, expected = change["path"], change["expected_sha256"]
                original = files.get(path)
                if original is None and expected is not None:
                    section._fail("expected-note-is-missing")
                if original is not None and expected is None:
                    section._fail("existing-note-requires-exact-review-hash")
                if original is not None and section._hash(original) != expected:
                    section._fail("existing-note-changed-since-review")
                if original is not None:
                    old_metadata, _body = parse_note(original)
                    if any(old_metadata.get(key) != proposed[path][1].get(key)
                           for key in ("pc_id", "type")):
                        section._fail("note-identity-change-requires-reviewed-migration")
            staged = {**files, **{path: values[0] for path, values in proposed.items()}}
            if (len(staged) > section.MAX_FILES
                    or sum(len(content) for content in staged.values()) > section.MAX_TOTAL_BYTES):
                section._fail("staged-context-exceeds-read-bound")
            if not validate_files(staged)["valid"]:
                section._fail("staged-canonical-context-is-invalid")
            for path, content in staged.items():
                write_private(candidate / path, content)
            frozen = refresh.plan_refresh(locked_root, candidate, [])
            if frozen["live"] != original_snapshot or section._inventory(locked_root, private=True) != files:
                section._fail("editable-vault-changed-since-validation")
            # An update cannot alter unlisted files, even their permission bits.
            if not set(frozen["additions"] + frozen["replacements"]).issubset(proposed):
                section._fail("unreviewed-change-in-staged-context")
            for source, content in inputs.items():
                limit = MAX_PLAN_BYTES if source == review else section.MAX_FILE_BYTES
                if _read(source, limit) != content:
                    section._fail("reviewed-input-changed-since-validation")
        # The refresh engine acquires this same directory lock itself; releasing
        # the read/preparation lock avoids self-deadlock. Its exact plan recheck
        # rejects any intervening writer before preparing or applying changes.
        result = refresh.apply_refresh(frozen, backup)
    changed = result["additions"] + result["replacements"]
    return {"format": "personal-context-section-apply/v1", "applied": True,
            "requested": len(changes), "created": result["additions"],
            "updated": result["replacements"], "unchanged": len(changes) - changed,
            "backup_root": result["backup_root"], "exported": False, "published": False}
