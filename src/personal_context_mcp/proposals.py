"""Reviewable, create-only requirement proposals (PC-011).

This module does not extract requirements or prove that prose is sanitized.
Candidates and their source references belong in private storage. A human must
review the exact rendered public text before supplying its content hash to the
publication operation. Publication does not change the authoritative spec.
"""

from contextlib import contextmanager
import difflib
import hashlib
import hmac
import os
from pathlib import Path
import re
import secrets
import stat


FORMAT = "requirement-proposal/v1"
_HASH = re.compile(r"[a-f0-9]{64}\Z")
_PROPOSAL_ID = re.compile(r"[a-z0-9][a-z0-9-]{0,63}\Z")
_REQUIREMENT_ID = re.compile(r"PC-[0-9]{3,6}\Z")


def _text(value, limit=4096):
    if (not isinstance(value, str) or not value.strip() or len(value) > limit
            or any(ord(c) < 32 or ord(c) == 127 or 0xD800 <= ord(c) <= 0xDFFF
                   for c in value)):
        raise ValueError("Proposal fields must be bounded, nonempty single-line strings")
    return value


def _hash(value):
    if not isinstance(value, str) or not _HASH.fullmatch(value):
        raise ValueError("Expected a lowercase SHA-256 digest")
    return value


def validate_candidate(candidate):
    """Validate a strict structured candidate and return an independent copy.

    The schema separates public requirement prose from private source IDs. It
    validates structure only: personal information can still occur in any prose
    field or the proposal ID and must be removed during human review.
    """
    if (not isinstance(candidate, dict)
            or set(candidate) != {"format", "id", "base_spec_sha256", "requirements"}
            or candidate["format"] != FORMAT):
        raise ValueError("Expected a requirement-proposal/v1 candidate")
    identifier = _text(candidate["id"], 64)
    if not _PROPOSAL_ID.fullmatch(identifier):
        raise ValueError("Proposal ID must contain only lowercase letters, digits and hyphens")
    base = _hash(candidate["base_spec_sha256"])
    rows = candidate["requirements"]
    if not isinstance(rows, list) or not 1 <= len(rows) <= 100:
        raise ValueError("Expected between 1 and 100 requirement proposals")
    requirements = []
    seen = set()
    for row in rows:
        if (not isinstance(row, dict)
                or set(row) != {"id", "title", "requirement", "acceptance", "source_event_ids"}):
            raise ValueError("Invalid requirement proposal fields")
        requirement_id = _text(row["id"], 9)
        if not _REQUIREMENT_ID.fullmatch(requirement_id) or requirement_id in seen:
            raise ValueError("Requirement IDs must be unique PC identifiers")
        seen.add(requirement_id)
        acceptance = row["acceptance"]
        if not isinstance(acceptance, list) or not 1 <= len(acceptance) <= 50:
            raise ValueError("Expected between 1 and 50 acceptance criteria")
        sources = row["source_event_ids"]
        if not isinstance(sources, list) or not 1 <= len(sources) <= 100:
            raise ValueError("Each requirement needs private source event references")
        sources = [_text(value, 512) for value in sources]
        if len(set(sources)) != len(sources):
            raise ValueError("Duplicate private source event reference")
        requirements.append({
            "id": requirement_id,
            "title": _text(row["title"], 240),
            "requirement": _text(row["requirement"]),
            "acceptance": [_text(value) for value in acceptance],
            "source_event_ids": sources,
        })
    return {"format": FORMAT, "id": identifier, "base_spec_sha256": base,
            "requirements": requirements}


def _markdown(value):
    return re.sub(r"([\\`*_{}\[\]<>()#!|])", r"\\\1", value)


def render_public_proposal(candidate):
    """Render only allowlisted public fields; this is not semantic redaction."""
    candidate = validate_candidate(candidate)
    lines = [f"# Requirement proposal: {candidate['id']}", "",
             "Status: draft. Review of this proposal does not accept or implement its requirements.",
             "", f"Specification baseline (SHA-256): `{candidate['base_spec_sha256']}`.", "",
             "Source references remain in the private proposal record.", ""]
    for requirement in candidate["requirements"]:
        lines.extend([
            f"## {requirement['id']}: {_markdown(requirement['title'])}", "",
            _markdown(requirement["requirement"]), "", "Acceptance criteria:", "",
            *[f"- {_markdown(value)}" for value in requirement["acceptance"]], "",
        ])
    return "\n".join(lines)


def content_sha256(candidate):
    """Hash exactly the UTF-8 public Markdown bytes shown for review."""
    return hashlib.sha256(render_public_proposal(candidate).encode("utf-8")).hexdigest()


