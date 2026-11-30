"""Bounded maintenance of canonical OKF sections; no publishing or automation.

Export checks authenticate and decrypt in memory. Mutations accept an explicitly
reviewed complete note, preserve unrelated bytes and operate only in an editable
private vault outside Git. Derived catalog adapters are disposable local output.
"""

from contextlib import contextmanager
import fcntl
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import re
import stat

from .store_layout import EXPORT_DIR, MANIFEST_PATH, legacy_layout_present, transport_present
from . import migration_bundle as boundary
from . import selective_export as transport
from .canonical_context import SECTIONS, active_sections, parse_note, validate_files, catalog_document
from .memory_io import open_regular, safe_path, write_private
from .memory_store import AgeCipher, StoreError, _outside_git
from .sensitivity import classify_bytes

MAX_FILE_BYTES = 2 * 1024 * 1024
MAX_TOTAL_BYTES = 64 * 1024 * 1024
MAX_FILES = 10000
_DIGEST = re.compile(r"[a-f0-9]{64}\Z")
_NAME = re.compile(r"[a-z0-9]+(?:-[a-z0-9]+)*\Z")


class SectionError(ValueError):
    """Static diagnostics never interpolate untrusted paths or note contents."""


def _fail(code):
    raise SectionError(code)


def _hash(data):
    return hashlib.sha256(data).hexdigest()


def _inventory(root, *, private):
    files, total = {}, 0
    root = safe_path(root)
    if private:
        _outside_git(root)
    for current, directories, names in os.walk(root, followlinks=False):
        parent = Path(current)
        info = parent.stat()
        if private and (info.st_uid != os.getuid() or stat.S_IMODE(info.st_mode) != 0o700):
            _fail("editable-vault-needs-private-directories")
        for name in sorted(directories):
            path = parent / name
            if path.is_symlink():
                _fail("unsafe-context-entry")
        if not private:
            directories[:] = [name for name in directories if name != ".git"]
        elif ".git" in directories or ".git" in names:
            _fail("editable-vault-must-remain-outside-git")
        for name in sorted(names):
            if not private and name == ".git":
                continue  # Worktree metadata is not context content.
            path = parent / name
            relative = path.relative_to(root).as_posix()
            if len(files) >= MAX_FILES:
                _fail("context-exceeds-read-bound")
            with open_regular(path, private=private) as stream:
                before = os.fstat(stream.fileno())
                if not private:
                    boundary._permissions(before)
                data = stream.read(MAX_FILE_BYTES + 1)
                after = os.fstat(stream.fileno())
            if boundary._signature(before) != boundary._signature(after):
                _fail("context-changed-during-read")
            total += len(data)
            if len(data) > MAX_FILE_BYTES or total > MAX_TOTAL_BYTES:
                _fail("context-exceeds-read-bound")
            files[relative] = data
    return files


def load_files(repository, cipher=None):
    """Return complete logical bytes and protected logical paths, never bodies."""
    root = safe_path(repository)
    if not root.is_dir():
        _fail("context-directory-required")
    if legacy_layout_present(root):
        _fail("legacy-or-mixed-store-layout-requires-reviewed-migration")
    if not transport_present(root):
        try:
            _outside_git(root)
        except StoreError:
            # A fresh ordinary Git scaffold has no transport yet. Checking it is
            # read-only; all mutations and export preparation still require a
            # separate private editable vault and explicitly enforce that rule.
            ordinary = _inventory(root, private=False)
            for path, data in ordinary.items():
                if classify_bytes(data)["sensitivity"] != "ordinary":
                    _fail("plaintext-git-needs-reviewed-selective-export")
                if path.endswith(".md") and data.startswith((b"---\n", b"---\r\n", b"\xef\xbb\xbf---")):
                    metadata, _ = parse_note(data)
                    if metadata.get("pc_sensitivity") == "sensitive":
                        _fail("plaintext-git-needs-reviewed-selective-export")
            return ordinary, set()
        files = _inventory(root, private=True)
        _verify_ssh_assets(files, cipher)
        return files, set()
    transport.verify_export(root, cipher)
    with transport._root(root) as descriptor:
        manifest = transport._manifest(descriptor)
        index = transport._index(descriptor, manifest, cipher)
        files, protected = {}, set()
        total = 0
        for record in index["files"]:
            data = transport._contents(descriptor, record, cipher)
            total += len(data)
            if len(data) > MAX_FILE_BYTES or total > MAX_TOTAL_BYTES or len(files) >= MAX_FILES:
                _fail("context-exceeds-read-bound")
            files[record["path"]] = data
            if record["sensitivity"] == "sensitive":
                protected.add(record["path"])
    # Unknown files cannot silently evade the whole-bundle check. Ciphertext is
    # transport state; its stored descriptors were already authenticated above.
    physical = _inventory(root, private=False)
    expected = {row["stored"]["path"] for row in index["files"]}
    expected.update({MANIFEST_PATH, manifest["inventory"]["path"]})
    if set(physical) != expected:
        _fail("context-contains-unindexed-files")
    if validate_files(files, protected_paths=protected)["valid"]:
        # Verify explicit protection and metadata-link closure without applying
        # heuristic reclassification during a read-only structure check.
        from .section_export import _propagate_records
        records = []
        for path, data in files.items():
            sensitive = path in protected
            if path.endswith(".md") and data.startswith((b"---\n", b"---\r\n", b"\xef\xbb\xbf---")):
                metadata, _ = parse_note(data)
                sensitive = sensitive or metadata.get("pc_sensitivity") == "sensitive"
            records.append({"path": path, "group": "note:" + path,
                            "sensitivity": "sensitive" if sensitive else "ordinary", "reasons": []})
        _propagate_records(records, files)
        if any(row["sensitivity"] != "ordinary" and row["path"] not in protected for row in records):
            _fail("export-protection-disagrees-with-declared-context")
    _verify_ssh_assets(files, cipher)
    return files, protected


