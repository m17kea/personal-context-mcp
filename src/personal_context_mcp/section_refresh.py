"""Review and install a complete canonical selective export locally.

The private plan binds physical preimages and complete logical revisions. It is
review material, not evidence of semantic approval. Applying it requires the
same valid stores, preserves every existing concept identity and protection
floor, and delegates recoverable writes to context_refresh. No Git publication
or readable-vault mutation occurs here.
"""

import hashlib
import json

from .store_layout import MANIFEST_PATH
from . import context_refresh as refresh
from . import migration_bundle as boundary
from .canonical_context import parse_note, validate_files
from .memory_io import read_json, safe_path
from .memory_store import _outside_git


FORMAT = "personal-context-section-refresh-plan/v1"
MAX_PLAN_BYTES = 32 * 1024 * 1024


def _fail(code):
    raise ValueError(code)


def _json(data):
    return (json.dumps(data, sort_keys=True, ensure_ascii=False, indent=2, allow_nan=False) + "\n").encode()


def _boundaries(repository, export, public_root, private_root):
    if public_root is None:
        _fail("section-refresh-needs-public-root-boundary")
    repository, export, public_root, private_root = map(safe_path, (repository, export, public_root, private_root))
    roots = (repository, export, private_root)
    if any(not boundary._separate(path, public_root) for path in roots):
        _fail("section-refresh-must-be-separate-from-public-code")
    if any(not boundary._separate(first, second)
           for index, first in enumerate(roots) for second in roots[index + 1:]):
        _fail("section-refresh-needs-separate-roots")
    _outside_git(export)
    _outside_git(private_root)
    return repository, export, public_root, private_root


def _logical(repository, cipher):
    from .section_commands import load_files
    from .section_export import _records
    from .ssh_backup import is_backup_path
    if not (repository / MANIFEST_PATH).is_file():
        _fail("section-refresh-requires-selective-exports")
    files, protected = load_files(repository, cipher)
    if cipher is None and any(is_backup_path(path) for path in files):
        _fail("section-refresh-ssh-backups-require-authentication")
    if not validate_files(files, protected_paths=protected)["valid"]:
        _fail("section-refresh-requires-canonical-exports")
    # Export plans already perform this triage; recheck here so a hand-built or
    # edited candidate cannot bypass credential holds or classification floors.
    records = _records(files)
    if any(record["sensitivity"] == "exclude" for record in records):
        _fail("section-refresh-excludes-credentials")
    if any(record["sensitivity"] == "sensitive" and record["path"] not in protected for record in records):
        _fail("section-refresh-needs-reviewed-protection")
    inventory, identities = {}, {}
    for path, data in sorted(files.items()):
        identity = None
        if path.endswith(".md") and data.startswith((b"---\n", b"---\r\n", b"\xef\xbb\xbf---")):
            metadata, _body = parse_note(data)
            identity = metadata.get("pc_id")
            if identity is not None:
                if type(identity) is not str or identity in identities:
                    _fail("section-refresh-requires-unambiguous-identities")
                identities[identity] = path
        inventory[path] = {"sha256": hashlib.sha256(data).hexdigest(), "bytes": len(data),
                           "protected": path in protected, "pc_id": identity}
    return inventory, identities, protected


def _preservation(old, new):
    from .ssh_backup import is_backup_path

    old_files, old_ids, old_protected = old
    new_files, new_ids, new_protected = new
    if set(old_ids) - set(new_ids):
        _fail("section-refresh-cannot-remove-existing-identities")
    # SSH recovery objects are already encrypted logical files, rather than
    # protected notes with concept identities. Keep each snapshot immutable so
    # a stale vault or an edited candidate cannot silently discard recovery.
    # A replacement key set is a new snapshot under a new name.
    for path, record in old_files.items():
        if is_backup_path(path):
            if path not in new_files:
                _fail("section-refresh-cannot-remove-ssh-backups")
            if any(record[key] != new_files[path][key] for key in ("sha256", "bytes")):
                _fail("section-refresh-cannot-replace-ssh-backups")
    for path in old_protected:
        identity = old_files[path]["pc_id"]
        # A renamed concept keeps its floor by identity, and an existing path
        # keeps its floor even if its owner changed. Unidentified protected
        # records cannot disappear through an ordinary refresh.
        if path in new_files and path not in new_protected:
            _fail("section-refresh-cannot-lower-existing-protection")
        if identity is not None:
            if new_ids[identity] not in new_protected:
                _fail("section-refresh-cannot-lower-existing-protection")
        elif path not in new_files:
            _fail("section-refresh-cannot-remove-protected-records")


