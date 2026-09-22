"""Canonical refresh plans preserve identity, private boundaries and recovery."""

import copy
import fcntl
import json
import os
from pathlib import Path
import stat
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

from personal_context_mcp import canonical_context as canonical
from personal_context_mcp import context_refresh as physical
from personal_context_mcp import section_refresh as refresh
from personal_context_mcp import selective_export as transport
from personal_context_mcp.canonical_migration import _load
from personal_context_mcp.memory_store import AgeCipher
from personal_context_mcp.plugin_runtime import requirement_document


def note(identity="preference:workflow", body="# Workflow\n\nA synthetic ordinary preference.\n", **metadata):
    return canonical.render_note({"type": "Preference", "title": "Synthetic preference",
                                  "pc_schema_version": 2, "pc_id": identity,
                                  "pc_section": "persona", "pc_sensitivity": "ordinary", **metadata}, body)


def fixture():
    files = {"index.md": b'---\nokf_version: "0.2"\n---\n# Context\n\n[Persona](persona/index.md)\n',
             ".metadata/plugin-requirements.json": json.dumps(requirement_document(capabilities=[
                 "canonical-okf-v1", "selective-export-v2", "project-folders-v1",
                 "distilled-context-v1", "owned-decisions-v1"])).encode(),
             "persona/workflow.md": note(),
             "persona/quiet-choice.md": note("preference:quiet", "# Quiet choice\n\nA protected synthetic preference.\n")}
    files.update({section + "/index.md": ("# " + section.capitalize() + "\n").encode()
                  for section in ("persona", "agents", "projects", "repositories", "tasks")})
    return files


class FakeCipher:
    """Synthetic framing, not encryption or authentication."""
    recipient = "age1" + "q" * 58

    def __init__(self, label=b"SYNTHETIC"):
        self.label = label

    def encrypt(self, data):
        return self.label + b":" + data[::-1]

    def decrypt(self, data):
        prefix = self.label + b":"
        if not data.startswith(prefix):
            raise ValueError("invalid synthetic frame")
        return data[len(prefix):][::-1]


class SectionRefreshTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.base = Path(temporary.name)
        self.repository = self.base / "repository"
        self.export = self.base / "candidate"
        self.output = self.base / "review"
        self.backup = self.base / "backup"
        self.public = self.base / "implementation"
        self.public.mkdir(mode=0o700)
        self.cipher = FakeCipher()
        self.private = "persona/quiet-choice.md"

    def export_files(self, files, destination, protected=(), cipher=None):
        inputs = Path(tempfile.mkdtemp(prefix="synthetic-inputs-", dir=self.base))
        entries = []
        for ordinal, (path, data) in enumerate(files.items()):
            source = inputs / str(ordinal)
            source.write_bytes(data)
            source.chmod(0o600)
            entries.append({"source": source, "path": path, "group": "synthetic",
                            "sensitivity": "sensitive" if path in protected else "ordinary"})
        transport.export_files(entries, destination, cipher)

    def pair(self, old=None, new=None, old_protected=None, new_protected=None):
        old = fixture() if old is None else old
        new = dict(old) if new is None else new
        old_protected = {self.private} if old_protected is None else old_protected
        new_protected = old_protected if new_protected is None else new_protected
        self.export_files(old, self.repository, old_protected, self.cipher)
        self.export_files(new, self.export, new_protected, self.cipher)
        return old, new

    @staticmethod
    def snapshot(root):
        return {path.relative_to(root).as_posix():
                (stat.S_IMODE(path.stat().st_mode), None if path.is_dir() else path.read_bytes())
                for path in root.rglob("*")}

    def prepare(self):
        return refresh.prepare_refresh(self.repository, self.export, self.output,
                                       cipher=self.cipher, public_root=self.public)

    def apply(self):
        return refresh.apply_refresh(self.output / "plan.json", self.backup, cipher=self.cipher)

    def test_prepare_is_read_only_private_and_binds_complete_logical_and_physical_revisions(self):
        old, new = self.pair()
        before, candidate = self.snapshot(self.repository), self.snapshot(self.export)
        result = self.prepare()
        self.assertFalse(result["applied"])
        self.assertFalse(result["source_modified"])
        self.assertFalse(result["published"])
        self.assertTrue(result["review_required"])
        self.assertEqual("plan.json", result["plan"])
        self.assertEqual(before, self.snapshot(self.repository))
        self.assertEqual(candidate, self.snapshot(self.export))
        self.assertFalse(self.backup.exists())
        self.assertEqual(0o700, stat.S_IMODE(self.output.stat().st_mode))
        plan_path = self.output / "plan.json"
        self.assertEqual(0o600, stat.S_IMODE(plan_path.stat().st_mode))
        plan = json.loads(plan_path.read_bytes())
        self.assertEqual(set(old), set(plan["logical"]["live"]))
        self.assertEqual(set(new), set(plan["logical"]["candidate"]))
        self.assertEqual("preference:quiet", plan["logical"]["live"][self.private]["pc_id"])
        self.assertTrue(plan["logical"]["live"][self.private]["protected"])
        self.assertEqual(set(plan["refresh"]["superseded"]),
                         set(plan["refresh"]["live"]["files"]) - set(plan["refresh"]["candidate"]["files"]))
        self.assertNotIn("preference:quiet", json.dumps(result))

    def test_apply_preserves_identity_and_git_replaces_obsolete_transport_with_private_backup(self):
        old = fixture()
        new = dict(old)
        moved = "persona/quiet-workflow.md"
        new[moved] = new.pop(self.private)
        new["persona/workflow.md"] = note(body="# Workflow\n\nA reviewed revised preference.\n")
        new["tasks/next-step.md"] = canonical.render_note({"type": "Task", "title": "Next step",
            "pc_schema_version": 2, "pc_id": "task:next-step", "pc_section": "tasks"}, "A new action.\n")
        self.pair(old, new, new_protected={moved})
        (self.repository / ".git").mkdir(mode=0o700)
        (self.repository / ".git/HEAD").write_text("ref: refs/heads/main\n")
        before, candidate = self.snapshot(self.repository), self.snapshot(self.export)
        self.prepare()
        plan = json.loads((self.output / "plan.json").read_bytes())
        result = self.apply()
        self.assertTrue(result["applied"])
        self.assertTrue(result["backup_created"])
        self.assertFalse(result["published"])
        self.assertNotIn(str(self.backup), json.dumps(result))
        self.assertEqual((new, {moved}), _load(self.repository, self.cipher))
        self.assertEqual(candidate, self.snapshot(self.export))
        self.assertEqual(before[".git/HEAD"], self.snapshot(self.repository)[".git/HEAD"])
        for path in plan["refresh"]["superseded"]:
            self.assertFalse((self.repository / path).exists())
            self.assertEqual(before[path][1], (self.backup / "originals" / path).read_bytes())
        self.assertEqual("applied", json.loads((self.backup / "receipt.json").read_bytes())["status"])
        self.assertFalse((self.repository / moved).exists())

    def test_missing_identity_is_refused_before_review_output_exists(self):
        old = fixture()
        new = dict(old)
        del new["persona/workflow.md"]
        self.pair(old, new)
        before = self.snapshot(self.repository)
        with self.assertRaisesRegex(ValueError, "existing-identities"):
            self.prepare()
        self.assertFalse(self.output.exists())
        self.assertEqual(before, self.snapshot(self.repository))

    def test_identity_retirement_can_keep_record_as_reference_without_dropping_history(self):
        old = fixture()
        new = dict(old)
        metadata, body = canonical.parse_note(old["persona/workflow.md"])
        new["persona/workflow.md"] = canonical.render_note({**metadata, "type": "Reference", "status": "retired"}, body)
        self.pair(old, new)
        self.prepare()
        self.apply()
        self.assertEqual(new, _load(self.repository, self.cipher)[0])

    def test_protection_floor_cannot_be_lowered_by_rename_body_change_or_path_reuse(self):
        for variation in ("same-path", "rename", "reuse"):
            with self.subTest(variation=variation), tempfile.TemporaryDirectory() as temporary:
                base = Path(temporary)
                old = fixture()
                new = dict(old)
                metadata, _ = canonical.parse_note(new[self.private])
                target = self.private if variation == "same-path" else "persona/renamed-choice.md"
                del new[self.private]
                new[target] = canonical.render_note(metadata, "An innocuous revised body.\n")
                new_protected = set()
                if variation == "reuse":
                    new[self.private] = note("preference:new-owner", "A replacement owner.\n")
                    new_protected.add(target)
                self.export_files(old, base / "old", {self.private}, self.cipher)
                self.export_files(new, base / "new", new_protected, self.cipher)
                with self.assertRaisesRegex(ValueError, "lower-existing-protection"):
                    refresh.prepare_refresh(base / "old", base / "new", base / "plan", self.cipher, self.public)
                self.assertFalse((base / "plan").exists())

    def test_unidentified_protected_record_cannot_disappear(self):
        old = fixture()
        old["persona/log.md"] = b"# History\n\nA protected owner history.\n"
        new = dict(old)
        del new["persona/log.md"]
        self.pair(old, new, old_protected={self.private, "persona/log.md"}, new_protected={self.private})
        with self.assertRaisesRegex(ValueError, "protected-records"):
            self.prepare()
        self.assertFalse(self.output.exists())

    def test_unindexed_file_in_either_export_is_never_implicitly_deleted(self):
        self.pair()
        for root in (self.repository, self.export):
            with self.subTest(root=root):
                extra = root / "owner-authored.txt"
                extra.write_text("Unique owner content")
                extra.chmod(0o600)
                with self.assertRaises(ValueError):
                    self.prepare()
                self.assertFalse(self.output.exists())
                self.assertEqual("Unique owner content", extra.read_text())
                extra.unlink()

    def test_noncanonical_or_unprotected_sensitive_candidate_is_rejected(self):
        for variation in ("dangling", "declared-sensitive", "credential"):
            with self.subTest(variation=variation), tempfile.TemporaryDirectory() as temporary:
                base = Path(temporary)
                old = fixture()
                new = dict(old)
                if variation == "dangling":
                    new["persona/workflow.md"] = note(body="[Missing](missing.md)\n")
                elif variation == "declared-sensitive":
                    new["persona/workflow.md"] = note(pc_sensitivity="sensitive")
                else:
                    new["persona/workflow.md"] = note(body="-----BEGIN OPENSSH PRIVATE KEY-----\nsynthetic-only\n-----END OPENSSH PRIVATE KEY-----\n")
                self.export_files(old, base / "old", {self.private}, self.cipher)
                self.export_files(new, base / "new", {self.private}, self.cipher)
                with self.assertRaises(ValueError):
                    refresh.prepare_refresh(base / "old", base / "new", base / "plan", self.cipher, self.public)
                self.assertFalse((base / "plan").exists())

    def test_stale_physical_preimages_modes_or_candidate_abort_before_backup(self):
        for variation in ("source-bytes", "source-mode", "candidate-bytes", "candidate-extra"):
            with self.subTest(variation=variation), tempfile.TemporaryDirectory() as temporary:
                base = Path(temporary)
                files = fixture()
                old, new, plan, backup = (base / name for name in ("old", "new", "plan", "backup"))
                self.export_files(files, old, {self.private}, self.cipher)
                self.export_files(files, new, {self.private}, self.cipher)
                refresh.prepare_refresh(old, new, plan, self.cipher, self.public)
                if variation == "source-mode":
                    (old / "persona/workflow.md").chmod(0o640)
                else:
                    target = old if variation == "source-bytes" else new
                    path = target / ("unindexed.txt" if variation == "candidate-extra" else "persona/workflow.md")
                    path.write_bytes(b"Changed after review\n")
                    path.chmod(0o600)
                before = self.snapshot(old)
                with self.assertRaises(ValueError):
                    refresh.apply_refresh(plan / "plan.json", backup, self.cipher)
                self.assertEqual(before, self.snapshot(old))
                self.assertFalse(backup.exists())

    def test_edited_logical_or_physical_plan_and_duplicate_json_fail(self):
        self.pair()
        self.prepare()
        plan_path = self.output / "plan.json"
        original = json.loads(plan_path.read_bytes())
        for variation in ("logical", "physical", "duplicate"):
            with self.subTest(variation=variation):
                plan = copy.deepcopy(original)
                if variation == "logical":
                    plan["logical"]["live"][self.private]["protected"] = False
                elif variation == "physical":
                    plan["refresh"]["superseded"] = []
                text = json.dumps(plan)
                if variation == "duplicate":
                    text = text[:-1] + ', "logical": {}}'
                plan_path.write_text(text)
                before = self.snapshot(self.repository)
                with self.assertRaises(ValueError):
                    self.apply()
                self.assertFalse(self.backup.exists())
                self.assertEqual(before, self.snapshot(self.repository))
        plan_path.write_text(json.dumps(original))

    def test_wrong_cipher_and_missing_identity_fail_without_mutation(self):
        self.pair()
        self.prepare()
        before = self.snapshot(self.repository)
        for cipher in (None, FakeCipher(b"OTHER")):
            with self.subTest(cipher=cipher), self.assertRaises(ValueError):
                refresh.apply_refresh(self.output / "plan.json", self.backup, cipher)
            self.assertFalse(self.backup.exists())
            self.assertEqual(before, self.snapshot(self.repository))

    def test_plain_readable_vault_is_not_a_refresh_export(self):
        self.pair()
        plain = self.base / "plain"
        plain.mkdir(mode=0o700)
        for path, data in fixture().items():
            target = plain / path
            target.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
            target.write_bytes(data)
            target.chmod(0o600)
        with self.assertRaisesRegex(ValueError, "selective-exports"):
            refresh.prepare_refresh(plain, self.export, self.output, self.cipher, self.public)
        self.assertFalse(self.output.exists())

    def test_public_code_git_private_roots_and_overlap_boundaries_reject(self):
        self.pair()
        for repository, export, output, public in (
            (self.repository, self.export, self.output, self.repository),
            (self.repository, self.export, self.output, self.base),
            (self.repository, self.export, self.public / "review", self.public),
            (self.repository, self.export, self.repository / "review", self.public),
            (self.repository, self.repository, self.output, self.public),
            (self.repository, self.export, self.output, None),
        ):
            with self.subTest(repository=repository, export=export, output=output, public=public), self.assertRaises(ValueError):
                refresh.prepare_refresh(repository, export, output, self.cipher, public)
        (self.export / ".git").mkdir(mode=0o700)
        (self.export / ".git/HEAD").write_text("ref: refs/heads/main\n")
        with self.assertRaises(ValueError):
            self.prepare()
        (self.export / ".git/HEAD").unlink()
        (self.export / ".git").rmdir()
        git_plan = self.base / "git-plan"
        git_plan.mkdir(mode=0o700)
        (git_plan / ".git").mkdir(mode=0o700)
        (git_plan / ".git/HEAD").write_text("ref: refs/heads/main\n")
        with self.assertRaises(ValueError):
            refresh.prepare_refresh(self.repository, self.export, git_plan / "plan", self.cipher, self.public)
        self.assertFalse(self.output.exists())

    def test_backup_overlap_existing_or_public_root_refused(self):
        self.pair()
        self.prepare()
        existing = self.base / "existing-backup"
        existing.mkdir(mode=0o700)
        (existing / "owner.txt").write_text("Keep owner backup")
        for backup in (self.repository / "backup", self.export / "backup", self.output / "backup", self.public / "backup", existing):
            with self.subTest(backup=backup):
                before = self.snapshot(self.repository)
                with self.assertRaises(ValueError):
                    refresh.apply_refresh(self.output / "plan.json", backup, self.cipher)
                self.assertEqual(before, self.snapshot(self.repository))
        self.assertEqual("Keep owner backup", (existing / "owner.txt").read_text())

    def test_change_during_logical_verification_aborts_preparation(self):
        self.pair()
        original = refresh._logical
        count = 0

        def changed_after_read(*args):
            nonlocal count
            result = original(*args)
            count += 1
            if count == 2:
                (self.repository / "persona/workflow.md").write_bytes(b"Concurrent owner edit\n")
            return result

        with patch.object(refresh, "_logical", side_effect=changed_after_read):
            with self.assertRaisesRegex(ValueError, "changed-during-validation"):
                self.prepare()
        self.assertFalse(self.output.exists())
        self.assertEqual(b"Concurrent owner edit\n", (self.repository / "persona/workflow.md").read_bytes())

    def test_failed_write_rolls_back_original_export_and_keeps_recovery_backup(self):
        old = fixture()
        new = dict(old)
        new["persona/workflow.md"] = note(body="Reviewed updated preference.\n")
        self.pair(old, new)
        self.prepare()
        before = self.snapshot(self.repository)
        actual = physical._install_file
        count = 0

        def fail_second_write(*args):
            nonlocal count
            count += 1
            if count == 2:
                raise OSError("synthetic write failure")
            return actual(*args)

        with patch.object(physical, "_install_file", side_effect=fail_second_write):
            with self.assertRaisesRegex(ValueError, "original files restored"):
                self.apply()
        self.assertEqual(before, self.snapshot(self.repository))
        self.assertEqual((old, {self.private}), _load(self.repository, self.cipher))
        self.assertEqual("rolled-back", json.loads((self.backup / "receipt.json").read_bytes())["status"])

    def test_snapshot_uses_fresh_directory_description_without_releasing_original_lock(self):
        directory = self.base / "held"
        directory.mkdir(mode=0o700)
        (directory / "index.md").write_bytes(b"Before replacement\n")
        (directory / "index.md").chmod(0o600)
        with physical._root(directory) as held:
            fcntl.flock(held, fcntl.LOCK_EX | fcntl.LOCK_NB)
            original = os.listdir
            seen = []

            def stale_held_iterator(descriptor):
                # Emulate Btrfs retaining the held directory's old offset after
                # atomic replacement. A new open description sees every entry.
                seen.append(descriptor)
                return [] if descriptor == held else original(descriptor)

            with patch.object(physical.os, "listdir", side_effect=stale_held_iterator):
                first = physical._snapshot(held, live=True)
                replacement = directory / "replacement"
                replacement.write_bytes(b"After replacement\n")
                replacement.chmod(0o600)
                replacement.replace(directory / "index.md")
                second = physical._snapshot(held, live=True)
            self.assertNotIn(held, seen)
            self.assertEqual({"index.md"}, set(first["files"]))
            self.assertEqual({"index.md"}, set(second["files"]))
            self.assertNotEqual(first["files"]["index.md"]["sha256"], second["files"]["index.md"]["sha256"])
            with physical._root(directory) as contender:
                with self.assertRaises(BlockingIOError):
                    fcntl.flock(contender, fcntl.LOCK_EX | fcntl.LOCK_NB)

    @unittest.skipUnless(os.environ.get("PERSONAL_CONTEXT_AGE_TEST_BINARY"), "set PERSONAL_CONTEXT_AGE_TEST_BINARY for real age")
    def test_actual_age_cli_prepare_and_apply_with_identity_restore_exact_canonical_bytes(self):
        binary = Path(os.environ["PERSONAL_CONTEXT_AGE_TEST_BINARY"])
        keygen = binary.with_name("age-keygen")
        key = self.base / "synthetic.agekey"
        subprocess.run([str(keygen), "-o", str(key)], check=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        key.chmod(0o600)
        recipient = subprocess.run([str(keygen), "-y", str(key)], check=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE).stdout.decode().strip()
        self.cipher = AgeCipher(binary, recipient, key)
        old = fixture()
        new = dict(old)
        new["persona/workflow.md"] = note(body="An updated ordinary choice.\n")
        self.pair(old, new)
        prefix = [sys.executable, "-m", "personal_context_mcp", "section"]
        keys = ["--identity", str(key), "--age-binary", str(binary)]
        prepared = subprocess.run(prefix + ["prepare-refresh", "--repository", str(self.repository),
            "--export", str(self.export), "--output", str(self.output), "--public-root", str(self.public)] + keys,
            check=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        self.assertTrue(json.loads(prepared.stdout)["review_required"])
        applied = subprocess.run(prefix + ["apply-refresh", "--plan", str(self.output / "plan.json"),
            "--backup", str(self.backup)] + keys, check=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        self.assertTrue(json.loads(applied.stdout)["applied"])
        self.assertEqual((new, {self.private}), _load(self.repository, self.cipher))
        self.assertNotIn(b"preference:quiet", prepared.stdout + applied.stdout)
        for path in self.repository.rglob("*"):
            if path.is_file():
                self.assertNotIn(b"A protected synthetic preference.", path.read_bytes())
                self.assertNotIn(b"AGE-SECRET-KEY-", path.read_bytes())


if __name__ == "__main__":
    unittest.main()
