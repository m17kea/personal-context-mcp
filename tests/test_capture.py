"""Synthetic host-boundary/replay fixtures for PC-010; no account access."""

import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from personal_context_mcp.capture import MAX_TEXT, parse_hook, parse_rollout


class CaptureTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name) / "project"
        self.root.mkdir()

    def hook(self, name="UserPromptSubmit", **updates):
        payload = {"cwd": str(self.root), "session_id": "synthetic-session",
                   "turn_id": "turn-1", "hook_event_name": name,
                   "prompt": "Please support local review.", "transcript_path": None}
        payload.update(updates)
        return payload

    def header(self, **updates):
        payload = {"id": "synthetic-session", "cwd": str(self.root),
                   "cli_version": "0.153.0", "history_mode": "legacy"}
        payload.update(updates)
        return self.line("session_meta", payload)

    @staticmethod
    def line(kind, payload):
        return json.dumps({"type": kind, "payload": payload,
                           "timestamp": "2026-01-01T12:00:00Z"}) + "\n"

    def message(self, text="Synthetic request", role="user", **updates):
        payload = {"type": "message", "role": role,
                   "content": [{"type": "input_text", "text": text}]}
        payload.update(updates)
        return self.line("response_item", payload)

    def test_inline_message_duplicate_and_revision_identity(self):
        first = parse_hook(self.hook(), self.root)["events"][0]
        duplicate = parse_hook(self.hook(), self.root)["events"][0]
        edited = parse_hook(self.hook(prompt="Please support reviewed local changes."), self.root)["events"][0]
        self.assertEqual(first, duplicate)
        self.assertEqual(first["source_id"], edited["source_id"])
        self.assertNotEqual(first["revision_id"], edited["revision_id"])
        self.assertNotEqual(first["event_id"], edited["event_id"])
        self.assertEqual(first["role"], "user")

    def test_turns_preserve_identical_repeated_prompts(self):
        first = parse_hook(self.hook(), self.root)["events"][0]
        second = parse_hook(self.hook(turn_id="turn-2"), self.root)["events"][0]
        self.assertNotEqual(first["event_id"], second["event_id"])

    def test_exact_root_filters_sibling_child_worktree_and_relative(self):
        for path in (self.root.with_name("project-extra"), self.root / "nested",
                     self.root.with_name("worktree"), Path("project")):
            with self.subTest(path=path):
                result = parse_hook(self.hook(cwd=str(path)), self.root)
                self.assertTrue(result["ignored"])
                self.assertFalse(result["events"])

    def test_symlink_canonical_root(self):
        alias = self.root.with_name("alias")
        alias.symlink_to(self.root)
        self.assertFalse(parse_hook(self.hook(cwd=str(alias)), self.root)["ignored"])

    def test_invalid_payloads_and_unsupported_event_fail_with_safe_gap(self):
        for payload in (None, [], {}, self.hook(hook_event_name=[]),
                        self.hook(session_id={}), self.hook(hook_event_name="SyntheticUnknown")):
            with self.subTest(payload=payload):
                result = parse_hook(payload, self.root)
                self.assertFalse(result["events"])
                self.assertTrue(result["gaps"])

    def test_hook_omits_tool_fields_and_never_opens_transcript(self):
        result = parse_hook(self.hook(transcript_path="/not-opened/synthetic.jsonl",
                                    tool_input="SYNTHETIC_SECRET", model="SYNTHETIC_SECRET"), self.root)
        self.assertNotIn("SYNTHETIC_SECRET", json.dumps(result))
        self.assertIn("transcript-not-reconciled", result["gaps"])

    def test_stop_is_latest_only_and_nullable(self):
        result = parse_hook(self.hook("Stop", last_assistant_message="Synthetic final."), self.root)
        self.assertEqual(result["events"][0]["text"], "Synthetic final.")
        self.assertIn("inline-hooks-partial", result["gaps"])
        empty = parse_hook(self.hook("Stop", last_assistant_message=None), self.root)
        self.assertIn("missing-or-oversized-visible-message", empty["gaps"])

    def test_lifecycle_interrupt_compaction_restart_end(self):
        for name, kwargs, gap in (
                ("Interrupt", {}, "interrupted-turn-content-incomplete"),
                ("PreCompact", {"trigger": "auto"}, "compaction-requires-reconciliation"),
                ("PostCompact", {"trigger": "manual"}, "compaction-requires-reconciliation"),
                ("SessionStart", {"source": "resume", "turn_id": None}, "hook-occurrence-id-unavailable"),
                ("SessionEnd", {"reason": "other", "turn_id": None}, "hook-occurrence-id-unavailable")):
            result = parse_hook(self.hook(name, **kwargs), self.root)
            self.assertEqual(result["events"][0]["kind"], name)
            self.assertIsNone(result["events"][0]["role"])
            self.assertEqual(result["events"][0]["text"], "")
            self.assertIn(gap, result["gaps"])

    def test_unknown_lifecycle_metadata_does_not_capture_arbitrary_content(self):
        result = parse_hook(self.hook("SessionEnd", reason="SYNTHETIC_SECRET"), self.root)
        self.assertNotIn("SYNTHETIC_SECRET", json.dumps(result))
        self.assertIn("unsupported-lifecycle-metadata", result["gaps"])

    def test_oversized_hook_text_is_rejected_not_silently_truncated(self):
        result = parse_hook(self.hook(prompt="x" * (MAX_TEXT + 1)), self.root)
        self.assertEqual(result["events"][0]["text"], "")
        self.assertIn("missing-or-oversized-visible-message", result["gaps"])

    def test_rollout_filters_before_consuming_other_project_content(self):
        def excluded_stream():
            yield self.header(cwd=str(self.root.with_name("other")))
            raise AssertionError("Other project content consumed")
        result = parse_rollout(excluded_stream(), self.root)
        self.assertTrue(result["ignored"])
        self.assertEqual(result["events"], [])

    def test_rollout_requires_metadata_and_expected_session(self):
        for lines in ([], ["broken"], [self.message()], [self.header(id="another")]):
            result = parse_rollout(lines, self.root, expected_session_id="synthetic-session")
            self.assertFalse(result["events"])
            self.assertTrue(result["gaps"])

    def test_rollout_replay_append_duplicate_and_revision(self):
        lines = [self.header(), self.message(id="message-1"), self.message(id="message-1")]
        original = parse_rollout(lines, self.root)
        self.assertEqual(len(original["events"]), 1)
        self.assertEqual(original, parse_rollout(lines, self.root))
        lines.append(self.message("Revised synthetic request", id="message-1"))
        revised = parse_rollout(lines, self.root)["events"]
        self.assertEqual(len(revised), 2)
        self.assertEqual(revised[0]["source_id"], revised[1]["source_id"])
        self.assertNotEqual(revised[0]["revision_id"], revised[1]["revision_id"])

    def test_ordinal_ids_stable_on_replay_append_and_warn_about_rewrites(self):
        lines = [self.header(), self.message(), self.message()]
        original = parse_rollout(lines, self.root)
        self.assertNotEqual(original["events"][0]["source_id"], original["events"][1]["source_id"])
        self.assertIn("ordinal-identity-rewrite-sensitive", original["gaps"])
        appended = parse_rollout(lines + [self.message("Third synthetic request")], self.root)
        self.assertEqual(original["events"], appended["events"][:2])

    def test_rollout_omits_reasoning_instruction_tools_and_directed_messages(self):
        lines = [self.header(), self.message("Keep this."),
                 self.message("SYNTHETIC_SECRET", role="system"),
                 self.message("SYNTHETIC_SECRET", role="developer"),
                 self.message("SYNTHETIC_SECRET", role="assistant", channel="analysis"),
                 self.message("SYNTHETIC_SECRET", role="assistant", phase="analysis"),
                 self.message("SYNTHETIC_SECRET", role="assistant", recipient="some_tool"),
                 self.line("response_item", {"type": "reasoning", "summary": "SYNTHETIC_SECRET"}),
                 self.line("response_item", {"type": "function_call_output", "output": "SYNTHETIC_SECRET"}),
                 self.message("Visible final", role="assistant", phase="final_answer")]
        result = parse_rollout(lines, self.root)
        self.assertEqual([e["text"] for e in result["events"]], ["Keep this.", "Visible final"])
        self.assertNotIn("SYNTHETIC_SECRET", json.dumps(result))

    def test_rollout_attachment_omission_and_corruption_are_visible(self):
        lines = [self.header(), self.message(content=[{"type": "input_image", "image_url": "SYNTHETIC_SECRET"}]),
                 "{truncated", self.line("synthetic_unknown", {}), self.message("Surviving text")]
        result = parse_rollout(lines, self.root)
        self.assertEqual(len(result["events"]), 1)
        self.assertIn("attachment-or-unsupported-content-omitted", result["gaps"])
        self.assertIn("malformed-or-oversized-record", result["gaps"])
        self.assertIn("unsupported-record-type", result["gaps"])
        self.assertNotIn("SYNTHETIC_SECRET", json.dumps(result))

    def test_rollout_compaction_interruption_and_paginated_history_gaps(self):
        lines = [self.header(history_mode="paginated"), self.message(),
                 self.line("compacted", {"message": "SYNTHETIC_PRIVATE_SUMMARY"}),
                 self.line("event_msg", {"type": "turn_aborted"})]
        result = parse_rollout(lines, self.root)
        for gap in ("paginated-history-reconciliation-unverified", "compaction-requires-reconciliation",
                    "interrupted-turn-content-incomplete"):
            self.assertIn(gap, result["gaps"])
        self.assertNotIn("SYNTHETIC_PRIVATE_SUMMARY", json.dumps(result))

    def test_rollout_project_or_session_change_discards_mixed_input(self):
        for extra in (self.header(id="different"), self.header(cwd=str(self.root.with_name("other"))),
                      self.line("turn_context", {"cwd": str(self.root.with_name("other"))})):
            result = parse_rollout([self.header(), self.message(), extra], self.root)
            self.assertFalse(result["events"])
            self.assertTrue(result["gaps"])
        self.assertEqual(len(parse_rollout([self.header(), self.message(), self.header()], self.root)["events"]), 1)

    def test_rollout_subagent_and_fork_history_unsupported(self):
        for kwargs in ({"source": {"subagent": {}}}, {"parent_thread_id": "parent"},
                       {"forked_from_id": "parent"}):
            def fork_stream():
                yield self.header(**kwargs)
                raise AssertionError("Unsupported fork history consumed")
            result = parse_rollout(fork_stream(), self.root)
            self.assertIn("fork-or-subagent-history-unsupported", result["gaps"])

    def test_transcript_boundaries_and_duplicate_metadata_keys(self):
        with patch("personal_context_mcp.capture.MAX_LINES", 2):
            result = parse_rollout([self.header(), self.message(), self.message()], self.root)
        self.assertEqual(len(result["events"]), 1)
        self.assertIn("transcript-limit-exceeded", result["gaps"])
        with patch("personal_context_mcp.capture.MAX_LINE", 10):
            result = parse_rollout([self.header()], self.root)
        self.assertIn("transcript-metadata-missing", result["gaps"])
        duplicate = '{"type":"session_meta","payload":{"id":"s","cwd":"/other","cwd":' + json.dumps(str(self.root)) + '}}'
        result = parse_rollout([duplicate], self.root)
        self.assertFalse(result["events"])
        self.assertIn("transcript-metadata-missing", result["gaps"])

    def test_event_message_unknown_shape_is_explicit_gap(self):
        result = parse_rollout([self.header(), self.message(),
                                self.line("event_msg", {"type": "future_message", "item": {"secret": "SYNTHETIC_SECRET"}})], self.root)
        self.assertIn("unsupported-event-message", result["gaps"])
        self.assertIn("event-message-items-not-reconciled", result["gaps"])
        self.assertNotIn("SYNTHETIC_SECRET", json.dumps(result))


if __name__ == "__main__":
    unittest.main()
