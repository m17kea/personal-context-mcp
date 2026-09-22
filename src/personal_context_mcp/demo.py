"""A narrow synthetic input contract and create-only OKF v0.2 producer.

This does not parse arbitrary YAML or validate general OKF bundles. Generation
time comes from the fixture. Existing documents are never reconciled or replaced.
POSIX directory descriptors prevent following output-directory symlinks.
"""

from contextlib import contextmanager
from dataclasses import dataclass
from datetime import date, datetime
import hashlib
import json
import os
from pathlib import Path
import re
import stat
from urllib.parse import urlsplit

from . import __version__


DEMO = {
    "fixture_type": "synthetic-email-candidates/v1",
    "generated_at": "2026-09-10T12:00:00Z",
    "actions": [{
        "provider": "gmail", "account": "synthetic-account-one",
        "message_id": "message-001", "action_id": "action-001",
        "title": "Review the fictional project agenda",
        "source_resource": "https://example.invalid/mail/message-001",
        "pc_task_status": "proposed", "due_date": "2026-09-14",
    }],
}


def _text(value):
    if (not isinstance(value, str) or not value.strip() or len(value) > 2048
            or any(ord(c) < 32 or ord(c) == 127 or 0xD800 <= ord(c) <= 0xDFFF
                   for c in value)):
        raise ValueError("Fields must contain nonempty single-line strings")
    return value


def _digest(*parts):
    return hashlib.sha256(json.dumps(parts, ensure_ascii=True).encode()).hexdigest()


def _markdown(value):
    return re.sub(r"([\\`*_{}\[\]<>()#!|])", r"\\\1", value)


@dataclass(frozen=True)
class ActionCandidate:
    """Provider-neutral proposal; an adapter must supply stable identifiers."""

    provider: str
    account: str
    message_id: str
    action_id: str
    title: str
    source_resource: str
    pc_task_status: str
    due_date: str | None = None

    @property
    def identifier(self):
        return _digest(self.provider, self.account, self.message_id, self.action_id)

    @classmethod
    def parse(cls, raw):
        required = set(cls.__dataclass_fields__) - {"due_date"}
        if (not isinstance(raw, dict) or not required <= raw.keys()
                or raw.keys() - required - {"due_date"}):
            raise ValueError("Invalid candidate fields")
        for key, value in raw.items():
            if key != "due_date" or value is not None:
                _text(value)
        candidate = cls(**raw)
        if not re.fullmatch(r"[a-z][a-z0-9-]{0,63}", candidate.provider):
            raise ValueError("Invalid provider identifier")
        if not candidate.account.startswith("synthetic-"):
            raise ValueError("Demo requires a synthetic account identifier")
        if candidate.pc_task_status != "proposed":
            raise ValueError("Demo accepts only proposed tasks")
        uri = urlsplit(candidate.source_resource)
        if (uri.scheme != "https" or uri.netloc != "example.invalid"
                or uri.fragment or uri.query or "\\" in candidate.source_resource):
            raise ValueError("Demo sources must be HTTPS URLs on example.invalid")
        if candidate.due_date is not None:
            if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", candidate.due_date):
                raise ValueError("Due dates must use YYYY-MM-DD")
            date.fromisoformat(candidate.due_date)
        return candidate


def parse_fixture(raw):
    if (not isinstance(raw, dict)
            or set(raw) != {"fixture_type", "generated_at", "actions"}
            or raw["fixture_type"] != "synthetic-email-candidates/v1"):
        raise ValueError("Expected a synthetic-email-candidates/v1 fixture")
    at = _text(raw["generated_at"])
    if not re.fullmatch(r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z", at):
        raise ValueError("Generation time must use YYYY-MM-DDTHH:MM:SSZ")
    datetime.strptime(at, "%Y-%m-%dT%H:%M:%SZ")
    if not isinstance(raw["actions"], list) or not 1 <= len(raw["actions"]) <= 100:
        raise ValueError("Demo requires between 1 and 100 action candidates")
    actions = sorted((ActionCandidate.parse(x) for x in raw["actions"]),
                     key=lambda x: x.identifier)
    if len({x.identifier for x in actions}) != len(actions):
        raise ValueError("Duplicate action identity")
    return at, actions


def _unique_object(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("Duplicate JSON field")
        result[key] = value
    return result


def read_fixture(path):
    with Path(path).open("rb") as stream:
        contents = stream.read(1_048_577)
    if len(contents) > 1_048_576:
        raise ValueError("Demo input exceeds 1 MiB")
    return json.loads(contents, object_pairs_hook=_unique_object)


def render_action(action, at):
    # JSON string quoting is a subset of YAML 1.2 string syntax.
    quote = lambda value: json.dumps(value, ensure_ascii=True)
    source_id = "email-" + _digest(action.provider, action.account, action.message_id)
    lines = ["---", "type: Task", f"title: {quote(action.title)}",
             "status: draft", "pc_task_status: proposed", "pc_synthetic: true",
             "generated:", f"  by: personal-context-mcp/{__version__}",
             f"  at: {quote(at)}", "sources:", f"  - id: {source_id}",
             f"    resource: {quote(action.source_resource)}"]
    if action.due_date is not None:
        lines.append(f"pc_due_date: {quote(action.due_date)}")
    lines += ["---", "", f"# {_markdown(action.title)}", "",
              f"Pre-extracted action proposal from a synthetic email.[^{source_id}]", "",
              "Requires review. This fixture does not establish a real obligation.", "",
              f"[^{source_id}]: Synthetic email fixture.", ""]
    return "\n".join(lines)


@contextmanager
def _directory(path):
    path = Path(path)
    if ".." in path.parts:
        raise ValueError("Output path must not contain '..'")
    path = path.absolute()
    if path == Path(path.anchor):
        raise ValueError("Output must be a dedicated directory, not a filesystem root")
    flags = os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW
    fd = os.open(path.anchor, flags)
    try:
        for part in path.parts[1:]:
            try:
                os.mkdir(part, 0o700, dir_fd=fd)
            except FileExistsError:
                pass
            next_fd = os.open(part, flags, dir_fd=fd)
            os.close(fd)
            fd = next_fd
        yield fd
    finally:
        os.close(fd)


def _write_new(fd, name, contents):
    flags = os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW
    try:
        target = os.open(name, flags, 0o600, dir_fd=fd)
    except FileExistsError:
        if not stat.S_ISREG(os.stat(name, dir_fd=fd, follow_symlinks=False).st_mode):
            raise ValueError("Output entry exists but is not a regular file")
        return "preserved"
    with os.fdopen(target, "w", encoding="utf-8", newline="\n") as stream:
        stream.write(contents)
    return "created"


def write_demo(raw, output):
    """Create documents; preserve all existing regular files, including edits."""
    at, actions = parse_fixture(raw)  # Validate the entire fixture before writing.
    index = ("---\nokf_version: '0.2'\n---\n\n# Synthetic personal context demo\n\n"
             "* [Tasks](tasks/) - Unreviewed proposals from synthetic email fixtures.\n")
    counts = {"created": 0, "preserved": 0}
    with _directory(output) as root_fd:
        try:
            os.mkdir("tasks", 0o700, dir_fd=root_fd)
        except FileExistsError:
            pass
        tasks_fd = os.open("tasks", os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW,
                           dir_fd=root_fd)
        try:
            counts[_write_new(root_fd, "index.md", index)] += 1
            for action in actions:
                counts[_write_new(tasks_fd, action.identifier + ".md",
                                  render_action(action, at))] += 1
        finally:
            os.close(tasks_fd)
    return counts
