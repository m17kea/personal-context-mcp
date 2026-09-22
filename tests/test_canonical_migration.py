"""Synthetic legacy data preservation and fail-closed canonical migration."""

import copy
import hashlib
import json
from pathlib import Path
import tempfile
import unittest

from personal_context_mcp import canonical_context as canonical
from personal_context_mcp import canonical_migration as migration
from personal_context_mcp import selective_export as transport


REPO = "repo-" + "a" * 64
NOW = "2026-09-21T12:00:00Z"


def encoded(value):
    return (json.dumps(value, sort_keys=True) + "\n").encode()


def legacy_note(kind="Reference", title="Synthetic note", body="# Synthetic note\n", **metadata):
    return canonical.render_note({"type": kind, "title": title, "status": "draft", **metadata}, body)


def fixture():
    row = {"id": REPO, "kind": "project", "role": "project", "name": "demo",
           "origin": "https://example.invalid/demo.git", "branch": "main", "commit": "b" * 40,
           "project_id": "demo", "dirty_count": 2, "untracked_count": 3}
    nodes = {
        REPO: {"type": "Repository", "path": "repositories/demo.md", "source_id": REPO},
        "project:demo": {"type": "Project", "path": "projects/demo.md", "source_id": "demo"},
    }
    reviews = [{"type": "Repository", "source_id": REPO, "name": "demo", "title": "Demo source", "adopt_sha256": "c" * 64},
               {"type": "Project", "source_id": "demo", "name": "demo"}]
    return {
        "index.md": b'---\nokf_version: "0.2"\n---\n# Legacy context\n',
        "projects/demo.md": legacy_note("Project", "Demo", "# Demo\n\nOwner-authored project purpose.\n",
                                        owner_extension={"verified": False, "values": [None, True, 9]}),
        "repositories/demo.md": legacy_note("Repository", "Demo source", "# Demo source\n\nOwner-authored restoration caveat.\n"),
        "_system/catalog/catalog.json": encoded({"format": "personal-context-repository-catalog/v1", "repositories": [row]}),
        "_system/graph/registry.json": encoded({"nodes": nodes, "reserved_nodes": copy.deepcopy(nodes),
                                               "managed": {}, "conversations": {}, "edges": []}),
        "_system/graph/reviewed-concepts.json": encoded({"format": "personal-context-graph-review/v1", "concepts": reviews}),
    }


