"""Synthetic graph evidence; no private stores or filesystem discovery."""

import hashlib
import json
import unittest

from personal_context_mcp.knowledge_graph import END, START, build_graph


def digest(value):
    return hashlib.sha256(value.encode()).hexdigest()


def data(value):
    return json.dumps(value).encode()


def note(title="Example"):
    return f'---\ntype: Reference\ntitle: "{title}"\n---\n\n# {title}\n\nAuthored text.\n'.encode()


def conversation(files, session="session-one", title="Build the synthetic garden", adapter="rollout", **meta):
    identity = digest(session)
    source = f"_system/sources/conversations/{identity}/{adapter}.json"
    transcript = f"conversations/{identity}/{adapter}.md"
    files[source] = data({"schema": "personal-context-visible-conversation/v1",
                          "metadata": {"id": session, **meta},
                          "messages": [{"role": "user", "text": title}]})
    files[transcript] = note("Imported local conversation") + title.encode() + b"\n"
    return identity, source, transcript


def catalog(files, *, role="project", project="garden", name="Garden tools"):
    identity = "repo-" + digest(name)
    row = {"id": identity, "name": name, "role": role,
           "kind": role if role in {"project", "reference"} else "tooling" if role == "implementation" else "persona",
           "project_id": project if role == "project" else None}
    files["_system/catalog/catalog.json"] = data({"format": "personal-context-repository-catalog/v1", "repositories": [row]})
    files["_system/catalog/host-projects.json"] = data({"schema": "personal-context-host-repository-links/v1", "projects": [
        {"host_project_id": "host-garden", "repositories": [{"repository_id": identity, "kind": row["kind"], "project_id": row["project_id"]}]}]})
    return identity


def continuity(files, threads=(), roots=()):
    value = {"schema": "personal-context-host-continuity/v1", "threads": list(threads), "projects": [], "project_roots": list(roots)}
    files["_system/graph/continuity.json"] = data(value)
    return value


