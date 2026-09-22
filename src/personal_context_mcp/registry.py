"""Private portable repository catalog: work projects and persona components.

Registration only reads Git metadata. It never clones, installs, activates or
executes repository code. Machine paths live in a separate local binding file;
only the catalog and OKF concepts are portable context artifacts.
"""

from contextlib import contextmanager
import fcntl
import hashlib
import json
import os
from pathlib import Path
import re
from urllib.parse import urlsplit

from .store_layout import REQUIREMENT_PATH, legacy_layout_present, transport_present
from . import backup
from .memory_io import _private, open_regular, read_json, safe_path, write_private
from .memory_store import StoreError, _open_directory, _outside_git
from .migration_repos import _git, _origin, _repository, _SHA


ROLES = ("project", "skills", "context", "implementation", "reference")
_FORMAT = "personal-context-repository-catalog/v1"
_BINDINGS = "personal-context-local-repository-bindings/v1"
_REPO_ID = re.compile(r"repo-[a-f0-9]{64}\Z")
_PROJECT_ID = re.compile(r"[a-z0-9][a-z0-9-]{0,79}\Z")
MAX_REPOSITORIES = 1000
MAX_CATALOG_BYTES = 4 * 1024 * 1024


def _root(value):
    root = safe_path(value)
    _outside_git(root)
    return root


def _refuse_canonical_catalog(root):
    """A declared canonical store must not gain a competing JSON authority."""
    if not root.exists():
        return
    if not root.is_dir():
        raise StoreError("Catalog root must be a directory")
    if legacy_layout_present(root) or transport_present(root):
        raise StoreError("Context stores require reviewed section operations; no catalog registration is allowed")
    path = safe_path(root / REQUIREMENT_PATH)
    if not path.exists():
        return
    from .plugin_runtime import status
    status(path)
    requirement = read_json(path, max_bytes=16384)
    if "canonical-okf-v1" in requirement["required_capabilities"]:
        raise StoreError("Canonical context uses reviewed section put/apply; derive a separate local catalog adapter for clone operations")


def _canonical_origin(origin):
    value = _origin(origin)
    if value is None:
        raise StoreError("Repository origin is not a portable URL without credentials")
    if "://" not in value:
        host, path = value.split(":", 1)
        host = host.split("@", 1)[-1].lower()
    else:
        parts = urlsplit(value)
        host = parts.hostname.lower()
        default_port = {"ssh": 22, "https": 443, "http": 80, "git": 9418}[parts.scheme]
        if parts.port not in (None, default_port):
            host += ":" + str(parts.port)
        path = parts.path
    path = path.strip("/")
    if path.endswith(".git"):
        path = path[:-4]
    if not path or ".." in path.split("/"):
        raise StoreError("Repository origin path is not portable")
    if host == "github.com":
        path = path.lower()
    return host + "/" + path


def _identifier(identity):
    return "repo-" + hashlib.sha256(identity.encode()).hexdigest()


@contextmanager
def _locked(vault, *, create=False):
    root = _root(vault)
    _refuse_canonical_catalog(root)
    fd = _open_directory(root, create=create)
    try:
        _private(os.fstat(fd), directory=True)
        _refuse_canonical_catalog(root)
        if create:
            for name in ("registry", ".local"):
                try:
                    os.mkdir(name, 0o700, dir_fd=fd)
                except FileExistsError:
                    pass
        directory_fd = os.open("registry", os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW, dir_fd=fd)
        try:
            _private(os.fstat(directory_fd), directory=True)
            lock = os.open(".lock", os.O_RDWR | os.O_CREAT | os.O_NOFOLLOW | os.O_NONBLOCK,
                           0o600, dir_fd=directory_fd)
            try:
                _private(os.fstat(lock))
                fcntl.flock(lock, fcntl.LOCK_EX)
                yield root
            finally:
                os.close(lock)
        finally:
            os.close(directory_fd)
    finally:
        os.close(fd)


