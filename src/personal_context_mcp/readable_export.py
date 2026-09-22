"""Prepare reviewed, exact-revision exports from a restored legacy snapshot.

Source evidence is never executed. Local plans contain private paths and stay
outside Git. Ordinary text is the baseline; related representations share the
strongest classification. The transport implementation handles encryption.
"""

from collections import Counter
import hashlib
import json
import os
from pathlib import Path
import posixpath
import re
import tempfile
from urllib.parse import unquote, urlsplit

from . import migration_bundle as boundary
from .memory_io import open_regular, read_json, safe_path, write_private
from .memory_store import _outside_git, AgeCipher
from .sensitivity import classify_bytes, MAX_TEXT_BYTES


FORMAT = "personal-context-readable-plan/v1"
RANK = {"ordinary": 0, "sensitive": 1, "exclude": 2}


def _read(path):
    with open_regular(path, private=True) as stream:
        before = os.fstat(stream.fileno())
        data = stream.read(MAX_TEXT_BYTES + 1)
        after = os.fstat(stream.fileno())
    if boundary._signature(before) != boundary._signature(after):
        raise ValueError("Source changed during classification")
    return data


def _mapping(relative):
    """Finite adapter: no arbitrary files from home or source repositories."""
    path = relative.as_posix()
    parts = relative.parts
    if len(parts) == 4 and parts[:2] == ("vault", "conversations"):
        if relative.suffix == ".md":
            return path.removeprefix("vault/"), "conversation:" + parts[2]
        if relative.suffix == ".json":
            return "_system/sources/" + path.removeprefix("vault/"), "conversation:" + parts[2]
    if len(parts) == 3 and parts[:2] == ("vault", "projects") and relative.suffix == ".md":
        return path.removeprefix("vault/"), "project:" + relative.stem
    if parts[:3] == ("vault", "context", "0") and relative.suffix == ".md":
        return "persona/imported-context/" + "/".join(parts[3:]), "context:" + "/".join(parts[3:])
    if parts[:3] == ("vault", "catalog", ".okf") and relative.suffix == ".md":
        return "repositories/imported/" + "/".join(parts[3:]), "catalog"
    exact = {
        "vault/persona/profile.md": ("persona/imported-profile.md", "persona"),
        "vault/persona/agent-setup.md": ("agents/imported-setup.md", "agents"),
        "vault/catalog/registry/catalog.json": ("_system/catalog/catalog.json", "catalog"),
        "vault/catalog/registry/host-projects.json": ("_system/catalog/host-projects.json", "catalog"),
        "vault/continuity/codex-index.json": ("_system/sources/codex-index.json", "conversation-index"),
        "packages/codex/config-preferences.json": ("_system/preferences/codex.json", "agents"),
        "packages/codex/plugin-inventory.json": ("_system/preferences/plugins.json", "agents"),
        "home/.codex/AGENTS.md": ("agents/imported-instructions.md", "agents"),
        "repositories/index.json": ("_system/imports/repository-bundles.json", "legacy-metadata"),
        "recovery/coverage.json": ("_system/imports/legacy-coverage.json", "legacy-metadata"),
    }
    return exact.get(path)


def _normalize(data, source, target):
    if not target.endswith(".md"):
        return data
    text = data.decode("utf-8-sig")
    # Imported nested indexes are indexes of the root bundle, not new bundles.
    if Path(target).name == "index.md":
        text = re.sub(r'\A---\n(?:okf_version:[^\n]*\n)---\n', '', text)
    elif not re.match(r"\A---\n(?:(?!---\n).)*\btype:", text, re.S):
        text = ('---\ntype: Reference\ntitle: Imported context evidence\nstatus: draft\n---\n'
                + text)
    if source.startswith("vault/catalog/.okf/"):
        text = text.replace("../../registry/", "../../../_system/catalog/")
    return text.encode()