class KnowledgeGraphTests(unittest.TestCase):
    def test_unsupported_repository_role_requires_review_without_reclassification(self):
        files = {}
        catalog(files, role="legacy-platform", name="Legacy source")
        before = dict(files)
        with self.assertRaisesRegex(ValueError, "Unsupported repository role"):
            build_graph(files)
        self.assertEqual(files, before)

    def test_reference_graph_retains_repository_without_project_or_setup_relationships(self):
        files = {"agents/overview.md": note("Agents"), "persona/overview.md": note("Preferences")}
        identity = catalog(files, role="reference", name="External platform source")
        imported = "repositories/imported/repositories/" + identity + ".md"
        files[imported] = note("External repository")
        first = build_graph(files)
        self.assertEqual(first["summary"]["repositories"], 1)
        self.assertEqual(first["summary"]["projects"], 0)
        edges = first["registry"]["edges"]
        self.assertTrue(any(e["source"] == identity and e["relation"] == "has imported context" for e in edges))
        self.assertFalse(any(e["source"].startswith("hub:") for e in edges))
        second = build_graph(first["files"], existing=first["registry"])
        self.assertEqual(second["files"], first["files"])

    def test_os_development_project_is_preserved_as_work(self):
        files = {}
        identity = catalog(files, role="project", name="Desktop platform extension")
        result = build_graph(files)
        self.assertEqual(result["summary"]["projects"], 1)
        self.assertEqual(result["summary"]["repositories"], 1)
        self.assertEqual(result["registry"]["nodes"][identity]["title"], "Desktop platform extension")

    def test_human_names_evidence_backlinks_and_exact_transcript_preservation(self):
        files = {"conversations/index.md": note("Conversations")}
        identity, source, transcript = conversation(files)
        result = build_graph(files)
        row = result["registry"]["conversations"][identity]
        self.assertEqual("build-the-synthetic-garden", row["folder"])
        self.assertTrue(row["path"].endswith("/build-the-synthetic-garden.md"))
        self.assertNotIn(source, result["files"])
        new_source, new_transcript = result["moves"][source], result["moves"][transcript]
        self.assertEqual(result["files"][new_source], files[source])
        self.assertTrue(result["files"][new_transcript].startswith(files[transcript]))
        self.assertIn(b"Evidence for", result["files"][new_transcript])
        self.assertIn(b"Transcript rollout.md", result["files"][row["path"]])
        self.assertIn(b'pc_conversation_id: "session-one"', result["files"][row["path"]])
        self.assertIn(row["path"].split("/", 1)[1].encode(), result["files"]["conversations/index.md"])
        self.assertEqual(result["registry"]["nodes"]["conversation:" + identity]["source_id"], "session-one")
        self.assertEqual(result["summary"]["conversations"], 1)

    def test_title_uses_reviewed_continuity_and_persists_after_changes(self):
        files = {}
        identity, _, _ = conversation(files)
        approved = continuity(files, threads=[{"id": "session-one", "title": "A reviewed human title"}])
        first = build_graph(files, continuity=approved)
        record = first["registry"]["conversations"][identity]
        self.assertEqual(record["title"], "A reviewed human title")
        second = build_graph(first["files"], continuity=approved, existing=first["registry"])
        self.assertEqual(first["files"], second["files"])
        self.assertEqual(first["registry"], second["registry"])
        self.assertEqual(second["moves"], {})

    def test_sensitive_title_is_not_derived_into_path_or_registry(self):
        files = {}
        identity, _, _ = conversation(files, title="Please work on the project")
        approved = continuity(files, threads=[{"id": "session-one", "title": "My salary is £50000"}])
        result = build_graph(files, continuity=approved)
        self.assertEqual(result["registry"]["conversations"][identity]["title"], "Please work on the project")
        self.assertNotIn("50000", json.dumps(result["registry"]))
        self.assertFalse(any("salary" in path for path in result["files"]))

    def test_multiple_adapters_one_canonical_conversation_and_no_text_in_summary(self):
        files = {}
        identity, _, _ = conversation(files)
        conversation(files, adapter="history-db", title="More synthetic text")
        result = build_graph(files)
        self.assertEqual(len(result["registry"]["conversations"]), 1)
        edges = [edge for edge in result["registry"]["edges"] if edge["source"] == "conversation:" + identity]
        self.assertEqual(len(edges), 4)
        self.assertNotIn("synthetic", json.dumps(result["summary"]))

    def test_lineage_only_links_available_verified_identities(self):
        files = {}
        parent, _, _ = conversation(files, "parent", "Plan the garden")
        child, _, _ = conversation(files, "child", "Measure the garden", parent_thread_id="parent", forked_from_id="missing")
        result = build_graph(files)
        edges = [edge for edge in result["registry"]["edges"] if edge["relation"] in {"child of", "forked from"}]
        self.assertEqual(len(edges), 1)
        self.assertEqual((edges[0]["source"], edges[0]["target"]), ("conversation:" + child, "conversation:" + parent))
        self.assertEqual(result["summary"]["omissions"], {"unavailable-lineage-target": 1})
        self.assertNotIn(digest("missing"), json.dumps(result["registry"]))
        parent_note = result["registry"]["conversations"][parent]["path"]
        self.assertIn(b"Parent of", result["files"][parent_note])

    def test_catalog_membership_explicit_projects_and_exact_roots(self):
        files = {"projects/index.md": note("Projects"), "repositories/index.md": note("Repositories")}
        repository = catalog(files)
        first, _, _ = conversation(files, "one", title="Plan the garden", cwd="/work/garden")
        descendant, _, _ = conversation(files, "descendant", title="Plan the garden beds", cwd="/work/garden/child")
        assigned, _, _ = conversation(files, "assigned", title="Schedule the garden work", cwd="/elsewhere")
        approved = continuity(files, threads=[{"id": "assigned", "project_id": "host-garden"}],
                              roots=[{"project_id": "host-garden", "path": "/work/garden"}])
        result = build_graph(files, continuity=approved)
        membership = [edge for edge in result["registry"]["edges"] if edge["relation"] == "recorded in project"]
        self.assertEqual({edge["source"] for edge in membership}, {"conversation:" + first, "conversation:" + assigned})
        self.assertNotIn("conversation:" + descendant, {edge["source"] for edge in membership})
        self.assertEqual({edge["target"] for edge in membership}, {"project:garden"})
        self.assertTrue(any(edge["source"] == "project:garden" and edge["target"] == repository for edge in result["registry"]["edges"]))
        self.assertEqual(result["summary"]["projects"], 1)

    def test_persona_repository_is_not_a_work_project(self):
        files = {"persona/overview.md": note("Persona"), "agents/overview.md": note("Agents")}
        repository = catalog(files, role="skills")
        result = build_graph(files)
        self.assertEqual(result["summary"]["projects"], 0)
        edges = result["registry"]["edges"]
        self.assertEqual(len([edge for edge in edges if edge["target"] == repository]), 2)
        self.assertIn(b"Uses skills component", result["files"]["agents/overview.md"])

    def test_readable_support_context_links_use_catalog_provenance_and_rerun(self):
        files = {}
        repository = catalog(files)
        repo_source = "_system/sources/repositories/garden-tools/context.md"
        project_source = "_system/sources/projects/garden-tools/context.md"
        files[repo_source] = note("Retained repository source")
        files[project_source] = note("Retained project source")
        first = build_graph(files)
        edges = [edge for edge in first["registry"]["edges"] if edge["relation"] == "has imported context"]
        expected = {repository: (repo_source, "/repositories/0/id"),
                    "project:garden": (project_source, "/repositories/0/project_id")}
        self.assertEqual(len(edges), 2)
        for edge in edges:
            source, pointer = expected[edge["source"]]
            self.assertEqual(first["registry"]["nodes"][edge["target"]]["path"], source)
            self.assertEqual(edge["provenance"], {"path": "_system/catalog/catalog.json", "pointer": pointer})
            self.assertTrue(first["files"][source].startswith(files[source]))
            canonical = first["registry"]["nodes"][edge["source"]]["path"]
            self.assertIn(b"Has imported context", first["files"][canonical])
            self.assertIn(b"Context for", first["files"][source])
        second = build_graph(first["files"], existing=first["registry"])
        self.assertEqual(first["files"], second["files"])
        self.assertEqual(first["registry"], second["registry"])

    def test_legacy_context_paths_still_link_without_relocation(self):
        files = {}
        repository = catalog(files)
        repo_source = f"repositories/imported/persona/{repository}.md"
        project_source = "repositories/imported/projects/garden.md"
        files[repo_source] = note("Legacy repository source")
        files[project_source] = note("Legacy project source")
        graph = build_graph(files)
        targets = {graph["registry"]["nodes"][edge["target"]]["path"]
                   for edge in graph["registry"]["edges"] if edge["relation"] == "has imported context"}
        self.assertEqual(targets, {repo_source, project_source})
        self.assertNotIn(repo_source, graph["moves"])
        self.assertNotIn(project_source, graph["moves"])

    def test_support_paths_follow_explicit_canonical_names(self):
        files = {}
        repository = catalog(files)
        reviewed = {"format": "personal-context-graph-review/v1", "concepts": [
            {"type": "Repository", "source_id": repository, "name": "garden-code"},
            {"type": "Project", "source_id": "garden", "name": "garden-work"}]}
        files["_system/graph/reviewed-concepts.json"] = data(reviewed)
        repo_source = "_system/sources/repositories/garden-code/context.md"
        project_source = "_system/sources/projects/garden-work/context.md"
        files[repo_source] = note("Reviewed repository source")
        files[project_source] = note("Reviewed project source")
        unbound = "_system/sources/projects/garden-tools/context.md"
        files[unbound] = note("Unbound source retained as authored content")
        graph = build_graph(files, reviewed=reviewed)
        targets = {graph["registry"]["nodes"][edge["target"]]["path"]
                   for edge in graph["registry"]["edges"] if edge["relation"] == "has imported context"}
        self.assertEqual(targets, {repo_source, project_source})
        self.assertEqual(graph["files"][unbound], files[unbound])

    def test_legacy_and_readable_context_ambiguity_is_rejected(self):
        for kind in ("Repository", "Project"):
            with self.subTest(kind=kind):
                files = {}
                repository = catalog(files)
                legacy = (f"repositories/imported/persona/{repository}.md" if kind == "Repository"
                          else "repositories/imported/projects/garden.md")
                domain = "repositories" if kind == "Repository" else "projects"
                files[legacy] = note("Retained source")
                files[f"_system/sources/{domain}/garden-tools/context.md"] = files[legacy]
                with self.assertRaisesRegex(ValueError, "Multiple imported context representations"):
                    build_graph(files)

    def test_unregistered_or_protected_support_does_not_create_relationships(self):
        unbound = "_system/sources/projects/unregistered/context.md"
        files = {unbound: note("Unregistered source")}
        catalog(files)
        graph = build_graph(files, protected_paths={"_system/sources/projects/garden-tools/context.md"})
        self.assertFalse(any(edge["relation"] == "has imported context" for edge in graph["registry"]["edges"]))
        self.assertEqual(graph["files"][unbound], files[unbound])

    def test_persona_support_keeps_repository_role_without_creating_project(self):
        files = {}
        repository = catalog(files, role="skills")
        source = "_system/sources/repositories/garden-tools/context.md"
        files[source] = note("Retained skills context")
        graph = build_graph(files)
        edges = [edge for edge in graph["registry"]["edges"] if edge["relation"] == "has imported context"]
        self.assertEqual(len(edges), 1)
        self.assertEqual(edges[0]["source"], repository)
        self.assertEqual(graph["summary"]["projects"], 0)

    def test_no_keyword_similarity_edges(self):
        files = {}
        conversation(files, "one", "Garden garden garden")
        conversation(files, "two", "Garden garden planning")
        result = build_graph(files)
        self.assertTrue(all(edge["relation"] == "has transcript evidence" for edge in result["registry"]["edges"]))
        paths = [row["path"] for row in result["registry"]["conversations"].values()]
        self.assertEqual(len(set(paths)), 2)

    def test_authored_text_survives_and_edited_managed_links_refuse(self):
        files = {}
        identity, _, _ = conversation(files)
        first = build_graph(files)
        path = first["registry"]["conversations"][identity]["path"]
        first["files"][path] += b"\nMy authored continuation note.\n"
        second = build_graph(first["files"], existing=first["registry"])
        self.assertTrue(second["files"][path].endswith(b"My authored continuation note.\n"))
        second["files"][path] = second["files"][path].replace(b"Related context", b"Edited relationship")
        with self.assertRaisesRegex(ValueError, "Managed graph section changed"):
            build_graph(second["files"], existing=second["registry"])

    def test_path_and_identity_conflicts_are_rejected(self):
        with self.assertRaises(ValueError):
            build_graph({"../escape.md": note()})
        files = {}
        _, source, _ = conversation(files)
        files[source] = data({"schema": "personal-context-visible-conversation/v1", "metadata": {"id": "different"}, "messages": []})
        with self.assertRaisesRegex(ValueError, "identity disagree"):
            build_graph(files)

    def test_protected_sources_and_targets_never_enter_graph(self):
        files = {}
        _, source, _ = conversation(files)
        with self.assertRaisesRegex(ValueError, "Protected source"):
            build_graph(files, protected_paths={source})
        with self.assertRaises(ValueError):
            build_graph({".metadata/export/inventory.age": b"encrypted"})

    def test_continuity_requires_matching_ordinary_evidence(self):
        with self.assertRaisesRegex(ValueError, "matching ordinary evidence"):
            build_graph({}, continuity={"threads": []})

    def test_authored_canonical_path_collision_is_refused(self):
        files = {}
        identity, _, _ = conversation(files)
        initial = build_graph(files)
        canonical = initial["registry"]["conversations"][identity]["path"]
        files[canonical] = note("An unrelated authored concept")
        with self.assertRaisesRegex(ValueError, "collides with an existing authored file"):
            build_graph(files)

    def test_canonical_basename_collision_with_adapter_uses_context_suffix(self):
        files = {}
        identity, _, _ = conversation(files, title="Rollout")
        result = build_graph(files)
        self.assertTrue(result["registry"]["conversations"][identity]["path"].endswith("/rollout-context.md"))
        self.assertEqual(result["files"], build_graph(result["files"], existing=result["registry"])["files"])

    def test_reversed_markers_and_malformed_registry_fail_cleanly(self):
        files = {}
        _, _, transcript = conversation(files)
        files[transcript] += (END + "\n" + START + "\n").encode()
        with self.assertRaisesRegex(ValueError, "Conflicting managed"):
            build_graph(files)
        for entry in ({"conversations": {digest("one"): None}}, {"generated": [None]}, {"managed": {"one.md": None}}, {"nodes": {"one": None}}):
            entry["format"] = "personal-context-knowledge-graph/v1"
            with self.assertRaises(ValueError):
                build_graph({}, existing=entry)

    def test_directory_links_rewrite_to_canonical_note(self):
        files = {}
        identity, _, _ = conversation(files)
        files["projects/imported.md"] = note() + f"\n[Conversation](../conversations/{identity}/)\n".encode()
        result = build_graph(files)
        canonical = result["registry"]["conversations"][identity]["path"]
        self.assertIn(("../" + canonical).encode(), result["files"]["projects/imported.md"])

    def test_unowned_markers_in_transcript_are_not_overwritten(self):
        files = {}
        _, _, transcript = conversation(files)
        files[transcript] += (START + "\nSource example\n" + END).encode()
        with self.assertRaisesRegex(ValueError, "Managed graph section changed"):
            build_graph(files)

    def test_unclosed_source_code_fence_cannot_hide_generated_navigation(self):
        files = {}
        _, _, transcript = conversation(files)
        files[transcript] += b"\n```python\n# Truncated source example\n"
        first = build_graph(files)
        renamed = first["moves"][transcript]
        self.assertTrue(first["files"][renamed].startswith(files[transcript]))
        self.assertIn(b"# Truncated source example\n\n```\n\n<!-- personal-context", first["files"][renamed])
        second = build_graph(first["files"], existing=first["registry"])
        self.assertEqual(first["files"], second["files"])


if __name__ == "__main__":
    unittest.main()