class CanonicalMigrationTests(unittest.TestCase):
    def migrate(self, files, protected=()):
        # The fixture's root index is disposable, reviewed navigation. Other
        # pre-existing prose is deliberately not approved for replacement.
        reviews = {"index.md": hashlib.sha256(fixture()["index.md"]).hexdigest()}
        return migration.migrate_files(files, protected_paths=protected, now=NOW,
                                       reviewed_replacements=reviews)

    def test_catalog_identities_names_reviews_and_authored_metadata_survive(self):
        original = fixture()
        untouched = copy.deepcopy(original)
        result = self.migrate(original)
        self.assertEqual(untouched, original)
        self.assertTrue(result["validation"]["valid"])
        row = json.loads(original["_system/catalog/catalog.json"])["repositories"][0]
        self.assertEqual([row], canonical.catalog_document(result["files"])["repositories"])
        for path in ("projects/demo.md", "repositories/demo.md"):
            before, body = canonical.parse_note(original[path])
            after, migrated_body = canonical.parse_note(result["files"][path])
            self.assertEqual(body, migrated_body)
            self.assertEqual(before["title"], after["title"])
            self.assertEqual(after["pc_provenance"]["migration"]["source_sha256"], hashlib.sha256(original[path]).hexdigest())
        project, _ = canonical.parse_note(result["files"]["projects/demo.md"])
        self.assertEqual({"verified": False, "values": [None, True, 9]}, project["owner_extension"])
        self.assertEqual("project:demo", project["pc_id"])
        self.assertEqual({"id": "demo", "repository_ids": [REPO]}, project["pc_project"])
        repository, _ = canonical.parse_note(result["files"]["repositories/demo.md"])
        self.assertEqual(REPO, repository["pc_id"])
        self.assertEqual("c" * 64, repository["pc_provenance"]["name_review"]["adopt_sha256"])

    def test_authored_imported_context_merges_into_canonical_owner(self):
        files = fixture()
        source = "_system/sources/projects/demo/context.md"
        files[source] = legacy_note("Project", "Earlier project name", "# Original project\n\nKeep this specific owner constraint.\n",
                                    custom_evidence={"confidence": "unverified", "version": 3})
        result = self.migrate(files)
        self.assertNotIn(source, result["files"])
        metadata, body = canonical.parse_note(result["files"]["projects/demo.md"])
        self.assertIn("Keep this specific owner constraint.", body)
        self.assertIn("Owner-authored project purpose.", body)
        self.assertEqual(files[source], legacy_note("Project", "Earlier project name", "# Original project\n\nKeep this specific owner constraint.\n",
                                                  custom_evidence={"confidence": "unverified", "version": 3}))
        imported = metadata["pc_provenance"]["imported_sources"][0]
        self.assertEqual(source, imported["path"])
        self.assertEqual({"confidence": "unverified", "version": 3}, imported["metadata"]["custom_evidence"])

    def test_recognised_empty_import_stub_retires_without_redundant_body(self):
        files = fixture()
        source = "_system/sources/projects/demo/context.md"
        files[source] = legacy_note("Project", "Demo", "# Project\n\nRepository inventory is maintained in the [catalog](../../../catalog/catalog.json).[^repository-catalog]\n\nAdd goals and continuation notes here. Existing prose is preserved on registration.\n\n[^repository-catalog]: [Repository catalog](../../../catalog/catalog.json)\n")
        result = self.migrate(files)
        metadata, body = canonical.parse_note(result["files"]["projects/demo.md"])
        self.assertNotIn("## Imported context", body)
        self.assertEqual(1, len(metadata["pc_provenance"]["imported_sources"]))
        self.assertIn(source, result["retired"])

    def test_owner_prose_appended_to_stub_paragraph_is_not_discarded(self):
        files = fixture()
        files["_system/sources/projects/demo/context.md"] = legacy_note("Project", "Demo",
            "# Project\n\nAdd goals and continuation notes here. Owner requires offline search.\n")
        result = self.migrate(files)
        self.assertIn(b"Owner requires offline search.", result["files"]["projects/demo.md"])

    def test_protected_host_source_keeps_body_metadata_and_classification(self):
        files = fixture()
        source = "_system/sources/projects/quiet-project/host-project.md"
        body = '# Private host project\n\nSource project ID: "host-project-example"\n\nExact private source observation.\n'
        files[source] = legacy_note("Project", "Private host project", body, owner_annotation="Preserve this source annotation")
        files["_system/graph/continuity.json"] = encoded({"projects": [{"id": "host-project-example", "name": "Private host project", "position": 1}],
            "project_roots": [{"project_id": "host-project-example", "path": "/synthetic/host/path", "position": 0}], "threads": []})
        files["_system/catalog/host-projects.json"] = encoded({"projects": [{"host_project_id": "host-project-example", "repositories": []}]})
        result = self.migrate(files, {source})
        target = "projects/quiet-project-source.md"
        self.assertEqual({target}, result["protected_paths"])
        metadata, actual_body = canonical.parse_note(result["files"][target])
        self.assertEqual(body, actual_body)
        self.assertEqual("Reference", metadata["type"])
        self.assertEqual("Project", metadata["pc_provenance"]["source_type"])
        self.assertEqual("sensitive", metadata["pc_sensitivity"])
        self.assertEqual("Preserve this source annotation", metadata["owner_annotation"])
        self.assertEqual(0, metadata["pc_host_observation"]["roots"][0]["position"])
        self.assertNotIn(b"quiet-project-source", result["files"]["projects/index.md"])
        self.assertNotIn(b"Private host project", result["files"]["projects/index.md"])

    def test_six_imported_typed_concepts_keep_unknown_metadata_and_bodies(self):
        files = fixture()
        cases = [("personal", "memory-preferences", "Preference", "persona/memory-preferences.md"),
                 ("personal", "key-recovery", "Preference", "persona/key-recovery.md"),
                 ("activity", "monitoring", "Reference", "projects/activity/monitoring.md"),
                 ("idea", "product-goals", "Reference", "projects/idea/product-goals.md"),
                 ("idea", "supplier-enquiries", "Reference", "projects/idea/supplier-enquiries.md"),
                 ("memory-design", "storage-design", "Decision", "decisions/memory-design/storage-design.md")]
        for folder, name, kind, _target in cases:
            old = "persona/imported-context/" + folder + "/" + name + ".md"
            files[old] = legacy_note(kind, name, "# " + name + "\n\nDistinct authored prose.\n", tags=["synthetic"],
                                     generated={"at": NOW, "by": "synthetic-source"}, sources=[{"id": "owner", "resource": "Owner request recorded earlier"}])
        result = self.migrate(files)
        for folder, name, _kind, target in cases:
            old = "persona/imported-context/" + folder + "/" + name + ".md"
            before, body = canonical.parse_note(files[old])
            after, actual = canonical.parse_note(result["files"][target])
            self.assertEqual(body, actual)
            for key in ("type", "title", "tags", "generated", "sources"):
                self.assertEqual(before[key], after[key])

    def test_edited_managed_section_fails_closed_without_mutating_input(self):
        files = fixture()
        block = migration.START + "\nOriginal generated links.\n" + migration.END
        registry = json.loads(files["_system/graph/registry.json"])
        registry["managed"]["projects/demo.md"] = {"sha256": hashlib.sha256(block.encode()).hexdigest()}
        files["_system/graph/registry.json"] = encoded(registry)
        files["projects/demo.md"] += ("\n" + block.replace("Original", "Owner-edited")).encode()
        before = copy.deepcopy(files)
        with self.assertRaisesRegex(ValueError, "Edited generated"):
            self.migrate(files)
        self.assertEqual(before, files)

    def test_verified_managed_section_removed_and_relationships_rebuilt(self):
        files = fixture()
        block = migration.START + "\nOld generated section.\n" + migration.END
        registry = json.loads(files["_system/graph/registry.json"])
        registry["managed"]["projects/demo.md"] = {"sha256": hashlib.sha256(block.encode()).hexdigest()}
        registry["edges"] = [{"source": "project:demo", "target": REPO, "relation": "uses repository"}]
        files["_system/graph/registry.json"] = encoded(registry)
        files["projects/demo.md"] += ("\n" + block).encode()
        result = self.migrate(files)
        metadata, body = canonical.parse_note(result["files"]["projects/demo.md"])
        self.assertNotIn("Old generated section", body)
        self.assertNotIn(migration.START, body)
        self.assertIn("[Demo source](../repositories/demo.md)", body)
        self.assertEqual([{"target": "repositories/demo.md", "relation": "uses repository"}], metadata["pc_relations"])

    def test_remigration_of_canonical_files_is_exact_and_idempotent(self):
        first = self.migrate(fixture())
        second = migration.migrate_files(first["files"], protected_paths=first["protected_paths"], now=NOW)
        self.assertEqual(first["files"], second["files"])
        self.assertEqual(first["protected_paths"], second["protected_paths"])
        self.assertEqual({}, second["moves"])
        self.assertEqual([], second["retired"])

    def test_collision_stops_before_candidate_publication(self):
        files = fixture()
        files["persona/imported-context/personal/preferences.md"] = legacy_note("Preference", "Imported preference", "Keep the first preference.\n")
        files["persona/preferences.md"] = legacy_note("Preference", "Existing preference", "Keep the other preference.\n")
        with tempfile.TemporaryDirectory() as temporary:
            base = Path(temporary)
            inputs = base / "inputs"
            inputs.mkdir(mode=0o700)
            entries = []
            for ordinal, (path, content) in enumerate(files.items()):
                source = inputs / str(ordinal)
                source.write_bytes(content)
                source.chmod(0o600)
                entries.append({"source": source, "path": path, "group": "synthetic", "sensitivity": "ordinary"})
            legacy = base / "legacy"
            transport.export_files(entries, legacy)
            before = {p.relative_to(legacy).as_posix(): p.read_bytes() for p in legacy.rglob("*") if p.is_file()}
            destination = base / "candidate"
            with self.assertRaisesRegex(ValueError, "collision"):
                migration.prepare_migration(legacy, destination)
            self.assertFalse(destination.exists())
            self.assertEqual(before, {p.relative_to(legacy).as_posix(): p.read_bytes() for p in legacy.rglob("*") if p.is_file()})

    def test_authored_profile_setup_guides_and_indexes_require_exact_review(self):
        files = fixture()
        authored = {
            "persona/imported-profile.md": "Owner-specific profile prose.",
            "agents/imported-setup.md": "Owner-specific agent setup instruction.",
            "persona/overview.md": "Owner-specific overview text.",
            "README.md": "Owner-specific introduction.",
            "AGENTS.md": "Owner-specific global instruction.",
        }
        for path, prose in authored.items():
            files[path] = legacy_note("Reference", "Owner annotation", "# Owner annotation\n\n" + prose + "\n",
                                     source_extension={"original_path": path})
        files["tasks/index.md"] = b"# Tasks\n\nOwner-specific task index introduction.\n"
        files["_system/preferences/codex.json"] = encoded({"preferences": {"model": "synthetic-model"}, "restore": "review-and-merge"})
        before = copy.deepcopy(files)
        with self.assertRaisesRegex(ValueError, "review"):
            self.migrate(files)
        self.assertEqual(before, files)
        reviews = {path: hashlib.sha256(data).hexdigest() for path, data in files.items()
                   if path in authored or path in ("index.md", "tasks/index.md")}
        result = migration.migrate_files(files, now=NOW, reviewed_replacements=reviews)
        self.assertTrue(result["validation"]["valid"])
        self.assertEqual(before, files)

    def test_old_review_cannot_authorize_new_authored_guide_revision(self):
        files = fixture()
        files["README.md"] = legacy_note(body="# Earlier reviewed guide\n")
        reviews = {"index.md": hashlib.sha256(files["index.md"]).hexdigest(),
                   "README.md": hashlib.sha256(files["README.md"]).hexdigest()}
        files["README.md"] += b"\nOwner made a new edit after review.\n"
        before = copy.deepcopy(files)
        with self.assertRaisesRegex(ValueError, "review"):
            migration.migrate_files(files, now=NOW, reviewed_replacements=reviews)
        self.assertEqual(before, files)


if __name__ == "__main__":
    unittest.main()