def _verify_ssh_assets(files, cipher):
    """Authenticate recovery artifacts when an explicit identity is supplied.

    Ordinary note editing remains keyless and performs structural validation;
    export and refresh additionally require recovery authentication.
    """
    if cipher is not None:
        from .ssh_backup import is_backup_path, verify_bytes
        for path, data in files.items():
            if is_backup_path(path):
                verify_bytes(data, cipher)


def check(repository, cipher=None):
    files, protected = load_files(repository, cipher)
    report = validate_files(files, protected_paths=protected)
    report["transport_verified"] = (safe_path(repository) / MANIFEST_PATH).exists()
    from .ssh_backup import is_backup_path
    report["ssh_backups"] = sum(is_backup_path(path) for path in files)
    report["ssh_backups_verified"] = bool(report["ssh_backups"] and cipher is not None)
    return report


def listing(repository, section=None, cipher=None):
    if section is not None and section not in SECTIONS:
        _fail("unknown-section")
    files, protected = load_files(repository, cipher)
    report = validate_files(files, protected_paths=protected)
    if not report["valid"]:
        _fail("invalid-canonical-context")
    current_sections = active_sections(files)
    if section is not None and section not in current_sections:
        _fail("section-unavailable-in-declared-profile")
    notes = []
    for path, data in sorted(files.items()):
        if not path.endswith(".md") or PurePosixPath(path).name in {"index.md", "log.md"}:
            continue
        metadata, _body = parse_note(data)
        owner = PurePosixPath(path).parts[0]
        if owner not in current_sections:
            continue
        if section is None or owner == section:
            notes.append({"path": path, "section": owner,
                          "type": metadata["type"], "id": metadata["pc_id"],
                          "title": metadata.get("title"), "sensitive": path in protected,
                          "sha256": _hash(data)})
    return {"format": "personal-context-section-list/v1", "notes": notes,
            "sections": report["sections"], "bodies_included": False}