def preview_proposal(candidate, existing=None):
    """Return a unified diff without filesystem writes or accepting requirements.

    ``existing`` optionally compares existing proposal text. Publication always
    creates a new file and will refuse to overwrite that existing proposal.
    """
    candidate = validate_candidate(candidate)
    if existing is not None and not isinstance(existing, str):
        raise ValueError("Existing proposal must be text or None")
    name = f"docs/proposals/{candidate['id']}.md"
    return "".join(difflib.unified_diff(
        (existing or "").splitlines(keepends=True),
        render_public_proposal(candidate).splitlines(keepends=True),
        fromfile=f"a/{name}" if existing is not None else "/dev/null",
        tofile=f"b/{name}",
    ))


@contextmanager
def _existing_directory(path):
    """Open every directory component without following symlinks (POSIX)."""
    path = Path(path)
    if ".." in path.parts:
        raise ValueError("Public root must not contain '..'")
    path = path.absolute()
    if path == Path(path.anchor):
        raise ValueError("Public root must be a dedicated directory")
    flags = os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW
    fd = os.open(path.anchor, flags)
    try:
        for part in path.parts[1:]:
            next_fd = os.open(part, flags, dir_fd=fd)
            os.close(fd)
            fd = next_fd
        yield path, fd
    finally:
        os.close(fd)


def _specification_hash(docs_fd):
    flags = os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK
    fd = os.open("specification.md", flags, dir_fd=docs_fd)
    with os.fdopen(fd, "rb") as stream:
        before = os.fstat(stream.fileno())
        if not stat.S_ISREG(before.st_mode):
            raise ValueError("Specification must be a regular file")
        data = stream.read(2_097_153)
        after = os.fstat(stream.fileno())
        if len(data) > 2_097_152:
            raise ValueError("Specification exceeds 2 MiB")
        if (before.st_size, before.st_mtime_ns, before.st_ctime_ns) != (
                after.st_size, after.st_mtime_ns, after.st_ctime_ns):
            raise ValueError("Specification changed during baseline verification")
    return hashlib.sha256(data).hexdigest()


def publish_reviewed(candidate, public_root, expected_base_sha256,
                     approved_content_sha256):
    """Create a public draft only for an exact reviewed content hash and baseline.

    The caller must explicitly obtain review of the public Markdown and require
    an affirmative publication gate. Possession of a hash is not proof of human
    review. Private source linkage is neither rendered nor written here.

    Files are installed atomically and never overwritten. No authoritative
    specification update, Git commit, remote push or requirement acceptance is
    performed. Hash checks detect a changed baseline; subsequent edits to the
    specification still require normal Git review of this draft.
    """
    candidate = validate_candidate(candidate)
    expected = _hash(expected_base_sha256)
    approved = _hash(approved_content_sha256)
    content = render_public_proposal(candidate).encode("utf-8")
    if not hmac.compare_digest(hashlib.sha256(content).hexdigest(), approved):
        raise ValueError("Public proposal content differs from the reviewed hash")
    if not hmac.compare_digest(candidate["base_spec_sha256"], expected):
        raise ValueError("Candidate baseline differs from the expected specification hash")
    flags = os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW
    with _existing_directory(public_root) as (path, root_fd):
        docs_fd = os.open("docs", flags, dir_fd=root_fd)
        try:
            if not hmac.compare_digest(_specification_hash(docs_fd), expected):
                raise ValueError("Specification baseline is stale; review a new candidate")
            try:
                os.mkdir("proposals", 0o755, dir_fd=docs_fd)
            except FileExistsError:
                pass
            proposals_fd = os.open("proposals", flags, dir_fd=docs_fd)
            try:
                name = candidate["id"] + ".md"
                temporary = ".proposal-" + secrets.token_hex(16) + ".tmp"
                target_fd = os.open(temporary, os.O_WRONLY | os.O_CREAT | os.O_EXCL
                                    | os.O_NOFOLLOW, 0o600, dir_fd=proposals_fd)
                try:
                    with os.fdopen(target_fd, "wb") as stream:
                        stream.write(content)
                        stream.flush()
                        os.fsync(stream.fileno())
                        os.fchmod(stream.fileno(), 0o644)
                    if not hmac.compare_digest(_specification_hash(docs_fd), expected):
                        raise ValueError("Specification baseline changed during publication")
                    # link() is atomic and fails for all existing destinations,
                    # including regular files, symlinks and dangling symlinks.
                    os.link(temporary, name, src_dir_fd=proposals_fd,
                            dst_dir_fd=proposals_fd, follow_symlinks=False)
                finally:
                    os.unlink(temporary, dir_fd=proposals_fd)
                os.fsync(proposals_fd)
            finally:
                os.close(proposals_fd)
        finally:
            os.close(docs_fd)
    return path / "docs" / "proposals" / name
