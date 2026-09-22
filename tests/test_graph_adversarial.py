"""Synthetic graph continuity, source-bound relationships and edit protection."""

import hashlib
import json
import unittest

from personal_context_mcp.knowledge_graph import END, START, build_graph


def _encoded(value):
    return (json.dumps(value, sort_keys=True) + "\n").encode()


class GraphAdversarialTests(unittest.TestCase):
    session = "synthetic-chat"
    identity = hashlib.sha256(session.encode()).hexdigest()

    def files(self, extra_text="", metadata=None):
        meta = {"id": self.session, "cwd": "/work/search-app"}
        meta.update(metadata or {})
        return {
            "conversations/index.md": b"# Conversations\n\nOwner introduction.\n",
            f"conversations/{self.identity}/rollout.md": (
                "---\ntype: Reference\n---\n# Synthetic transcript\n\nBuild the search app.\n" + extra_text).encode(),
            f"_system/sources/conversations/{self.identity}/rollout.json": _encoded({
                "schema": "personal-context-visible-conversation/v1", "metadata": meta,
                "messages": [{"role": "user", "text": "Build the search app."}]}),
        }

    def test_exact_rerun_preserves_files_and_registry(self):
        first = build_graph(self.files())
        second = build_graph(first["files"], existing=first["registry"])
        self.assertEqual(first["files"], second["files"])
        self.assertEqual(first["registry"], second["registry"])
        self.assertEqual(second["moves"], {})

    def test_similar_name_and_workspace_without_recorded_join_do_not_link_project(self):
        files = self.files()
        repo_id = "repo-" + "a" * 64
        files["_system/catalog/catalog.json"] = _encoded({"repositories": [{
            "id": repo_id, "name": "Search app", "role": "project", "kind": "git",
            "project_id": "search-app"}]})
        files["_system/catalog/host-projects.json"] = _encoded({"projects": [{
            "host_project_id": "synthetic-project", "repositories": [{
                "repository_id": repo_id, "project_id": "search-app", "kind": "git"}]}]})
        graph = build_graph(files)
        self.assertIn("project:search-app", graph["registry"]["nodes"])
        conversation = "conversation:" + self.identity
        self.assertFalse(any(edge["source"] == conversation and edge["target"] == "project:search-app"
                             for edge in graph["registry"]["edges"]))

    def test_unavailable_private_parent_does_not_create_named_node_or_link(self):
        parent = "synthetic-private-parent"
        parent_hash = hashlib.sha256(parent.encode()).hexdigest()
        graph = build_graph(self.files(metadata={"parent_thread_id": parent}),
                            protected_paths={f"conversations/{parent_hash}/rollout.md"})
        self.assertEqual(graph["summary"]["omissions"], {"unavailable-lineage-target": 1})
        serialized_registry = json.dumps(graph["registry"])
        self.assertNotIn(parent, serialized_registry)
        self.assertNotIn(parent_hash, serialized_registry)

    def test_owner_prose_outside_managed_block_survives_rerun(self):
        first = build_graph(self.files())
        files = dict(first["files"])
        note = first["registry"]["conversations"][self.identity]["path"]
        files[note] += b"\nOwner-added next step: benchmark search.\n"
        second = build_graph(files, existing=first["registry"])
        self.assertEqual(second["files"][note], files[note])

    def test_edited_owned_block_is_not_overwritten(self):
        first = build_graph(self.files())
        files = dict(first["files"])
        note = first["registry"]["conversations"][self.identity]["path"]
        files[note] = files[note].replace(b"## Related context", b"## Owner revised related context")
        with self.assertRaisesRegex(ValueError, "changed"):
            build_graph(files, existing=first["registry"])

    def test_raw_markers_in_code_are_preserved_as_transcript_evidence(self):
        example = f"\n```html\n{START}\nExample owner source.\n{END}\n```\n"
        graph = build_graph(self.files(extra_text=example))
        transcript = next(data for path, data in graph["files"].items()
                          if path.startswith("conversations/") and path.endswith("/rollout.md"))
        self.assertIn(example.encode(), transcript)
        second = build_graph(graph["files"], existing=graph["registry"])
        self.assertEqual(graph["files"], second["files"])


if __name__ == "__main__":
    unittest.main()