@contextmanager
def _vault_lock(vault):
    root = safe_path(vault)
    _outside_git(root)
    if legacy_layout_present(root):
        _fail("legacy-or-mixed-store-layout-requires-reviewed-migration")
    if transport_present(root):
        _fail("write-requires-decrypted-editable-vault")
    fd = os.open(root, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        info = os.fstat(fd)
        if info.st_uid != os.getuid() or stat.S_IMODE(info.st_mode) != 0o700:
            _fail("editable-vault-needs-private-directories")
        fcntl.flock(fd, fcntl.LOCK_EX)
        yield root, (info.st_dev, info.st_ino)
        current = root.stat()
        if (info.st_dev, info.st_ino) != (current.st_dev, current.st_ino):
            _fail("editable-vault-moved-during-write")
    finally:
        os.close(fd)


def put(vault, section, path, note, expected_sha256=None):
    if section not in SECTIONS:
        _fail("unknown-section")
    relative = PurePosixPath(path)
    if (relative.is_absolute() or len(relative.parts) < 2 or relative.parts[0] != section
            or relative.suffix != ".md" or relative.name in {"index.md", "log.md"}
            or not _NAME.fullmatch(relative.stem)
            or any(not _NAME.fullmatch(part) for part in relative.parts[1:-1]) or str(relative) != path):
        _fail("note-path-needs-section-and-readable-name")
    if expected_sha256 is not None and (not isinstance(expected_sha256, str) or not _DIGEST.fullmatch(expected_sha256)):
        _fail("invalid-expected-note-hash")
    with open_regular(safe_path(note), private=True) as stream:
        before = os.fstat(stream.fileno())
        proposed = stream.read(MAX_FILE_BYTES + 1)
        if boundary._signature(before) != boundary._signature(os.fstat(stream.fileno())):
            _fail("reviewed-note-changed-during-read")
    if len(proposed) > MAX_FILE_BYTES:
        _fail("reviewed-note-exceeds-read-bound")
    metadata, _body = parse_note(proposed)
    if "pc_section" in metadata and metadata["pc_section"] != section:
        _fail("note-section-disagrees-with-path")
    with _vault_lock(vault) as (root, identity):
        if (root / EXPORT_DIR).exists():
            _fail("put-requires-decrypted-editable-vault")
        files = _inventory(root, private=True)
        if section not in active_sections(files):
            _fail("section-unavailable-in-declared-profile")
        original = files.get(path)
        if original is None and expected_sha256 is not None:
            _fail("expected-note-is-missing")
        if original is not None and expected_sha256 is None:
            _fail("existing-note-requires-exact-review-hash")
        if original is not None and _hash(original) != expected_sha256:
            _fail("existing-note-changed-since-review")
        if original is not None:
            original_metadata, _ = parse_note(original)
            if any(original_metadata.get(key) != metadata.get(key) for key in ("pc_id", "type")):
                _fail("note-identity-change-requires-reviewed-migration")
        staged = dict(files, **{path: proposed})
        report = validate_files(staged)
        if not report["valid"]:
            _fail("staged-canonical-context-is-invalid")
        if _inventory(root, private=True) != files:
            _fail("editable-vault-changed-since-validation")
        info = root.stat()
        if (info.st_dev, info.st_ino) != identity:
            _fail("editable-vault-moved-during-write")
        write_private(root / path, proposed, replace=original is not None)
    return {"format": "personal-context-section-put/v1", "section": section,
            "created": original is None, "updated": original is not None,
            "sha256": _hash(proposed), "exported": False, "published": False}


def export_catalog(repository, destination, cipher=None):
    files, protected = load_files(repository, cipher)
    if not validate_files(files, protected_paths=protected)["valid"]:
        _fail("invalid-canonical-context")
    catalog = catalog_document(files)
    target = safe_path(destination)
    _outside_git(target)
    source = safe_path(repository)
    if target == source or source in target.parents or target in source.parents:
        _fail("catalog-adapter-must-be-separate")
    data = (json.dumps(catalog, sort_keys=True, indent=2) + "\n").encode()
    with boundary._new_tree(target) as root:
        with boundary._restore_file(root, "registry/catalog.json", False) as stream:
            stream.write(data)
    return {"format": "personal-context-catalog-adapter/v1",
            "repositories": len(catalog["repositories"]), "local_only": True,
            "authoritative": False, "published": False}


def _keys(command):
    keys = command.add_mutually_exclusive_group()
    keys.add_argument("--config")
    keys.add_argument("--identity")
    command.add_argument("--age-binary", default="age")


def add_commands(commands):
    section = commands.add_parser("section", help="Check and maintain canonical OKF sections")
    actions = section.add_subparsers(dest="section_action", required=True)
    for action in ("check", "list", "export-catalog", "migrate", "organise-projects", "retire-conversations", "organise-decisions", "simplify-metadata"):
        command = actions.add_parser(action)
        command.add_argument("--repository", required=True)
        _keys(command)
        if action == "list":
            command.add_argument("--section", choices=SECTIONS)
        if action in ("export-catalog", "migrate", "organise-projects", "retire-conversations", "organise-decisions", "simplify-metadata"):
            command.add_argument("--destination", required=True)
        if action in ("migrate", "organise-projects", "retire-conversations", "organise-decisions", "simplify-metadata"):
            command.add_argument("--public-root", required=True)
        if action == "migrate":
            command.add_argument("--review", help="Exact legacy note preimages reviewed for migration replacements")
        if action == "retire-conversations":
            command.add_argument("--review", help="Reviewed empty-section retirement and navigation preimages")
        if action == "organise-decisions":
            command.add_argument("--review", help="Reviewed Decision ownership, relocation and navigation preimages")
    apply = actions.add_parser("apply", help="Apply a reviewed multi-note change with an outside-Git recovery backup")
    apply.add_argument("--vault", required=True)
    apply.add_argument("--plan", required=True)
    apply.add_argument("--backup", "--backup-root", dest="backup", required=True)
    prepare = actions.add_parser("prepare-export", help="Freeze a reviewed canonical vault export plan")
    prepare.add_argument("--vault", required=True)
    prepare.add_argument("--output", required=True)
    export = actions.add_parser("export", help="Publish a reviewed canonical plan into a new local export")
    export.add_argument("--plan", required=True)
    export.add_argument("--destination", required=True)
    export.add_argument("--public-root", required=True)
    _keys(export)
    export.add_argument("--recipient", help="Public age recipient when not using --config")
    prepare_refresh = actions.add_parser("prepare-refresh", help="Review replacing a canonical selective export")
    prepare_refresh.add_argument("--repository", required=True)
    prepare_refresh.add_argument("--export", required=True)
    prepare_refresh.add_argument("--output", required=True)
    prepare_refresh.add_argument("--public-root", required=True)
    _keys(prepare_refresh)
    apply_refresh = actions.add_parser("apply-refresh", help="Apply an unchanged refresh plan with a private recovery backup")
    apply_refresh.add_argument("--plan", required=True)
    apply_refresh.add_argument("--backup", required=True)
    _keys(apply_refresh)
    command = actions.add_parser("put", help="Write one explicitly reviewed note in a private editable vault")
    command.add_argument("--vault", required=True)
    command.add_argument("--section", required=True, choices=SECTIONS)
    command.add_argument("--path", required=True)
    command.add_argument("--note", required=True)
    command.add_argument("--expected-sha256")


def _cipher(args, *, repository=None):
    if args.config:
        from .memory import load_config
        config = load_config(args.config, require_project=False)
        return AgeCipher(config["age_binary"], config["recipient"], identity=config["identity_file"])
    if args.identity:
        recipient = transport.inspect_manifest(repository or args.repository)["recipient"]
        if recipient is None:
            return None
        return AgeCipher(args.age_binary, recipient, identity=args.identity)
    return None


def run(args):
    if args.section_action == "prepare-refresh":
        from .section_refresh import prepare_refresh
        return prepare_refresh(args.repository, args.export, args.output,
                               cipher=_cipher(args, repository=args.export), public_root=args.public_root)
    if args.section_action == "apply-refresh":
        from .section_refresh import _read_plan, apply_refresh
        _path, plan = _read_plan(args.plan)
        return apply_refresh(args.plan, args.backup,
                             cipher=_cipher(args, repository=plan["refresh"]["candidate_root"]))
    if args.section_action == "apply":
        from .section_apply import apply_notes
        return apply_notes(args.vault, args.plan, args.backup)
    if args.section_action == "prepare-export":
        from .section_export import prepare_export
        return prepare_export(args.vault, args.output)
    if args.section_action == "export":
        from .section_export import export_plan
        cipher = None
        if args.config:
            if args.recipient:
                _fail("export-use-config-or-explicit-recipient")
            from .memory import load_config
            config = load_config(args.config, require_project=False)
            cipher = AgeCipher(config["age_binary"], config["recipient"], identity=config["identity_file"])
        elif args.recipient:
            cipher = AgeCipher(args.age_binary, args.recipient, identity=args.identity)
        elif args.identity:
            _fail("export-identity-needs-public-recipient")
        return export_plan(args.plan, args.destination, cipher=cipher, public_root=args.public_root)
    if args.section_action == "put":
        return put(args.vault, args.section, args.path, args.note, args.expected_sha256)
    cipher = _cipher(args)
    if args.section_action == "check":
        return check(args.repository, cipher)
    if args.section_action == "list":
        return listing(args.repository, args.section, cipher)
    if args.section_action == "export-catalog":
        return export_catalog(args.repository, args.destination, cipher)
    if args.section_action == "migrate":
        from .canonical_migration import prepare_migration
        return prepare_migration(args.repository, args.destination, cipher=cipher, public_root=args.public_root, review=args.review)
    if args.section_action == "organise-projects":
        from .project_layout import prepare_layout
        return prepare_layout(args.repository, args.destination, cipher=cipher, public_root=args.public_root)
    if args.section_action == "simplify-metadata":
        from .metadata_simplification import prepare_simplification
        return prepare_simplification(args.repository, args.destination, cipher=cipher, public_root=args.public_root)
    if args.section_action == "retire-conversations":
        from .conversation_retirement import prepare_retirement
        return prepare_retirement(args.repository, args.destination, cipher=cipher, public_root=args.public_root, review=args.review)
    if args.section_action == "organise-decisions":
        from .decision_layout import prepare_layout
        return prepare_layout(args.repository, args.destination, cipher=cipher, public_root=args.public_root, review=args.review)
    _fail("unknown-section-command")
