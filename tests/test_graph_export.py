"""Synthetic privacy and preservation boundaries for staged graph exports."""

import hashlib
import json
import os
from pathlib import Path
import stat
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

from personal_context_mcp import graph_export as graph
from personal_context_mcp import selective_export as transport


class FakeCipher:
    """Test framing only; deliberately not a cryptographic implementation."""

    recipient = "age1" + "q" * 58

    def encrypt(self, data):
        return b"SYNTHETIC:" + data[::-1]

    def decrypt(self, data):
        if not data.startswith(b"SYNTHETIC:"):
            raise ValueError("Invalid synthetic payload")
        return data[10:][::-1]


def encoded(value):
    return (json.dumps(value, ensure_ascii=False, indent=2) + "\n").encode()


def visible(identity, text="Build a synthetic garden planner"):
    return encoded({"schema": "personal-context-visible-conversation/v1",
                    "metadata": {"id": identity},
                    "messages": [{"role": "user", "text": text}]})


def evidence_path(identity):
    digest = hashlib.sha256(identity.encode()).hexdigest()
    return f"_system/sources/conversations/{digest}/rollout.json"


def continuity(threads, projects=None, roots=None):
    return {"schema": "personal-context-host-continuity/v1", "threads": threads,
            "projects": projects or [], "project_roots": roots or []}


class OrdinaryContinuityTests(unittest.TestCase):
    def test_only_ordinary_present_identities_and_allowed_fields_are_projected(self):
        files = {evidence_path("present"): visible("present")}
        result = graph.ordinary_continuity(files, continuity([
            {"id": "present", "title": "Garden planner", "archived": False,
             "updated_at": 123, "unused_source_value": "must not be copied"},
            {"id": "excluded", "title": "Held source title"},
        ]))
        self.assertEqual(result["threads"], [{"id": "present", "title": "Garden planner",
                                               "archived": False, "updated_at": 123}])
        self.assertNotIn("Held source title", json.dumps(result))
        self.assertNotIn("unused_source_value", json.dumps(result))

    def test_private_medical_financial_intimate_and_secret_metadata_are_withheld(self):
        rows = [
            {"id": "marked", "title": "Plain title", "pc_sensitivity": "private"},
            {"id": "medical", "title": "My diagnosis and treatment"},
            {"id": "financial", "title": "My mortgage review"},
            {"id": "intimate", "title": "Keep this between us"},
            {"id": "secret", "title": "Plain title", "access_token": "ghp_" + "A" * 32},
        ]
        files = {evidence_path(row["id"]): visible(row["id"]) for row in rows}
        self.assertEqual(graph.ordinary_continuity(files, continuity(rows))["threads"], [])

    def test_projects_require_known_catalog_binding_and_roots_inherit_row_gate(self):
        files = {"_system/catalog/host-projects.json": encoded({"projects": [
            {"host_project_id": "garden"}, {"host_project_id": "held"}]})}
        result = graph.ordinary_continuity(files, continuity([], [
            {"id": "garden", "name": "Garden planner"},
            {"id": "held", "name": "My medical history"},
            {"id": "absent", "name": "Absent catalog record"},
        ], [
            {"project_id": "garden", "path": "/synthetic/garden"},
            {"project_id": "garden", "path": "/synthetic/held", "classification": "private"},
            {"project_id": "held", "path": "/synthetic/medical"},
            {"project_id": "absent", "path": "/synthetic/absent"},
        ]))
        self.assertEqual(result["projects"], [{"id": "garden", "name": "Garden planner"}])
        self.assertEqual(result["project_roots"], [{"project_id": "garden", "path": "/synthetic/garden"}])

    def test_duplicate_identity_is_ambiguous_and_unknown_schema_is_not_projected(self):
        files = {evidence_path("present"): visible("present")}
        with self.assertRaisesRegex(ValueError, "Ambiguous"):
            graph.ordinary_continuity(files, continuity([
                {"id": "present", "title": "One"}, {"id": "present", "title": "Two"}]))
        self.assertIsNone(graph.ordinary_continuity(files, {"schema": "unknown"}))


class GraphExportTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.base = Path(self.temporary.name)
        self.sources = self.base / "sources"
        self.sources.mkdir(mode=0o700)
        self.repository = self.base / "source-repository"
        self.destination = self.base / "graph-export"
        self.public = self.base / "public-code"
        self.public.mkdir(mode=0o700)
        self.cipher = FakeCipher()
        self.identity = "synthetic-ordinary-session"
        self.digest = hashlib.sha256(self.identity.encode()).hexdigest()
        self.ordinary_path = f"conversations/{self.digest}/rollout.md"
        self.sensitive_path = "persona/synthetic-protected-consultation.md"
        self.sensitive = b"---\ntype: Reference\npc_sensitivity: sensitive\n---\nMy diagnosis remains local.\n"
        self.index = continuity([
            {"id": self.identity, "title": "Garden planner", "archived": False},
            {"id": "excluded-session", "title": "Excluded source subject"},
            {"id": "sensitive-session", "title": "My medical history"},
        ])
        self.entries = []
        self.add("index.md", b'---\nokf_version: "0.2"\n---\n# Synthetic context\n')
        self.add(self.ordinary_path, b"---\ntype: Conversation\n---\n# Source evidence\n\nBuild a garden planner.\n")
        self.add(evidence_path(self.identity), visible(self.identity))
        self.add(self.sensitive_path, self.sensitive, "sensitive")
        self.add("_system/sources/codex-index.json", encoded(self.index), "sensitive")
        transport.export_files(self.entries, self.repository, self.cipher, self.public)

    def add(self, path, data, sensitivity="ordinary"):
        source = self.sources / str(len(self.entries))
        source.write_bytes(data)
        source.chmod(0o600)
        self.entries.append({"source": source, "path": path,
                             "sensitivity": sensitivity, "group": "synthetic"})

    def export(self, destination=None):
        return graph.graph_export(self.repository, destination or self.destination,
                                  self.cipher, self.public)

    def consolidation_source(self):
        """Build a fresh synthetic export with overlapping adapter observations."""
        messages = [
            {"id": "question-one", "role": "user", "text": "Plan three garden beds.", "ordinal": 1},
            {"id": "answer-one", "role": "assistant", "text": "The three beds fit beside the shed.", "ordinal": 2},
            {"id": "question-two", "role": "user", "text": "Keep a path between the beds.", "ordinal": 3},
        ]
        source_path = evidence_path(self.identity)
        first = next(entry for entry in self.entries if entry["path"] == source_path)
        first["source"].write_bytes(encoded({"schema": "personal-context-visible-conversation/v1",
            "metadata": {"id": self.identity, "source_format": "codex-rollout-jsonl"},
            "messages": messages}))
        second_path = source_path.rsplit("/", 1)[0] + "/history-projection.json"
        self.add(second_path, encoded({"schema": "personal-context-visible-conversation/v1",
            "metadata": {"id": self.identity, "source_format": "codex-thread-history-projection"},
            "messages": [dict(message, source_table="thread_items") for message in messages[:2]]}))
        self.add(f"conversations/{self.digest}/history-projection.md",
                 b"---\ntype: Conversation\n---\n# Projection evidence\n\nRetained adapter presentation.\n")
        repository = self.base / "consolidation-source"
        transport.export_files(self.entries, repository, self.cipher, self.public)
        return repository, messages

    @staticmethod
    def snapshot(root):
        return {p.relative_to(root).as_posix(): (p.read_bytes(), stat.S_IMODE(p.stat().st_mode))
                for p in root.rglob("*") if p.is_file()}

    def test_real_builder_renames_without_mutation_and_protected_content_roundtrips(self):
        before = self.snapshot(self.repository)
        report = self.export()
        self.assertFalse(report["source_modified"])
        self.assertFalse(report["published"])
        self.assertEqual(self.snapshot(self.repository), before)
        self.assertFalse((self.destination / self.ordinary_path).exists())
        registry = json.loads((self.destination / "_system/graph/registry.json").read_bytes())
        canonical = registry["conversations"][self.digest]["path"]
        self.assertIn("garden-planner", canonical)
        self.assertTrue((self.destination / canonical).is_file())
        projected = json.loads((self.destination / "_system/graph/continuity.json").read_bytes())
        self.assertEqual(projected["threads"], self.index["threads"][:1])
        self.assertFalse((self.destination / self.sensitive_path).exists())
        self.assertFalse((self.destination / "_system/sources/codex-index.json").exists())
        public_bytes = b"\n".join(data for data, _ in self.snapshot(self.destination).values())
        for value in (self.sensitive, self.sensitive_path.encode(), b"Excluded source subject",
                      b"excluded-session", b"sensitive-session", b"My medical history"):
            self.assertNotIn(value, public_bytes)
        transport.verify_export(self.destination, self.cipher)
        restored = self.base / "restored"
        transport.import_files(self.destination, restored, self.cipher, self.public)
        self.assertEqual((restored / self.sensitive_path).read_bytes(), self.sensitive)
        self.assertEqual(json.loads((restored / "_system/sources/codex-index.json").read_bytes()), self.index)

    def test_authored_supplement_is_preserved_and_archives_are_not_crawled(self):
        authored = self.repository / "persona/authored.md"
        authored.parent.mkdir(mode=0o700, exist_ok=True)
        data = b"---\ntype: Preference\ncustom_field: keep-me\n---\n# Authored note\n\nKeep the garden simple.\n"
        authored.write_bytes(data)
        for directory in (".git", "_system/recovery", "_system/snapshots/old"):
            path = self.repository / directory
            path.mkdir(mode=0o700, parents=True, exist_ok=True)
            (path / "ignored.md").write_text("pc_sensitivity: sensitive\n")
        self.export()
        self.assertEqual((self.destination / "persona/authored.md").read_bytes(), data)
        self.assertEqual(authored.read_bytes(), data)
        self.assertFalse((self.destination / ".git").exists())
        self.assertFalse((self.destination / "_system/recovery").exists())
        self.assertFalse((self.destination / "_system/snapshots").exists())

    def test_repeated_export_keeps_names_and_ordinary_bytes_stable(self):
        self.export()
        before = self.snapshot(self.destination)
        repeated = self.base / "repeated"
        report = graph.graph_export(self.destination, repeated, self.cipher, self.public)
        self.assertEqual(report["renamed_paths"], 0)
        self.assertEqual(self.snapshot(self.destination), before)
        for path, (data, _) in before.items():
            if not path.startswith(".metadata/export/"):
                self.assertEqual((repeated / path).read_bytes(), data, path)
        transport.verify_export(repeated, self.cipher)

    def test_changed_owned_source_invalidates_export_before_builder(self):
        (self.repository / self.ordinary_path).write_text("An unreviewed source change")
        with patch("personal_context_mcp.knowledge_graph.build_graph") as builder:
            with self.assertRaises(ValueError):
                self.export()
            builder.assert_not_called()
        self.assertFalse(self.destination.exists())

    def test_existing_destination_and_public_or_source_overlap_do_not_overwrite(self):
        self.destination.mkdir(mode=0o700)
        sentinel = self.destination / "authored.md"
        sentinel.write_text("Preserve existing destination")
        with self.assertRaises(ValueError):
            self.export()
        self.assertEqual(sentinel.read_text(), "Preserve existing destination")
        for destination in (self.public / "leak", self.repository / "nested", self.repository):
            with self.subTest(destination=destination.name):
                with self.assertRaises(ValueError):
                    self.export(destination)

    def test_supplementary_sensitive_or_unsafe_files_fail_without_publication(self):
        source = self.repository / "supplement.md"
        for data in (b"My diagnosis remains local.\n", b"pc_sensitivity: private\n"):
            with self.subTest(data=data):
                source.write_bytes(data)
                with self.assertRaisesRegex(ValueError, "sensitivity review"):
                    self.export()
                self.assertFalse(self.destination.exists())
        source.unlink()
        source.symlink_to(self.sources / "0")
        with self.assertRaises((ValueError, OSError)):
            self.export()
        source.unlink()
        os.link(self.sources / "0", source)
        with self.assertRaises(ValueError):
            self.export()
        self.assertFalse(self.destination.exists())

    def test_generated_sensitive_paths_content_and_protected_overlap_are_rejected(self):
        def builder(files, **kwargs):
            return {"files": dict(files), "registry": {}, "moves": {}, "summary": {}}

        cases = [
            ("notes/generated.md", b"My medical history"),
            ("notes/My diagnosis.md", b"Ordinary body"),
            (self.sensitive_path, b"Do not shadow protected content"),
            ("../escaped.md", b"Ordinary body"),
        ]
        for path, data in cases:
            def inject(files, **kwargs):
                result = builder(files, **kwargs)
                result["files"][path] = data
                return result
            with self.subTest(path=path), patch("personal_context_mcp.knowledge_graph.build_graph", side_effect=inject):
                with self.assertRaises(ValueError):
                    self.export()
                self.assertFalse(self.destination.exists())

    def test_plaintext_scratch_inside_git_is_refused_and_removed(self):
        temporary_parent = self.base / "git-temporary"
        (temporary_parent / ".git").mkdir(parents=True)
        (temporary_parent / ".git/HEAD").write_text("ref: refs/heads/synthetic\n")
        original = tempfile.TemporaryDirectory
        def redirected(**kwargs):
            return original(dir=temporary_parent, **kwargs)
        with patch.object(graph.tempfile, "TemporaryDirectory", side_effect=redirected):
            with self.assertRaisesRegex(ValueError, "outside Git"):
                self.export()
        self.assertEqual(sorted(p.name for p in temporary_parent.iterdir()), [".git"])
        self.assertFalse(self.destination.exists())

    def reviewed(self, **extra):
        path = self.base / "reviewed-concepts.json"
        value = {"format": "personal-context-graph-review/v1", "concepts": [{
            "type": "Conversation", "source_id": self.identity,
            "name": "garden-planning", "title": "Garden planning", **extra}]}
        path.write_bytes(encoded(value))
        path.chmod(0o600)
        return path, value

    def test_reviewed_export_preserves_authored_revision_and_roundtrips(self):
        path = "conversations/garden-planning/garden-planning.md"
        original = (b'---\ntype: Conversation\ncustom_owner_field: retained\n---\n'
                    b'# Garden planning\n\nThe owner chose raised beds.\n')
        authored = self.repository / path
        authored.parent.mkdir(mode=0o700, parents=True)
        authored.write_bytes(original)
        authored.chmod(0o600)
        review, _ = self.reviewed(adopt_sha256=hashlib.sha256(original).hexdigest())
        before = self.snapshot(self.repository)
        graph.graph_export(self.repository, self.destination, self.cipher, self.public, review)
        self.assertEqual(before, self.snapshot(self.repository))
        self.assertTrue((self.destination / path).read_bytes().startswith(original))
        self.assertEqual((self.destination / "_system/graph/reviewed-concepts.json").read_bytes(), review.read_bytes())
        transport.verify_export(self.destination, self.cipher)
        restored = self.base / "reviewed-restored"
        transport.import_files(self.destination, restored, self.cipher, self.public)
        self.assertEqual((restored / path).read_bytes(), (self.destination / path).read_bytes())
        self.assertEqual((restored / self.sensitive_path).read_bytes(), self.sensitive)
        for suffix, current_review in (("implicit", None), ("explicit", review)):
            repeated = self.base / suffix
            graph.graph_export(self.destination, repeated, self.cipher, self.public, current_review)
            for rel, (data, _) in self.snapshot(self.destination).items():
                if not rel.startswith(".metadata/export/"):
                    self.assertEqual((repeated / rel).read_bytes(), data, rel)

    def test_reviewed_project_repository_indentless_sources_survive_export_and_repeat(self):
        repository_id = "repo-" + hashlib.sha256(b"synthetic-garden-tools").hexdigest()
        project_path, repository_path = "projects/garden-planning.md", "repositories/garden-tools.md"
        catalog_path = "_system/catalog/catalog.json"
        catalog = encoded({"format": "personal-context-repository-catalog/v1", "repositories": [{
            "id": repository_id, "name": "Garden tools", "role": "project", "kind": "project", "project_id": "garden"}]})
        project_note = (b'---\ntype: Project\ntitle: "Garden planning"\npc_project_id: "garden"\n'
                        b'sources:\n- type: Repository\n  resource: "../repositories/garden-tools.md"\n'
                        b'  description: "Owner-curated repository association."\n'
                        b'- type: Reference\n  resource: "../_system/catalog/catalog.json"\n'
                        b'custom_owner_field: "Keep this exact punctuation: [beds], paths."\n---\n\n'
                        b'# Garden planning\n\nThe owner chose three raised beds and a wide path.\n')
        repository_note = ('---\ntype: Repository\ntitle: "Garden tools"\npc_repository_id: "' + repository_id + '"\n'
                           'sources: # Preserve this comment and indentless sequence.\n'
                           '- type: Project\n  resource: "../projects/garden-planning.md"\n'
                           '  description: "Owner-curated project association."\n'
                           'custom_owner_field: "Keep the tool inventory here."\n---\n\n'
                           '# Garden tools\n\nThe repository contains the garden planner implementation.\n').encode()
        for path, data in ((catalog_path, catalog), (project_path, project_note), (repository_path, repository_note)):
            self.add(path, data)
        selected = {"index.md", catalog_path, project_path, repository_path}
        repository = self.base / "project-review-source"
        transport.export_files([entry for entry in self.entries if entry["path"] in selected],
                               repository, public_root=self.public)
        review = self.base / "project-repository-review.json"
        review_bytes = encoded({"format": "personal-context-graph-review/v1", "concepts": [
            {"type": "Project", "source_id": "garden", "name": "garden-planning", "title": "Garden planning",
             "adopt_sha256": hashlib.sha256(project_note).hexdigest()},
            {"type": "Repository", "source_id": repository_id, "name": "garden-tools", "title": "Garden tools",
             "adopt_sha256": hashlib.sha256(repository_note).hexdigest()}]})
        review.write_bytes(review_bytes)
        review.chmod(0o600)
        before = self.snapshot(repository)
        report = graph.graph_export(repository, self.destination, public_root=self.public, reviewed_concepts=review)
        self.assertFalse(report["source_modified"])
        self.assertFalse(report["published"])
        self.assertEqual(before, self.snapshot(repository))
        self.assertEqual(review_bytes, review.read_bytes())
        project_export = (self.destination / project_path).read_bytes()
        repository_export = (self.destination / repository_path).read_bytes()
        self.assertTrue(project_export.startswith(project_note))
        self.assertTrue(repository_export.startswith(repository_note))
        self.assertIn(b"- Uses repository: [Garden tools](../repositories/garden-tools.md)", project_export)
        self.assertIn(b"- Repository for: [Garden planning](../projects/garden-planning.md)", repository_export)
        self.assertIn(b"[source /repositories/0/project_id](../_system/catalog/catalog.json)", project_export)
        self.assertEqual(catalog, (self.destination / catalog_path).read_bytes())
        registry = json.loads((self.destination / "_system/graph/registry.json").read_bytes())
        self.assertEqual(project_path, registry["nodes"]["project:garden"]["path"])
        self.assertEqual(repository_path, registry["nodes"][repository_id]["path"])
        self.assertEqual([{"source": "project:garden", "target": repository_id, "relation": "uses repository",
                          "provenance": {"path": catalog_path, "pointer": "/repositories/0/project_id"}}], registry["edges"])
        self.assertIn(project_path, registry["managed"])
        self.assertIn(repository_path, registry["managed"])
        transport.verify_export(self.destination)
        exported = self.snapshot(self.destination)
        repeated = self.base / "project-review-repeated"
        repeat_report = graph.graph_export(self.destination, repeated, public_root=self.public)
        self.assertEqual(0, repeat_report["renamed_paths"])
        self.assertEqual(exported, self.snapshot(repeated))
        self.assertEqual(exported, self.snapshot(self.destination))
        self.assertEqual(before, self.snapshot(repository))
        transport.verify_export(repeated)

    def test_unrequested_retained_review_cannot_authorize_adoption(self):
        review, _ = self.reviewed()
        evidence = self.repository / "_system/graph/reviewed-concepts.json"
        # A saved review is not even an indexed source in this fixture. The
        # exporter must not discover/replay it as an instruction on its own.
        evidence.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
        evidence.write_bytes(review.read_bytes())
        evidence.chmod(0o600)
        self.export()
        registry = json.loads((self.destination / "_system/graph/registry.json").read_bytes())
        self.assertEqual(registry["conversations"][self.digest]["folder"], "garden-planner")

    def test_invalid_review_is_rejected_before_destination_creation(self):
        before = self.snapshot(self.repository)
        review, document = self.reviewed()
        for contents in (b"invalid JSON", encoded({**document, "concepts": [{
            "type": "Conversation", "source_id": "absent", "name": "unknown"}]}),
                         encoded({**document, "concepts": [{
            "type": "Conversation", "source_id": self.identity, "name": "garden",
            "title": "My medical history"}]})):
            review.write_bytes(contents)
            with self.subTest(contents=contents), self.assertRaises(ValueError):
                graph.graph_export(self.repository, self.destination, self.cipher, self.public, review)
            self.assertFalse(self.destination.exists())
            self.assertEqual(before, self.snapshot(self.repository))

    def test_review_symlink_is_rejected_without_export(self):
        review, _ = self.reviewed()
        alias = self.base / "review-link.json"
        alias.symlink_to(review)
        with self.assertRaises((ValueError, OSError)):
            graph.graph_export(self.repository, self.destination, self.cipher, self.public, alias)
        self.assertFalse(self.destination.exists())

    def test_different_retained_review_requires_reconciliation(self):
        review, document = self.reviewed()
        graph.graph_export(self.repository, self.destination, self.cipher, self.public, review)
        document["concepts"][0]["name"] = "renamed-garden"
        review.write_bytes(encoded(document))
        repeated = self.base / "conflicting-review"
        with self.assertRaisesRegex(ValueError, "retained review"):
            graph.graph_export(self.destination, repeated, self.cipher, self.public, review)
        self.assertFalse(repeated.exists())

    def test_cli_uses_explicit_review_without_touching_source(self):
        ordinary = self.base / "ordinary-repository"
        transport.export_files([entry for entry in self.entries if entry["sensitivity"] == "ordinary"],
                               ordinary, public_root=self.public)
        review, _ = self.reviewed()
        before = self.snapshot(ordinary)
        result = subprocess.run([sys.executable, "-m", "personal_context_mcp", "context", "graph-export",
                                 "--repository", str(ordinary), "--destination", str(self.destination),
                                 "--public-root", str(self.public), "--reviewed-concepts", str(review)],
                                capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertFalse(json.loads(result.stdout)["source_modified"])
        self.assertEqual(before, self.snapshot(ordinary))
        self.assertTrue((self.destination / "conversations/garden-planning/garden-planning.md").is_file())

    def test_cli_reexport_is_byte_identical_across_python_hash_seeds(self):
        for identity, title in (("seed-session-a", "Arrange garden paths"), ("seed-session-z", "Zone garden beds")):
            digest = hashlib.sha256(identity.encode()).hexdigest()
            self.add(evidence_path(identity), visible(identity, title))
            self.add(f"conversations/{digest}/rollout.md",
                     ("---\ntype: Conversation\n---\n# Synthetic evidence\n\n" + title + "\n").encode())
        ordinary = self.base / "hash-seed-source"
        transport.export_files([entry for entry in self.entries if entry["sensitivity"] == "ordinary"],
                               ordinary, public_root=self.public)
        source_before = self.snapshot(ordinary)
        repeated = self.base / "hash-seed-reexport"
        command = [sys.executable, "-m", "personal_context_mcp", "context", "graph-export",
                   "--public-root", str(self.public), "--consolidate-conversations"]
        for seed, repository, destination in (("11", ordinary, self.destination),
                                              ("97", self.destination, repeated)):
            result = subprocess.run(command + ["--repository", str(repository), "--destination", str(destination)],
                                    env={**os.environ, "PYTHONHASHSEED": seed}, capture_output=True, text=True)
            self.assertEqual(0, result.returncode, result.stderr)
            self.assertFalse(json.loads(result.stdout)["source_modified"])
        registry = json.loads((self.destination / "_system/graph/registry.json").read_bytes())
        canonical = {identity: node for identity, node in registry["nodes"].items()
                     if node["type"] in {"Conversation", "Project", "Repository"}}
        self.assertEqual(3, len(canonical))
        self.assertEqual({"Conversation"}, {node["type"] for node in canonical.values()})
        self.assertEqual(3, len(registry["session_classifications"]))
        self.assertEqual(source_before, self.snapshot(ordinary))
        # Both exports are ordinary-only, so compare the complete file trees,
        # including the registry and unencrypted transport manifest/index. A
        # JSON-value comparison would miss nondeterministic serialized bytes.
        self.assertEqual(self.snapshot(self.destination), self.snapshot(repeated))
        transport.verify_export(self.destination)
        transport.verify_export(repeated)

    def test_consolidated_export_preserves_sources_and_sensitive_roundtrip(self):
        repository, messages = self.consolidation_source()
        before = self.snapshot(repository)
        report = graph.graph_export(repository, self.destination, self.cipher, self.public,
                                    consolidate_conversations=True)
        self.assertEqual(before, self.snapshot(repository))
        self.assertFalse(report["source_modified"])
        self.assertFalse(report["published"])
        self.assertEqual(report["consolidation"]["sessions"], 1)
        self.assertEqual(report["consolidation"]["ordering_needs_review"], 0)
        registry = json.loads((self.destination / "_system/graph/registry.json").read_bytes())
        concept = registry["conversations"][self.digest]
        folder = concept["folder"]
        transcript_path = f"conversations/{folder}/transcript.md"
        visible_notes = sorted(path.relative_to(self.destination).as_posix()
                               for path in (self.destination / "conversations").rglob("*.md"))
        self.assertEqual(visible_notes, sorted([concept["path"], transcript_path]))
        transcript = (self.destination / transcript_path).read_text()
        positions = []
        for message in messages:
            self.assertEqual(transcript.count(message["text"]), 1)
            positions.append(transcript.index(message["text"]))
        self.assertEqual(positions, sorted(positions))
        evidence_root = f"_system/sources/conversations/{folder}"
        for adapter in ("rollout", "history-projection"):
            old = f"_system/sources/conversations/{self.digest}/{adapter}.json"
            self.assertEqual((self.destination / evidence_root / (adapter + ".json")).read_bytes(), before[old][0])
            old_md = f"conversations/{self.digest}/{adapter}.md"
            self.assertEqual((self.destination / evidence_root / (adapter + ".md")).read_bytes(), before[old_md][0])
        verification = json.loads((self.destination / evidence_root / "verification.json").read_bytes())
        self.assertEqual(verification["verification"]["observation_count"], 5)
        self.assertEqual(verification["verification"]["record_count"], 3)
        self.assertEqual(verification["verification"]["merged_observations"], 2)
        self.assertTrue(verification["verification"]["coverage_complete"])
        self.assertTrue(verification["verification"]["verified_order"])
        self.assertEqual(sum(len(record["observations"]) for record in verification["records"]), 5)
        self.assertTrue(all("text" not in record for record in verification["records"]))
        self.assertEqual({item["path"] for item in verification["sources"]}, {
            evidence_root + "/rollout.json", evidence_root + "/history-projection.json"})
        self.assertFalse((self.destination / self.sensitive_path).exists())
        exported_bytes = b"\n".join(data for data, _ in self.snapshot(self.destination).values())
        for private in (self.sensitive, self.sensitive_path.encode(), b"My medical history", b"sensitive-session"):
            self.assertNotIn(private, exported_bytes)
        transport.verify_export(self.destination, self.cipher)
        restored = self.base / "consolidated-restored"
        transport.import_files(self.destination, restored, self.cipher, self.public)
        self.assertEqual((restored / self.sensitive_path).read_bytes(), self.sensitive)
        self.assertEqual((restored / transcript_path).read_text(), transcript)

    def test_consolidated_export_repeats_stably_without_repeating_the_flag(self):
        repository, _ = self.consolidation_source()
        graph.graph_export(repository, self.destination, self.cipher, self.public,
                           consolidate_conversations=True)
        before = self.snapshot(self.destination)
        repeated = self.base / "consolidated-repeated"
        report = graph.graph_export(self.destination, repeated, self.cipher, self.public)
        self.assertEqual(report["consolidation"]["sessions"], 1)
        self.assertEqual(report["renamed_paths"], 0)
        self.assertEqual(before, self.snapshot(self.destination))
        for path, (data, mode) in before.items():
            if not path.startswith(".metadata/export/"):
                self.assertEqual((repeated / path).read_bytes(), data, path)
                self.assertEqual(stat.S_IMODE((repeated / path).stat().st_mode), mode, path)
        transport.verify_export(repeated, self.cipher)

    def test_edit_to_consolidated_transcript_stops_before_new_destination(self):
        repository, _ = self.consolidation_source()
        graph.graph_export(repository, self.destination, self.cipher, self.public,
                           consolidate_conversations=True)
        transcript = next((self.destination / "conversations").rglob("transcript.md"))
        transcript.write_bytes(transcript.read_bytes() + b"\nUser-added observation; preserve it.\n")
        before = self.snapshot(self.destination)
        repeated = self.base / "edited-transcript-export"
        with self.assertRaises(ValueError):
            graph.graph_export(self.destination, repeated, self.cipher, self.public)
        self.assertFalse(repeated.exists())
        self.assertEqual(before, self.snapshot(self.destination))

    def test_consolidated_transcript_privacy_gate_stops_generated_sensitive_text(self):
        repository, _ = self.consolidation_source()
        before = self.snapshot(repository)
        with patch("personal_context_mcp.conversation_transcript.render_transcript",
                   return_value=b"---\ntype: Reference\n---\nMy diagnosis must remain local.\n"):
            with self.assertRaisesRegex(ValueError, "sensitivity review"):
                graph.graph_export(repository, self.destination, self.cipher, self.public,
                                   consolidate_conversations=True)
        self.assertFalse(self.destination.exists())
        self.assertEqual(before, self.snapshot(repository))

    def test_cli_consolidates_into_one_transcript_without_source_mutation(self):
        self.consolidation_source()
        ordinary = self.base / "ordinary-consolidation-source"
        transport.export_files([entry for entry in self.entries if entry["sensitivity"] == "ordinary"],
                               ordinary, public_root=self.public)
        before = self.snapshot(ordinary)
        result = subprocess.run([sys.executable, "-m", "personal_context_mcp", "context", "graph-export",
                                 "--repository", str(ordinary), "--destination", str(self.destination),
                                 "--public-root", str(self.public), "--consolidate-conversations"],
                                capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stderr)
        report = json.loads(result.stdout)
        self.assertEqual(report["consolidation"]["sessions"], 1)
        self.assertEqual(report["consolidation"]["ordering_needs_review"], 0)
        self.assertNotIn("Plan three garden beds", result.stdout)
        self.assertEqual(before, self.snapshot(ordinary))
        transcripts = list((self.destination / "conversations").rglob("transcript.md"))
        self.assertEqual(len(transcripts), 1)
        self.assertEqual(transcripts[0].read_text().count("\nPlan three garden beds.\n"), 1)
        transport.verify_export(self.destination)


if __name__ == "__main__":
    unittest.main()