def _read_catalog(root):
    path = root / "registry/catalog.json"
    if not path.exists():
        return {"format": _FORMAT, "repositories": []}
    value = read_json(path, max_bytes=MAX_CATALOG_BYTES, private=True)
    if (not isinstance(value, dict) or set(value) != {"format", "repositories"}
            or value["format"] != _FORMAT or not isinstance(value["repositories"], list)
            or len(value["repositories"]) > MAX_REPOSITORIES):
        raise StoreError("Unsupported repository catalog")
    fields = {"id", "kind", "role", "origin", "name", "commit", "branch", "project_id",
              "dirty_count", "untracked_count"}
    seen = set()
    for item in value["repositories"]:
        if (not isinstance(item, dict) or set(item) != fields
                or not isinstance(item["id"], str) or not _REPO_ID.fullmatch(item["id"])
                or item["id"] in seen or item["role"] not in ROLES
                or item["kind"] != _kind(item["role"])
                or not isinstance(item["name"], str) or not 0 < len(item["name"]) <= 256
                or (item["origin"] is not None and _origin(item["origin"]) != item["origin"])
                or (item["commit"] is not None and
                    (not isinstance(item["commit"], str) or not _SHA.fullmatch(item["commit"])))
                or (item["branch"] is not None and
                    (not isinstance(item["branch"], str) or len(item["branch"]) > 1024))
                or any(type(item[name]) is not int or item[name] < 0
                       for name in ("dirty_count", "untracked_count"))):
            raise StoreError("Invalid repository catalog entry")
        if item["role"] == "project":
            _project_id(item["project_id"])
        elif item["project_id"] is not None:
            raise StoreError("Non-project repositories cannot be assigned to work projects")
        seen.add(item["id"])
    return value


def _read_bindings(root):
    path = root / ".local/repository-bindings.json"
    if not path.exists():
        return {"format": _BINDINGS, "bindings": []}
    value = read_json(path, max_bytes=MAX_CATALOG_BYTES, private=True)
    if (not isinstance(value, dict) or set(value) != {"format", "bindings"}
            or value["format"] != _BINDINGS or not isinstance(value["bindings"], list)
            or len(value["bindings"]) > MAX_REPOSITORIES * 8):
        raise StoreError("Invalid local repository bindings")
    for item in value["bindings"]:
        if (not isinstance(item, dict) or set(item) != {"id", "path"}
                or not isinstance(item["id"], str) or not _REPO_ID.fullmatch(item["id"])
                or not isinstance(item["path"], str) or len(item["path"]) > 4096
                or not Path(item["path"]).is_absolute() or ".." in Path(item["path"]).parts):
            raise StoreError("Invalid local repository binding")
    return value


def _kind(role):
    if role in {"project", "reference"}:
        return role
    return "tooling" if role == "implementation" else "persona"


def _project_id(value):
    if not isinstance(value, str) or not _PROJECT_ID.fullmatch(value):
        raise StoreError("Project ID must be a short lowercase identifier")
    return value


def _source(repository):
    source = safe_path(repository)
    top, _ = _git(source, "rev-parse", "--path-format=absolute", "--show-toplevel")
    source = safe_path(top.decode().strip())
    with _repository(source) as (working, fd):
        def git(*args, allowed=(0,)):
            return _git(working, *args, pass_fds=(fd,), allowed=allowed)

        raw_origin, code = git("config", "--get", "remote.origin.url", allowed=(0, 1))
        origin = None if code else raw_origin.decode().strip()
        canonical = None if origin is None else _canonical_origin(origin)
        head, code = git("rev-parse", "--verify", "HEAD", allowed=(0, 128))
        commit = None if code else head.decode().strip()
        if commit is not None and not _SHA.fullmatch(commit):
            raise StoreError("Unsupported Git object identifier")
        branch, code = git("symbolic-ref", "--short", "--quiet", "HEAD", allowed=(0, 1))
        branch = None if code else branch.decode().strip()
        if commit:
            dirty, _ = git("diff", "--no-ext-diff", "--name-only", "-z", "HEAD")
        else:
            dirty, _ = git("ls-files", "--cached", "-z")
        untracked, _ = git("ls-files", "--others", "--exclude-standard", "-z")
    return source, canonical, {"origin": origin, "name": source.name[:256], "commit": commit,
                               "branch": branch, "dirty_count": dirty.count(b"\0"),
                               "untracked_count": untracked.count(b"\0")}


def _private_text(path):
    with open_regular(path, private=True) as stream:
        data = stream.read(MAX_CATALOG_BYTES + 1)
    if len(data) > MAX_CATALOG_BYTES:
        raise StoreError("OKF registry document exceeds size limit")
    return data.decode()


