"""Resolve memory owners without editing files, running hooks or using a network."""

import os
from pathlib import Path, PurePosixPath
import re
import subprocess
from urllib.parse import urlsplit

from .store_layout import REQUIREMENT_PATH, legacy_layout_present, transport_present
from .memory_io import _private, open_regular, read_json, safe_path
from .memory_store import _outside_git
from .plugin_runtime import _requirement


FORMAT = "personal-context-routing/v1"
_FIELDS = {"format", "context_repository", "context_origin", "vault", "encryption_config",
           "sync", "contexts", "project_overrides", "retired_origins"}
_SECTIONS = ("persona", "agents", "projects", "repositories", "tasks")
_SLUG = re.compile(r"[a-z0-9]+(?:-[a-z0-9]+)*\Z")


class RoutingError(ValueError):
    """Only fixed diagnostic codes; no private paths, config or Git output."""

    def __init__(self, code):
        self.code = code
        super().__init__(code)


def _fail(code):
    raise RoutingError(code)


def _absolute(value):
    if (type(value) is not str or not value or not Path(value).is_absolute()
            or any(ord(char) < 32 or ord(char) == 127 for char in value)):
        _fail("routing-path-must-be-absolute")
    try:
        return safe_path(value)
    except (ValueError, OSError):
        _fail("unsafe-routing-path")


def _git(directory, *arguments):
    environment = {key: value for key, value in os.environ.items() if not key.startswith("GIT_")}
    environment.update(LC_ALL="C", GIT_OPTIONAL_LOCKS="0", GIT_TERMINAL_PROMPT="0")
    try:
        return subprocess.run(["git", "-C", str(directory), *arguments], env=environment,
                              capture_output=True, text=True, timeout=10, check=False)
    except (OSError, UnicodeError, subprocess.SubprocessError):
        _fail("git-inspection-failed")


def _git_root(directory):
    result = _git(directory, "rev-parse", "--show-toplevel")
    if result.returncode == 0:
        return _absolute(result.stdout.strip())
    if result.stderr.startswith("fatal: not a git repository"):
        return None
    _fail("git-inspection-failed")


def github_identity(origin):
    """Accept credential-free GitHub HTTPS and the standard Git SSH user only."""
    if type(origin) is not str or not origin or any(char.isspace() for char in origin):
        _fail("invalid-routing-origin")
    scp = re.fullmatch(r"git@github\.com:([^?#]+)", origin, re.IGNORECASE)
    if scp:
        path = scp[1]
    else:
        try:
            parsed = urlsplit(origin)
            valid = (parsed.hostname == "github.com" and not parsed.query and not parsed.fragment
                     and not parsed.password and ((parsed.scheme == "https" and parsed.username is None
                         and parsed.port in (None, 443)) or (parsed.scheme == "ssh" and parsed.username == "git"
                         and parsed.port in (None, 22))))
        except ValueError:
            valid = False
        if not valid:
            _fail("invalid-routing-origin")
        path = parsed.path.lstrip("/")
    if path.endswith(".git"):
        path = path[:-4]
    if not re.fullmatch(r"[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+", path):
        _fail("invalid-routing-origin")
    return path.lower()


def _origins(root, *, required=False):
    # Listing remotes distinguishes an absent origin from a failed Git read.
    listed = _git(root, "remote")
    if listed.returncode:
        _fail("git-origin-inspection-failed")
    if "origin" not in listed.stdout.splitlines():
        if required:
            _fail("context-origin-is-missing")
        return []
    values = []
    for options in (("--all",), ("--push", "--all")):
        result = _git(root, "remote", "get-url", *options, "origin")
        if result.returncode or not result.stdout.strip():
            _fail("git-origin-inspection-failed")
        values.extend(result.stdout.splitlines())
    return values


def _relative(value, *, owner=False):
    if (type(value) is not str or not value or value.startswith("/") or "\\" in value
            or any(ord(char) < 32 or ord(char) == 127 for char in value)
            or any(part in {"", ".", "..", ".git"} for part in value.split("/"))):
        _fail("unsafe-routing-relative-path")
    parts = PurePosixPath(value).parts
    if owner:
        if len(parts) < 2 or parts[0] not in {"projects", "agents"}:
            _fail("context-target-needs-known-owner")
        if any(not _SLUG.fullmatch(part[:-3] if part.endswith(".md") else part) for part in parts[1:]):
            _fail("context-target-needs-readable-path")
        if parts[-1] in {"index.md", "log.md"}:
            _fail("context-target-needs-known-owner")
    return value


