"""Synthetic integration of reconciliation, ownership and graph navigation."""

import hashlib
import json
import unittest

from personal_context_mcp.conversation_classification import ACTION_REVIEW_START
from personal_context_mcp.graph_review import REVIEW_FORMAT, REVIEW_PATH
from personal_context_mcp.knowledge_graph import build_graph


def encoded(value):
    return (json.dumps(value, sort_keys=True) + "\n").encode()


def digest(value):
    return hashlib.sha256(value if isinstance(value, bytes) else value.encode()).hexdigest()


def source(files, session="garden-session", adapter="rollout", messages=None, **metadata):
    identity = digest(session)
    path = f"_system/sources/conversations/{identity}/{adapter}.json"
    files[path] = encoded({"schema": "personal-context-visible-conversation/v1",
        "metadata": {"id": session, **metadata}, "messages": messages or [
            {"id": "user-1", "role": "user", "text": "Plan the garden", "ordinal": 1,
             "timestamp": "2026-01-01T12:00:00Z"},
            {"id": "assistant-1", "role": "assistant", "text": "A synthetic plan.", "ordinal": 2,
             "timestamp": "2026-01-01T12:00:01Z"}]})
    md = f"conversations/{identity}/{adapter}.md"
    files[md] = b"---\ntype: Conversation\n---\n\nRetained adapter rendering with an owner annotation.\n"
    return identity, path, md


def review(files, session, name, kind):
    hashes = {path: digest(data) for path, data in files.items() if path.endswith(".json")
              and json.loads(data).get("metadata", {}).get("id") == session}
    document = {"format": REVIEW_FORMAT, "concepts": [{"type": "Conversation", "source_id": session,
        "name": name, "session_kind": kind, "source_sha256": hashes}]}
    files[REVIEW_PATH] = encoded(document)
    return document


