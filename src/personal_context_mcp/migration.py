"""CLI orchestration for private work/agent context recovery snapshots.

Snapshots and rehearsals never change the live desktop, authenticate accounts,
enable hooks, or execute instructions from captured content.
"""

from pathlib import Path
import tempfile

from .memory_io import read_json, safe_path, write_private
from .memory_store import AgeCipher, _outside_git


PLAN_FORMAT = "personal-context-migration-plan/v1"


def add_commands(commands):
    migration = commands.add_parser("migration", help="Inventory, snapshot and rehearse work/agent recovery")
    sub = migration.add_subparsers(dest="migration_command", required=True)
    plan = sub.add_parser("plan", help="Write a private inventory without displaying source contents")
    plan.add_argument("--home", default=str(Path.home()))
    plan.add_argument("--codex-home")
    plan.add_argument("--context-root", action="append", default=[])
    plan.add_argument("--repository", action="append", default=[], metavar="ROLE=PATH")
    plan.add_argument("--output", required=True)
    snapshot = sub.add_parser("snapshot", help="Create a new portable snapshot; never commit or push")
    snapshot.add_argument("--plan", required=True)
    snapshot.add_argument("--destination", required=True)
    snapshot.add_argument("--config", required=True, help="Existing private memory encryption configuration")
    snapshot.add_argument("--catalog-vault", help="Existing private catalog vault to preserve in this checkpoint")
    snapshot.add_argument("--public-root", required=True)
    for name in ("verify", "restore"):
        command = sub.add_parser(name)
        command.add_argument("--bundle", required=True)
        keys = command.add_mutually_exclusive_group(required=True)
        keys.add_argument("--config")
        keys.add_argument("--identity", help="Separate recovered age identity, outside Git")
        command.add_argument("--age-binary", default="age")
        if name == "restore":
            command.add_argument("--destination", required=True, help="NEW private rehearsal directory outside Git")
            command.add_argument("--public-root")
    repositories = sub.add_parser("restore-repositories", help="Recover bundled repositories offline into a NEW directory")
    repositories.add_argument("--recovery-root", required=True)
    repositories.add_argument("--destination", required=True)
    bootstrap = sub.add_parser("bootstrap", help="Retired: use the separately installed Personal Context plugin")
    bootstrap.add_argument("--repository", required=True)
    bootstrap.add_argument("--public-root", required=True)


def _repositories(values):
    result = {}
    for value in values:
        role, separator, path = value.partition("=")
        if not separator or role in result or not path:
            raise ValueError("Repository roles must be unique ROLE=PATH values")
        result[role] = str(safe_path(path))
    return result


def _public_report(plan):
    return {"entries": len(plan.get("entries", [])),
            "transforms": len(plan.get("transforms", [])),
            "repositories": len(plan.get("repository_sources", {})),
            "counts": plan.get("counts", {}), "gaps": plan.get("gaps", [])}


def write_plan(*, home, output, codex_home=None, context_roots=(), repository_sources=None):
    from .migration_discovery import discover
    output = safe_path(output)
    _outside_git(output)
    plan = discover(home, codex_home=codex_home, context_roots=context_roots,
                    repo_sources=repository_sources or {})
    envelope = {"format": PLAN_FORMAT, "plan": plan}
    write_private(output, envelope)
    return _public_report(plan)


def _plan(path):
    _outside_git(safe_path(path))
    value = read_json(path, private=True)
    if (not isinstance(value, dict) or set(value) != {"format", "plan"}
            or value["format"] != PLAN_FORMAT or not isinstance(value["plan"], dict)):
        raise ValueError("Unsupported migration plan")
    return value["plan"]


def _cipher(args):
    if args.config:
        from .memory import load_config
        cfg = load_config(args.config, require_project=False)
        return AgeCipher(cfg["age_binary"], cfg["recipient"], identity=cfg["identity_file"])
    from .migration_bundle import inspect_manifest
    manifest = inspect_manifest(args.bundle)
    return AgeCipher(args.age_binary, manifest["recipient"], identity=args.identity)