def _contained(root, relative):
    path = _absolute(str(root / _relative(relative)))
    if not path.is_relative_to(root):
        _fail("routing-target-escapes-root")
    return path


def default_config():
    selected = os.environ.get("PERSONAL_CONTEXT_CONFIG")
    if selected:
        return _absolute(selected)
    root = Path(os.environ.get("CODEX_HOME", str(Path.home() / ".codex"))).expanduser()
    return _absolute(str(root / "personal-context.json"))


def load_config(path):
    path = _absolute(str(path))
    try:
        _outside_git(path)
        value = read_json(path, private=True, max_bytes=256 * 1024)
    except FileNotFoundError:
        return None
    except (ValueError, OSError, UnicodeError, RecursionError):
        _fail("invalid-private-routing-config")
    if (type(value) is not dict or set(value) != _FIELDS or value["format"] != FORMAT
            or value["sync"] not in ("auto", "manual")
            or any(type(value[field]) is not list or len(value[field]) > 1024
                   for field in ("contexts", "project_overrides", "retired_origins"))):
        _fail("invalid-routing-config-shape")
    for field in ("context_repository", "vault", "encryption_config"):
        value[field] = _absolute(value[field])
    value["context_identity"] = github_identity(value["context_origin"])
    value["retired_identities"] = {github_identity(origin) for origin in value["retired_origins"]}
    if (len(value["retired_identities"]) != len(value["retired_origins"])
            or value["context_identity"] in value["retired_identities"]):
        _fail("conflicting-retired-routing-origins")
    ids, paths, overrides = set(), set(), set()
    for context in value["contexts"]:
        if (type(context) is not dict or set(context) != {"id", "paths", "target"}
                or type(context["id"]) is not str
                or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_-]{0,127}", context["id"])
                or context["id"] in ids or type(context["paths"]) is not list
                or not 1 <= len(context["paths"]) <= 1024):
            _fail("invalid-routing-context")
        ids.add(context["id"])
        context["target"] = _relative(context["target"], owner=True)
        context["paths"] = [_absolute(item) for item in context["paths"]]
        for item in context["paths"]:
            if item in paths:
                _fail("duplicate-routing-context-path")
            paths.add(item)
    for override in value["project_overrides"]:
        if type(override) is not dict or set(override) != {"root", "bundle"}:
            _fail("invalid-project-routing-override")
        override["root"] = _absolute(override["root"])
        override["bundle"] = _relative(override["bundle"])
        if override["root"] in overrides:
            _fail("duplicate-project-routing-override")
        overrides.add(override["root"])
        _contained(override["root"], override["bundle"])
    return value


def _central(config):
    repository, vault, encryption = (config[key] for key in ("context_repository", "vault", "encryption_config"))
    try:
        _outside_git(vault)
        _outside_git(encryption)
        if (repository == vault or repository in vault.parents or vault in repository.parents
                or encryption == vault or vault in encryption.parents):
            _fail("central-routing-paths-must-be-separate")
        if not repository.exists() or not vault.exists() or not encryption.exists():
            return ["central-routing-setup-is-incomplete"]
        if not repository.is_dir() or _git_root(repository) != repository:
            _fail("context-repository-needs-exact-git-root")
        if any(github_identity(origin) != config["context_identity"] for origin in _origins(repository, required=True)):
            _fail("context-origin-mismatch")
        _private(vault.stat(), directory=True)
        with open_regular(encryption, private=True):
            pass
        for root in (repository, vault):
            if legacy_layout_present(root):
                _fail("legacy-or-mixed-central-layout-requires-reviewed-migration")
            declared = _requirement(root / REQUIREMENT_PATH)
            if "owned-decisions-v1" not in declared["required_capabilities"]:
                _fail("central-routing-needs-owner-profile")
        if transport_present(vault):
            _fail("central-routing-needs-decrypted-private-vault")
        for relative in (REQUIREMENT_PATH, "index.md", *(name + "/index.md" for name in _SECTIONS)):
            with open_regular(vault / relative, private=True):
                pass
    except RoutingError:
        raise
    except (ValueError, OSError, UnicodeError):
        _fail("invalid-central-routing-boundary")
    return []


