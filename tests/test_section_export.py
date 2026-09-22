"""Canonical exports bind a whole private vault and enforce protection floors."""

import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from personal_context_mcp import canonical_context as canonical
from personal_context_mcp import section_export as export
from personal_context_mcp import selective_export as transport
from personal_context_mcp.plugin_runtime import requirement_document


class FakeCipher:
    """Test framing only; not encryption or authentication."""

    recipient = "age1" + "q" * 58

    def encrypt(self, data):
        return b"SYNTHETIC:" + data[::-1]

    def decrypt(self, data):
        if not data.startswith(b"SYNTHETIC:"):
            raise ValueError("invalid synthetic frame")
        return data[10:][::-1]


def note(name, body="Synthetic work.\n", sensitivity="ordinary"):
    return canonical.render_note({"type": "Task", "title": name,
                                  "pc_schema_version": 2, "pc_id": "task:" + name,
                                  "pc_section": "tasks", "pc_sensitivity": sensitivity}, body)


def fixture():
    files = {"index.md": b'---\nokf_version: "0.2"\n---\n# Context\n',
             ".metadata/plugin-requirements.json": json.dumps(requirement_document(canonical=True)).encode()}
    files.update({section + "/index.md": ("# " + section + "\n").encode()
                  for section in canonical.SECTIONS})
    files["tasks/build-search.md"] = note("build-search")
    return files


class SectionExportTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.base = Path(temporary.name)
        self.vault = self.base / "vault"
        self.vault.mkdir(mode=0o700)
        self.prepared = self.base / "prepared"
        self.destination = self.base / "export"
        self.files = fixture()
        self.assertTrue(canonical.validate_files(self.files)["valid"])
        for path, data in self.files.items():
            self.put(self.vault, path, data)

    def put(self, root, path, data):
        destination = root / path
        destination.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
        destination.write_bytes(data)
        destination.chmod(0o600)
        return destination

    @property
    def plan_path(self):
        return self.prepared / "plan.json"

    def prepare(self):
        return export.prepare_export(self.vault, self.prepared)

    def edit_plan(self, function):
        plan = json.loads(self.plan_path.read_text())
        function(plan)
        self.plan_path.write_text(json.dumps(plan))

    def assert_rejected(self, pattern=None, cipher=None):
        with self.assertRaisesRegex(ValueError, pattern or ".*"):
            export.export_plan(self.plan_path, self.destination, cipher)
        self.assertFalse(self.destination.exists())

    def test_ordinary_roundtrip_preserves_every_byte_and_does_not_mutate_source(self):
        prepared = self.prepare()
        self.assertEqual(len(self.files), prepared["ordinary_files"])
        self.assertEqual(0, prepared["sensitive_files"])
        self.assertFalse(prepared["published"])
        result = export.export_plan(self.plan_path, self.destination)
        restored = self.base / "restored"
        transport.import_files(self.destination, restored)
        self.assertEqual(len(self.files), result["files"])
        for path, original in self.files.items():
            self.assertEqual(original, (self.vault / path).read_bytes())
            self.assertEqual(original, (self.destination / path).read_bytes())
            self.assertEqual(original, (restored / path).read_bytes())

    def test_explicit_sensitive_note_and_linking_index_are_encrypted(self):
        protected = note("quiet-goal", "Synthetic confidential objective.\n", "sensitive")
        self.put(self.vault, "tasks/quiet-goal.md", protected)
        index = b"# Tasks\n[Quiet goal](quiet-goal.md)\n"
        self.put(self.vault, "tasks/index.md", index)
        summary = self.prepare()
        self.assertEqual(2, summary["sensitive_files"])
        result = export.export_plan(self.plan_path, self.destination, FakeCipher())
        self.assertEqual(2, result["sensitive_files"])
        self.assertFalse((self.destination / "tasks/quiet-goal.md").exists())
        self.assertFalse((self.destination / "tasks/index.md").exists())
        restored = self.base / "restored"
        transport.import_files(self.destination, restored, FakeCipher())
        self.assertEqual(protected, (restored / "tasks/quiet-goal.md").read_bytes())
        self.assertEqual(index, (restored / "tasks/index.md").read_bytes())

    def test_sensitive_export_requires_cipher_before_destination_creation(self):
        self.put(self.vault, "tasks/private-goal.md", note("private-goal", sensitivity="sensitive"))
        self.prepare()
        self.assert_rejected()

    def test_metadata_only_relationship_inherits_protected_target_and_cannot_downgrade(self):
        self.put(self.vault, "tasks/quiet-goal.md", note("quiet-goal", sensitivity="sensitive"))
        metadata, body = canonical.parse_note(self.files["tasks/build-search.md"])
        metadata["pc_relations"] = [{"target": "tasks/quiet-goal.md", "relation": "depends on"}]
        self.put(self.vault, "tasks/build-search.md", canonical.render_note(metadata, body))
        self.put(self.vault, "tasks/index.md", b"# Tasks\n[Search](build-search.md)\n")
        summary = self.prepare()
        self.assertEqual(3, summary["sensitive_files"])
        self.edit_plan(lambda p: next(r for r in p["files"] if r["path"] == "tasks/build-search.md").update(sensitivity="ordinary"))
        self.assert_rejected("downgrade", FakeCipher())

    def test_credentials_held_without_frozen_copy_and_never_exported(self):
        secret = note("credential-example", 'api_key="synthetic-credential-value-12345"\n')
        self.put(self.vault, "tasks/credential-example.md", secret)
        summary = self.prepare()
        self.assertEqual(1, summary["held_files"])
        self.assertFalse((self.prepared / "working/tasks/credential-example.md").exists())
        result = export.export_plan(self.plan_path, self.destination)
        self.assertEqual(1, result["held_files"])
        for path in self.destination.rglob("*"):
            if path.is_file():
                self.assertNotIn(b"synthetic-credential-value-12345", path.read_bytes())
        self.assertEqual(secret, (self.vault / "tasks/credential-example.md").read_bytes())

    def test_hand_edit_cannot_export_credential_as_sensitive(self):
        self.put(self.vault, "tasks/credential-example.md", note("credential-example", 'password="synthetic-secret-12345"\n'))
        self.prepare()
        self.edit_plan(lambda p: next(r for r in p["files"] if r["sensitivity"] == "exclude").update(sensitivity="sensitive"))
        self.assert_rejected("downgrade", FakeCipher())

    def test_quoted_metadata_sensitive_floor_cannot_be_downgraded(self):
        data = note("private-goal", sensitivity="sensitive").replace(b"pc_sensitivity: sensitive", b'"pc_sensitivity": "sensitive"')
        self.put(self.vault, "tasks/private-goal.md", data)
        self.prepare()
        self.edit_plan(lambda p: next(r for r in p["files"] if r["path"] == "tasks/private-goal.md").update(sensitivity="ordinary"))
        self.assert_rejected("downgrade")

    def test_source_bytes_changed_since_review_require_new_plan(self):
        self.prepare()
        self.put(self.vault, "tasks/build-search.md", note("build-search", "Changed intent.\n"))
        self.assert_rejected("revision-changed")

    def test_added_or_deleted_vault_note_cannot_be_omitted_from_review(self):
        self.prepare()
        added = self.put(self.vault, "tasks/extra-goal.md", note("extra-goal"))
        self.assert_rejected("membership-changed")
        added.unlink()
        (self.vault / "tasks/build-search.md").unlink()
        self.assert_rejected("membership-changed")

    def test_extra_missing_or_changed_frozen_file_is_rejected(self):
        self.prepare()
        extra = self.put(self.prepared / "working", "tasks/extra-goal.md", note("extra-goal"))
        self.assert_rejected("frozen-export")
        extra.unlink()
        target = self.prepared / "working/tasks/build-search.md"
        original = target.read_bytes()
        target.unlink()
        self.assert_rejected("frozen-export")
        self.put(self.prepared / "working", "tasks/build-search.md", original + b"Changed frozen bytes.\n")
        self.assert_rejected("frozen-export")

    def test_edited_plan_omission_duplicate_and_group_change_are_rejected(self):
        self.prepare()
        original = self.plan_path.read_bytes()
        self.edit_plan(lambda p: p["files"].pop())
        self.assert_rejected("membership-changed")
        self.plan_path.write_bytes(original)
        self.edit_plan(lambda p: p["files"].append(p["files"][0]))
        self.assert_rejected("invalid-section-export-record")
        self.plan_path.write_bytes(original)
        self.edit_plan(lambda p: p["files"][0].update(group="other"))
        self.assert_rejected("invalid-section-export-record")

    def test_reviewed_upgrade_requires_backlink_upgrade_too(self):
        self.put(self.vault, "tasks/index.md", b"# Tasks\n[Build](build-search.md)\n")
        self.prepare()
        self.edit_plan(lambda p: next(r for r in p["files"] if r["path"] == "tasks/build-search.md").update(sensitivity="sensitive"))
        self.assert_rejected("linked-protection", FakeCipher())
        self.edit_plan(lambda p: next(r for r in p["files"] if r["path"] == "tasks/index.md").update(sensitivity="sensitive"))
        result = export.export_plan(self.plan_path, self.destination, FakeCipher())
        self.assertEqual(2, result["sensitive_files"])

    def test_held_required_index_blocks_invalid_partial_export(self):
        self.prepare()
        self.edit_plan(lambda p: next(r for r in p["files"] if r["path"] == "tasks/index.md").update(sensitivity="exclude"))
        self.assert_rejected("held-files-prevent-valid")

    def test_existing_destination_is_never_replaced(self):
        self.prepare()
        kept = self.put(self.destination, "authored.md", b"Owner work\n")
        with self.assertRaises(ValueError):
            export.export_plan(self.plan_path, self.destination)
        self.assertEqual(b"Owner work\n", kept.read_bytes())

    def test_private_vault_and_plan_must_stay_outside_git(self):
        (self.vault / ".git").mkdir(mode=0o700)
        with self.assertRaises(ValueError):
            self.prepare()
        self.assertFalse(self.prepared.exists())
        (self.vault / ".git").rmdir()
        self.prepare()
        self.put(self.prepared, ".git/HEAD", b"ref: refs/heads/main\n")
        self.assert_rejected()

    def test_symlink_and_readable_private_source_fail_closed(self):
        target = self.vault / "tasks/build-search.md"
        target.chmod(0o644)
        with self.assertRaises(ValueError):
            self.prepare()
        self.assertFalse(self.prepared.exists())
        target.chmod(0o600)
        outside = self.base / "outside.md"
        outside.write_bytes(target.read_bytes())
        outside.chmod(0o600)
        target.unlink()
        target.symlink_to(outside)
        with self.assertRaises(ValueError):
            self.prepare()
        self.assertFalse(self.prepared.exists())

    def test_frozen_output_cannot_be_nested_inside_source(self):
        with self.assertRaisesRegex(ValueError, "separate"):
            export.prepare_export(self.vault, self.vault / "frozen")
        self.assertFalse((self.vault / "frozen").exists())

    def test_source_change_during_final_validation_publishes_nothing(self):
        self.prepare()
        real_load = export._load_vault
        calls = []

        def mutate_before_second_load(vault):
            calls.append(vault)
            if len(calls) == 2:
                self.put(self.vault, "tasks/build-search.md", note("build-search", "Concurrent update.\n"))
            return real_load(vault)

        with patch.object(export, "_load_vault", side_effect=mutate_before_second_load):
            self.assert_rejected("changed-during-export-validation")


if __name__ == "__main__":
    unittest.main()