def create_snapshot(plan_path, destination, cipher, public_root, catalog_vault=None):
    from .migration_discovery import prepare_plan
    from .migration_repos import prepare_repositories
    from .migration_catalog import stage_catalog
    from .migration_bundle import create_bundle, verify_bundle
    plan = _plan(plan_path)
    # tempfile roots are outside repositories; generated plaintext is short-lived
    # and removed even when snapshot validation fails. No bodies enter stdout.
    with tempfile.TemporaryDirectory(prefix="personal-context-migration-") as scratch:
        staging = Path(scratch)
        prepared = prepare_plan(plan, staging / "sources")
        catalog = stage_catalog(prepared, staging / "catalog", vault=catalog_vault)
        repos = {}
        for source in plan.get("repository_sources", []):
            if (not isinstance(source, dict) or set(source) != {"role", "path"}
                    or source["role"] in repos):
                raise ValueError("Invalid or duplicate repository source")
            repos[source["role"]] = source["path"]
        packaged = (prepare_repositories(repos, staging / "repositories") if repos
                    else {"entries": [], "repositories": [], "gaps": []})
        gaps = prepared.get("gaps", []) + packaged.get("gaps", []) + catalog["gaps"]
        if "skills" in repos:
            gaps = [gap for gap in gaps if gap.get("code") != "managed-skills-repository-required"]
        counts = {**prepared.get("counts", {}), "catalog": catalog["counts"]}
        receipt = {"format": "personal-context-coverage/v1", "counts": counts,
                   "gaps": gaps, "repositories": packaged.get("repositories", []),
                   "complete_machine_clone": False,
                   "requires": ["separate recovery key", "account reauthentication",
                                "destination-specific setup review"]}
        write_private(staging / "coverage.json", receipt)
        persona = ("---\ntype: Persona\ntitle: Personal context\nstatus: draft\n---\n"
                   "# Personal store\n\nThis store combines personal preferences, agent setup, "
                   "memories, conversations and ongoing projects.\n\n"
                   "Configuration and skill repositories are persona components; they are not "
                   "automatically active work projects. Repository sources are pinned in "
                   "the recovery catalog, with offline bundles where provided.\n\n"
                   "Read recovery/coverage.json before claiming completeness. Account "
                   "authentication and the decryption identity are restored separately.\n")
        write_private(staging / "persona.md", persona.encode())
        entries = prepared["entries"] + packaged["entries"] + catalog["entries"] + [
            {"source": str(staging / "coverage.json"), "path": "recovery/coverage.json",
             "sensitivity": "sensitive", "group": "recovery"},
            {"source": str(staging / "persona.md"), "path": "vault/persona/profile.md",
             "sensitivity": "ordinary", "group": "persona"}]
        result = create_bundle(entries, destination, cipher, metadata={"coverage": receipt},
                               public_root=public_root)
        result = verify_bundle(destination, cipher)
        return {**result, "counts": counts, "gaps": gaps,
                "complete_machine_clone": False}


class BootstrapRetiredError(ValueError):
    """Fixed, public guidance for the removed copied-runtime installation command."""


def install_bootstrap(repository, public_root):
    """Fail closed for old callers; the context checkout must remain data-only.

    Keep the old signature so an existing caller receives actionable guidance
    instead of accidentally creating a replacement runtime or changing files.
    """
    raise BootstrapRetiredError(
        "migration bootstrap is retired. Install the Personal Context plugin "
        "separately and use its scripts/cli.py for migration verify, restore and "
        "restore-repositories. No files were changed."
    )


def run(args):
    command = args.migration_command
    if command == "plan":
        return write_plan(home=args.home, output=args.output, codex_home=args.codex_home,
                          context_roots=args.context_root, repository_sources=_repositories(args.repository))
    if command == "bootstrap":
        return install_bootstrap(args.repository, args.public_root)
    if command == "restore-repositories":
        from .migration_repos import restore_repositories
        return restore_repositories(args.recovery_root, args.destination)
    cipher = _cipher(args)
    if command == "snapshot":
        return create_snapshot(args.plan, args.destination, cipher, args.public_root, args.catalog_vault)
    if command == "verify":
        from .migration_bundle import verify_bundle
        return verify_bundle(args.bundle, cipher)
    if command == "restore":
        from .migration_bundle import restore_bundle
        return restore_bundle(args.bundle, args.destination, cipher, public_root=args.public_root)
    raise ValueError("Unknown migration command")
