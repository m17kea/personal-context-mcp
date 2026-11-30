"""Review exact canonical-vault revisions before selective Git export.

Preparation and frozen readable copies remain private and outside Git. The plan
is an editable owner review, not an authenticated approval: callers can raise a
classification or hold a file, but cannot bypass current source, metadata or
linked-content protection floors. Credentials are never copied into the frozen
tree or exported. The original vault is never modified.
"""

from collections import Counter
import hashlib
import json
from pathlib import Path
import tempfile

from .store_layout import transport_present
from . import migration_bundle as boundary
from .canonical_context import parse_note, validate_files
from .memory_io import read_json, safe_path, write_private
from .memory_store import _outside_git
from .readable_export import _propagate
from .selective_export import export_files
from .sensitivity import classify_bytes


FORMAT = "personal-context-section-export-plan/v1"
RANK = {"ordinary": 0, "sensitive": 1, "exclude": 2}
_FIELDS = {"path", "sha256", "bytes", "group", "sensitivity", "reasons"}


def _fail(code):
    # Source paths, excerpts and protected titles never enter error messages.
    raise ValueError(code)


def _hash(data):
    return hashlib.sha256(data).hexdigest()


def _load_vault(vault):
    from .section_commands import load_files
    vault = safe_path(vault)
    _outside_git(vault)
    if transport_present(vault):
        _fail("prepare-export-requires-readable-private-vault")
    files, protected = load_files(vault)
    if protected or not validate_files(files)["valid"]:
        _fail("invalid-canonical-editable-vault")
    return files


def _records(files):
    records = []
    for path, data in sorted(files.items()):
        from .ssh_backup import is_backup_path, validate_ciphertext
        if is_backup_path(path):
            validate_ciphertext(data)
            result = {"sensitivity": "ordinary", "reasons": ["already-encrypted-ssh-backup"]}
        else:
            result = classify_bytes(data)
        if path.endswith(".md") and data.startswith((b"---\n", b"---\r\n", b"\xef\xbb\xbf---")):
            metadata, _body = parse_note(data)
            if metadata.get("pc_sensitivity") == "sensitive" and result["sensitivity"] == "ordinary":
                result = {"sensitivity": "sensitive", "reasons": ["canonical-sensitive-metadata"]}
        records.append({"path": path, "sha256": _hash(data), "bytes": len(data),
                        "group": "note:" + path, **result})
    _propagate_records(records, files)
    return records


def _propagate_records(records, files):
    """Close protection over both prose links and canonical metadata edges."""
    relations = {}
    for path, data in files.items():
        if path.endswith(".md") and data.startswith((b"---\n", b"---\r\n", b"\xef\xbb\xbf---")):
            metadata, _body = parse_note(data)
            relations[path] = [row["target"] for row in metadata.get("pc_relations", [])]
    by_path = {row["path"]: row for row in records}
    while True:
        previous = [row["sensitivity"] for row in records]
        _propagate(records, files)
        for path, targets in relations.items():
            row = by_path[path]
            if row["sensitivity"] == "ordinary" and any(by_path[target]["sensitivity"] != "ordinary" for target in targets):
                row["sensitivity"] = "sensitive"
                row["reasons"].append("protected-canonical-relationship")
        if previous == [row["sensitivity"] for row in records]:
            return


def _summary(records):
    counts = Counter(row["sensitivity"] for row in records)
    return {"format": FORMAT, "files": len(records),
            "ordinary_files": counts["ordinary"], "sensitive_files": counts["sensitive"],
            "held_files": counts["exclude"],
            "classification": "local-heuristic-review-required",
            "local_only": True, "published": False}


def prepare_export(vault, output):
    """Freeze current canonical bytes outside Git and create a private plan.

    No credential-indicator file is copied. The inventory still binds those
    files to their exact revision so a later edit cannot bypass the hold.
    """
    from .section_commands import _vault_lock
    vault, output = safe_path(vault), safe_path(output)
    _outside_git(vault)
    _outside_git(output)
    if not boundary._separate(vault, output):
        _fail("export-preparation-requires-separate-roots")
    with _vault_lock(vault):
        files = _load_vault(vault)
        records = _records(files)
        plan = {"format": FORMAT, "vault": str(vault), "files": records}
        with boundary._new_tree(output) as root:
            for row in records:
                if row["sensitivity"] == "exclude":
                    continue
                with boundary._restore_file(root, "working/" + row["path"], False) as stream:
                    stream.write(files[row["path"]])
            if _load_vault(vault) != files:
                _fail("vault-changed-during-export-preparation")
            boundary._write(root, "plan.json", (json.dumps(plan, sort_keys=True, indent=2) + "\n").encode())
    return _summary(records)