class GraphConsolidationTests(unittest.TestCase):
    def test_opening_match_and_context_labels_preserve_citation_positions(self):
        files = {}
        combined = '<recommended_plugins>\nSynthetic tools\n</recommended_plugins>\n<environment_context>\nSynthetic workspace\n</environment_context>'
        instructions = '# AGENTS.md instructions\n<INSTRUCTIONS>\nSynthetic retained instructions.\n</INSTRUCTIONS>'
        def message(identity, role, text, ordinal, second):
            return {"id": identity, "role": role, "text": text, "ordinal": ordinal,
                    "timestamp": f"2026-01-01T12:00:{second:02d}.000Z"}
        rollout = [message("setup", "user", combined, 1, 0),
                   message("rollout-opening", "user", "Plan the garden", 2, 1),
                   message("shared-answer", "assistant", "A synthetic plan.", 3, 2),
                   message("instructions", "user", instructions, 4, 3),
                   message("next-question", "user", "Describe the next step.", 5, 4),
                   message("last-answer", "assistant", "The retained stopping point.", 6, 5)]
        projection = [dict(rollout[1], id="projection-opening", ordinal=1),
                      dict(rollout[2], ordinal=2), dict(rollout[4], ordinal=3),
                      dict(rollout[5], ordinal=4)]
        identity, _, _ = source(files, messages=rollout)
        source(files, adapter="history-projection", messages=projection)
        first = build_graph(files, consolidate=True)
        row = first["registry"]["conversations"][identity]
        self.assertEqual(row["folder"], "plan-the-garden")
        report = json.loads(first["files"]["_system/sources/conversations/plan-the-garden/verification.json"])
        self.assertEqual(report["verification"]["record_count"], 6)
        self.assertEqual(report["verification"]["observation_count"], 10)
        self.assertTrue(report["verification"]["verified_order"])
        self.assertEqual(report["records"][1]["merge_basis"], "exact-text-time-observed-start")
        self.assertEqual(report["records"][-1]["text_sha256"], digest(rollout[-1]["text"]))
        self.assertEqual(report["records"][-1]["record_id"], "record-6")
        self.assertEqual({entry["kind"] for entry in report["classification"]["captured_context"]},
                         {"combined_context", "agents_instructions"})
        transcript = first["files"]["conversations/plan-the-garden/transcript.md"]
        self.assertEqual(transcript.count(b"\nPlan the garden\n"), 1)
        self.assertIn(combined.encode(), transcript)
        self.assertIn(instructions.encode(), transcript)
        self.assertIn(b"Captured context: combined context", transcript)
        self.assertIn(b"Captured context: agents instructions", transcript)
        second = build_graph(first["files"], existing=first["registry"])
        self.assertEqual(first["files"], second["files"])

    def test_single_transcript_exact_sources_coverage_and_idempotency(self):
        files = {"conversations/index.md": b"# Conversations\n"}
        identity, first, md = source(files)
        _, second, _ = source(files, adapter="history-projection")
        result = build_graph(files, consolidate=True)
        row = result["registry"]["conversations"][identity]
        folder = row["folder"]
        visible = {path for path in result["files"] if path.startswith(f"conversations/{folder}/")}
        self.assertEqual(visible, {row["path"], f"conversations/{folder}/transcript.md"})
        for path in (first, second):
            self.assertEqual(result["files"][result["moves"][path]], files[path])
        self.assertEqual(result["files"][result["moves"][md]], files[md])
        report = json.loads(result["files"][f"_system/sources/conversations/{folder}/verification.json"])
        self.assertEqual(report["verification"]["observation_count"], 4)
        self.assertEqual(report["verification"]["record_count"], 2)
        self.assertNotIn("text", report["records"][0])
        self.assertIn(b"transcript.md", result["files"][row["path"]])
        rerun = build_graph(result["files"], existing=result["registry"])
        self.assertEqual(result["files"], rerun["files"])
        self.assertEqual(result["registry"], rerun["registry"])

    def test_context_is_retained_but_not_used_as_title(self):
        files = {}
        context = "<environment_context>\nCaptured setup\n</environment_context>"
        identity, _, _ = source(files, messages=[
            {"id": "context", "role": "user", "text": context, "ordinal": 1},
            {"id": "question", "role": "user", "text": "Plan the garden", "ordinal": 2}])
        result = build_graph(files, consolidate=True)
        row = result["registry"]["conversations"][identity]
        self.assertEqual(row["folder"], "plan-the-garden")
        self.assertIn(context.encode(), result["files"][f"conversations/{row['folder']}/transcript.md"])

    def test_unrelated_authored_notes_remain_visible(self):
        files = {}
        identity, _, _ = source(files)
        authored = f"conversations/{identity}/my-notes.md"
        files[authored] = b"# My notes\n\nAn independently authored note.\n"
        result = build_graph(files, consolidate=True)
        target = "conversations/plan-the-garden/my-notes.md"
        self.assertEqual(result["moves"][authored], target)
        self.assertEqual(result["files"][target], files[authored])
        self.assertEqual(result["files"], build_graph(result["files"], existing=result["registry"])["files"])

    def test_removing_or_changing_one_adapter_refuses_record_loss(self):
        files = {}
        source(files)
        _, second, _ = source(files, adapter="history-projection", messages=[
            {"id": "unique", "ordinal": 3, "role": "assistant", "text": "Only in this adapter."}])
        first = build_graph(files, consolidate=True)
        target = first["moves"][second]
        for replacement in (None, first["files"][target] + b"\n"):
            changed = dict(first["files"])
            if replacement is None:
                del changed[target]
            else:
                changed[target] = replacement
            with self.assertRaisesRegex(ValueError, "source evidence changed or is missing"):
                build_graph(changed, existing=first["registry"])

    def test_generated_edits_missing_evidence_and_collisions_fail(self):
        files = {}
        source(files)
        result = build_graph(files, consolidate=True)
        for path in result["registry"]["transcripts"]:
            for replacement in (None, result["files"][path] + b"Owner edit"):
                changed = dict(result["files"])
                if replacement is None:
                    del changed[path]
                else:
                    changed[path] = replacement
                with self.assertRaisesRegex(ValueError, "preserve and reconcile"):
                    build_graph(changed, existing=result["registry"])
        occupied = dict(files)
        occupied["_system/sources/conversations/plan-the-garden/verification.json"] = b"{}"
        with self.assertRaises(ValueError):
            build_graph(occupied, consolidate=True)

    def test_legacy_graph_can_be_consolidated_without_losing_authored_notes(self):
        files = {}
        identity, _, _ = source(files)
        first = build_graph(files)
        overview = first["registry"]["conversations"][identity]["path"]
        first["files"][overview] += b"\nOwner continuation note.\n"
        second = build_graph(first["files"], existing=first["registry"], consolidate=True)
        self.assertIn(b"Owner continuation note.", second["files"][overview])
        adapter = "_system/sources/conversations/plan-the-garden/rollout.md"
        self.assertIn(b"owner annotation", second["files"][adapter])
        third = build_graph(second["files"], existing=second["registry"])
        self.assertEqual(second["files"], third["files"])

    def test_candidates_stay_indexed_confirmed_reviews_have_distinct_relationship(self):
        files = {"conversations/index.md": b"# Conversations\n"}
        parent, _, _ = source(files)
        child, _, _ = source(files, session="review-session", parent_thread_id="garden-session",
                             messages=[{"id": "review-prompt", "role": "user", "ordinal": 1,
                                        "text": ACTION_REVIEW_START + "\nSynthetic transcript"}])
        candidate = build_graph(files, consolidate=True)
        candidate_row = candidate["registry"]["conversations"][child]
        self.assertIn(candidate_row["folder"].encode(), candidate["files"]["conversations/index.md"])
        self.assertEqual(candidate["summary"]["consolidation"]["classification_candidates"], 1)
        reviewed = review(files, "review-session", "garden-action-review", "internal_action_review")
        result = build_graph(files, reviewed=reviewed, consolidate=True)
        row = result["registry"]["conversations"][child]
        self.assertNotIn(row["folder"].encode(), result["files"]["conversations/index.md"])
        self.assertTrue(any(edge["relation"] == "reviews context" and edge["source"] == "conversation:" + child
                            and edge["target"] == "conversation:" + parent for edge in result["registry"]["edges"]))
        self.assertIn(b"Confirmed internal action-review", result["files"][row["path"]])
        self.assertEqual(result["files"], build_graph(result["files"], existing=result["registry"])["files"])

    def test_review_classification_is_bound_to_exact_source_bytes(self):
        files = {}
        _, path, _ = source(files)
        reviewed = review(files, "garden-session", "garden-planning", "internal_action_review")
        files[path] += b"\n"
        with self.assertRaisesRegex(ValueError, "source digests"):
            build_graph(files, reviewed=reviewed, consolidate=True)
        files[path] = files[path][:-1]
        first = build_graph(files, reviewed=reviewed, consolidate=True)
        changed = dict(first["files"])
        changed[first["moves"][path]] += b"\n"
        with self.assertRaisesRegex(ValueError, "evidence changed"):
            build_graph(changed, existing=first["registry"])

    def test_ambiguous_order_is_reported_and_protected_paths_refused(self):
        files = {}
        source(files)
        source(files, adapter="history-projection", messages=[
            {"role": "user", "text": "Another retained observation", "ordinal": 4}])
        result = build_graph(files, consolidate=True)
        self.assertEqual(result["summary"]["consolidation"]["ordering_needs_review"], 1)
        folder = result["registry"]["conversations"][digest("garden-session")]["folder"]
        with self.assertRaisesRegex(ValueError, "protected|occupied"):
            build_graph(files, consolidate=True, protected_paths={f"conversations/{folder}/transcript.md"})
