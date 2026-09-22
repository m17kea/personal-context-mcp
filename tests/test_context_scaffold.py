"""Synthetic acceptance tests for a context repository rooted in OKF."""

import json
from pathlib import Path
import re
import shutil
import subprocess
import tempfile
import unittest
from urllib.parse import unquote, urlsplit

from personal_context_mcp.context_scaffold import LegacyRecoveryRetirementRequired, scaffold_context


@unittest.skipUnless(shutil.which("git"), "Git executable is required")
class ContextScaffoldTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.base = Path(self.temporary.name)
        self.repository = self.base / "private-context"
        self.repository.mkdir(mode=0o700)
        subprocess.run(["git", "init", "--quiet", "--initial-branch=main", str(self.repository)],
                       check=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        self.public_root = Path(__file__).resolve().parents[1]

    def scaffold(self, **kwargs):
        return scaffold_context(self.repository, self.public_root, **kwargs)

    def write(self, relative, data):
        path = self.repository / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data if isinstance(data, bytes) else data.encode())
        return path

    def user_files(self):
        return {str(path.relative_to(self.repository)): path.read_bytes()
                for path in self.repository.rglob("*")
                if path.is_file() and ".git" not in path.relative_to(self.repository).parts}

    def legacy_support(self, *, runtime=None):
        self.write("snapshots/synthetic/manifest.json", '{"synthetic":true}\n')
        self.write("snapshots/synthetic/index.age", b"age-encryption.org/v1\nSYNTHETIC\x00\xff\n")
        self.write("snapshots/synthetic/objects/opaque.age", bytes(range(256)))
        if runtime:
            self.write(f"{runtime}/runtime/demo.py", 'MESSAGE = "synthetic-recovery-runtime"\n')
            self.write(f"{runtime}/personal-context.py", 'print("synthetic launcher")\n')
            self.write(f"{runtime}/README.md", "# Authored old recovery instructions\n")
        self.write("LATEST.json", json.dumps({
            "snapshot": "snapshots/synthetic",
            "note": "retain unrelated checkpoint metadata",
        }) + "\n")

    def test_context_root_is_navigable_okf_with_persona_and_work_domains(self):
        self.scaffold()
        root_index = (self.repository / "index.md").read_text()
        self.assertRegex(root_index, r'(?m)^okf_version:\s*["\']?0\.2["\']?\s*$')
        domains = ("persona", "agents", "projects", "repositories",
                   "tasks")
        for domain in domains:
            with self.subTest(domain=domain):
                self.assertTrue((self.repository / domain / "index.md").is_file())
                self.assertIn(domain, root_index)

        self.assertFalse((self.repository / "machines").exists())
        markdown = list(self.repository.rglob("*.md"))
        for path in markdown:
            text = path.read_text()
            with self.subTest(path=path.relative_to(self.repository)):
                if path.name not in {"index.md", "log.md"}:
                    self.assertTrue(text.startswith("---\n"), "Concept requires frontmatter")
                    frontmatter = text.split("---\n", 2)[1]
                    self.assertRegex(frontmatter, r"(?m)^type:\s*\S.*$")
                # Follow the generated navigation a reader sees, including OKF
                # bundle-root links, while excluding code examples and URIs.
                prose = re.sub(r"```.*?```", "", text, flags=re.S)
                for target in re.findall(r"(?<!!)\[[^\]]+\]\(([^\s)]+)\)", prose):
                    parts = urlsplit(target.strip("<>"))
                    if parts.scheme or parts.netloc or not parts.path:
                        continue
                    relative = unquote(parts.path)
                    destination = ((self.repository / relative.lstrip("/"))
                                   if relative.startswith("/") else path.parent / relative)
                    self.assertTrue(destination.resolve().is_relative_to(self.repository))
                    self.assertTrue(destination.exists(), f"Broken generated link: {target}")
        self.assertTrue((self.repository / "README.md").is_file())
        self.assertTrue((self.repository / "AGENTS.md").is_file())

    def test_current_scaffold_has_only_dot_metadata_and_old_marker_fails_before_writes(self):
        self.scaffold()
        self.assertTrue((self.repository / ".metadata/plugin-requirements.json").is_file())
        self.assertFalse((self.repository / "_system").exists())
        for path in self.repository.rglob("*.md"):
            self.assertNotIn("_system/", path.read_text())
        marker = (self.repository / ".metadata/plugin-requirements.json").read_bytes()
        self.write("_system/plugin.json", marker)
        before = self.user_files()
        with self.assertRaisesRegex(ValueError, "Old or mixed"):
            self.scaffold()
        self.assertEqual(self.user_files(), before)

    def test_new_scaffold_requires_external_plugin_and_creates_no_runtime(self):
        self.scaffold()
        instructions = (self.repository / "AGENTS.md").read_text()
        self.assertIn("plugin is a prerequisite", instructions)
        self.assertIn("do not copy an implementation into this repository", instructions)
        requirement = json.loads((self.repository / ".metadata/plugin-requirements.json").read_text())
        self.assertEqual(requirement["format"], "personal-context-plugin-requirement/v1")
        self.assertEqual(requirement["plugin"], "personal-context")
        self.assertEqual(requirement["runtime_contract"], 1)
        self.assertEqual(set(requirement["required_capabilities"]), {"canonical-okf-v1", "selective-export-v2", "project-folders-v1", "distilled-context-v1", "owned-decisions-v1", "memory-routing-v1", "concise-metadata-v1"})
        text = "\n".join(path.read_text() for path in self.repository.rglob("*.md"))
        self.assertIn("scripts/cli.py plugin status --requirement .metadata/plugin-requirements.json", text)
        self.assertNotIn("python3 _system/recovery", text)
        self.assertFalse(any(path.suffix in {".py", ".pyc", ".sh"}
                             for path in self.repository.rglob("*") if ".git" not in path.parts))
        self.assertFalse((self.repository / "_system/recovery").exists())

    def test_empty_scaffold_is_complete_canonical_without_invented_projects(self):
        from personal_context_mcp.canonical_context import parse_note, validate_files
        report = self.scaffold()
        self.assertEqual(report["profile"], "canonical-v2")
        valid = validate_files(self.user_files())
        self.assertTrue(valid["valid"], valid["errors"])
        self.assertEqual(valid["projects"], 0)
        self.assertEqual(valid["repositories"], 0)
        from personal_context_mcp.section_commands import check
        self.assertTrue(check(self.repository)["valid"])
        self.assertFalse(check(self.repository)["transport_verified"])
        self.assertTrue(all(count == 1 for count in valid["sections"].values()))
        self.assertEqual(len(valid["sections"]), 5)
        self.assertFalse((self.repository / "conversations").exists())
        self.assertFalse((self.repository / "decisions").exists())
        self.assertNotIn("conversations/", (self.repository / "index.md").read_text())
        self.assertNotIn("conversations/", (self.repository / "projects/overview.md").read_text())
        self.assertNotIn("decisions/", (self.repository / "index.md").read_text())
        self.assertIn("Five linked", (self.repository / "README.md").read_text())
        metadata, body = parse_note((self.repository / "persona/overview.md").read_bytes())
        metadata["owner_field"] = {"preserve": True}
        from personal_context_mcp.canonical_context import render_note
        authored = render_note(metadata, body + "\nOwner-authored continuation.\n")
        self.write("persona/overview.md", authored)
        before = self.user_files()
        self.assertEqual(self.scaffold()["created_files"], 0)
        self.assertEqual(self.user_files(), before)
        self.assertTrue(validate_files(self.user_files())["valid"])

    def test_existing_legacy_content_is_preserved_and_not_declared_canonical(self):
        self.write("persona/preferences.md", "---\ntype: Preference\n---\nAuthored legacy knowledge.\n")
        before = self.user_files()
        report = self.scaffold()
        self.assertEqual(report["profile"], "legacy")
        requirement = json.loads((self.repository / ".metadata/plugin-requirements.json").read_bytes())
        self.assertNotIn("canonical-okf-v1", requirement["required_capabilities"])
        self.assertNotIn("project-folders-v1", requirement["required_capabilities"])
        self.assertNotIn("distilled-context-v1", requirement["required_capabilities"])
        self.assertNotIn("owned-decisions-v1", requirement["required_capabilities"])
        for path, data in before.items():
            self.assertEqual((self.repository / path).read_bytes(), data)

    def test_existing_flat_canonical_store_is_not_silently_claimed_as_folder_layout(self):
        from personal_context_mcp.canonical_context import render_note, validate_files
        from personal_context_mcp.context_scaffold import scaffold_files
        for path, data in scaffold_files(project_folders=False, distilled=False).items():
            self.write(path, data)
        self.write("projects/early-idea.md", render_note({"type": "Project", "pc_schema_version": 2,
            "pc_id": "project:early", "pc_section": "projects",
            "pc_project": {"id": "early", "repository_ids": []}}, "# Keep the author's layout\n"))
        before = self.user_files()
        self.assertTrue(validate_files(before)["valid"])
        self.assertEqual(self.scaffold()["created_files"], 0)
        self.assertEqual(self.user_files(), before)
        requirement = json.loads(before[".metadata/plugin-requirements.json"])
        self.assertNotIn("project-folders-v1", requirement["required_capabilities"])
        self.assertNotIn("distilled-context-v1", requirement["required_capabilities"])
        self.assertEqual(len(validate_files(self.user_files())["sections"]), 7)

    def test_existing_distilled_store_preserves_global_decisions_until_reviewed_migration(self):
        from personal_context_mcp.canonical_context import render_note, validate_files
        from personal_context_mcp.context_scaffold import scaffold_files
        for path, data in scaffold_files(owned_decisions=False).items():
            self.write(path, data)
        self.write("decisions/authored.md", render_note({"type": "Decision", "pc_schema_version": 2,
            "pc_id": "decision:authored", "pc_section": "decisions"}, "# Keep the owner's rationale\n"))
        before = self.user_files()
        self.assertEqual(self.scaffold()["created_files"], 0)
        self.assertEqual(self.user_files(), before)
        self.assertEqual(len(validate_files(before)["sections"]), 6)
        requirement = json.loads(before[".metadata/plugin-requirements.json"])
        self.assertNotIn("owned-decisions-v1", requirement["required_capabilities"])

    def test_existing_owner_profile_does_not_gain_new_operational_requirements_on_rerun(self):
        from personal_context_mcp.context_scaffold import scaffold_files
        files = scaffold_files()
        requirement = json.loads(files[".metadata/plugin-requirements.json"])
        requirement["required_capabilities"].remove("memory-routing-v1")
        files[".metadata/plugin-requirements.json"] = json.dumps(requirement).encode()
        for path, data in files.items():
            self.write(path, data)
        before = self.user_files()
        self.assertEqual(self.scaffold()["created_files"], 0)
        self.assertEqual(self.user_files(), before)

    def test_missing_guides_preserve_explicit_metadata_profile_and_authored_notes(self):
        from personal_context_mcp.canonical_context import parse_note, render_note, validate_files
        from test_section_refresh import fixture
        files = fixture()
        metadata, body = parse_note(files["persona/workflow.md"])
        metadata["owner_field"] = {"preserve": [True, "authored"]}
        files["persona/workflow.md"] = render_note(metadata, body + "\nAuthored continuation.\n")
        for path, data in files.items():
            self.write(path, data)
        self.assertTrue(validate_files(files)["valid"])
        self.assertFalse((self.repository / "agents/overview.md").exists())

        report = self.scaffold()
        after = self.user_files()
        self.assertGreater(report["created_files"], 0)
        self.assertTrue(validate_files(after)["valid"])
        for path, data in files.items():
            self.assertEqual(after[path], data, path)
        guide, _ = parse_note(after["agents/overview.md"])
        self.assertEqual(guide["pc_schema_version"], 2)
        self.assertEqual(guide["pc_section"], "agents")
        self.assertNotIn("concise-metadata-v1", json.loads(
            after[".metadata/plugin-requirements.json"])["required_capabilities"])
        self.assertNotIn("concise-metadata-v1", after["AGENTS.md"].decode())
        self.assertEqual(self.scaffold()["created_files"], 0)
        self.assertEqual(self.user_files(), after)

    def test_declared_canonical_invalid_content_stops_before_missing_guides_created(self):
        from personal_context_mcp.plugin_runtime import requirement_document
        self.write(".metadata/plugin-requirements.json", json.dumps(requirement_document(canonical=True)))
        self.write("persona/invalid.md", "---\ntype: Preference\n---\nInvalid canonical record.\n")
        before = self.user_files()
        with self.assertRaisesRegex(ValueError, "valid complete profile"):
            self.scaffold()
        self.assertEqual(self.user_files(), before)
        self.assertFalse((self.repository / "index.md").exists())

    def test_enrolled_canonical_export_is_not_modified_by_in_place_scaffolding(self):
        from personal_context_mcp.plugin_runtime import requirement_document
        self.write(".metadata/plugin-requirements.json", json.dumps(requirement_document(canonical=True)))
        self.write(".metadata/export/manifest.json", "{}")
        before = self.user_files()
        with self.assertRaisesRegex(ValueError, "selective exports require"):
            self.scaffold()
        self.assertEqual(self.user_files(), before)

    def test_preserves_authored_plugin_contract_for_explicit_compatibility_review(self):
        from personal_context_mcp.plugin_runtime import requirement_document
        requirement = requirement_document()
        requirement["required_capabilities"] = ["legacy-snapshot-v1"]
        original = self.write(".metadata/plugin-requirements.json", json.dumps(requirement, indent=4) + "\n").read_bytes()
        self.scaffold()
        self.assertEqual((self.repository / ".metadata/plugin-requirements.json").read_bytes(), original)

    def test_incompatible_existing_plugin_contract_prevents_all_scaffold_writes(self):
        from personal_context_mcp.plugin_runtime import PluginRequirementError, requirement_document
        requirement = requirement_document()
        requirement["runtime_contract"] = 2
        self.write(".metadata/plugin-requirements.json", json.dumps(requirement) + "\n")
        before = self.user_files()
        with self.assertRaises(PluginRequirementError):
            self.scaffold()
        self.assertEqual(self.user_files(), before)
        self.assertFalse((self.repository / "index.md").exists())

    def test_legacy_runtime_requires_reviewed_retirement_before_any_scaffold_writes(self):
        for runtime in ("recovery", "_system/recovery"):
            for migrate in (False, True):
                with self.subTest(runtime=runtime, migrate=migrate):
                    self.legacy_support(runtime=runtime)
                    before = self.user_files()
                    with self.assertRaisesRegex(LegacyRecoveryRetirementRequired, "reviewed retirement"):
                        self.scaffold(migrate_support=migrate)
                    self.assertEqual(self.user_files(), before)
                    self.assertFalse((self.repository / "index.md").exists())
                    shutil.rmtree(self.repository / runtime)

    def test_rerun_preserves_existing_indexes_instructions_and_user_prose(self):
        self.write("index.md", '---\nokf_version: "0.2"\n---\n# My curated context\n')
        self.write("AGENTS.md", "---\ntype: Reference\n---\n# Owner instructions\nKeep my existing choices.\n")
        self.write("persona/preferences.md", "---\ntype: Preference\ncustom_field: retained\n---\nMy authored prose.\n")
        before = self.user_files()
        self.scaffold()
        for name, data in before.items():
            self.assertEqual((self.repository / name).read_bytes(), data)
        self.write("tasks/index.md", "# Tasks\nMy manually curated organization.\n")
        once = self.user_files()
        self.scaffold()
        self.assertEqual(self.user_files(), once)

    def test_existing_readme_and_instructions_gain_type_without_losing_authored_body(self):
        bodies = {
            "README.md": "# My personal store\nAuthored introduction and external references.\n",
            "AGENTS.md": "# Owner instructions\nKeep my existing choices.\n",
        }
        for name, body in bodies.items():
            self.write(name, body)
        self.scaffold()
        for name, body in bodies.items():
            text = (self.repository / name).read_text()
            self.assertTrue(text.endswith(body))
            self.assertTrue(text.startswith("---\n"))
            self.assertRegex(text.split("---\n", 2)[1], r"(?m)^type:\s*\S.*$")
        once = self.user_files()
        self.scaffold()
        self.assertEqual(self.user_files(), once)

    def test_support_move_requires_explicit_opt_in(self):
        self.legacy_support()
        before = self.user_files()
        self.scaffold()
        for name, data in before.items():
            actual = (self.repository / name).read_bytes()
            if name.endswith(".md"):
                self.assertTrue(actual.endswith(data))
            else:
                self.assertEqual(actual, data)
        self.assertFalse((self.repository / "_system/snapshots").exists())
        self.assertFalse((self.repository / "_system/recovery").exists())

    def test_support_migration_moves_only_checkpoint_data_and_preserves_ciphertext(self):
        self.legacy_support()
        before = self.user_files()
        self.scaffold(migrate_support=True)
        for name, data in before.items():
            if name.startswith("snapshots/"):
                self.assertEqual((self.repository / "_system" / name).read_bytes(), data)
        self.assertFalse((self.repository / "snapshots").exists())
        self.assertFalse((self.repository / "recovery").exists())
        self.assertFalse((self.repository / "LATEST.json").exists())
        latest = json.loads((self.repository / "_system/LATEST.json").read_text())
        self.assertEqual(latest["snapshot"], "_system/snapshots/synthetic")
        self.assertEqual(latest["note"], "retain unrelated checkpoint metadata")
        self.assertFalse((self.repository / "_system/recovery").exists())
        self.assertFalse(any(path.suffix == ".py" for path in self.repository.rglob("*")))
        once = self.user_files()
        self.scaffold(migrate_support=True)
        self.assertEqual(self.user_files(), once)

    def test_support_collision_is_detected_before_any_legacy_artifact_moves(self):
        self.legacy_support()
        self.write("_system/snapshots/do-not-overwrite.age", b"SYNTHETIC_EXISTING_CHECKPOINT")
        before = self.user_files()
        with self.assertRaises((ValueError, OSError)):
            self.scaffold(migrate_support=True)
        for name, data in before.items():
            self.assertEqual((self.repository / name).read_bytes(), data)
        self.assertFalse((self.repository / "_system/recovery").exists())
        self.assertFalse((self.repository / "_system/LATEST.json").exists())

    def test_invalid_checkpoint_pointer_is_rejected_before_support_moves(self):
        self.legacy_support()
        self.write("LATEST.json", '{"snapshot":"snapshots/../../unrelated"}\n')
        before = self.user_files()
        with self.assertRaises((ValueError, OSError)):
            self.scaffold(migrate_support=True)
        self.assertEqual(self.user_files(), before)
        self.assertFalse((self.repository / "_system/recovery").exists())

    def test_public_repository_and_nested_nonroot_target_are_rejected(self):
        before = self.user_files()
        with self.assertRaises((ValueError, OSError)):
            scaffold_context(self.repository, self.repository)
        self.assertEqual(self.user_files(), before)
        child = self.repository / "not-a-repository-root"
        child.mkdir()
        with self.assertRaises((ValueError, OSError)):
            scaffold_context(child, self.public_root)
        self.assertEqual(list(child.iterdir()), [])

    def test_symlink_destination_cannot_write_outside_context_repository(self):
        outside = self.base / "unrelated-user-data"
        outside.mkdir()
        protected = outside / "index.md"
        protected.write_text("Preserve this unrelated index.\n")
        (self.repository / "persona").symlink_to(outside, target_is_directory=True)
        with self.assertRaises((ValueError, OSError)):
            self.scaffold()
        self.assertEqual(protected.read_text(), "Preserve this unrelated index.\n")
        self.assertEqual(sorted(path.name for path in outside.iterdir()), ["index.md"])

    def test_symlink_support_destination_is_rejected_before_migration(self):
        self.legacy_support()
        outside = self.base / "unrelated-support"
        outside.mkdir()
        (self.repository / "_system").symlink_to(outside, target_is_directory=True)
        before = self.user_files()
        with self.assertRaises((ValueError, OSError)):
            self.scaffold(migrate_support=True)
        for name, data in before.items():
            self.assertEqual((self.repository / name).read_bytes(), data)
        self.assertEqual(list(outside.iterdir()), [])


if __name__ == "__main__":
    unittest.main()
