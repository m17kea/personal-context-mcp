"""Synthetic metadata-to-prose migration preserves evidence and privacy floors."""

import copy
import html
import json
from pathlib import Path
import tempfile
import unittest

from personal_context_mcp import canonical_context as canonical
from personal_context_mcp import metadata_simplification as simplify
from personal_context_mcp import selective_export as transport
from personal_context_mcp.canonical_migration import _load
from personal_context_mcp.plugin_runtime import requirement_document
from personal_context_mcp.sensitivity import classify_bytes
from personal_context_mcp.store_layout import REQUIREMENT_PATH


REPO = "repo-" + "a" * 64


def note(section, kind, identity, body="# Authored text\n", **extra):
    return canonical.render_note({"type": kind, "pc_schema_version": 2, "pc_section": section,
        "pc_id": identity, "pc_sensitivity": "ordinary", **extra}, body)


def fixture():
    row = {"id": REPO, "kind": "project", "role": "project", "origin": "https://example.invalid/demo.git",
           "name": "demo", "branch": "work", "commit": "b" * 40, "project_id": "demo",
           "dirty_count": 2, "untracked_count": 3}
    files = {"index.md": b'---\nokf_version: "0.2"\n---\n# Synthetic context\n',
             REQUIREMENT_PATH: json.dumps(requirement_document([
                 "canonical-okf-v1", "selective-export-v2", "project-folders-v1",
                 "distilled-context-v1", "owned-decisions-v1", "memory-routing-v1"])).encode()}
    files.update({section + "/index.md": ("# " + section + "\n").encode() for section in canonical.OWNER_SECTIONS})
    files.update({"projects/demo/index.md": b"# Demo\n", "projects/demo/context/index.md": b"# Context\n"})
    files["projects/demo/project.md"] = note("projects", "Project", "project:demo",
        pc_project={"id": "demo", "repository_ids": [REPO], "custom": {"retain": [1, None]}},
        pc_project_id="demo", pc_work_status="active", last_observed="2026-09-22")
    files["repositories/demo.md"] = note("repositories", "Repository", REPO,
        pc_repository=row, pc_repository_id=REPO, pc_repository_role="project",
        pc_relations=[{"target": "projects/demo/project.md", "relation": "repository for", "evidence": "Owner supplied"}],
        sources=[{"id": "source", "resource": "https://example.invalid/evidence"}])
    files["agents/preferences.md"] = note("agents", "Agent Configuration", "agents:preferences")
    return files


def update(files, path="agents/preferences.md", **fields):
    metadata, body = canonical.parse_note(files[path])
    metadata.update(fields)
    files[path] = canonical.render_note(metadata, body)


class FakeCipher:
    recipient = "age1" + "q" * 58

    def encrypt(self, data):
        return b"SYNTHETIC:" + data[::-1]

    def decrypt(self, data):
        if not data.startswith(b"SYNTHETIC:"):
            raise ValueError("invalid synthetic frame")
        return data[10:][::-1]


