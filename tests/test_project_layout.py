"""Project folders preserve canonical authority, evidence and privacy."""

import copy
import json
from pathlib import Path
import tempfile
import unittest

from personal_context_mcp import canonical_context as canonical
from personal_context_mcp import project_layout as layout
from personal_context_mcp import selective_export as transport
from personal_context_mcp.canonical_migration import _load
from personal_context_mcp.plugin_runtime import requirement_document


REPO = "repo-" + "a" * 64


def note(section, kind, identity, body, **metadata):
    return canonical.render_note({"type": kind, "title": "Synthetic " + kind,
                                  "pc_schema_version": 2, "pc_id": identity,
                                  "pc_section": section, "pc_sensitivity": "ordinary",
                                  **metadata}, body)


def fixture():
    row = {"id": REPO, "kind": "project", "role": "project", "name": "demo",
           "origin": "https://example.invalid/demo.git", "branch": "main", "commit": "b" * 40,
           "project_id": "demo", "dirty_count": 2, "untracked_count": 3}
    files = {"index.md": b'---\nokf_version: "0.2"\n---\n# Context\n[Projects](projects/index.md)\n',
             ".metadata/plugin-requirements.json": json.dumps(requirement_document(capabilities=["canonical-okf-v1", "selective-export-v2"])).encode()}
    files.update({section + "/index.md": ("# " + section + "\n").encode() for section in canonical.SECTIONS})
    files["projects/index.md"] += b"\n[Demo](demo.md)\n"
    files["projects/demo.md"] = note("projects", "Project", "project:demo",
        "# Demo\n\nPreserve authored goals.\n\n[Source](../repositories/demo.md#state)\n",
        pc_project={"id": "demo", "repository_ids": [REPO]},
        owner_extension={"confidence": "unverified", "values": [None, False, 7]},
        sources=[{"id": "repository", "resource": "../repositories/demo.md", "note": "Keep source metadata"}])
    files["repositories/demo.md"] = note("repositories", "Repository", REPO,
        "# Source\n\n[Project](../projects/demo.md#goals)\n",
        pc_repository_id=REPO, pc_repository=row,
        pc_relations=[{"target": "projects/demo.md", "relation": "repository for", "evidence": "Owner relation"}],
        sources=[{"id": "project", "resource": "projects/demo.md", "observed_at": "2026-09-21"}])
    return files


class FakeCipher:
    """Test framing only; does not provide encryption."""
    recipient = "age1" + "q" * 58

    def encrypt(self, data):
        return b"SYNTHETIC:" + data[::-1]

    def decrypt(self, data):
        if not data.startswith(b"SYNTHETIC:"):
            raise ValueError("bad synthetic frame")
        return data[10:][::-1]