def _propagate(records, contents=None):
    def families_and_indexes():
        previous = [r["sensitivity"] for r in records]
        _families_and_indexes(records)
        return previous != [r["sensitivity"] for r in records]

    families_and_indexes()
    # Backlinks can reveal a private concept's name or topic. Follow only local
    # Markdown links and source references; never fetch or execute linked data.
    links = {}
    for path, data in (contents or {}).items():
        if not path.endswith(".md"):
            continue
        targets = []
        text = data.decode("utf-8-sig")
        references = re.findall(r'\]\(([^\s)]+)(?:\s+[^)]*)?\)', text)
        references += re.findall(r'(?m)^\s*resource:\s*[\"\']?([^\s\"\']+)', text)
        references += re.findall(r'\]\(<([^>\n]+)>', text)
        references += re.findall(r'(?m)^\s*\[[^]\n]+\]:\s*<?([^\s>]+)', text)
        for raw in references:
            try:
                parsed = urlsplit(raw.strip("<>"))
            except ValueError:
                continue
            if parsed.scheme or parsed.netloc or not parsed.path:
                continue
            decoded = unquote(parsed.path)
            target = posixpath.normpath(decoded.lstrip("/") if decoded.startswith("/") else
                                       posixpath.join(posixpath.dirname(path), decoded))
            if not target.startswith(("../", "/")):
                targets.append(target)
            # OKF source resources may be bundle-relative as well as relative
            # to the concept. Matching either protected target is conservative.
            bundle_target = posixpath.normpath(decoded.lstrip("/"))
            if not bundle_target.startswith("../"):
                targets.append(bundle_target)
        links[path] = targets
    changed = True
    while changed:
        changed = families_and_indexes()
        protected = [r["path"] for r in records if r["path"] and r["sensitivity"] != "ordinary"]
        for record in records:
            if record["sensitivity"] == "ordinary" and any(
                    target == path or path.startswith(target.rstrip("/") + "/")
                    for target in links.get(record["path"], []) for path in protected):
                record["sensitivity"] = "sensitive"
                record["reasons"].append("protected-linked-metadata")
                changed = True


def _families_and_indexes(records):
    families = {}
    for record in records:
        group = record["group"]
        families[group] = max(families.get(group, "ordinary"), record["sensitivity"], key=RANK.get)
    for record in records:
        result = families[record["group"]]
        if RANK[result] > RANK[record["sensitivity"]]:
            record["sensitivity"] = result
            record["reasons"].append("related-representation")
    # Mixed indexes may reveal titles/relationships of held/private records.
    protected_conversations = any(r["group"].startswith("conversation:") and r["sensitivity"] != "ordinary" for r in records)
    protected_context = any(r["group"].startswith("context:") and r["sensitivity"] != "ordinary" for r in records)
    for record in records:
        if record["sensitivity"] != "ordinary":
            continue
        if ((protected_conversations and (record["group"] == "conversation-index" or record["group"].startswith("project:")))
                or (protected_context and record["path"].startswith("persona/imported-context/") and record["path"].endswith("/index.md"))):
            record["sensitivity"] = "sensitive"
            record["reasons"].append("protected-derived-metadata")


def summary(plan):
    counts = Counter(r["sensitivity"] for r in plan["files"])
    reasons = Counter(reason for r in plan["files"] if r["sensitivity"] != "ordinary" for reason in r["reasons"])
    return {"files": len(plan["files"]), "ordinary_files": counts["ordinary"],
            "sensitive_files": counts["sensitive"], "held_files": counts["exclude"],
            "held_or_sensitive_reasons": dict(sorted(reasons.items())),
            "classification": "local-heuristic-review-required", "published": False}


def prepare_export(restored_root, output):
    """Make a fresh local working tree and exact-byte plan; no Git writes."""
    restored_root, output = safe_path(restored_root), safe_path(output)
    _outside_git(restored_root)
    _outside_git(output)
    if not boundary._separate(restored_root, output):
        raise ValueError("Preparation requires separate input and output")
    records = []
    contents = {}
    total = 0
    with boundary._new_tree(output) as root:
        for source in sorted(restored_root.rglob("*")):
            if source.is_symlink():
                raise ValueError("Restored source contains a symlink")
            if source.is_dir():
                continue
            if len(records) >= boundary.MAX_FILES:
                raise ValueError("Preparation exceeds file count limit")
            relative = source.relative_to(restored_root)
            mapping = _mapping(relative)
            if mapping is None:
                records.append({"source": relative.as_posix(), "path": None, "group": "unsupported",
                                "sensitivity": "exclude", "reasons": ["unsupported-source-review-required"], "sha256": None})
                continue
            data = _read(source)
            result = classify_bytes(data)
            target, group = mapping
            if result["sensitivity"] != "exclude":
                normalized = _normalize(data, relative.as_posix(), target)
                if normalized != data:
                    data = normalized
                    result = classify_bytes(data)
            total += len(data)
            if total > boundary.MAX_TOTAL_BYTES:
                raise ValueError("Preparation exceeds total size limit")
            records.append({"source": relative.as_posix(), "path": target, "group": group,
                            **result, "sha256": hashlib.sha256(data).hexdigest()})
            if result["sensitivity"] != "exclude":
                contents[target] = data
                with boundary._restore_file(root, "working/" + target, False) as stream:
                    stream.write(data)
        _propagate(records, contents)
        plan = {"format": FORMAT, "files": records}
        boundary._write(root, "plan.json", (json.dumps(plan, indent=2) + "\n").encode())
    return summary(plan)


