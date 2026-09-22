"""Plan conversation nesting from explicit ordinary source metadata only.

This projection does not classify a session as a confirmed review, read files,
move source evidence, or infer relationships from titles or message bodies.
Callers must pass only ordinary, identity-verified conversation sources, retain
the returned evidence, and separately reconcile any existing registered paths.
"""

from collections import Counter
from collections.abc import Mapping
import hashlib
import posixpath
import re
import unicodedata

from .context_links import validate_readable_name
from .conversation_classification import provider_role_hints


MAX_CONVERSATIONS = 20000
MAX_SOURCES = 20000
MAX_DEPTH = 32
MAX_PATH_BYTES = 4096
_HASH = re.compile(r"[0-9a-f]{64}\Z")
_CATEGORIES = frozenset({"reviews", "sub-agents"})
_RANDOM_NAME = re.compile(r"(?:^|-)[0-9a-f]{16,64}(?:-|$)|"
                          r"[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}")


def _identity(value):
    if not isinstance(value, str) or not _HASH.fullmatch(value):
        raise ValueError("Conversation layout identity must be a SHA-256 hex string")
    return value


def _text(value, limit=4096):
    return (isinstance(value, str) and bool(value.strip()) and len(value) <= limit
            and not any(unicodedata.category(char).startswith("C") for char in value))


def _source_path(value):
    if (not _text(value) or len(value.encode()) > MAX_PATH_BYTES or value.startswith("/")
            or "\\" in value or any(part in {"", ".", "..", ".git"} for part in value.split("/"))):
        raise ValueError("Unsafe conversation layout evidence path")
    return value


def _readable(value):
    validate_readable_name(value)
    if value in {"index", "log"} or _RANDOM_NAME.search(value):
        raise ValueError("Conversation layout requires readable, non-reserved names")
    return value


def _canonical_path(value, leaf):
    _source_path(value)
    parts = value.split("/")
    if (len(parts) < 3 or len(parts) % 2 != 1 or parts[0] != "conversations"
            or not parts[-1].endswith(".md") or parts[-2] != leaf):
        raise ValueError("Invalid conversation layout canonical path")
    if (len(parts) - 3) // 2 > MAX_DEPTH:
        raise ValueError("Conversation layout nesting exceeds its depth bound")
    for index, part in enumerate(parts[1:-1], start=1):
        if index % 2:
            _readable(part)
        elif part not in _CATEGORIES:
            raise ValueError("Invalid conversation layout folder category")
    _readable(parts[-1][:-3])
    return value


def _role_evidence(path, metadata):
    """Use the classifier's field/value allowlist and precise JSON pointers."""
    result = []
    for hint in provider_role_hints(metadata):
        result.append({"path": path, "pointer": "/metadata/" + hint["field"].replace(".", "/")})
    retained = metadata.get("provider_role_hints", [])
    if isinstance(retained, list):
        # The importer retains at most the five observed provider role fields.
        for ordinal, hint in enumerate(retained[:5]):
            if (not isinstance(hint, Mapping) or set(hint) != {"field", "value"}
                    or not isinstance(hint["field"], str)):
                continue
            # Reconstruct one literal field for validation by the shared
            # allowlist; arbitrary retained strings cannot become evidence.
            parts = hint["field"].split(".")
            if len(parts) > 3:
                continue
            envelope = value = {}
            for part in parts[:-1]:
                value[part] = {}
                value = value[part]
            value[parts[-1]] = hint["value"]
            if dict(hint) in provider_role_hints(envelope):
                result.append({"path": path, "pointer": f"/metadata/provider_role_hints/{ordinal}"})
    return result


def _previous(value):
    if value is None:
        return {}
    if not isinstance(value, Mapping) or len(value) > MAX_CONVERSATIONS:
        raise ValueError("Invalid previous conversation placements")
    for identity, row in value.items():
        _identity(identity)
        if (not isinstance(row, Mapping) or set(row) != {"category", "parent", "evidence"}
                or not isinstance(row["category"], str) or row["category"] not in _CATEGORIES
                or not isinstance(row["evidence"], list)
                or not row["evidence"] or len(row["evidence"]) > MAX_SOURCES * 11):
            raise ValueError("Invalid previous conversation placement")
        _identity(row["parent"])
        for item in row["evidence"]:
            if (not isinstance(item, Mapping) or set(item) != {"path", "pointer"}
                    or not _text(item["pointer"]) or not item["pointer"].startswith("/metadata/")):
                raise ValueError("Invalid previous conversation placement evidence")
            _source_path(item["path"])
    return value


