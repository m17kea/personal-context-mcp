"""Reviewed multi-note changes preserve complete canonical context and recovery."""

import hashlib
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from personal_context_mcp import context_refresh as refresh
from personal_context_mcp import section_apply
from personal_context_mcp import section_commands as section
from personal_context_mcp.canonical_context import SECTIONS, render_note, validate_files
from personal_context_mcp.memory_io import write_private
from personal_context_mcp.plugin_runtime import requirement_document


REPO = "repo-" + "a" * 64


class SectionApplyTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.base = Path(self.temporary.name)
        self.vault = self.base / "vault"
        self.vault.mkdir(mode=0o700)
        self.backup = self.base / "recovery-backup"
        self.plan = self.base / "reviewed-changes.json"
        self.files = {"index.md": b'---\nokf_version: "0.2"\n---\n# Synthetic context\n',
                      ".metadata/plugin-requirements.json": json.dumps(requirement_document(canonical=True)).encode()}
        self.files.update({section_name + "/index.md": ("# " + section_name + "\n").encode()
                           for section_name in SECTIONS})
        self.files["persona/work-style.md"] = self.note("persona", "Preference", "persona:style", "# Authored preference\nDo not overwrite casually.\n")
        for path, content in self.files.items():
            write_private(self.vault / path, content)
        self.assertTrue(validate_files(self.files)["valid"])

    @staticmethod
    def note(section_name, kind, identity, body="# Synthetic note\n", **extra):
        return render_note({"type": kind, "title": "Synthetic note", "pc_schema_version": 2,
                            "pc_id": identity, "pc_section": section_name,
                            "pc_sensitivity": "ordinary", **extra}, body)

    def source(self, name, content):
        path = self.base / name
        write_private(path, content, replace=path.exists())
        return path

    def changes(self, *changes):
        write_private(self.plan, {"format": section_apply.FORMAT, "changes": list(changes)}, replace=self.plan.exists())
        return self.plan

    def change(self, path, content, name="reviewed-note.md", expected=None):
        return {"path": path, "note": str(self.source(name, content)), "expected_sha256": expected}

    def pair(self):
        project = self.note("projects", "Project", "project:demo", "# Demo\n[Source](../repositories/demo.md)\n",
                            pc_project={"id": "demo", "repository_ids": [REPO]})
        repository = self.note("repositories", "Repository", REPO, pc_repository_id=REPO,
            pc_repository={"id": REPO, "kind": "project", "role": "project", "name": "demo",
                           "origin": "https://example.invalid/team/demo.git", "commit": "b" * 40,
                           "branch": "main", "project_id": "demo", "dirty_count": 0, "untracked_count": 0})
        return [self.change("projects/demo.md", project, "reviewed-project.md"),
                self.change("repositories/demo.md", repository, "reviewed-repository.md")]

    def snapshot(self):
        return {path.relative_to(self.vault).as_posix(): path.read_bytes()
                for path in self.vault.rglob("*") if path.is_file()}

    def apply(self):
        return section_apply.apply_notes(self.vault, self.plan, self.backup)

    def test_paired_project_and_repository_are_validated_together_and_applied_with_backup(self):
        changes = self.pair()
        self.changes(*changes)
        before = self.snapshot()
        result = self.apply()
        self.assertEqual((result["created"], result["updated"], result["unchanged"]), (2, 0, 0))
        self.assertFalse(result["exported"] or result["published"])
        current = self.snapshot()
        for path, content in before.items():
            self.assertEqual(current[path], content)
        self.assertTrue(validate_files(current)["valid"])
        receipt = json.loads((self.backup / "receipt.json").read_text())
        self.assertEqual(receipt["status"], "applied")
        for change in changes:
            self.assertEqual((self.backup / "incoming" / change["path"]).read_bytes(),
                             Path(change["note"]).read_bytes())
        self.assertEqual(self.backup.stat().st_mode & 0o777, 0o700)

    def test_exact_reviewed_update_preserves_identity_unknown_metadata_and_other_notes(self):
        original = self.files["persona/work-style.md"]
        updated = self.note("persona", "Preference", "persona:style", "# Reviewed preference\n",
                            custom_field={"retained": [1, "two"]})
        self.changes(self.change("persona/work-style.md", updated, expected=hashlib.sha256(original).hexdigest()), *self.pair())
        result = self.apply()
        self.assertEqual((result["created"], result["updated"]), (2, 1))
        self.assertEqual((self.vault / "persona/work-style.md").read_bytes(), updated)
        self.assertEqual((self.backup / "originals/persona/work-style.md").read_bytes(), original)
        for path, content in self.files.items():
            if path != "persona/work-style.md":
                self.assertEqual((self.vault / path).read_bytes(), content)

    def test_stale_hash_and_missing_create_intent_fail_before_any_note_changes(self):
        original = self.files["persona/work-style.md"]
        for expected in (None, "0" * 64):
            self.changes(self.change("persona/work-style.md", original, expected=expected), *self.pair())
            with self.subTest(expected=expected), self.assertRaises(ValueError):
                self.apply()
            self.assertEqual(self.snapshot(), self.files)
            self.assertFalse(self.backup.exists())

    def test_partial_project_membership_is_invalid_and_does_not_create_anything(self):
        self.changes(self.pair()[0])
        with self.assertRaisesRegex(section.SectionError, "staged-canonical-context-is-invalid"):
            self.apply()
        self.assertEqual(self.snapshot(), self.files)
        self.assertFalse(self.backup.exists())

    def test_source_symlink_wrong_permissions_and_sources_inside_vault_are_rejected(self):
        content = self.note("tasks", "Task", "task:demo")
        regular = self.source("regular.md", content)
        linked = self.base / "linked.md"
        linked.symlink_to(regular)
        for source in (linked, self.vault / "persona/work-style.md"):
            self.changes({"path": "tasks/demo.md", "note": str(source), "expected_sha256": None})
            with self.subTest(source=source.name), self.assertRaises(ValueError):
                self.apply()
            self.assertEqual(self.snapshot(), self.files)
        regular.chmod(0o644)
        self.changes({"path": "tasks/demo.md", "note": str(regular), "expected_sha256": None})
        with self.assertRaises(ValueError):
            self.apply()
        self.assertEqual(self.snapshot(), self.files)
        self.assertFalse(self.backup.exists())

    def test_plan_cannot_delete_repeat_paths_or_change_indexes_and_root_files(self):
        change = self.pair()[0]
        for invalid in ([{**change, "delete": True}], [change, change],
                        [{**change, "path": "projects/index.md"}], [{**change, "path": "AGENTS.md"}],
                        [{**change, "path": "../outside.md"}], [{**change, "path": "tasks/run.py"}]):
            self.changes(*invalid)
            with self.subTest(invalid=invalid), self.assertRaises(ValueError):
                self.apply()
            self.assertEqual(self.snapshot(), self.files)
            self.assertFalse(self.backup.exists())

    def test_duplicate_json_keys_empty_plan_and_excessive_batch_are_rejected(self):
        self.source("reviewed-changes.json", b'{"format":"personal-context-section-changes/v1","changes":[],"changes":[]}')
        with self.assertRaises(ValueError):
            self.apply()
        for entries in ([], self.pair() * 33):
            self.changes(*entries)
            with self.assertRaises(ValueError):
                self.apply()
        self.assertEqual(self.snapshot(), self.files)
        self.assertFalse(self.backup.exists())

    def test_combined_store_bound_is_checked_before_any_new_notes_are_written(self):
        changes = self.pair()
        self.changes(*changes)
        total = sum(len(content) for content in self.files.values())
        total += sum(len(Path(change["note"]).read_bytes()) for change in changes)
        with patch.object(section, "MAX_TOTAL_BYTES", total - 1), self.assertRaisesRegex(section.SectionError, "staged-context-exceeds"):
            self.apply()
        self.assertEqual(self.snapshot(), self.files)
        self.assertFalse(self.backup.exists())

    def test_identity_changes_are_not_hidden_inside_reviewed_whole_note_updates(self):
        original = self.files["persona/work-style.md"]
        changed = self.note("persona", "Preference", "persona:replacement")
        self.changes(self.change("persona/work-style.md", changed, expected=hashlib.sha256(original).hexdigest()))
        with self.assertRaisesRegex(section.SectionError, "identity-change"):
            self.apply()
        self.assertEqual(self.snapshot(), self.files)
        self.assertFalse(self.backup.exists())

    def test_concurrent_unlisted_edit_between_preparation_and_apply_is_preserved(self):
        self.changes(*self.pair())
        real_apply = refresh.apply_refresh
        path = self.vault / "persona/work-style.md"
        concurrent = self.files["persona/work-style.md"] + b"\nConcurrent authored note.\n"

        def changed(plan, backup):
            write_private(path, concurrent, replace=True)
            return real_apply(plan, backup)

        with patch.object(refresh, "apply_refresh", side_effect=changed), self.assertRaises(refresh.RefreshError):
            self.apply()
        self.assertEqual(self.snapshot(), {**self.files, "persona/work-style.md": concurrent})
        self.assertFalse(self.backup.exists())

    def test_reviewed_input_changed_during_staging_is_rejected_before_apply(self):
        changes = self.pair()
        self.changes(*changes)
        real_plan = refresh.plan_refresh

        def change_review(*args):
            plan = real_plan(*args)
            source = Path(changes[0]["note"])
            write_private(source, source.read_bytes() + b"\nUnexpected review change.\n", replace=True)
            return plan

        with patch.object(refresh, "plan_refresh", side_effect=change_review), self.assertRaisesRegex(section.SectionError, "reviewed-input-changed"):
            self.apply()
        self.assertEqual(self.snapshot(), self.files)
        self.assertFalse(self.backup.exists())

    def test_failure_after_first_replacement_restores_originals_and_retains_receipt(self):
        original = self.files["persona/work-style.md"]
        updated = self.note("persona", "Preference", "persona:style", "# Reviewed update\n")
        self.changes(self.change("persona/work-style.md", updated, expected=hashlib.sha256(original).hexdigest()), *self.pair())
        real_install = refresh._install_file
        calls = []

        def fail_second(*args):
            calls.append(args[2])
            if len(calls) == 2:
                raise OSError("synthetic injected installation failure")
            return real_install(*args)

        with patch.object(refresh, "_install_file", side_effect=fail_second), self.assertRaisesRegex(refresh.RefreshError, "original files restored"):
            self.apply()
        self.assertEqual(self.snapshot(), self.files)
        self.assertEqual(json.loads((self.backup / "receipt.json").read_text())["status"], "rolled-back")
        self.assertEqual((self.backup / "originals/persona/work-style.md").read_bytes(), original)

    def test_backup_is_explicit_new_and_outside_the_vault(self):
        self.changes(*self.pair())
        self.backup.mkdir(mode=0o700)
        write_private(self.backup / "preserve.txt", b"existing backup")
        with self.assertRaisesRegex(section.SectionError, "backup-must-be-new"):
            self.apply()
        with self.assertRaisesRegex(section.SectionError, "outside-vault"):
            section_apply.apply_notes(self.vault, self.plan, self.vault / "backup")
        self.assertEqual(self.snapshot(), self.files)
        self.assertEqual((self.backup / "preserve.txt").read_bytes(), b"existing backup")


if __name__ == "__main__":
    unittest.main()
