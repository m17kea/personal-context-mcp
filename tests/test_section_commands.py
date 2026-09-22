"""Canonical maintenance preserves complete private OKF and transport boundaries."""

import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

from personal_context_mcp import section_commands as section, selective_export
from personal_context_mcp.canonical_context import SECTIONS, render_note, validate_files
from personal_context_mcp.plugin_runtime import requirement_document
from personal_context_mcp.registry import list_repositories, prepare_clone


class FakeCipher:
    recipient = "age1" + "q" * 58

    def encrypt(self, data):
        return b"SYNTHETIC:" + data[::-1]

    def decrypt(self, data):
        if not data.startswith(b"SYNTHETIC:"):
            raise ValueError("invalid synthetic ciphertext")
        return data[10:][::-1]


class SectionCommandTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.vault = self.root / "vault"
        self.vault.mkdir(mode=0o700)
        self.files = {"index.md": b'---\nokf_version: "0.2"\n---\n# Synthetic context\n',
                      ".metadata/plugin-requirements.json": json.dumps(requirement_document(canonical=True)).encode()}
        self.files.update({name + "/index.md": ("# " + name + "\n").encode() for name in SECTIONS})
        self.files["persona/work-style.md"] = self.note("persona", "Preference", "preference:style")
        self.repository_id = "repo-" + "a" * 64
        self.row = {"id": self.repository_id, "kind": "reference", "role": "reference",
                    "origin": "https://example.invalid/team/reference.git", "name": "Reference",
                    "commit": "b" * 40, "branch": "main", "project_id": None,
                    "dirty_count": 0, "untracked_count": 0}
        self.files["repositories/reference.md"] = self.note("repositories", "Repository", self.repository_id,
                pc_repository_id=self.repository_id, pc_repository=self.row)
        self.write_files(self.vault, self.files)
        self.assertTrue(validate_files(self.files)["valid"])

    @staticmethod
    def note(section_name, kind, identity, body="# Synthetic note\n", **extra):
        return render_note({"type": kind, "title": "Synthetic note", "pc_schema_version": 2,
                            "pc_id": identity, "pc_section": section_name, "pc_sensitivity": "ordinary", **extra}, body)

    @staticmethod
    def write_files(root, files):
        for path, data in files.items():
            target = root / path
            target.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
            target.write_bytes(data)
            target.chmod(0o600)

    def reviewed(self, data):
        path = self.root / "reviewed.md"
        path.write_bytes(data)
        path.chmod(0o600)
        return path

    def snapshot(self):
        return {p.relative_to(self.vault).as_posix(): p.read_bytes() for p in self.vault.rglob("*") if p.is_file()}

    def test_old_and_mixed_markers_cannot_fall_back_to_private_vault(self):
        marker = self.vault / ".metadata/plugin-requirements.json"
        for mixed in (False, True):
            with self.subTest(mixed=mixed):
                original = marker.read_bytes()
                self.write_files(self.vault, {"_system/plugin.json": original})
                if not mixed:
                    marker.unlink()
                before = self.snapshot()
                with patch.object(section, "_inventory", side_effect=AssertionError("must reject before vault fallback")):
                    with self.assertRaisesRegex(ValueError, "legacy-or-mixed"):
                        section.check(self.vault)
                self.assertEqual(self.snapshot(), before)
                self.write_files(self.vault, {".metadata/plugin-requirements.json": original})
                (self.vault / "_system/plugin.json").unlink()

    def test_incomplete_or_empty_transport_cannot_be_read_or_mutated_as_vault(self):
        export = self.vault / ".metadata/export"
        export.mkdir(mode=0o700)
        for incomplete in (False, True):
            with self.subTest(incomplete=incomplete):
                if incomplete:
                    self.write_files(self.vault, {".metadata/export/inventory.json": b"{}"})
                before = self.snapshot()
                with patch.object(section, "_inventory", side_effect=AssertionError("must reject before vault fallback")):
                    with self.assertRaises(ValueError):
                        section.check(self.vault)
                note = self.reviewed(self.note("persona", "Preference", "preference:new"))
                with self.assertRaisesRegex(ValueError, "decrypted-editable-vault"):
                    section.put(self.vault, "persona", "persona/new.md", note)
                self.assertEqual(self.snapshot(), before)

    def distilled_vault(self):
        self.files.pop("conversations/index.md")
        (self.vault / "conversations/index.md").unlink()
        self.files[".metadata/plugin-requirements.json"] = json.dumps(requirement_document(
            ["canonical-okf-v1", "distilled-context-v1", "selective-export-v2"])).encode()
        self.write_files(self.vault, self.files)

    def owner_vault(self):
        self.distilled_vault()
        self.files.pop("decisions/index.md")
        (self.vault / "decisions/index.md").unlink()
        self.files[".metadata/plugin-requirements.json"] = json.dumps(requirement_document(
            ["canonical-okf-v1", "project-folders-v1", "distilled-context-v1", "owned-decisions-v1", "selective-export-v2"])).encode()
        self.write_files(self.vault, self.files)

    def export(self, private=False):
        if private:
            self.files["persona/work-style.md"] = self.note("persona", "Preference", "preference:style", pc_sensitivity="sensitive")
            self.write_files(self.vault, self.files)
        destination = self.root / "export"
        entries = [{"source": str(self.vault / path), "path": path, "group": "context",
                    "sensitivity": "sensitive" if private and path == "persona/work-style.md" else "ordinary"} for path in self.files]
        cipher = FakeCipher() if private else None
        selective_export.export_files(entries, destination, cipher)
        return destination, cipher

    def test_check_list_and_catalog_use_complete_canonical_notes(self):
        before = self.snapshot()
        report = section.check(self.vault)
        self.assertTrue(report["valid"])
        self.assertEqual(report["repositories"], 1)
        result = section.listing(self.vault, "persona")
        self.assertEqual(len(result["notes"]), 1)
        self.assertNotIn("body", result["notes"][0])
        self.assertFalse(result["bodies_included"])
        adapter = self.root / "adapter"
        section.export_catalog(self.vault, adapter)
        self.assertEqual(list_repositories(adapter)["repositories"], [self.row])
        self.assertEqual(prepare_clone(adapter, self.repository_id, self.root / "clone")["commit"], self.row["commit"])
        self.assertEqual(self.snapshot(), before)
        self.assertFalse((self.vault / "registry").exists())

    def test_distilled_listing_catalog_export_and_repeated_layout_keep_six_sections(self):
        from personal_context_mcp.project_layout import organise_files
        from personal_context_mcp.section_export import prepare_export, export_plan
        self.distilled_vault()
        before = self.snapshot()
        report = section.listing(self.vault)
        self.assertEqual(len(report["sections"]), 6)
        self.assertNotIn("conversations", report["sections"])
        adapter = self.root / "distilled-adapter"
        section.export_catalog(self.vault, adapter)
        self.assertEqual(list_repositories(adapter)["repositories"], [self.row])
        organised = organise_files(before)["files"]
        self.assertEqual(organise_files(organised)["files"], organised)
        self.assertFalse(any(path.startswith("conversations/") for path in organised))
        self.assertEqual(len(validate_files(organised)["sections"]), 6)
        prepared = self.root / "distilled-prepared"
        prepare_export(self.vault, prepared)
        destination = self.root / "distilled-export"
        export_plan(prepared / "plan.json", destination, public_root=Path(__file__).resolve().parents[1])
        exported = section.check(destination)
        self.assertTrue(exported["valid"])
        self.assertEqual(len(exported["sections"]), 6)
        self.assertEqual(self.snapshot(), before)

    def test_distilled_put_and_listing_cannot_recreate_retired_conversation_section(self):
        self.distilled_vault()
        before = self.snapshot()
        reviewed = self.reviewed(self.note("conversations", "Conversation", "conversation:example"))
        with self.assertRaisesRegex(ValueError, "section-unavailable-in-declared-profile"):
            section.put(self.vault, "conversations", "conversations/example.md", reviewed)
        with self.assertRaisesRegex(ValueError, "section-unavailable-in-declared-profile"):
            section.listing(self.vault, "conversations")
        self.assertEqual(self.snapshot(), before)

    def test_owned_decision_put_list_catalog_and_export_preserve_five_section_profile(self):
        from personal_context_mcp.project_layout import organise_files
        from personal_context_mcp.section_export import prepare_export, export_plan
        self.owner_vault()
        decision = self.reviewed(self.note("tasks", "Decision", "decision:work", pc_task_id="task:small"))
        before = self.snapshot()
        with self.assertRaisesRegex(ValueError, "staged-canonical-context-is-invalid"):
            section.put(self.vault, "tasks", "tasks/small/rationale.md", decision)
        self.assertEqual(self.snapshot(), before)
        section.put(self.vault, "tasks", "tasks/small.md", self.reviewed(self.note("tasks", "Task", "task:small")))
        decision = self.reviewed(self.note("tasks", "Decision", "decision:work", pc_task_id="task:small"))
        section.put(self.vault, "tasks", "tasks/small/rationale.md", decision)
        listed = section.listing(self.vault)
        self.assertEqual(len(listed["sections"]), 5)
        self.assertEqual({row["type"] for row in listed["notes"] if row["section"] == "tasks"}, {"Task", "Decision"})
        with self.assertRaisesRegex(ValueError, "section-unavailable-in-declared-profile"):
            section.listing(self.vault, "decisions")
        adapter = self.root / "owner-adapter"
        section.export_catalog(self.vault, adapter)
        self.assertEqual(list_repositories(adapter)["repositories"], [self.row])
        organised = organise_files(self.snapshot())["files"]
        self.assertEqual(organise_files(organised)["files"], organised)
        self.assertEqual(len(validate_files(organised)["sections"]), 5)
        prepared = self.root / "owner-prepared"
        prepare_export(self.vault, prepared)
        destination = self.root / "owner-export"
        export_plan(prepared / "plan.json", destination, public_root=Path(__file__).resolve().parents[1])
        report = section.check(destination)
        self.assertTrue(report["valid"])
        self.assertEqual(len(report["sections"]), 5)
        self.assertFalse((destination / "decisions").exists())

    @unittest.skipUnless(shutil.which("git"), "Git is required for an ordinary scaffold checkout")
    def test_plain_canonical_git_scaffold_is_checkable_but_not_mutable(self):
        subprocess.run([shutil.which("git"), "init", "--quiet", str(self.vault)], check=True, capture_output=True)
        before = {path: (self.vault / path).read_bytes() for path in self.files}
        report = section.check(self.vault)
        self.assertTrue(report["valid"])
        self.assertFalse(report["transport_verified"])
        with self.assertRaises(ValueError):
            section.put(self.vault, "tasks", "tasks/new-task.md", self.reviewed(self.note("tasks", "Task", "task:new")))
        self.assertEqual(before, {path: (self.vault / path).read_bytes() for path in self.files})
        self.assertFalse((self.vault / "tasks/new-task.md").exists())

    @unittest.skipUnless(shutil.which("git"), "Git is required for an ordinary scaffold checkout")
    def test_plain_git_cannot_claim_valid_for_sensitive_or_credential_notes(self):
        subprocess.run([shutil.which("git"), "init", "--quiet", str(self.vault)], check=True, capture_output=True)
        for content in (
            self.note("persona", "Preference", "preference:style", pc_sensitivity="sensitive"),
            self.note("persona", "Preference", "preference:style", body="api_key: sk-" + "a" * 48 + "\n"),
        ):
            self.write_files(self.vault, {"persona/work-style.md": content})
            with self.assertRaisesRegex(ValueError, "plaintext-git-needs-reviewed-selective-export"):
                section.check(self.vault)
            result = self.cli("check", "--repository", self.vault)
            self.assertEqual(result.returncode, 2)
            self.assertNotIn("sk-", result.stderr + result.stdout)
            self.assertNotIn("work-style", result.stderr + result.stdout)

    def test_create_and_exact_reviewed_update_preserve_other_bytes(self):
        before = self.snapshot()
        new = self.note("tasks", "Task", "task:review", body="# Reviewed task\n")
        result = section.put(self.vault, "tasks", "tasks/review-plan.md", self.reviewed(new))
        self.assertTrue(result["created"])
        self.assertFalse(result["exported"])
        for path, data in before.items():
            self.assertEqual((self.vault / path).read_bytes(), data)
        update = new.replace(b"# Reviewed task", b"# Completed review")
        result = section.put(self.vault, "tasks", "tasks/review-plan.md", self.reviewed(update), hashlib.sha256(new).hexdigest())
        self.assertTrue(result["updated"])
        self.assertEqual((self.vault / "tasks/review-plan.md").read_bytes(), update)
        self.assertEqual((self.vault / "tasks/review-plan.md").stat().st_mode & 0o777, 0o600)

    def test_existing_note_requires_matching_hash_and_unchanged_identity(self):
        original = self.files["persona/work-style.md"]
        note = self.reviewed(original)
        for expected in (None, "0" * 64):
            with self.assertRaises(ValueError):
                section.put(self.vault, "persona", "persona/work-style.md", note, expected)
        changed_identity = original.replace(b"preference:style", b"preference:other")
        with self.assertRaises(ValueError):
            section.put(self.vault, "persona", "persona/work-style.md", self.reviewed(changed_identity), hashlib.sha256(original).hexdigest())
        self.assertEqual(self.snapshot(), self.files)

    def test_invalid_whole_bundle_and_bad_note_fail_without_writes(self):
        before = self.snapshot()
        invalid = self.note("tasks", "Task", "preference:style")
        with self.assertRaises(ValueError):
            section.put(self.vault, "tasks", "tasks/new-task.md", self.reviewed(invalid))
        broken_link = self.note("tasks", "Task", "task:new", body="[Missing](missing.md)\n")
        with self.assertRaises(ValueError):
            section.put(self.vault, "tasks", "tasks/new-task.md", self.reviewed(broken_link))
        malformed = b"---\ntype: Task\ntype: Preference\n---\nPrivate body\n"
        with self.assertRaises(ValueError):
            section.put(self.vault, "tasks", "tasks/new-task.md", self.reviewed(malformed))
        self.assertEqual(self.snapshot(), before)

    def test_readable_paths_and_sections_cannot_escape_vault(self):
        note = self.reviewed(self.note("tasks", "Task", "task:new"))
        for path in ("../outside.md", "/tmp/outside.md", "tasks/../outside.md", "tasks/index.md", "tasks/log.md", "persona/mismatch.md", "tasks/random-1234567890abcdef.md"):
            with self.subTest(path=path), self.assertRaises(ValueError):
                section.put(self.vault, "tasks", path, note)
        self.assertEqual(self.snapshot(), self.files)

    def test_concurrent_unrelated_change_blocks_target_write(self):
        actual = section._inventory
        calls = 0
        def changed(root, **kwargs):
            nonlocal calls
            calls += 1
            if calls == 2:
                (self.vault / "persona/work-style.md").write_bytes(self.files["persona/work-style.md"] + b"\nExternal edit\n")
            return actual(root, **kwargs)
        with patch.object(section, "_inventory", changed), self.assertRaises(ValueError):
            section.put(self.vault, "tasks", "tasks/new-task.md", self.reviewed(self.note("tasks", "Task", "task:new")))
        self.assertFalse((self.vault / "tasks/new-task.md").exists())
        self.assertIn(b"External edit", (self.vault / "persona/work-style.md").read_bytes())

    def test_private_vault_refuses_git_symlinks_and_open_permissions(self):
        (self.vault / ".git").mkdir()
        with self.assertRaises(ValueError): section.check(self.vault)
        (self.vault / ".git").rmdir()
        target = self.vault / "persona/work-style.md"
        data = target.read_bytes()
        target.unlink()
        target.symlink_to(self.reviewed(data))
        with self.assertRaises(ValueError): section.check(self.vault)
        target.unlink();target.write_bytes(data);target.chmod(0o644)
        with self.assertRaises(ValueError): section.check(self.vault)

    def test_export_check_authenticates_sensitive_records_only_in_memory(self):
        store, cipher = self.export(private=True)
        before = {p.relative_to(store).as_posix(): p.read_bytes() for p in store.rglob("*") if p.is_file()}
        self.assertTrue(section.check(store, cipher)["valid"])
        self.assertTrue(section.listing(store, "persona", cipher)["notes"][0]["sensitive"])
        self.assertEqual(before, {p.relative_to(store).as_posix(): p.read_bytes() for p in store.rglob("*") if p.is_file()})
        with self.assertRaises(ValueError): section.check(store)
        with self.assertRaises(ValueError): section.put(store, "tasks", "tasks/new-task.md", self.reviewed(self.note("tasks", "Task", "task:new")))
        self.assertFalse((store / "persona/work-style.md").exists())

    def test_export_cannot_underprotect_explicit_sensitive_note(self):
        self.files["persona/work-style.md"] = self.note("persona", "Preference", "preference:style", pc_sensitivity="sensitive")
        self.write_files(self.vault, self.files)
        store, cipher = self.export()
        with self.assertRaisesRegex(ValueError, "export-protection-disagrees"):
            section.check(store, cipher)

    def test_export_cannot_leave_sensitive_links_or_metadata_relations_ordinary(self):
        for metadata_relation in (False, True):
            with self.subTest(metadata_relation=metadata_relation):
                relation = {"pc_relations": [{"target": "persona/work-style.md", "relation": "uses preference"}]} if metadata_relation else {}
                body = "# Reference\n" if metadata_relation else "[Preference](../persona/work-style.md)\n"
                self.files["repositories/reference.md"] = self.note("repositories", "Repository", self.repository_id,
                    body=body, pc_repository_id=self.repository_id, pc_repository=self.row, **relation)
                self.write_files(self.vault, self.files)
                store, cipher = self.export(private=True)
                with self.assertRaisesRegex(ValueError, "export-protection-disagrees"):
                    section.check(store, cipher)
                shutil.rmtree(store)

    def test_export_extra_or_corrupt_files_cannot_evade_whole_bundle_check(self):
        store, cipher = self.export()
        (store / "unindexed.md").write_bytes(b"Unindexed data")
        with self.assertRaises(ValueError): section.check(store, cipher)
        (store / "unindexed.md").unlink()
        (store / "persona/work-style.md").write_bytes(b"Changed outside export")
        with self.assertRaises(ValueError): section.check(store, cipher)

    def test_protected_validation_errors_do_not_reveal_titles_or_paths(self):
        self.files["persona/work-style.md"] = b"---\ninvalid: YAML_PRIVATE_SENTINEL\n---\n"
        self.write_files(self.vault, self.files)
        store = self.root / "broken-export"
        entries = [{"source": str(self.vault / path), "path": path, "group": "context", "sensitivity": "sensitive" if path == "persona/work-style.md" else "ordinary"} for path in self.files]
        cipher = FakeCipher()
        selective_export.export_files(entries, store, cipher)
        report = section.check(store, cipher)
        self.assertFalse(report["valid"])
        encoded = json.dumps(report)
        self.assertNotIn("work-style.md", encoded)
        self.assertNotIn("YAML_PRIVATE_SENTINEL", encoded)
        self.assertIn("[redacted]", encoded)

    def cli(self, *arguments):
        source = Path(__file__).resolve().parents[1]
        package = self.root / "cli-package/personal-context"
        if not package.exists():
            built = subprocess.run([sys.executable, "-I", str(source / "scripts/build_plugin.py"), "--output", str(package)], capture_output=True, text=True)
            self.assertEqual(built.returncode, 0, built.stderr)
        return subprocess.run([sys.executable, "-I", "-S", str(package / "scripts/cli.py"), "section", *map(str, arguments)], capture_output=True, text=True)

    def test_standalone_cli_organises_repo_free_project_without_changing_source(self):
        self.files["projects/early-idea.md"] = self.note("projects", "Project", "project:early",
            pc_project={"id": "early", "repository_ids": []})
        self.write_files(self.vault, self.files)
        source_export, _cipher = self.export()
        before = self.snapshot()
        source_before = {p.relative_to(source_export): p.read_bytes() for p in source_export.rglob("*") if p.is_file()}
        destination = self.root / "organised"
        result = self.cli("organise-projects", "--repository", source_export,
            "--destination", destination, "--public-root", Path(__file__).resolve().parents[1])
        self.assertEqual(result.returncode, 0, result.stderr)
        report = json.loads(result.stdout)
        self.assertEqual(report["layout"], "project-folders-v1")
        self.assertFalse(report["source_modified"])
        self.assertFalse(report["published"])
        self.assertEqual(self.snapshot(), before)
        self.assertEqual({p.relative_to(source_export): p.read_bytes() for p in source_export.rglob("*") if p.is_file()}, source_before)
        self.assertTrue((destination / "projects/early-idea/project.md").is_file())
        self.assertTrue((destination / "projects/early-idea/index.md").is_file())
        self.assertTrue((destination / "projects/early-idea/context/index.md").is_file())
        checked = self.cli("check", "--repository", destination)
        self.assertEqual(checked.returncode, 0, checked.stderr)
        self.assertTrue(json.loads(checked.stdout)["valid"])

    def test_standalone_retirement_cli_requires_exact_review_then_repeats_without_review(self):
        self.files["conversations/index.md"] = b"# Conversations\n"
        self.files["index.md"] += b"\n- [Conversations](conversations/index.md)\n"
        self.write_files(self.vault, self.files)
        source, _cipher = self.export()
        source_before = {p.relative_to(source): p.read_bytes() for p in source.rglob("*") if p.is_file()}
        destination = self.root / "retired"
        arguments = ("retire-conversations", "--repository", source, "--destination", destination,
                     "--public-root", Path(__file__).resolve().parents[1])
        self.assertEqual(self.cli(*arguments).returncode, 2)
        self.assertFalse(destination.exists())
        review = self.root / "retirement-review.json"
        review.write_text(json.dumps({"format": "personal-context-conversation-retirement-review/v1",
            "replacements": {path: hashlib.sha256(self.files[path]).hexdigest()
                             for path in ("conversations/index.md", "index.md")}}))
        review.chmod(0o600)
        result = self.cli(*arguments, "--review", review)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(json.loads(result.stdout)["removed_logical_files"], 1)
        self.assertFalse((destination / "conversations").exists())
        self.assertEqual({p.relative_to(source): p.read_bytes() for p in source.rglob("*") if p.is_file()}, source_before)
        repeated = self.root / "retired-again"
        result = self.cli("retire-conversations", "--repository", destination, "--destination", repeated,
                          "--public-root", Path(__file__).resolve().parents[1])
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(json.loads(result.stdout)["removed_logical_files"], 0)
        self.assertEqual(len(section.check(repeated)["sections"]), 6)

    def test_standalone_organise_decisions_moves_reviewed_note_then_repeats_without_review(self):
        from personal_context_mcp.canonical_context import parse_note
        self.distilled_vault()
        self.files[".metadata/plugin-requirements.json"] = json.dumps(requirement_document(
            ["canonical-okf-v1", "project-folders-v1", "distilled-context-v1", "selective-export-v2"])).encode()
        self.files["decisions/index.md"] = b"# Decisions\n\n- [Rationale](rationale.md)\n"
        self.files["decisions/rationale.md"] = self.note("decisions", "Decision", "decision:style")
        self.write_files(self.vault, self.files)
        source, _cipher = self.export()
        before = {p.relative_to(source): p.read_bytes() for p in source.rglob("*") if p.is_file()}
        destination = self.root / "owned-export"
        arguments = ("organise-decisions", "--repository", source, "--destination", destination,
                     "--public-root", Path(__file__).resolve().parents[1])
        self.assertEqual(self.cli(*arguments).returncode, 2)
        self.assertFalse(destination.exists())
        review = self.root / "decision-review.json"
        review.write_text(json.dumps({"format": "personal-context-decision-layout-review/v1",
            "moves": {"decisions/rationale.md": {"sha256": hashlib.sha256(self.files["decisions/rationale.md"]).hexdigest(),
                      "destination": "agents/rationale.md"}}, "replacements": {},
            "retire": {"decisions/index.md": hashlib.sha256(self.files["decisions/index.md"]).hexdigest()}}))
        review.chmod(0o600)
        result = self.cli(*arguments, "--review", review)
        self.assertEqual(result.returncode, 0, result.stderr)
        report = json.loads(result.stdout)
        self.assertEqual(report["layout"], "owned-decisions-v1")
        self.assertEqual(report["moved_records"], 1)
        metadata, body = parse_note((destination / "agents/rationale.md").read_bytes())
        self.assertEqual(metadata["pc_id"], "decision:style")
        self.assertEqual(metadata["type"], "Decision")
        self.assertEqual(body, parse_note(self.files["decisions/rationale.md"])[1])
        self.assertFalse((destination / "decisions").exists())
        self.assertEqual({p.relative_to(source): p.read_bytes() for p in source.rglob("*") if p.is_file()}, before)
        repeated = self.root / "owned-again"
        result = self.cli("organise-decisions", "--repository", destination, "--destination", repeated,
                          "--public-root", Path(__file__).resolve().parents[1])
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(json.loads(result.stdout)["moved_records"], 0)
        self.assertEqual(len(section.check(repeated)["sections"]), 5)

    def test_cli_review_export_roundtrip_and_invalid_check_exit(self):
        preparation = self.root / "prepared"
        result = self.cli("prepare-export", "--vault", self.vault, "--output", preparation)
        self.assertEqual(result.returncode, 0, result.stderr)
        export = self.root / "cli-export"
        result = self.cli("export", "--plan", preparation / "plan.json", "--destination", export, "--public-root", Path(__file__).resolve().parents[1])
        self.assertEqual(result.returncode, 0, result.stderr)
        result = self.cli("check", "--repository", export)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertTrue(json.loads(result.stdout)["valid"])
        invalid = self.note("tasks", "Task", "task:broken", body="[Broken](missing.md)\n")
        self.write_files(self.vault, {"tasks/broken.md": invalid})
        result = self.cli("check", "--repository", self.vault)
        self.assertEqual(result.returncode, 2)
        self.assertFalse(json.loads(result.stdout)["valid"])

    @unittest.skipUnless(os.environ.get("PERSONAL_CONTEXT_AGE_TEST_BINARY"), "set PERSONAL_CONTEXT_AGE_TEST_BINARY for canonical CLI encryption")
    def test_cli_real_age_canonical_prepare_encrypt_check_import(self):
        binary = Path(os.environ["PERSONAL_CONTEXT_AGE_TEST_BINARY"])
        keygen = binary.with_name("age-keygen")
        key = self.root / "synthetic.agekey"
        subprocess.run([str(keygen), "-o", str(key)], check=True, capture_output=True)
        key.chmod(0o600)
        recipient = subprocess.run([str(keygen), "-y", str(key)], check=True, capture_output=True, text=True).stdout.strip()
        private = self.note("persona", "Preference", "preference:style", body="# Private synthetic note\n", pc_sensitivity="sensitive")
        self.write_files(self.vault, {"persona/work-style.md": private})
        preparation = self.root / "age-prepared"
        result = self.cli("prepare-export", "--vault", self.vault, "--output", preparation)
        self.assertEqual(result.returncode, 0, result.stderr)
        export = self.root / "age-export"
        result = self.cli("export", "--plan", preparation / "plan.json", "--destination", export, "--public-root", Path(__file__).resolve().parents[1], "--recipient", recipient, "--identity", key, "--age-binary", binary)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertGreater(json.loads(result.stdout)["sensitive_files"], 0)
        self.assertFalse((export / "persona/work-style.md").exists())
        result = self.cli("check", "--repository", export, "--identity", key, "--age-binary", binary)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertTrue(json.loads(result.stdout)["valid"])
        from personal_context_mcp.memory_store import AgeCipher
        restored = self.root / "restored"
        selective_export.import_files(export, restored, AgeCipher(binary, recipient, identity=key))
        self.assertEqual((restored / "persona/work-style.md").read_bytes(), private)

    def test_standalone_pure_python_parser_works_without_site_packages(self):
        source = Path(__file__).resolve().parents[1]
        package = self.root / "package/personal-context"
        build = subprocess.run([sys.executable, "-I", str(source / "scripts/build_plugin.py"), "--output", str(package)], capture_output=True, text=True)
        self.assertEqual(build.returncode, 0, build.stderr)
        self.assertTrue((package / "runtime/licenses/PyYAML-LICENSE").exists())
        self.assertFalse(list((package / "runtime/yaml").glob("*.so")))
        poison = self.root / "poison"
        poison.mkdir()
        marker = self.root / "executed"
        (poison / "yaml.py").write_text("from pathlib import Path\nPath(" + repr(str(marker)) + ").touch()\nraise RuntimeError('untrusted parser')\n")
        environment = dict(os.environ, PYTHONPATH=str(poison))
        result = subprocess.run([sys.executable, "-I", "-S", str(package / "scripts/cli.py"), "section", "check", "--repository", str(self.vault)], cwd=poison, env=environment, capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertTrue(json.loads(result.stdout)["valid"])
        self.assertFalse(marker.exists())
        manifest = json.loads((package / "runtime-manifest.json").read_bytes())
        self.assertEqual(manifest["dependencies"]["PyYAML"]["implementation"], "pure-python")
        self.assertIn("runtime/licenses/PyYAML-LICENSE", manifest["files"])
        event = json.dumps({"cwd": str(source)})
        hook = subprocess.run([sys.executable, "-I", "-S", str(package / "scripts/track_project.py")], input=event, env=dict(environment, PERSONAL_CONTEXT_VAULT=str(self.vault)), capture_output=True, text=True)
        self.assertEqual(hook.returncode, 0, hook.stderr)
        self.assertIn("canonical", hook.stderr)
        self.assertFalse((self.vault / "registry").exists())


if __name__ == "__main__":
    unittest.main()