def plan_layout(groups, conversations, previous=None):
    """Return all canonical paths, evidence-backed child placements and counts.

    ``groups`` maps hashed conversation identities to ``documents`` lists of
    ``(ordinary source path, document)`` pairs. ``conversations`` maps identities
    to registered ``folder`` leaf names and canonical ``path`` values. Each
    placed child needs a provider review hint or nonempty ``agent_path`` plus a
    single consistent, explicit ``parent_thread_id`` across all its documents.
    A review hint takes precedence over an agent path. Neither message markers,
    titles, agent-path ancestry nor ``forked_from_id`` establish a placement.

    Missing, ambiguous or unavailable ordinary parents leave a root conversation
    and increment a count, without exposing unavailable parent IDs. ``previous``
    is the earlier *placements mapping*. A changed or removed placement for a
    currently present child requires explicit reconciliation. Evidence can grow
    without changing its parent/category. Missing earlier children remain the
    caller's responsibility to reserve across partial inventories.
    """
    if (not isinstance(groups, Mapping) or not isinstance(conversations, Mapping)
            or len(groups) > MAX_CONVERSATIONS or len(conversations) > MAX_CONVERSATIONS):
        raise ValueError("Conversation layout inventory exceeds its bound")
    old = _previous(previous)
    for identity in set(groups) | set(conversations):
        _identity(identity)
    leaves, basenames, owners = {}, {}, {}
    for identity, row in sorted(conversations.items()):
        _identity(identity)
        if not isinstance(row, Mapping):
            raise ValueError("Invalid conversation layout record")
        leaf = _readable(row.get("folder"))
        _canonical_path(row.get("path"), leaf)
        if leaf in owners and owners[leaf] != identity:
            raise ValueError("Conversation layout folder names must remain globally unique")
        owners[leaf], leaves[identity] = identity, leaf
        basenames[identity] = posixpath.basename(row["path"])

    placements, omissions = {}, Counter()
    source_count, seen = 0, set()
    for identity in sorted(conversations):
        group = groups.get(identity, {})
        if not isinstance(group, Mapping) or not isinstance(group.get("documents", []), list):
            raise ValueError("Invalid conversation layout source group")
        documents = group.get("documents", [])
        source_count += len(documents)
        if source_count > MAX_SOURCES:
            raise ValueError("Conversation layout sources exceed their bound")
        parents, parent_evidence, reviews, agents = set(), [], [], []
        for pair in documents:
            if not isinstance(pair, (tuple, list)) or len(pair) != 2:
                raise ValueError("Invalid conversation layout source entry")
            path, document = pair
            _source_path(path)
            if path in seen:
                raise ValueError("Duplicate conversation layout source path")
            seen.add(path)
            if not isinstance(document, Mapping) or not isinstance(document.get("metadata"), Mapping):
                raise ValueError("Invalid conversation layout source document")
            metadata = document["metadata"]
            source_id = metadata.get("id")
            if not _text(source_id) or hashlib.sha256(source_id.encode()).hexdigest() != identity:
                raise ValueError("Conversation layout source identity disagrees with its group")
            parent = metadata.get("parent_thread_id")
            if parent is not None and parent != "":
                if not _text(parent):
                    raise ValueError("Invalid explicit conversation layout parent identity")
                parents.add(hashlib.sha256(parent.encode()).hexdigest())
                parent_evidence.append({"path": path, "pointer": "/metadata/parent_thread_id"})
            reviews.extend(_role_evidence(path, metadata))
            if _text(metadata.get("agent_path")):
                agents.append({"path": path, "pointer": "/metadata/agent_path"})
        category = "reviews" if reviews else "sub-agents" if agents else None
        if category is None:
            continue
        if not parents:
            omissions["missing-parent"] += 1
            continue
        if len(parents) != 1:
            omissions["ambiguous-parent"] += 1
            continue
        parent = next(iter(parents))
        if parent not in conversations:
            omissions["missing-ordinary-parent"] += 1
            continue
        evidence = parent_evidence + (reviews if category == "reviews" else agents)
        placements[identity] = {"category": category, "parent": parent, "evidence": [
            {"path": path, "pointer": pointer}
            for path, pointer in sorted({(item["path"], item["pointer"]) for item in evidence})]}

    for identity, row in old.items():
        current = placements.get(identity)
        if identity in conversations and (current is None or any(
                row[field] != current[field] for field in ("parent", "category"))):
            raise ValueError("Previous conversation placement changed; reconcile it first")

    paths, depths = {}, {}
    for identity in sorted(conversations):
        chain, active, current = [], set(), identity
        while current not in paths:
            if current in active:
                raise ValueError("Conversation layout parent cycle requires reconciliation")
            active.add(current)
            chain.append(current)
            if len(chain) > MAX_DEPTH + 1:
                raise ValueError("Conversation layout nesting exceeds its depth bound")
            placement = placements.get(current)
            if placement is None:
                break
            current = placement["parent"]
        for child in reversed(chain):
            placement = placements.get(child)
            if placement is None:
                path = f"conversations/{leaves[child]}/{basenames[child]}"
                depth = 0
            else:
                parent = placement["parent"]
                depth = depths[parent] + 1
                if depth > MAX_DEPTH:
                    raise ValueError("Conversation layout nesting exceeds its depth bound")
                path = (posixpath.dirname(paths[parent]) + "/" + placement["category"]
                        + "/" + leaves[child] + "/" + basenames[child])
            paths[child] = _canonical_path(path, leaves[child])
            depths[child] = depth
    return {"paths": dict(sorted(paths.items())), "placements": placements,
            "omissions": dict(sorted(omissions.items()))}
