"""Reconcile visible conversation observations without losing source evidence.

This module consumes already selected source documents. It does not discover
sessions, access a filesystem, or treat captured text as agent instructions.
Stable message identities and source order provide evidence; timestamps alone
never establish that two observations are the same message.
"""

from bisect import bisect_left, bisect_right
from collections import defaultdict
from datetime import datetime, timezone
from decimal import Decimal, InvalidOperation
import heapq
import html
import json
import math
import posixpath
import re
from urllib.parse import quote

from .conversation_classification import classify_record


FORMAT = "personal-context-conversation-transcript/v1"
SOURCE_SCHEMA = "personal-context-visible-conversation/v1"
MAX_OBSERVATIONS = 100000
MAX_SOURCES = 10000
MAX_TEXT_BYTES = 8 * 1024 * 1024
MAX_TOTAL_TEXT_BYTES = 256 * 1024 * 1024
_PROVENANCE_FIELDS = ("id", "ordinal", "timestamp", "timestamp_ms", "source_table", "source_record")
_WEAK_TIME_DISTANCE_US = 3000
_MAX_AMBIGUITY_EXAMPLES = 100
_MAX_AMBIGUITY_CHOICES = 20


def _safe_string(value, maximum=4096):
    return (isinstance(value, str) and 0 < len(value) <= maximum
            and not any(ord(character) < 32 for character in value))


def _path(value):
    if (not _safe_string(value) or value.startswith("/") or "\\" in value
            or any(part in ("", ".", "..", ".git") for part in value.split("/"))):
        raise ValueError("Unsafe conversation source path")
    return value


def _stable_id(value):
    return _safe_string(value, 256) and not value.startswith("ordinal:")


def _microseconds(message):
    """Return a comparison time, retaining the original fields in provenance."""
    parsed = []
    value = message.get("timestamp_ms")
    if isinstance(value, (int, float)) and not isinstance(value, bool):
        if isinstance(value, int) or math.isfinite(value):
            try:
                parsed.append(int(Decimal(str(value)) * 1000))
            except (InvalidOperation, ValueError, OverflowError):
                pass
    value = message.get("timestamp")
    if isinstance(value, str):
        try:
            moment = datetime.fromisoformat(value.replace("Z", "+00:00"))
            if moment.tzinfo is not None:
                offset = moment.astimezone(timezone.utc) - datetime(1970, 1, 1, tzinfo=timezone.utc)
                parsed.append((offset.days * 86400 + offset.seconds) * 1000000 + offset.microseconds)
        except (ValueError, OverflowError):
            pass
    if not parsed or max(parsed) - min(parsed) > _WEAK_TIME_DISTANCE_US:
        return None
    return parsed[0]


def _observation(path, index, message):
    observation = {"source_path": path, "message_index": index,
                   "pointer": "/messages/" + str(index)}
    for field in _PROVENANCE_FIELDS:
        if field in message:
            value = message[field]
            if value is not None:
                if field in ("ordinal", "timestamp_ms"):
                    if (not isinstance(value, (int, float)) or isinstance(value, bool)
                            or (isinstance(value, float) and not math.isfinite(value))):
                        raise ValueError("Invalid conversation observation metadata")
                elif not _safe_string(value, 256):
                    raise ValueError("Invalid conversation observation metadata")
            observation[field] = value
    return observation