class MetadataSimplificationTests(unittest.TestCase):
    def test_derived_fields_disappear_without_changing_catalog_ids_or_prose(self):
        files = fixture()
        original = copy.deepcopy(files)
        result = simplify.simplify_files(files)
        self.assertEqual(files, original)
        self.assertEqual(canonical.catalog_document(files), canonical.catalog_document(result["files"]))
        self.assertTrue(result["validation"]["valid"])
        self.assertIn(simplify.CAPABILITY, json.loads(result["files"][REQUIREMENT_PATH])["required_capabilities"])
        for path in ("projects/demo/project.md", "repositories/demo.md", "agents/preferences.md"):
            before, body = canonical.parse_note(files[path])
            after, actual_body = canonical.parse_note(result["files"][path])
            self.assertEqual(actual_body, body)
            self.assertEqual(after["pc_id"], before["pc_id"])
            self.assertEqual(after["type"], before["type"])
            for key in ("pc_schema_version", "pc_section", "pc_sensitivity"):
                self.assertNotIn(key, after)
        project, _ = canonical.parse_note(result["files"]["projects/demo/project.md"])
        self.assertEqual(project["pc_project"], {"repository_ids": [REPO], "custom": {"retain": [1, None]}})
        self.assertNotIn("pc_project_id", project)
        self.assertEqual(project["pc_work_status"], "active")
        self.assertEqual(project["last_observed"], "2026-09-22")
        repository, _ = canonical.parse_note(result["files"]["repositories/demo.md"])
        for key in ("pc_repository_id", "pc_repository_role"):
            self.assertNotIn(key, repository)
        self.assertNotIn("id", repository["pc_repository"])
        self.assertNotIn("kind", repository["pc_repository"])
        self.assertEqual(repository["pc_repository"]["branch"], "work")
        self.assertEqual(repository["pc_repository"]["dirty_count"], 2)
        before, _ = canonical.parse_note(files["repositories/demo.md"])
        self.assertEqual(repository["pc_relations"], before["pc_relations"])
        self.assertEqual(repository["sources"], before["sources"])

    def test_settings_plugins_and_observation_semantics_become_readable_body(self):
        files = fixture()
        update(files, pc_preferences={"model": "synthetic-model", "model_reasoning_effort": "high"},
               pc_restore_policy="review-and-merge; never replace configuration",
               pc_plugins=[{"name": "example@local", "desired": True, "installed": True,
                            "config_enabled": False, "authenticated": None, "version": "0.1"}],
               pc_observation={"at": "2026-09-22", "scope": "Local configuration only", "sources": ["Synthetic config"]},
               pc_git_observation={"branch": "work", "dirty_count": 2},
               pc_host_observation={"historical": True, "roots": [{"path": "/synthetic/old", "position": 0}]})
        metadata, body = canonical.parse_note(simplify.simplify_files(files)["files"]["agents/preferences.md"])
        for key in ("pc_preferences", "pc_restore_policy", "pc_plugins", "pc_observation", "pc_git_observation", "pc_host_observation"):
            self.assertNotIn(key, metadata)
        readable = html.unescape(body)
        for text in ("synthetic-model", "review-and-merge", "example@local", "2026-09-22",
                     "Local configuration only", "Synthetic config", "/synthetic/old", "Unknown (null)"):
            self.assertIn(text, readable)
        self.assertIn("original source and interpretation", body)
        self.assertIn("no restoration is implied or performed", body)
        self.assertIn("| Desired | Installed | Configuration enabled | Authenticated |", body)
        for literal in ("synthetic-model", "2026-09-22", "/synthetic/old", "0.1"):
            self.assertIn(literal, body)
        self.assertNotIn("```json", body)
        self.assertNotIn("```yaml", body)

    def test_only_recognized_bookkeeping_is_removed_and_unknown_provenance_survives(self):
        files = fixture()
        provenance = {"migration": {"source_path": "old/note.md", "source_sha256": "c" * 64, "at": "2026-09-21"},
            "name_review": {"type": "Project", "source_id": "demo", "name": "demo", "adopt_sha256": "d" * 64},
            "source_sha256": "e" * 64, "observed_before": "2026-09-21", "source_type": "Reference",
            "owner_extension": {"nested": {"retain": [None, False, 17]}}}
        update(files, pc_provenance=provenance, owner_field={"unaltered": [1, None]},
               generated={"by": "synthetic", "at": "2026-09-21"})
        after, body = canonical.parse_note(simplify.simplify_files(files)["files"]["agents/preferences.md"])
        self.assertEqual(after["pc_provenance"], {"owner_extension": provenance["owner_extension"]})
        self.assertEqual(after["owner_field"], {"unaltered": [1, None]})
        self.assertEqual(after["generated"], {"by": "synthetic", "at": "2026-09-21"})
        self.assertIn("Original source document type", body)
        self.assertIn("Observed before", body)
        for literal in ("old/note.md", "2026-09-21", "c" * 64, "d" * 64, "e" * 64, "demo"):
            self.assertIn(literal, body)
        self.assertIn("Migration dates record processing", body)

    def test_unknown_nested_bookkeeping_is_preserved_whole_and_malformed_records_are_not_guessed(self):
        files = fixture()
        provenance = {"migration": {"source_path": "old/note.md", "source_sha256": "c" * 64,
                "at": "2026-09-21", "unknown": {"retain": "owner evidence"}},
            "name_review": {"type": "Project", "source_id": "demo", "name": "demo", "adopt_sha256": 17},
            "source_sha256": "unrecognized fingerprint", "imported_sources": "not-a-list"}
        update(files, pc_provenance=provenance, pc_plugins=[{"name": "example", "future": {"nested": True}}],
               pc_observation=["unrecognized-observation"], pc_restore_policy={"unrecognized": True})
        after, _ = canonical.parse_note(simplify.simplify_files(files)["files"]["agents/preferences.md"])
        self.assertEqual(after["pc_provenance"], provenance)
        before, _ = canonical.parse_note(files["agents/preferences.md"])
        for key in ("pc_plugins", "pc_observation", "pc_restore_policy"):
            self.assertEqual(after[key], before[key])

    def test_imported_unique_metadata_retained_as_historical_inert_source_evidence(self):
        files = fixture()
        evidence = [{"path": "old/source.md", "sha256": "f" * 64,
            "metadata": {"type": "Project", "title": "Earlier title", "description": "Owner supplied context",
                "sources": [{"id": "evidence", "resource": "https://example.invalid/old", "title": "Earlier source"}],
                "unknown": {"confidence": "unverified", "counts": [3, 5]}}}]
        update(files, pc_provenance={"imported_sources": evidence})
        after, body = canonical.parse_note(simplify.simplify_files(files)["files"]["agents/preferences.md"])
        self.assertNotIn("pc_provenance", after)
        readable = html.unescape(body)
        for text in ("old/source.md", "Earlier title", "Owner supplied context", "Earlier source", "unverified", "counts"):
            self.assertIn(text, readable)
        self.assertEqual(list(canonical._links(after, body)), [])

    def test_metadata_cannot_inject_links_html_headings_or_table_rows(self):
        files = fixture()
        hostile = "[open](https://example.invalid)\n# New heading\n<script>action()</script>|cell"
        update(files, pc_observation={hostile: hostile}, pc_restore_policy=hostile)
        after, body = canonical.parse_note(simplify.simplify_files(files)["files"]["agents/preferences.md"])
        self.assertNotIn("[open](", body)
        self.assertNotIn("<script>", body)
        self.assertNotIn("\n# New heading", body)
        self.assertEqual(list(canonical._links(after, body)), [])
        self.assertIn(r"\[open\](https://example.invalid)", body)

    def test_second_run_is_byte_identical_and_does_not_repeat_rendered_sections(self):
        files = fixture()
        update(files, pc_preferences={"model": "synthetic"}, pc_observation={"at": "2026-09-22"})
        first = simplify.simplify_files(files)
        second = simplify.simplify_files(first["files"], protected_paths=first["protected_paths"])
        self.assertEqual(first["files"], second["files"])
        self.assertEqual(second["changed_notes"], 0)
        self.assertEqual(second["rendered_fields"], 0)

    def test_project_context_owner_and_sensitive_or_retired_flags_are_not_removed(self):
        files = fixture()
        path = "projects/demo/context/privacy.md"
        files[path] = note("projects", "Decision", "decision:privacy", pc_project_id="demo", pc_sensitivity="sensitive")
        result = simplify.simplify_files(files, protected_paths={path})
        metadata, _ = canonical.parse_note(result["files"][path])
        self.assertEqual(metadata["pc_project_id"], "demo")
        self.assertEqual(metadata["pc_sensitivity"], "sensitive")
        self.assertIn(path, result["protected_paths"])
        update(files, "repositories/demo.md", pc_retired=True)
        project, body = canonical.parse_note(files["projects/demo/project.md"])
        project["pc_project"]["repository_ids"] = []
        files["projects/demo/project.md"] = canonical.render_note(project, body)
        retired = simplify.simplify_files(files, protected_paths={path})
        repository, _ = canonical.parse_note(retired["files"]["repositories/demo.md"])
        self.assertIs(repository["pc_retired"], True)
        self.assertEqual(canonical.catalog_document(retired["files"])["repositories"], [])

    def test_credential_exclusion_happens_before_table_escaping_changes_detection(self):
        files = fixture()
        update(files, pc_git_observation={"password": "SyntheticCredentialValue12345"})
        original = copy.deepcopy(files)
        self.assertEqual(classify_bytes(files["agents/preferences.md"])["sensitivity"], "exclude")
        with self.assertRaisesRegex(ValueError, "excludes-credentials"):
            simplify.simplify_files(files)
        self.assertEqual(files, original)

    def test_original_classifier_sensitivity_remains_an_export_floor(self):
        files = fixture()
        update(files, pc_git_observation={"sort code": "12-34-56"})
        path = "agents/preferences.md"
        self.assertEqual(classify_bytes(files[path])["sensitivity"], "sensitive")
        result = simplify.simplify_files(files)
        self.assertIn(path, result["protected_paths"])
        self.assertEqual(classify_bytes(result["files"][path])["sensitivity"], "ordinary")

    def test_unreviewed_project_layout_and_invalid_source_fail_without_private_reports(self):
        files = fixture()
        marker = json.loads(files[REQUIREMENT_PATH])
        marker["required_capabilities"] = ["canonical-okf-v1", "selective-export-v2"]
        files[REQUIREMENT_PATH] = json.dumps(marker).encode()
        files["conversations/index.md"] = b"# Conversations\n"
        files["decisions/index.md"] = b"# Decisions\n"
        with self.assertRaisesRegex(ValueError, "reviewed-project-folders"):
            simplify.simplify_files(files)
        files["agents/preferences.md"] = b"PRIVATE-SOURCE-TEXT"
        with self.assertRaises(ValueError) as error:
            simplify.simplify_files(files)
        self.assertNotIn("PRIVATE-SOURCE-TEXT", str(error.exception))

    def test_wrapper_exports_new_candidate_with_protection_and_leaves_source_unchanged(self):
        with tempfile.TemporaryDirectory() as temporary:
            base = Path(temporary)
            source, destination, stage, public = [base / name for name in ("source", "candidate", "stage", "implementation")]
            stage.mkdir(mode=0o700)
            public.mkdir()
            files = fixture()
            update(files, pc_observation={"scope": "Synthetic private observation"}, pc_sensitivity="sensitive")
            entries = []
            for index, (path, data) in enumerate(files.items()):
                local = stage / str(index)
                local.write_bytes(data)
                local.chmod(0o600)
                entries.append({"source": local, "path": path, "group": "synthetic",
                                "sensitivity": "sensitive" if path == "agents/preferences.md" else "ordinary"})
            cipher = FakeCipher()
            transport.export_files(entries, source, cipher, public)
            before = {p.relative_to(source): p.read_bytes() for p in source.rglob("*") if p.is_file()}
            report = simplify.prepare_simplification(source, destination, cipher, public)
            self.assertTrue(report["catalog_equivalent"])
            self.assertFalse(report["source_modified"])
            self.assertFalse(report["published"])
            self.assertNotIn("Synthetic private observation", json.dumps(report))
            self.assertEqual(before, {p.relative_to(source): p.read_bytes() for p in source.rglob("*") if p.is_file()})
            restored, protected = _load(destination, cipher)
            self.assertIn("agents/preferences.md", protected)
            self.assertTrue(canonical.validate_files(restored, protected_paths=protected)["valid"])
            self.assertEqual(canonical.catalog_document(restored), canonical.catalog_document(files))


if __name__ == "__main__":
    unittest.main()