def _validated_plan(repository, export, public_root, cipher):
    # Physical snapshots surround logical verification. Every removal is then
    # a previously indexed ordinary or protected transport file, never an
    # unexamined file found by a deletion glob.
    before = refresh.plan_refresh(repository, export, [])
    old, new = _logical(repository, cipher), _logical(export, cipher)
    _preservation(old, new)
    superseded = sorted(set(before["live"]["files"]) - set(before["candidate"]["files"]))
    physical = refresh.plan_refresh(repository, export, superseded)
    if any(before[key] != physical[key] for key in ("live", "candidate", "root_identities")):
        _fail("section-refresh-input-changed-during-validation")
    return {"format": FORMAT, "public_root": str(public_root), "refresh": physical,
            "logical": {"live": old[0], "candidate": new[0]}}


def _summary(plan):
    physical = plan["refresh"]
    return {"format": FORMAT, "additions": len(physical["additions"]),
            "replacements": len(physical["replacements"]), "removed": len(physical["superseded"]),
            "preserved": len(physical["preserved"]),
            "logical_files": len(plan["logical"]["candidate"]),
            "protected_files": sum(row["protected"] for row in plan["logical"]["candidate"].values()),
            "published": False}


def prepare_refresh(repository, export, output, cipher=None, public_root=None):
    """Write a new private review plan; leave both exports and Git unchanged."""
    repository, export, public_root, output = _boundaries(repository, export, public_root, output)
    boundary._destination(output, cipher, public_root, restore=True, bundle=repository)
    plan = _validated_plan(repository, export, public_root, cipher)
    data = _json(plan)
    if len(data) > MAX_PLAN_BYTES:
        _fail("section-refresh-plan-exceeds-bound")
    with boundary._new_tree(output) as root:
        boundary._write(root, "plan.json", data)
        review = ("# Personal Context refresh review\n\n"
                  "Review the complete source and candidate revisions and changes in plan.json before applying. "
                  "Hashes and protection checks do not establish semantic approval.\n\n"
                  "The plan preserves existing concept identities and protection, and binds every physical "
                  "preimage. Apply requires a new private recovery backup. It does not commit, push, "
                  "or modify the readable vault.\n\n" +
                  "\n".join("- " + key.replace("_", " ") + ": " + str(value)
                            for key, value in _summary(plan).items() if type(value) is int) + "\n")
        boundary._write(root, "review.md", review.encode())
    return {**_summary(plan), "plan": "plan.json", "review_required": True,
            "source_modified": False, "applied": False}


def _read_plan(path):
    path = safe_path(path)
    _outside_git(path)
    document = read_json(path, private=True, max_bytes=MAX_PLAN_BYTES)
    if (type(document) is not dict or set(document) != {"format", "public_root", "refresh", "logical"}
            or document["format"] != FORMAT or type(document["public_root"]) is not str
            or type(document["refresh"]) is not dict or document["refresh"].get("format") != refresh.FORMAT
            or type(document["logical"]) is not dict or set(document["logical"]) != {"live", "candidate"}
            or any(type(document["refresh"].get(key)) is not str for key in ("live_root", "candidate_root"))):
        _fail("invalid-section-refresh-plan")
    _boundaries(document["refresh"]["live_root"], document["refresh"]["candidate_root"],
                document["public_root"], path.parent)
    return path, document


def apply_refresh(plan, backup, cipher=None):
    """Revalidate a reviewed private plan and apply with recoverable writes."""
    plan_path, expected = _read_plan(plan)
    repository = safe_path(expected["refresh"]["live_root"])
    export = safe_path(expected["refresh"]["candidate_root"])
    public_root = safe_path(expected["public_root"])
    backup = boundary._destination(backup, cipher, public_root, restore=True, bundle=repository)
    if not boundary._separate(backup, export) or not boundary._separate(backup, plan_path.parent):
        _fail("section-refresh-backup-needs-separate-root")
    current = _validated_plan(repository, export, public_root, cipher)
    if current != expected:
        _fail("section-refresh-plan-is-stale-or-edited")
    refresh.apply_refresh(current["refresh"], backup)
    return {**_summary(current), "applied": True, "backup_created": True, "source_modified": True}
