"""Concise notes retain catalog, ownership, revision and protection semantics."""

import copy
import hashlib
import json
from pathlib import Path
import tempfile
import unittest

from personal_context_mcp import canonical_context as canonical
from personal_context_mcp import project_layout, section_apply, section_commands, section_export, section_refresh
from personal_context_mcp import selective_export
from personal_context_mcp.context_scaffold import scaffold_files
from personal_context_mcp.memory_io import write_private
from personal_context_mcp.plugin_runtime import PluginRequirementError, requirement_document, status
from personal_context_mcp.store_layout import REQUIREMENT_PATH


REPO = "repo-" + "a" * 64
ROW = {"id": REPO, "kind": "project", "role": "project", "name": "Demo",
       "origin": "https://example.invalid/team/demo.git", "project_id": "demo",
       "branch": "reviewed-branch", "commit": "b" * 40, "dirty_count": 7, "untracked_count": 3}
CAPABILITIES = ["canonical-okf-v1", "selective-export-v2", "project-folders-v1",
                "distilled-context-v1", "owned-decisions-v1", "memory-routing-v1", "concise-metadata-v1"]


def note(kind, identity, body="# Authored note\n", **extra):
    return canonical.render_note({"type": kind, "pc_id": identity, "title": "Synthetic note", **extra}, body)


def fixture():
    files = {"index.md": b'---\nokf_version: "0.2"\n---\n# Context\n',
             REQUIREMENT_PATH: json.dumps(requirement_document(CAPABILITIES)).encode(),
             "persona/work-style.md": note("Preference", "preference:style", owner_field={"keep": [1, True]}),
             "persona/private.md": note("Preference", "preference:private", pc_sensitivity="sensitive"),
             "projects/demo/project.md": note("Project", "project:demo", "# Demo\n[Context](context/index.md)\n",
                 pc_project={"repository_ids": [REPO], "scope": "Shared work"}),
             "projects/demo/index.md": b"# Demo\n[Project](project.md)\n",
             "projects/demo/context/index.md": b"# Context\n",
             "repositories/demo.md": note("Repository", REPO,
                 pc_repository={key: value for key, value in ROW.items() if key not in {"id", "kind"}})}
    files.update({section + "/index.md": ("# " + section + "\n").encode() for section in canonical.OWNER_SECTIONS})
    return files


def explicit(files):
    files = dict(files)
    requirement = json.loads(files[REQUIREMENT_PATH])
    requirement["required_capabilities"].remove("concise-metadata-v1")
    files[REQUIREMENT_PATH] = json.dumps(requirement).encode()
    for path, data in list(files.items()):
        if path.endswith(".md") and Path(path).name != "index.md":
            metadata, body = canonical.parse_note(data)
            metadata.update(pc_schema_version=2, pc_section=path.split("/")[0])
            if metadata["type"] == "Repository":
                metadata["pc_repository"] = dict(ROW)
                metadata["pc_repository_id"] = REPO
            if metadata["type"] == "Project":
                metadata["pc_project"]["id"] = "demo"
                metadata["pc_project_id"] = "demo"
            files[path] = canonical.render_note(metadata, body)
    return files


class Cipher:
    recipient = "age1" + "q" * 58

    def encrypt(self, data):
        return b"SYNTHETIC:" + data[::-1]

    def decrypt(self, data):
        if not data.startswith(b"SYNTHETIC:"):
            raise ValueError("invalid synthetic framing")
        return data[10:][::-1]


class ConciseMetadataTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        self.files = fixture()

    def write(self, root, files):
        root.mkdir(mode=0o700, exist_ok=True)
        for path, data in files.items():
            write_private(root / path, data)

    def rewrite(self, files, path, edit):
        metadata, body = canonical.parse_note(files[path])
        edit(metadata)
        files[path] = canonical.render_note(metadata, body)

    def export(self, files, destination):
        inputs = self.root / (destination.name + "-inputs")
        self.write(inputs, files)
        entries = [{"path": path, "source": inputs / path, "group": "synthetic",
                    "sensitivity": "sensitive" if path == "persona/private.md" else "ordinary"}
                   for path in files]
        selective_export.export_files(entries, destination, Cipher())

    def test_concise_catalog_and_helpers_preserve_every_snapshot_field_without_mutation(self):
        previous = explicit(self.files)
        original = copy.deepcopy(self.files)
        self.assertTrue(canonical.validate_files(previous)["valid"])
        self.assertTrue(canonical.validate_files(self.files)["valid"])
        expected = {"format": "personal-context-repository-catalog/v1", "repositories": [ROW]}
        self.assertEqual(canonical.catalog_document(previous), expected)
        self.assertEqual(canonical.catalog_document(self.files), expected)
        repository, _ = canonical.parse_note(self.files["repositories/demo.md"])
        returned = canonical.repository_record(repository)
        returned["name"] = "Changed returned copy"
        self.assertEqual(repository["pc_repository"]["name"], "Demo")
        project, _ = canonical.parse_note(self.files["projects/demo/project.md"])
        returned = canonical.project_record(project)
        self.assertEqual(returned["id"], "demo")
        returned["repository_ids"].clear()
        self.assertEqual(project["pc_project"]["repository_ids"], [REPO])
        self.assertEqual(self.files, original)

    def test_profile_is_explicit_and_conflicting_legacy_copies_never_override_derived_values(self):
        without = dict(self.files)
        marker = json.loads(without[REQUIREMENT_PATH])
        marker["required_capabilities"].remove("concise-metadata-v1")
        without[REQUIREMENT_PATH] = json.dumps(marker).encode()
        self.assertFalse(canonical.validate_files(without)["valid"])
        changes = [
            ("repositories/demo.md", lambda m: m.update(pc_repository_id="repo-" + "c" * 64)),
            ("repositories/demo.md", lambda m: m.update(pc_repository_role="reference")),
            ("repositories/demo.md", lambda m: m["pc_repository"].update(id="repo-" + "c" * 64)),
            ("repositories/demo.md", lambda m: m["pc_repository"].update(kind="persona")),
            ("projects/demo/project.md", lambda m: m["pc_project"].update(id="different")),
            ("projects/demo/project.md", lambda m: m.update(pc_project_id="different")),
            ("persona/work-style.md", lambda m: m.update(pc_section="agents")),
            ("persona/work-style.md", lambda m: m.update(pc_schema_version=True)),
        ]
        for path, change in changes:
            with self.subTest(path=path, change=change):
                files = dict(self.files)
                self.rewrite(files, path, change)
                self.assertFalse(canonical.validate_files(files)["valid"])
        matching = explicit(self.files)
        matching[REQUIREMENT_PATH] = self.files[REQUIREMENT_PATH]
        self.assertTrue(canonical.validate_files(matching)["valid"])

    def test_catalog_membership_and_sensitive_relationship_floors_remain_enforced(self):
        broken = dict(self.files)
        self.rewrite(broken, "projects/demo/project.md", lambda m: m["pc_project"].update(repository_ids=[]))
        self.assertFalse(canonical.validate_files(broken)["valid"])
        self.rewrite(self.files, "persona/work-style.md", lambda m: m.update(
            pc_relations=[{"target": "persona/private.md", "relation": "uses"}]))
        records = {row["path"]: row for row in section_export._records(self.files)}
        self.assertEqual(records["persona/private.md"]["sensitivity"], "sensitive")
        self.assertEqual(records["persona/work-style.md"]["sensitivity"], "sensitive")
        self.assertEqual(records["repositories/demo.md"]["sensitivity"], "ordinary")

    def test_put_and_list_derive_section_preserve_identity_and_reject_stale_revision(self):
        vault = self.root / "vault"
        self.write(vault, self.files)
        listed = section_commands.listing(vault, "persona")
        self.assertEqual({row["section"] for row in listed["notes"]}, {"persona"})
        reviewed = self.root / "reviewed.md"
        metadata, body = canonical.parse_note(self.files["persona/work-style.md"])
        write_private(reviewed, canonical.render_note(metadata, body + "\nReviewed outcome.\n"))
        before = hashlib.sha256(self.files["persona/work-style.md"]).hexdigest()
        section_commands.put(vault, "persona", "persona/work-style.md", reviewed, before)
        self.assertEqual((vault / "persona/work-style.md").read_bytes(), reviewed.read_bytes())
        self.assertEqual((vault / "repositories/demo.md").read_bytes(), self.files["repositories/demo.md"])
        with self.assertRaises(ValueError):
            section_commands.put(vault, "persona", "persona/work-style.md", reviewed, before)

    def test_apply_updates_project_and_repository_membership_together_without_section_fields(self):
        vault = self.root / "vault"
        self.write(vault, self.files)
        proposed = {}
        self.rewrite(proposed := dict(self.files), "projects/demo/project.md",
                     lambda m: m["pc_project"].update(repository_ids=[]))
        self.rewrite(proposed, "repositories/demo.md",
                     lambda m: m["pc_repository"].update(role="reference", project_id=None))
        changes = []
        for number, path in enumerate(("projects/demo/project.md", "repositories/demo.md")):
            source = self.root / f"reviewed-{number}.md"
            write_private(source, proposed[path])
            changes.append({"path": path, "note": str(source),
                            "expected_sha256": hashlib.sha256(self.files[path]).hexdigest()})
        plan = self.root / "changes.json"
        write_private(plan, {"format": section_apply.FORMAT, "changes": changes})
        result = section_apply.apply_notes(vault, plan, self.root / "backup")
        self.assertEqual(result["updated"], 2)
        current, _ = section_commands.load_files(vault)
        self.assertEqual(canonical.catalog_document(current)["repositories"][0]["kind"], "reference")
        self.assertEqual(current["persona/work-style.md"], self.files["persona/work-style.md"])

    def test_refresh_from_explicit_to_concise_preserves_ids_protection_and_catalog(self):
        old, new = self.root / "old", self.root / "new"
        self.export(explicit(self.files), old)
        self.export(self.files, new)
        public = self.root / "implementation"
        public.mkdir(mode=0o700)
        review = self.root / "review"
        prepared = section_refresh.prepare_refresh(old, new, review, Cipher(), public)
        self.assertEqual(prepared["protected_files"], 1)
        section_refresh.apply_refresh(review / "plan.json", self.root / "backup", Cipher())
        files, protected = section_commands.load_files(old, Cipher())
        self.assertEqual(files, self.files)
        self.assertEqual(protected, {"persona/private.md"})
        self.assertEqual(canonical.catalog_document(files)["repositories"], [ROW])

    def test_project_organiser_uses_derived_identity_and_preserves_context_owner(self):
        path = "projects/demo/context/choice.md"
        self.files[path] = note("Decision", "decision:demo", pc_project_id="demo")
        self.assertTrue(canonical.validate_files(self.files)["valid"])
        result = project_layout.organise_files(self.files)
        self.assertEqual(canonical.catalog_document(result["files"])["repositories"], [ROW])
        metadata, _ = canonical.parse_note(result["files"][path])
        self.assertEqual(metadata["pc_project_id"], "demo")
        self.assertNotIn("pc_section", metadata)

    def test_fresh_scaffold_declares_concise_profile_and_omits_derivable_note_fields(self):
        files = scaffold_files()
        self.assertTrue(canonical.concise_profile(files))
        self.assertTrue(canonical.validate_files(files)["valid"])
        for path, data in files.items():
            if path.endswith(".md") and Path(path).name not in {"index.md", "log.md"}:
                metadata, _ = canonical.parse_note(data)
                self.assertFalse(set(metadata) & {"pc_schema_version", "pc_section", "pc_sensitivity"}, path)

    def test_capability_requires_canonical_contract_and_remains_visible_to_older_plugins(self):
        with self.assertRaises(PluginRequirementError):
            requirement_document(["concise-metadata-v1"])
        marker = self.root / "plugin-requirements.json"
        write_private(marker, requirement_document(CAPABILITIES))
        self.assertTrue(status(marker)["compatible"])
        from unittest.mock import patch
        from personal_context_mcp import plugin_runtime
        with patch.object(plugin_runtime, "CAPABILITIES", tuple(value for value in plugin_runtime.CAPABILITIES
                                                                if value != "concise-metadata-v1")):
            with self.assertRaises(PluginRequirementError):
                status(marker)


if __name__ == "__main__":
    unittest.main()