def _concept(root, item):
    """Create once; editable OKF prose always remains user-owned afterwards."""
    is_project = item["kind"] == "project"
    is_reference = item["kind"] == "reference"
    folder = "projects" if is_project else "repositories" if is_reference else "persona"
    identity = item["project_id"] if is_project else item["id"]
    relative = f"{folder}/{identity}.md"
    path = root / ".okf" / relative
    created = False
    if not path.exists():
        concept_type = "Project" if is_project else "Repository" if is_reference else "PersonaComponent"
        description = ("Registered work project; consult the catalog for its repositories."
                       if is_project else "External repository reference; no setup or project membership is implied."
                       if is_reference else "Registered persona or tool configuration repository.")
        text = ("---\ntype: " + concept_type + "\ntitle: " + json.dumps(item["name"]) +
                "\ndescription: " + json.dumps(description) + "\nstatus: draft\n"
                "sources:\n  - id: repository-catalog\n    resource: registry/catalog.json\n"
                "    title: Private repository catalog\n---\n\n# " + concept_type +
                "\n\nRepository inventory is maintained in the "
                "[catalog](../../registry/catalog.json).[^repository-catalog]\n\n"
                "Add goals and continuation notes here. Existing prose is preserved on registration.\n\n"
                "[^repository-catalog]: [Repository catalog](../../registry/catalog.json)\n")
        write_private(path, text.encode())
        created = True
    else:
        _private_text(path)
    index = root / ".okf/index.md"
    existing = _private_text(index) if index.exists() else '---\nokf_version: "0.2"\n---\n# Private context\n'
    target = f"]({relative})"
    if target not in existing:
        # IDs avoid injecting names or origin text into Markdown links.
        updated = existing.rstrip() + f"\n\n- [{identity}]({relative})\n"
        write_private(index, updated.encode(), replace=index.exists())
    return created


def register_repository(repository, vault, role="project", project_id=None):
    """Register one repository without copying its contents or changing it.

    A default project registration preserves a previously selected non-project role,
    including when the checkout moves. A repository with a credentialed or local
    origin is rejected instead of putting authentication data into the catalog.
    """
    if role not in ROLES:
        raise StoreError("Unknown repository role")
    _refuse_canonical_catalog(safe_path(vault))
    if project_id is not None:
        _project_id(project_id)
        if role != "project":
            raise StoreError("Only work repositories can be assigned to projects")
    source, canonical, metadata = _source(repository)
    with _locked(vault, create=True) as root:
        catalog, bindings = _read_catalog(root), _read_bindings(root)
        by_id = {item["id"]: item for item in catalog["repositories"]}
        local = next((item for item in bindings["bindings"] if item["path"] == str(source)), None)
        identifier = _identifier("remote:" + canonical if canonical else "local:" + str(source))
        matches = [item["id"] for item in by_id.values() if canonical is not None
                   and item["origin"] is not None and _canonical_origin(item["origin"]) == canonical]
        if len(matches) > 1:
            raise StoreError("Multiple catalog identities refer to this origin; resolve them explicitly")
        if matches:
            identifier = matches[0]
        if local is not None and local["id"] in by_id:
            prior = by_id[local["id"]]
            if prior["origin"] is not None and canonical is not None:
                if _canonical_origin(prior["origin"]) != canonical:
                    raise StoreError("Repository origin changed; resolve the existing registration explicitly")
            identifier = local["id"]
        previous = by_id.get(identifier)
        if previous:
            if role == "project" and previous["role"] != "project":
                if project_id is not None:
                    raise StoreError("Known non-project repository cannot be assigned to a work project")
                role = previous["role"]
            elif previous["role"] != role:
                raise StoreError("Repository role conflicts with its existing registration")
            if project_id is None:
                project_id = previous["project_id"]
            elif project_id != previous["project_id"]:
                raise StoreError("Repository is already assigned to another project")
        if role == "project" and project_id is None:
            project_id = "project-" + identifier[5:25]
        entry = {"id": identifier, "role": role, "kind": _kind(role),
                 "project_id": project_id, **metadata}
        if previous and previous["origin"] and metadata["origin"] is None:
            entry["origin"] = previous["origin"]
        if previous:
            entry["name"] = previous["name"]
        by_id[identifier] = entry
        if len(by_id) > MAX_REPOSITORIES:
            raise StoreError("Repository catalog exceeds the migration limit")
        changed = previous != entry
        catalog["repositories"] = sorted(by_id.values(), key=lambda item: item["id"])
        if changed or not (root / "registry/catalog.json").exists():
            write_private(root / "registry/catalog.json", catalog,
                          replace=(root / "registry/catalog.json").exists())
        binding = {"id": identifier, "path": str(source)}
        if binding not in bindings["bindings"]:
            bindings["bindings"] = [item for item in bindings["bindings"] if item["path"] != str(source)]
            bindings["bindings"].append(binding)
            write_private(root / ".local/repository-bindings.json", bindings,
                          replace=(root / ".local/repository-bindings.json").exists())
        concept_created = _concept(root, entry)
        return {"repository_id": identifier, "role": role, "kind": entry["kind"],
                "project_id": project_id, "registered": True, "created": previous is None,
                "updated": changed, "concept_created": concept_created,
                "repositories": len(by_id), "network_used": False}