class ProjectLayoutTests(unittest.TestCase):
    def test_moves_only_project_hub_preserving_identity_catalog_and_authored_metadata(self):
        files = fixture()
        original = copy.deepcopy(files)
        result = layout.organise_files(files)
        self.assertEqual(files, original)
        self.assertEqual({"projects/demo.md": "projects/demo/project.md"}, result["moves"])
        self.assertNotIn("projects/demo.md", result["files"])
        self.assertTrue(result["validation"]["valid"])
        self.assertEqual(canonical.catalog_document(files), canonical.catalog_document(result["files"]))
        before, _ = canonical.parse_note(files["projects/demo.md"])
        after, body = canonical.parse_note(result["files"]["projects/demo/project.md"])
        for key in ("pc_id", "pc_project", "owner_extension", "title", "type"):
            self.assertEqual(before[key], after[key])
        self.assertIn("Preserve authored goals.", body)
        self.assertIn("[Source](../../repositories/demo.md#state)", body)
        self.assertEqual("../../repositories/demo.md", after["sources"][0]["resource"])
        self.assertEqual(1, result["validation"]["projects"])
        requirement = json.loads(result["files"][".metadata/plugin-requirements.json"])
        self.assertIn("project-folders-v1", requirement["required_capabilities"])

    def test_reverse_prose_source_and_metadata_links_relocate_together(self):
        result = layout.organise_files(fixture())
        repository, body = canonical.parse_note(result["files"]["repositories/demo.md"])
        self.assertIn("[Project](../projects/demo/project.md#goals)", body)
        self.assertEqual("projects/demo/project.md", repository["sources"][0]["resource"])
        self.assertEqual({"target": "projects/demo/project.md", "relation": "repository for", "evidence": "Owner relation"}, repository["pc_relations"][0])
        self.assertIn(b"[Demo](demo/project.md)", result["files"]["projects/index.md"])
        self.assertIn(b"(project.md)", result["files"]["projects/demo/index.md"])
        self.assertIn(b"(../project.md)", result["files"]["projects/demo/context/index.md"])
        self.assertIn(b"[Project context](context/index.md)", result["files"]["projects/demo/project.md"])
        self.assertIn(b"including after repositories are added", result["files"]["projects/demo/context/index.md"])

    def test_existing_context_navigation_is_not_duplicated_and_code_example_is_not_navigation(self):
        files = fixture()
        metadata, body = canonical.parse_note(files["projects/demo.md"])
        files["projects/demo/context/index.md"] = b"# Context\n"
        files["projects/demo.md"] = canonical.render_note(metadata, body + "\n[Owner context link](demo/context/index.md#notes)\n")
        result = layout.organise_files(files)
        self.assertIn(b"[Owner context link](context/index.md#notes)", result["files"]["projects/demo/project.md"])
        self.assertNotIn(b"[Project context](context/index.md)", result["files"]["projects/demo/project.md"])
        files["projects/demo.md"] = canonical.render_note(metadata, body + "\n```markdown\n[Example](context/index.md)\n```\n")
        result = layout.organise_files(files)
        self.assertIn(b"[Project context](context/index.md)", result["files"]["projects/demo/project.md"])

    def test_metadata_relationship_on_index_rewrites_without_losing_authored_text(self):
        files = fixture()
        files["projects/index.md"] = canonical.render_note({"pc_relations": [{"target": "projects/demo.md", "relation": "contains"}],
                                                           "owner_extension": "Keep index metadata"}, "# Projects\n\nAuthored index introduction.\n")
        result = layout.organise_files(files)
        metadata, body = canonical.parse_note(result["files"]["projects/index.md"])
        self.assertEqual("projects/demo/project.md", metadata["pc_relations"][0]["target"])
        self.assertEqual("Keep index metadata", metadata["owner_extension"])
        self.assertEqual("# Projects\n\nAuthored index introduction.\n", body)

    def test_existing_authored_folder_and_context_indexes_are_preserved(self):
        files = fixture()
        folder_index = b"# Owner folder navigation\n\nKeep this exact introduction.\n[Hub](../demo.md)\n"
        context_index = b"# Owner evidence navigation\n\nKeep this exact evidence note.\n[Hub](../../demo.md)\n"
        files["projects/demo/index.md"] = folder_index
        files["projects/demo/context/index.md"] = context_index
        result = layout.organise_files(files)
        self.assertEqual(folder_index.replace(b"../demo.md", b"project.md"), result["files"]["projects/demo/index.md"])
        self.assertEqual(context_index.replace(b"../../demo.md", b"../project.md"), result["files"]["projects/demo/context/index.md"])

    def test_already_foldered_projects_are_byte_stable_on_repeat(self):
        first = layout.organise_files(fixture())
        second = layout.organise_files(first["files"], protected_paths=first["protected_paths"])
        self.assertEqual({}, second["moves"])
        self.assertEqual(first["files"], second["files"])
        self.assertEqual(first["protected_paths"], second["protected_paths"])

    def test_untyped_legacy_context_group_never_becomes_a_project(self):
        files = fixture()
        content = note("projects", "Reference", "projects:older-activity:goals", "# Older activity\n\nEarlier idea evidence.\n")
        files["projects/older-activity/goals.md"] = content
        result = layout.organise_files(files)
        self.assertEqual(content, result["files"]["projects/older-activity/goals.md"])
        self.assertNotIn("projects/older-activity/project.md", result["files"])
        self.assertNotIn("projects/older-activity/context/index.md", result["files"])

    def test_exactly_bound_host_reference_moves_into_owned_context_with_unchanged_body(self):
        files = fixture()
        body = "# Source observation\n\nKeep this exact historical evidence.\n"
        source = "projects/host-observation.md"
        files[source] = note("projects", "Reference", "projects:host-observation", body,
            pc_sensitivity="sensitive", owner_extension={"unknown": "preserve"},
            pc_host_observation={"repositories": [{"host_project_id": "synthetic-host-id", "repositories": [
                {"repository_id": REPO, "kind": "project", "project_id": "demo"}]}], "historical": True})
        result = layout.organise_files(files, protected_paths={source})
        target = "projects/demo/context/host-observation.md"
        metadata, actual_body = canonical.parse_note(result["files"][target])
        self.assertEqual(body, actual_body)
        self.assertEqual("demo", metadata["pc_project_id"])
        self.assertEqual("projects:host-observation", metadata["pc_id"])
        self.assertEqual({"unknown": "preserve"}, metadata["owner_extension"])
        self.assertIn(target, result["protected_paths"])
        self.assertNotIn(b"host-observation", result["files"]["projects/demo/context/index.md"])

    def test_unassigned_or_unmatched_host_reference_stays_in_place(self):
        for observation in ({}, {"repositories": []}, {"repositories": [{"repositories": [
                {"repository_id": "repo-" + "f" * 64, "kind": "project", "project_id": "demo"}]}]},
                {"repositories": [{"repositories": [{"repository_id": REPO, "kind": "persona", "project_id": None}]}]}):
            with self.subTest(observation=observation):
                files = fixture()
                source = "projects/unassigned-evidence.md"
                files[source] = note("projects", "Reference", "projects:unassigned", "Unassigned evidence.\n", pc_host_observation=observation)
                result = layout.organise_files(files)
                self.assertEqual(files[source], result["files"][source])
                self.assertNotIn(source, result["moves"])

    def test_conflicting_authored_host_ownership_fails_closed(self):
        files = fixture()
        files["projects/host-observation.md"] = note("projects", "Reference", "projects:host", "Keep evidence.\n",
            pc_project_id="different-owner", pc_host_observation={"repositories": [{"repositories": [
                {"repository_id": REPO, "kind": "project", "project_id": "demo"}]}]})
        with self.assertRaisesRegex(ValueError, "conflicting-project-ownership"):
            layout.organise_files(files)

    def test_new_navigation_to_protected_hub_is_protected_and_repeatable(self):
        files = fixture()
        metadata, body = canonical.parse_note(files["projects/demo.md"])
        metadata["pc_sensitivity"] = "sensitive"
        files["projects/demo.md"] = canonical.render_note(metadata, body)
        result = layout.organise_files(files, protected_paths={"projects/demo.md"})
        for path in ("projects/demo/project.md", "projects/demo/index.md", "projects/demo/context/index.md", "projects/index.md", "repositories/demo.md"):
            self.assertIn(path, result["protected_paths"])
        again = layout.organise_files(result["files"], protected_paths=result["protected_paths"])
        self.assertEqual(result["files"], again["files"])
        self.assertEqual(result["protected_paths"], again["protected_paths"])

    def test_destination_collision_fails_without_replacing_existing_context(self):
        files = fixture()
        files["projects/demo/project.md"] = note("projects", "Reference", "projects:existing-context", "Owner content must remain.\n")
        before = dict(files)
        with self.assertRaisesRegex(ValueError, "collision"):
            layout.organise_files(files)
        self.assertEqual(before, files)

    def test_zero_repository_project_can_have_its_own_canonical_folder(self):
        files = fixture()
        files["projects/early-idea.md"] = note("projects", "Project", "project:early-idea", "# Early idea\n\nAn explicitly stored idea.\n",
            pc_project={"id": "early-idea", "repository_ids": []})
        result = layout.organise_files(files)
        self.assertEqual(2, result["validation"]["projects"])
        metadata, _ = canonical.parse_note(result["files"]["projects/early-idea/project.md"])
        self.assertEqual([], metadata["pc_project"]["repository_ids"])
        self.assertIn("projects/early-idea/context/index.md", result["files"])

    def test_prepare_exports_new_candidate_without_touching_source_and_sensitive_roundtrip(self):
        files = fixture()
        source = "projects/unassigned-evidence.md"
        files[source] = note("projects", "Reference", "projects:unassigned", "Exact private source.\n", pc_sensitivity="sensitive")
        with tempfile.TemporaryDirectory() as temporary:
            base = Path(temporary)
            inputs = base / "inputs"
            inputs.mkdir(mode=0o700)
            entries = []
            for ordinal, (path, data) in enumerate(files.items()):
                path_source = inputs / str(ordinal)
                path_source.write_bytes(data)
                path_source.chmod(0o600)
                entries.append({"source": path_source, "path": path, "group": "synthetic",
                                "sensitivity": "sensitive" if path == source else "ordinary"})
            repository, destination = base / "source", base / "candidate"
            transport.export_files(entries, repository, FakeCipher())
            before = {path.relative_to(repository).as_posix(): path.read_bytes() for path in repository.rglob("*") if path.is_file()}
            report = layout.prepare_layout(repository, destination, FakeCipher())
            self.assertFalse(report["published"])
            self.assertFalse(report["source_modified"])
            self.assertEqual(1, report["moved_records"])
            actual, protected = _load(destination, FakeCipher())
            self.assertEqual(files[source], actual[source])
            self.assertIn(source, protected)
            self.assertNotIn("projects/demo.md", actual)
            self.assertIn("projects/demo/project.md", actual)
            self.assertEqual(before, {path.relative_to(repository).as_posix(): path.read_bytes() for path in repository.rglob("*") if path.is_file()})


if __name__ == "__main__":
    unittest.main()