def _plan(plan_path):
    plan_path = safe_path(plan_path)
    _outside_git(plan_path)
    plan = read_json(plan_path, private=True)
    if (type(plan) is not dict or set(plan) != {"format", "vault", "files"}
            or plan["format"] != FORMAT or type(plan["vault"]) is not str
            or type(plan["files"]) is not list or not 1 <= len(plan["files"]) <= 10000):
        _fail("invalid-section-export-plan")
    records = {}
    for row in plan["files"]:
        if (type(row) is not dict or set(row) != _FIELDS
                or type(row["path"]) is not str or row["path"] in records
                or type(row["group"]) is not str or row["group"] != "note:" + row["path"]
                or type(row["sensitivity"]) is not str or row["sensitivity"] not in RANK
                or not boundary._valid_digest(row["sha256"])
                or type(row["bytes"]) is not int or not 0 <= row["bytes"] <= 2 * 1024 * 1024
                or type(row["reasons"]) is not list or len(row["reasons"]) > 100
                or any(type(value) is not str or len(value) > 256 for value in row["reasons"])):
            _fail("invalid-section-export-record")
        boundary._logical_path(row["path"])
        records[row["path"]] = row
    return plan_path, plan, records


def export_plan(plan, destination, cipher=None, public_root=None):
    """Export reviewed frozen bytes only when the complete vault is unchanged.

    A changed source, frozen file, inventory or weakened classification fails
    before any destination is published. A fresh destination is required; this
    function does not replace a live Git checkout or publish to a remote.
    """
    from .section_commands import _inventory, _vault_lock
    plan_path, plan, reviewed = _plan(plan)
    vault, destination = safe_path(plan["vault"]), safe_path(destination)
    _outside_git(vault)
    if (not boundary._separate(vault, plan_path.parent)
            or not boundary._separate(vault, destination)
            or not boundary._separate(plan_path.parent, destination)):
        _fail("section-export-requires-separate-roots")
    with _vault_lock(vault):
        files = _load_vault(vault)
        # Only this dedicated recovery format may carry keys. Authenticate its
        # ciphertext before Git export; a plausible age header is not proof of
        # encryption or a restorable backup. Ordinary note gates are unchanged.
        from .ssh_backup import is_backup_path, verify_bytes
        for path, data in files.items():
            if is_backup_path(path):
                verify_bytes(data, cipher)
        if set(files) != set(reviewed):
            _fail("vault-membership-changed-prepare-and-review-again")
        floors = _records(files)
        for row in floors:
            decision = reviewed[row["path"]]
            if any(row[key] != decision[key] for key in ("sha256", "bytes", "group")):
                _fail("vault-revision-changed-prepare-and-review-again")
            if RANK[decision["sensitivity"]] < RANK[row["sensitivity"]]:
                _fail("section-export-would-downgrade-protection")
        working = plan_path.parent / "working"
        frozen = _inventory(working, private=True) if working.is_dir() else {}
        wanted_frozen = {row["path"]: files[row["path"]] for row in floors if row["sensitivity"] != "exclude"}
        if frozen != wanted_frozen:
            _fail("frozen-export-inventory-or-bytes-changed")
        # An owner may strengthen a classification. Recompute the resulting
        # backlink closure so that hand-edited review plans cannot leak it.
        checked = [dict(row, reasons=list(row["reasons"])) for row in plan["files"]]
        previous = [row["sensitivity"] for row in checked]
        _propagate_records(checked, files)
        if previous != [row["sensitivity"] for row in checked]:
            _fail("section-export-would-downgrade-linked-protection")
        selected = {row["path"]: files[row["path"]] for row in checked if row["sensitivity"] != "exclude"}
        if not validate_files(selected)["valid"]:
            _fail("held-files-prevent-valid-canonical-export")
        with tempfile.TemporaryDirectory(prefix="personal-context-section-export-") as scratch:
            scratch = safe_path(scratch)
            _outside_git(scratch)
            entries = []
            for ordinal, row in enumerate(checked):
                if row["sensitivity"] == "exclude":
                    continue
                source = scratch / str(ordinal)
                write_private(source, frozen[row["path"]])
                entries.append({"source": source, "path": row["path"],
                                "group": "canonical", "sensitivity": row["sensitivity"]})
            if _load_vault(vault) != files:
                _fail("vault-changed-during-export-validation")
            result = export_files(entries, destination, cipher, public_root)
    return {**result, "held_files": len(checked) - len(selected), "published": False}