def list_repositories(vault):
    """Explicit caller-requested metadata listing, without machine path bindings."""
    with _locked(vault) as root:
        return _read_catalog(root)


def prepare_clone(vault, repository_id, destination):
    """Return a validated clone plan; no network connection or file mutation."""
    if not isinstance(repository_id, str) or not _REPO_ID.fullmatch(repository_id):
        raise StoreError("Invalid repository ID")
    target = backup._checked_path(destination, [vault])
    if target.exists():
        raise StoreError("Repository restoration requires a new destination")
    with _locked(vault) as root:
        entry = next((item for item in _read_catalog(root)["repositories"]
                      if item["id"] == repository_id), None)
    if entry is None or entry["origin"] is None:
        raise StoreError("Repository is unknown or has no portable origin")
    _canonical_origin(entry["origin"])
    return {"repository_id": repository_id, "origin": entry["origin"],
            "destination": str(target), "commit": entry["commit"], "branch": entry["branch"],
            "role": entry["role"], "kind": entry["kind"], "action": "clone-plan",
            "executed": False, "network_used": False}


def clone_repository(vault, repository_id, destination, auth_helper=None):
    """Explicitly clone a catalogued HTTPS/SSH origin into a NEW private root.

    SSH agent authentication or explicitly selected GitHub CLI authentication
    must already be available on this machine. A failed
    clone leaves no destination. No scripts, hooks, filters or submodules run.
    The recorded commit is restored; missing/unpublished commits fail visibly.
    """
    if auth_helper not in (None, "github"):
        raise StoreError("Unsupported repository authentication helper")
    plan = prepare_clone(vault, repository_id, destination)
    origin = plan["origin"]
    if "://" in origin and urlsplit(origin).scheme not in {"https", "ssh"}:
        raise StoreError("Repository clone requires an HTTPS or SSH origin")
    target = safe_path(destination)
    with backup._new_tree(target) as fd:
        temporary = f"/proc/self/fd/{fd}"
        _git(temporary, "clone", "--quiet", "--no-checkout", "--no-local", "--", origin,
             temporary, pass_fds=(fd,), allow_network=True, auth_helper=auth_helper)
        # Only this explicitly requested clone can use a network transport.
        def git(*args):
            return _git(temporary, *args, pass_fds=(fd,))

        if plan["commit"] is not None:
            git("cat-file", "-e", plan["commit"] + "^{commit}")
            if plan["branch"] is None:
                git("checkout", "--quiet", "--detach", plan["commit"])
            else:
                git("check-ref-format", "--branch", plan["branch"])
                git("checkout", "--quiet", "-B", plan["branch"], plan["commit"])
        git("remote", "set-url", "origin", origin)
    return {"repository_id": repository_id, "destination": str(target),
            "commit": plan["commit"], "branch": plan["branch"],
            "role": plan["role"], "kind": plan["kind"], "cloned": True,
            "activated": False, "network_used": True, "auth_helper": auth_helper}


def add_commands(commands):
    catalog = commands.add_parser("catalog", help="Track project and persona repositories")
    actions = catalog.add_subparsers(dest="catalog_action", required=True)
    register = actions.add_parser("register", help="Record one local Git checkout")
    register.add_argument("--repository", required=True)
    register.add_argument("--vault", required=True)
    register.add_argument("--role", choices=ROLES, default="project")
    register.add_argument("--project-id")
    listing = actions.add_parser("list", help="List portable repository metadata")
    listing.add_argument("--vault", required=True)
    plan = actions.add_parser("clone-plan", help="Prepare a restore plan without accessing the network")
    plan.add_argument("--vault", required=True)
    plan.add_argument("--repository-id", required=True)
    plan.add_argument("--destination", required=True)
    clone = actions.add_parser("clone", help="Explicitly clone a catalogued HTTPS/SSH repository")
    clone.add_argument("--vault", required=True)
    clone.add_argument("--repository-id", required=True)
    clone.add_argument("--destination", required=True)
    clone.add_argument("--auth-helper", choices=("github",),
                       help="Use an already authenticated GitHub CLI for private HTTPS origins")


def run(args):
    if args.catalog_action == "register":
        return register_repository(args.repository, args.vault, args.role, args.project_id)
    if args.catalog_action == "list":
        return list_repositories(args.vault)
    if args.catalog_action == "clone-plan":
        return prepare_clone(args.vault, args.repository_id, args.destination)
    if args.catalog_action == "clone":
        return clone_repository(args.vault, args.repository_id, args.destination, args.auth_helper)
    raise StoreError("Unknown repository catalog action")