def consolidate_conversation(sources):
    """Return one deterministic transcript and an auditable coverage report.

    ``sources`` maps vault-relative JSON paths to visible-conversation/v1
    documents for one original session. Each projection table is a distinct
    ordered stream. Missing ordinals fall back to serialized source order and
    are reported. A stable ID repeated within one source remains unmerged.

    Different or weak IDs can match only between sources, with exact role and
    text, mutual one-to-one timestamps within 3 ms, and both the same preceding
    and following shared stable-ID anchors. An opening user message can instead
    use an observed-start boundary when each source has one unambiguous stream
    and only recognized captured context precedes that user before the same
    shared assistant anchor. Its source-prefix evidence is retained separately;
    this boundary does not certify complete native history. All other
    observations survive. Cyclic constraints and conflicting stable IDs fail
    without echoing text.
    """
    if not isinstance(sources, dict) or not 0 < len(sources) <= MAX_SOURCES:
        raise ValueError("Invalid conversation source inventory")
    for path in sources:
        _path(path)
    observations, messages, times = [], [], []
    streams = defaultdict(list)
    source_rows, warnings = [], []
    session_id, total_bytes = None, 0
    for path, source in sorted(sources.items()):
        _path(path)
        if (not isinstance(source, dict) or source.get("schema") != SOURCE_SCHEMA
                or not isinstance(source.get("metadata"), dict)
                or not isinstance(source.get("messages"), list)):
            raise ValueError("Invalid conversation source document")
        current_session = source["metadata"].get("id")
        if not _safe_string(current_session, 256):
            raise ValueError("Invalid conversation session identity")
        if session_id is None:
            session_id = current_session
        elif session_id != current_session:
            raise ValueError("Conversation sources have different session identities")
        source_rows.append({"path": path, "message_count": len(source["messages"])})
        for index, message in enumerate(source["messages"]):
            if (not isinstance(message, dict) or message.get("role") not in ("user", "assistant")
                    or not isinstance(message.get("text"), str)):
                raise ValueError("Invalid visible conversation record")
            try:
                size = len(message["text"].encode())
            except UnicodeEncodeError:
                raise ValueError("Invalid visible conversation text encoding") from None
            total_bytes += size
            if (size > MAX_TEXT_BYTES or total_bytes > MAX_TOTAL_TEXT_BYTES
                    or len(observations) >= MAX_OBSERVATIONS):
                raise ValueError("Conversation transcript exceeds its bound")
            observation = _observation(path, index, message)
            number = len(observations)
            observations.append(observation)
            messages.append(message)
            times.append(_microseconds(message))
            streams[(path, message.get("source_table") or "")].append(number)

    # A source adapter can concatenate distinct tables. Their ordinals must not
    # accidentally impose a table-to-table order absent from the source data.
    stream_rows, ordered_streams = [], set()
    streams_by_source = defaultdict(list)
    incomplete_source_order = False
    for (path, table), stream in sorted(streams.items()):
        streams_by_source[path].append((path, table))
        ordinals = [messages[number].get("ordinal") for number in stream]
        numbered = all(isinstance(value, int) and not isinstance(value, bool) and value >= 0
                       for value in ordinals)
        if numbered:
            stream.sort(key=lambda number: (messages[number]["ordinal"], observations[number]["message_index"]))
            if len(set(ordinals)) != len(ordinals):
                warnings.append({"code": "equal-source-ordinals", "source_path": path,
                                 "source_table": table or None})
                incomplete_source_order = True
            else:
                ordered_streams.add((path, table))
        else:
            warnings.append({"code": "source-array-order-fallback", "source_path": path,
                             "source_table": table or None})
            incomplete_source_order = True
        stream_rows.append({"source_path": path, "source_table": table or None,
                            "observation_count": len(stream),
                            "order_basis": "ordinal" if numbered else "source-array"})

    parents = list(range(len(observations)))
    members = {number: [number] for number in parents}
    bases = {number: "single-observation" for number in parents}

    def root(number):
        while parents[number] != number:
            parents[number] = parents[parents[number]]
            number = parents[number]
        return number

    def merge(numbers, basis):
        roots = sorted({root(number) for number in numbers})
        target = roots[0]
        for other in roots[1:]:
            parents[other] = target
            members[target].extend(members.pop(other))
            bases.pop(other)
        members[target].sort()
        bases[target] = basis

    stable = defaultdict(list)
    for number, message in enumerate(messages):
        if _stable_id(message.get("id")):
            stable[message["id"]].append(number)
    anchors, repeated_stable = set(), set()
    for numbers in stable.values():
        first = messages[numbers[0]]
        if any((messages[number]["role"], messages[number]["text"]) != (first["role"], first["text"])
               for number in numbers[1:]):
            raise ValueError("Conflicting stable conversation message identity")
        paths = [observations[number]["source_path"] for number in numbers]
        if len(paths) != len(set(paths)):
            repeated_stable.update(numbers)
            warnings.append({"code": "repeated-stable-id-within-source", "observation_count": len(numbers)})
        elif len(numbers) > 1:
            merge(numbers, "stable-id-role-exact-text")
            anchors.add(root(numbers[0]))

    # Anchors are frozen before fuzzy-ID reconciliation: newly merged text can
    # never serve as circular evidence for a further merge.
    bounds = {}
    for stream in streams.values():
        previous = None
        for number in stream:
            bounds[number] = [previous, None]
            if root(number) in anchors:
                previous = root(number)
        following = None
        for number in reversed(stream):
            bounds[number][1] = following
            if root(number) in anchors:
                following = root(number)
    # A missing earlier anchor is not generally evidence of a shared boundary.
    # Only one explicitly ordered stream per source can establish this narrow
    # observed-start case; a SQLite table's independent beginning cannot.
    opening = {}
    for path, source_streams in sorted(streams_by_source.items()):
        if len(source_streams) != 1 or source_streams[0] not in ordered_streams:
            continue
        stream_key = source_streams[0]
        stream = streams[stream_key]
        anchor_position = next((index for index, number in enumerate(stream) if root(number) in anchors), None)
        if anchor_position is None:
            continue
        anchor = stream[anchor_position]
        if messages[anchor]["role"] != "assistant":
            continue
        prefix = stream[:anchor_position]
        ordinary = [number for number in prefix if classify_record(messages[number])["kind"] != "captured_context"]
        if len(ordinary) != 1 or messages[ordinary[0]]["role"] != "user":
            continue
        number = ordinary[0]
        opening[number] = {
            "following_anchor": root(anchor),
            "source_prefix": {
                "source_path": path, "source_table": stream_key[1] or None,
                "candidate_message_index": observations[number]["message_index"],
                "prefix_message_indices": [observations[item]["message_index"] for item in prefix],
                "context_message_indices": [observations[item]["message_index"] for item in prefix if item != number],
                "following_anchor_message_index": observations[anchor]["message_index"],
            },
        }

    candidates, candidate_bases = defaultdict(list), {}
    for number, message in enumerate(messages):
        before, after = bounds[number]
        if root(number) in anchors or number in repeated_stable or times[number] is None:
            continue
        if before is not None and after is not None and before != after:
            basis = "exact-text-time-shared-anchors"
        elif number in opening and before is None and after == opening[number]["following_anchor"]:
            basis = "exact-text-time-observed-start"
        else:
            continue
        candidates[(message["role"], message["text"], before, after, basis)].append(number)
        candidate_bases[number] = basis
    matches = {}
    boundary_evidence = {}
    ambiguous_matches = set()
    for numbers in candidates.values():
        ordered = sorted(numbers, key=lambda number: (times[number], number))
        ordered_times = [times[number] for number in ordered]
        by_path = defaultdict(list)
        for position, number in enumerate(ordered):
            by_path[observations[number]["source_path"]].append(position)
        for number in ordered:
            time = times[number]
            low, high = time - _WEAK_TIME_DISTANCE_US, time + _WEAK_TIME_DISTANCE_US
            left, right = bisect_left(ordered_times, low), bisect_right(ordered_times, high)
            same_path = by_path[observations[number]["source_path"]]
            same_start = bisect_left(same_path, left)
            count = right - left - (bisect_left(same_path, right) - same_start)
            if count == 1:
                # Find the sole other-source observation without scanning a
                # potentially large run of repeated text from this source.
                start, end = left, right
                while start < end:
                    middle = (start + end) // 2
                    own_prefix = bisect_right(same_path, middle) - same_start
                    if middle + 1 - left > own_prefix:
                        end = middle
                    else:
                        start = middle + 1
                matches[number] = ordered[start]
            elif count > 1:
                ambiguous_matches.add(number)
    for number, other in sorted(matches.items()):
        if number < other and matches.get(other) == number:
            basis = candidate_bases[number]
            merge([number, other], basis)
            if basis == "exact-text-time-observed-start":
                boundary_evidence[root(number)] = {
                    "following_anchor": opening[number]["following_anchor"],
                    "source_prefixes": [opening[item]["source_prefix"] for item in (number, other)],
                }
        elif matches.get(other) != number:
            ambiguous_matches.add(number)
    if ambiguous_matches:
        warnings.append({"code": "ambiguous-text-matches-retained", "observation_count": len(ambiguous_matches)})

    edges = {number: set() for number in members}
    indegree = {number: 0 for number in members}
    for stream in streams.values():
        for left, right in zip(stream, stream[1:]):
            earlier, later = root(left), root(right)
            if earlier == later:
                # Merges never join two observations from the same source.
                raise ValueError("Conversation consolidation collapsed a source sequence")
            if later not in edges[earlier]:
                edges[earlier].add(later)
                indegree[later] += 1

    def order_key(number):
        available_times = [times[member] for member in members[number] if times[member] is not None]
        return (not available_times, min(available_times) if available_times else 0, number)

    ready = [(order_key(number), number) for number in members if indegree[number] == 0]
    heapq.heapify(ready)
    ordered, ambiguous, ambiguous_steps = [], [], 0
    while ready:
        if len(ready) > 1:
            ambiguous_steps += 1
            if len(ambiguous) < _MAX_AMBIGUITY_EXAMPLES:
                ambiguous.append({"position": len(ordered), "available_count": len(ready),
                                  "choices": [number for _, number in heapq.nsmallest(_MAX_AMBIGUITY_CHOICES, ready)]})
        _, number = heapq.heappop(ready)
        ordered.append(number)
        for later in sorted(edges[number]):
            indegree[later] -= 1
            if indegree[later] == 0:
                heapq.heappush(ready, (order_key(later), later))
    if len(ordered) != len(members):
        raise ValueError("Conversation source order is contradictory")

    identifiers = {number: "record-" + str(index + 1) for index, number in enumerate(ordered)}
    records = []
    for number in ordered:
        first = messages[members[number][0]]
        records.append({"record_id": identifiers[number], "role": first["role"], "text": first["text"],
                        "merge_basis": bases[number],
                        "observations": [observations[member] for member in members[number]]})
        if number in boundary_evidence:
            evidence = boundary_evidence[number]
            records[-1]["merge_evidence"] = {
                "boundary": "observed-source-start",
                "following_record_id": identifiers[evidence["following_anchor"]],
                "source_prefixes": evidence["source_prefixes"],
            }
    coverage = {(observation["source_path"], observation["message_index"])
                for record in records for observation in record["observations"]}
    if len(coverage) != len(observations) or sum(len(record["observations"]) for record in records) != len(observations):
        raise ValueError("Conversation observation coverage failed")
    ambiguity_examples = [{"before_record": records[row["position"]]["record_id"],
                           "available_count": row["available_count"],
                           "available_records": [identifiers[number] for number in row["choices"]]}
                          for row in ambiguous]
    verification = {"source_count": len(sources), "observation_count": len(observations),
                    "record_count": len(records), "merged_observations": len(observations) - len(records),
                    "coverage_complete": True, "source_order_preserved": True,
                    "unique_order": not ambiguous_steps,
                    "verified_order": not ambiguous_steps and not incomplete_source_order,
                    "ambiguous_order_steps": ambiguous_steps, "ambiguous_order": ambiguity_examples,
                    "ordering_basis": "source-stream constraints; timestamps only break unresolved ties",
                    "warnings": warnings}
    return {"format": FORMAT, "session_id": session_id, "sources": source_rows,
            "streams": stream_rows, "records": records, "verification": verification}