def export_plan(plan_path, destination, cipher=None, public_root=None):
    """Recheck exact reviewed bytes and export an immutable private stage."""
    from .selective_export import export_files
    plan_path = safe_path(plan_path)
    _outside_git(plan_path)
    plan = read_json(plan_path, private=True)
    if (not isinstance(plan, dict) or set(plan) != {"format", "files"}
            or plan["format"] != FORMAT or not isinstance(plan["files"], list)
            or not 1 <= len(plan["files"]) <= boundary.MAX_FILES):
        raise ValueError("Invalid readable export plan")
    # Recompute cross-representation constraints even if a plan was hand edited.
    entries = []
    contents = {}
    with tempfile.TemporaryDirectory(prefix="personal-context-readable-") as scratch:
        _outside_git(Path(scratch))
        for index, record in enumerate(plan["files"]):
            if (not isinstance(record, dict) or set(record) != {"source", "path", "group", "sensitivity", "reasons", "sha256"}
                    or record["sensitivity"] not in RANK or not isinstance(record["group"], str)
                    or not isinstance(record["reasons"], list)):
                raise ValueError("Invalid readable export record")
            source_path = boundary._logical_path(record["source"])
            expected = _mapping(Path(source_path))
            if expected is None:
                if record["sensitivity"] != "exclude" or record["path"] is not None or record["group"] != "unsupported":
                    raise ValueError("Unsupported source cannot be exported")
            elif expected != (record["path"], record["group"]):
                raise ValueError("Plan changed source family or logical path")
            if record["sensitivity"] == "exclude":
                continue
            logical = boundary._logical_path(record["path"])
            source = plan_path.parent / "working" / logical
            data = _read(source)
            if hashlib.sha256(data).hexdigest() != record["sha256"]:
                raise ValueError("Source revision changed; prepare and review again")
            current = classify_bytes(data)
            if RANK[current["sensitivity"]] > RANK[record["sensitivity"]]:
                raise ValueError("Plan would downgrade the current sensitivity policy")
            stable = Path(scratch) / str(index)
            write_private(stable, data)
            contents[logical] = data
            entries.append({"source": stable, "path": logical,
                            "sensitivity": record["sensitivity"], "group": record["group"].split(":", 1)[0]})
        previous = [r["sensitivity"] for r in plan["files"]]
        _propagate(plan["files"], contents)
        if previous != [r["sensitivity"] for r in plan["files"]]:
            raise ValueError("Plan would downgrade related source protection")
        return export_files(entries, destination, cipher, public_root)


def add_commands(actions):
    prepare = actions.add_parser("prepare-export", help="Normalize and classify a restored snapshot into a new local working tree")
    prepare.add_argument("--restored-root", required=True)
    prepare.add_argument("--output", required=True)
    export = actions.add_parser("export", help="Export exact reviewed revisions, encrypting sensitive files only")
    export.add_argument("--plan", required=True)
    export.add_argument("--destination", required=True)
    export.add_argument("--config")
    export.add_argument("--public-root", required=True)
    for action in ("verify-export", "import-export"):
        command = actions.add_parser(action)
        command.add_argument("--export", required=True)
        keys = command.add_mutually_exclusive_group()
        keys.add_argument("--config")
        keys.add_argument("--identity")
        command.add_argument("--age-binary", default="age")
        if action == "import-export":
            command.add_argument("--destination", required=True)
            command.add_argument("--public-root")


def run(args):
    from .selective_export import inspect_manifest, verify_export, import_files
    if args.context_action == "prepare-export":
        return prepare_export(args.restored_root, args.output)
    cipher = None
    if args.config:
        from .memory import load_config
        cfg = load_config(args.config, require_project=False)
        cipher = AgeCipher(cfg["age_binary"], cfg["recipient"], identity=cfg["identity_file"])
    elif getattr(args, "identity", None):
        cipher = AgeCipher(args.age_binary, inspect_manifest(args.export)["recipient"], identity=args.identity)
    if args.context_action == "export":
        return export_plan(args.plan, args.destination, cipher, args.public_root)
    if args.context_action == "verify-export":
        return verify_export(args.export, cipher)
    if args.context_action == "import-export":
        return import_files(args.export, args.destination, cipher, args.public_root)
    raise ValueError("Unknown context export command")
