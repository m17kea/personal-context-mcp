"""Synthetic preservation checks for parent-owned conversation directories."""
import hashlib
import json
import unittest
from personal_context_mcp.knowledge_graph import build_graph
from personal_context_mcp.graph_review import canonical_name
from personal_context_mcp.conversation_renames import RENAME_FORMAT, RENAME_PATH


def digest(value):
    return hashlib.sha256(value if isinstance(value, bytes) else value.encode()).hexdigest()


def fixture():
    files = {"conversations/index.md": b"# Conversations\n"}
    for identity, title, metadata in (
        ("garden", "Plan the garden", {}),
        ("worker", "Check the soil", {"parent_thread_id": "garden", "agent_path": "/root/soil"}),
        ("review", "Check the requested action", {"parent_thread_id": "worker", "provider_role_hints": [
            {"field": "source.subagent.other", "value": "guardian"}]}),
    ):
        path = f"_system/sources/conversations/{digest(identity)}/rollout.json"
        files[path] = json.dumps({"schema": "personal-context-visible-conversation/v1",
            "metadata": {"id": identity, **metadata}, "messages": [
                {"id": "first", "role": "user", "ordinal": 1, "text": title},
                {"id": "answer", "role": "assistant", "ordinal": 2, "text": "Recorded result."}]
        }, sort_keys=True).encode()
    return files


class NestedConversationsTests(unittest.TestCase):
    def test_reviewed_root_rename_moves_descendants_and_preserves_source_bytes(self):
        flat = build_graph(fixture(), consolidate=True)
        identity = digest("garden")
        old_note = flat["registry"]["conversations"][identity]["path"]
        old_source = "_system/sources/conversations/plan-the-garden/rollout.json"
        review = {"format": RENAME_FORMAT, "conversations": [{"source_id": "garden",
            "name": "garden-planning", "title": "Garden planning", "note_sha256": digest(flat["files"][old_note]),
            "source_sha256": {old_source: digest(flat["files"][old_source])}}]}
        flat["files"][RENAME_PATH] = json.dumps(review).encode()
        result = build_graph(flat["files"], existing=flat["registry"], nest_conversations=True,
                             conversation_renames=review)
        path = "conversations/garden-planning/garden-planning.md"
        self.assertEqual(result["registry"]["conversations"][identity]["path"], path)
        self.assertIn(b'title: "Garden planning"', result["files"][path])
        self.assertIn(b'# Garden planning\n', result["files"][path])
        self.assertNotIn(old_note, result["files"])
        self.assertEqual(flat["files"][old_source], result["files"]["_system/sources/conversations/garden-planning/rollout.json"])
        self.assertTrue(result["registry"]["conversations"][digest("worker")]["path"].startswith("conversations/garden-planning/sub-agents/"))
        repeated = build_graph(result["files"], existing=result["registry"])
        self.assertEqual(result["files"], repeated["files"])
        self.assertEqual(result["registry"], repeated["registry"])

    def test_recursive_layout_preserves_record_evidence_and_repeats(self):
        flat = build_graph(fixture(), consolidate=True)
        worker = flat["registry"]["conversations"][digest("worker")]["path"]
        original = flat["files"][worker]
        flat["files"][worker] = original + b"\nMy retained note.\n"
        nested = build_graph(flat["files"], existing=flat["registry"], nest_conversations=True)
        path = "conversations/plan-the-garden/sub-agents/check-the-soil/check-the-soil.md"
        review = "conversations/plan-the-garden/sub-agents/check-the-soil/reviews/check-the-requested-action/check-the-requested-action.md"
        self.assertEqual(nested["registry"]["conversations"][digest("worker")]["path"], path)
        self.assertEqual(nested["registry"]["conversations"][digest("review")]["path"], review)
        self.assertNotIn(worker, nested["files"])
        self.assertTrue(nested["files"][path].endswith(b"My retained note.\n"))
        self.assertNotIn(b"Check the soil", nested["files"]["conversations/index.md"])
        self.assertIn(b"sub-agents/check-the-soil", nested["files"]["conversations/plan-the-garden/plan-the-garden.md"])
        self.assertEqual(nested["registry"]["session_classifications"][digest("review")]["kind"], "internal_review_candidate")
        for name, data in flat["files"].items():
            if name.startswith("_system/sources/") and name.endswith(".json"):
                self.assertEqual(data, nested["files"][name])
        repeated = build_graph(nested["files"], existing=nested["registry"])
        self.assertEqual(nested["files"], repeated["files"])
        self.assertEqual(nested["registry"], repeated["registry"])

    def test_direct_nested_export_and_later_flat_export_are_equivalent(self):
        flat = build_graph(fixture(), consolidate=True)
        migrated = build_graph(flat["files"], existing=flat["registry"], nest_conversations=True)
        direct = build_graph(fixture(), consolidate=True, nest_conversations=True)
        for key, row in direct["registry"]["conversations"].items():
            self.assertEqual(row["path"], migrated["registry"]["conversations"][key]["path"])

    def test_modified_transcript_prevents_relocation(self):
        flat = build_graph(fixture(), consolidate=True)
        path = "conversations/check-the-soil/transcript.md"
        flat["files"][path] += b"Owner edit\n"
        with self.assertRaisesRegex(ValueError, "transcript.*changed"):
            build_graph(flat["files"], existing=flat["registry"], nest_conversations=True)

    def test_authored_target_is_not_overwritten(self):
        flat = build_graph(fixture(), consolidate=True)
        path = "conversations/plan-the-garden/sub-agents/check-the-soil/check-the-soil.md"
        flat["files"][path] = b"An authored note\n"
        with self.assertRaises(ValueError):
            build_graph(flat["files"], existing=flat["registry"], nest_conversations=True)

    def test_protected_sidecar_prevents_ordinary_directory_relocation(self):
        flat = build_graph(fixture(), consolidate=True)
        with self.assertRaisesRegex(ValueError, "protected content"):
            build_graph(flat["files"], existing=flat["registry"], nest_conversations=True,
                        protected_paths={"conversations/check-the-soil/private.md"})

    def test_nested_canonical_grammar_rejects_arbitrary_directories(self):
        self.assertEqual(canonical_name("Conversation", "conversations/main/sub-agents/helper/reviews/check/check.md"), "check")
        for path in ("conversations/main/other/helper/helper.md", "conversations/main/files/file/file.md", "conversations/main/sub-agents/../bad.md"):
            with self.subTest(path=path), self.assertRaises(ValueError):
                canonical_name("Conversation", path)


if __name__ == "__main__":
    unittest.main()