def _owner_target(vault, relative):
    path = _contained(vault, relative)
    if not path.exists():
        _fail("configured-context-owner-is-missing")
    try:
        parent = path if path.is_dir() else path.parent
        for directory in (parent, *parent.parents):
            if not directory.is_relative_to(vault):
                break
            _private(directory.stat(), directory=True)
        if path.is_dir():
            if (path / "index.md").exists():
                with open_regular(path / "index.md", private=True):
                    pass
        elif path.suffix == ".md":
            with open_regular(path, private=True):
                pass
        else:
            _fail("context-target-needs-known-owner")
    except RoutingError:
        raise
    except (ValueError, OSError):
        _fail("invalid-private-context-owner")
    return path


def resolve(cwd, config_path=None, scope="auto"):
    if scope not in {"auto", "personal"}:
        _fail("invalid-routing-scope")
    cwd = _absolute(str(cwd))
    if not cwd.is_dir():
        _fail("routing-cwd-needs-existing-directory")
    config_path = default_config() if config_path is None else _absolute(str(config_path))
    config = load_config(config_path)
    root = _git_root(cwd)
    reasons = _central(config) if config is not None else ["personal-context-routing-config-is-missing"]
    result = {"format": "personal-context-routing-result/v1", "route": "setup_required",
              "bundle_root": None, "target_dir": None, "repo_root": None,
              "personal_root": None, "vault": None, "personal_dir": None, "agent_dir": None,
              "export_repository": None, "encryption_config": None, "sync": None,
              "auto_sync_requires_review": True, "privacy_verified": False,
              "config_path": str(config_path), "setup_reasons": reasons, "read_only": True}
    if config is not None:
        repository, vault = config["context_repository"], config["vault"]
        result.update(personal_root=str(repository), vault=str(vault), personal_dir=str(vault / "persona"),
                      agent_dir=str(vault / "agents"), export_repository=str(repository),
                      encryption_config=str(config["encryption_config"]), sync=config["sync"])
        central = (root == repository or cwd.is_relative_to(vault)
                   or (root is None and cwd.is_relative_to(config_path.parent)))
        if scope == "personal" or central:
            if not reasons:
                result.update(route="personal", bundle_root=str(vault), target_dir=str(vault / "persona"),
                              repo_root=str(repository))
            return result
    elif scope == "personal":
        return result
    if root is not None:
        if config is not None:
            for origin in _origins(root):
                try:
                    retired = github_identity(origin) in config["retired_identities"]
                except RoutingError:
                    retired = False  # Other repository providers remain valid project owners.
                if retired:
                    result["setup_reasons"] = ["retired-origin-must-not-receive-memory-writes"]
                    return result
        relative = next((item["bundle"] for item in (config or {}).get("project_overrides", [])
                         if item["root"] == root), ".okf")
        target = _contained(root, relative)
        if target.exists() and not target.is_dir():
            _fail("project-memory-target-needs-directory")
        result.update(route="project", bundle_root=str(target), target_dir=str(target), repo_root=str(root),
                      sync="project_workflow")
        return result
    if config is not None and not reasons:
        matches = [(len(path.parts), context) for context in config["contexts"]
                   for path in context["paths"] if cwd.is_relative_to(path)]
        if matches:
            context = max(matches, key=lambda item: item[0])[1]
            target = _owner_target(config["vault"], context["target"])
            result.update(route="context", bundle_root=str(config["vault"]), target_dir=str(target),
                          repo_root=str(config["context_repository"]), context_id=context["id"])
        else:
            result["setup_reasons"] = ["non-git-context-needs-explicit-owner-mapping"]
    return result


def add_commands(commands):
    parser = commands.add_parser("routing", help="Resolve memory owners without writing or synchronizing")
    actions = parser.add_subparsers(dest="routing_action", required=True)
    resolve_parser = actions.add_parser("resolve")
    resolve_parser.add_argument("--cwd", required=True)
    resolve_parser.add_argument("--scope", choices=("auto", "personal"), default="auto")
    resolve_parser.add_argument("--config")


def run(args):
    return resolve(args.cwd, args.config, args.scope)