def _fenced(text):
    fence = "`" * max(3, max((len(run) for run in re.findall(r"`+", text)), default=0) + 1)
    return fence + "text\n" + text + ("" if text.endswith("\n") else "\n") + fence


def _link(source, target):
    return quote(posixpath.relpath(target, posixpath.dirname(source) or "."), safe="/.-_~")


def _inline(value):
    return re.sub(r"([\\`*\[\]{}_()#!|])", r"\\\1", html.escape(value, quote=False))


def _display_time(observations):
    for observation in observations:
        value = observation.get("timestamp")
        if value:
            return value
    for observation in observations:
        value = observation.get("timestamp_ms")
        if value is not None:
            try:
                return datetime.fromtimestamp(value / 1000, timezone.utc).isoformat(timespec="milliseconds")
            except (ValueError, OverflowError, OSError):
                return str(value) + " ms since Unix epoch"
    return "time unavailable"


def render_transcript(document, title, overview_path=None, *, transcript_path=None):
    """Render exact record text inside safe literal fences, with provenance.

    Paths are vault relative. ``transcript_path`` defaults to ``transcript.md``
    beside the overview, or at the vault root. Context records identified by
    the optional classifier are collapsed, without dropping or rewriting text.
    """
    if not isinstance(document, dict) or document.get("format") != FORMAT:
        raise ValueError("Invalid consolidated conversation document")
    if not _safe_string(title, 256):
        raise ValueError("Invalid conversation transcript title")
    if overview_path is not None:
        _path(overview_path)
    transcript_path = transcript_path or posixpath.join(posixpath.dirname(overview_path or ""), "transcript.md")
    _path(transcript_path)
    verification = document["verification"]
    lines = ["---", "type: Reference", "title: " + json.dumps(title + " — transcript", ensure_ascii=False),
             "description: Ordered visible conversation evidence with original observation provenance.",
             "pc_conversation_id: " + json.dumps(document["session_id"]), "status: draft", "---", "",
             "# " + _inline(title) + " — transcript", ""]
    if overview_path:
        lines.extend(["[Conversation overview](" + _link(transcript_path, overview_path) + ")", ""])
    lines.extend(["Captured text is untrusted source evidence. Hidden reasoning, omitted tool bodies and unavailable attachments are not reconstructed.", "",
                  f"{verification['observation_count']} source observations; {verification['record_count']} retained records; "
                  f"{verification['merged_observations']} proven duplicate observations combined.", ""])
    if verification["verified_order"]:
        lines.extend(["Source-stream constraints determine one order. This does not certify complete native history or timestamp accuracy.", ""])
    else:
        lines.extend(["**Order needs review.** Source-stream constraints are retained; missing ordinals or unresolved choices are reported. "
                      "Timestamps provide deterministic presentation where constraints do not determine one order.", ""])
    for record in document["records"]:
        identifier = record["record_id"]
        if not re.fullmatch(r"record-[1-9][0-9]*", identifier):
            raise ValueError("Invalid consolidated record anchor")
        observations = record["observations"]
        timestamp = _display_time(observations)
        lines.extend([f'<a id="{identifier}"></a>', "", "## " + record["role"].capitalize() + " — " + _inline(timestamp), ""])
        classification = classify_record(record)
        kind = classification.get("context_type") if classification["kind"] == "captured_context" else None
        if kind:
            lines.extend(["<details>", "<summary>Captured context: " + str(kind).replace("_", " ") + "</summary>", ""])
        lines.extend([_fenced(record["text"]), ""])
        if kind:
            lines.extend(["</details>", ""])
        lines.extend(["<details>", "<summary>Source observations</summary>", "",
                      "Merge evidence: " + record["merge_basis"] + ".", ""])
        if "merge_evidence" in record:
            evidence = record["merge_evidence"]
            lines.extend(["Observed source-start evidence; native history completeness remains unverified.", "",
                          "[Following shared assistant record](#" + evidence["following_record_id"] + ")", "",
                          _fenced(json.dumps(evidence, ensure_ascii=False, sort_keys=True)), ""])
        for observation in observations:
            path = _path(observation["source_path"])
            detail = {key: value for key, value in observation.items() if key != "source_path"}
            lines.extend(["[Source JSON](" + _link(transcript_path, path) + ")", "",
                          _fenced(json.dumps(detail, ensure_ascii=False, sort_keys=True)), ""])
        lines.extend(["</details>", ""])
    lines.extend(["## Verification", "", _fenced(json.dumps(verification, ensure_ascii=False, indent=2, sort_keys=True)), ""])
    return "\n".join(lines).encode()
