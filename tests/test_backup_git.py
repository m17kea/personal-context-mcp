"""Synthetic encrypted snapshot transfers across an explicit Git boundary."""

import base64
import hashlib
import json
import os
from pathlib import Path
import shutil
import stat
import subprocess
import tempfile
import unittest
from unittest.mock import patch

from personal_context_mcp import backup, backup_git
from personal_context_mcp.memory_store import AgeCipher, EventStore, StoreError


class FakeCipher:
    """Not encryption: exercise transport validation; age has separate tests."""

    recipient = "age1" + "q" * 58

    def encrypt(self, value):
        return b"SYNTHETIC:" + base64.b64encode(value)

    def decrypt(self, value):
        if not value.startswith(b"SYNTHETIC:"):
            raise StoreError("Invalid synthetic ciphertext")
        return base64.b64decode(value[10:], validate=True)


@unittest.skipUnless(shutil.which("git"), "Git executable is required")
class GitBackupTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.base = Path(temporary.name)
        self.project = self.base / "public-code"
        self.repository = self.base / "private-backup"
        self.initialize(self.project)
        self.initialize(self.repository)
        self.cipher = FakeCipher()
        self.store = EventStore(self.base / "private" / "archive", self.cipher, None)
        self.event = {"event_id": "synthetic/session/item-1", "text": "Synthetic private source."}
        self.store.append(self.event)
        self.snapshot = self.base / "backups" / "original"
        self.created = backup.create_backup(self.store, self.snapshot)
        self.snapshot_id = self.created["manifest_sha256"]
        self.destination = self.base / "imports" / "snapshot"

    def git(self, directory, *arguments):
        env = {key: value for key, value in os.environ.items() if not key.startswith("GIT_")}
        env.update(GIT_CONFIG_NOSYSTEM="1", GIT_CONFIG_GLOBAL=os.devnull)
        return subprocess.run(
            [shutil.which("git"), "-C", str(directory), "-c", "user.name=Synthetic Test",
             "-c", "user.email=synthetic@example.invalid", "-c", "core.hooksPath=" + os.devnull,
             *arguments], stdout=subprocess.PIPE, stderr=subprocess.PIPE,
            check=True, env=env, timeout=10,
        ).stdout.decode().strip()

    def initialize(self, directory):
        directory.mkdir(mode=0o755)
        self.git(directory, "init", "--quiet")
        (directory / "README.md").write_text("Synthetic existing content\n")
        self.git(directory, "add", "README.md")
        self.git(directory, "commit", "--quiet", "-m", "Synthetic fixture")

    def export(self, **changes):
        arguments = {"snapshot": self.snapshot, "repository": self.repository,
                     "project_root": self.project, "cipher": self.cipher}
        arguments.update(changes)
        return backup_git.export_git_backup(**arguments)

    def imported(self, **changes):
        arguments = {"repository": self.repository, "snapshot_id": self.snapshot_id,
                     "destination": self.destination, "project_root": self.project,
                     "cipher": self.cipher}
        arguments.update(changes)
        return backup_git.import_git_backup(**arguments)

    def exported_path(self):
        return self.repository / "snapshots" / self.snapshot_id

    def test_export_preserves_existing_files_and_never_stages_commits_or_pushes(self):
        marker = self.repository / "user-note.txt"
        marker.write_text("Synthetic user edit")
        self.git(self.repository, "add", "user-note.txt")
        index_before = (self.repository / ".git" / "index").read_bytes()
        head_before = self.git(self.repository, "rev-parse", "HEAD")
        result = self.export(expected_manifest_sha256=self.snapshot_id)
        self.assertEqual(result["snapshot_id"], self.snapshot_id)
        self.assertTrue(result["authenticated"])
        self.assertEqual(result["decrypted_events"], 1)
        self.assertFalse(result["staged"] or result["committed"] or result["pushed"])
        self.assertEqual(marker.read_text(), "Synthetic user edit")
        self.assertEqual((self.repository / ".git" / "index").read_bytes(), index_before)
        self.assertEqual(self.git(self.repository, "rev-parse", "HEAD"), head_before)
        self.assertEqual((self.exported_path() / "manifest.json").read_bytes(),
                         (self.snapshot / "manifest.json").read_bytes())
        for path in self.exported_path().rglob("*"):
            self.assertEqual(stat.S_IMODE(path.stat().st_mode), 0o700 if path.is_dir() else 0o600)
            if path.is_file():
                self.assertNotIn(self.event["text"].encode(), path.read_bytes())

    def test_import_from_fresh_clone_accepts_checkout_modes_and_restores_privately(self):
        self.export()
        self.git(self.repository, "add", "snapshots")
        self.git(self.repository, "commit", "--quiet", "-m", "Synthetic ciphertext snapshot")
        clone = self.base / "fresh-clone"
        self.git(self.base, "clone", "--quiet", "--no-hardlinks", str(self.repository), str(clone))
        # Git does not preserve private directory or file permission bits.
        clone.chmod(0o755)
        for path in (clone / "snapshots").rglob("*"):
            path.chmod(0o755 if path.is_dir() else 0o644)
        (clone / "snapshots").chmod(0o755)
        cloned = clone / "snapshots" / self.snapshot_id
        before = {p.relative_to(cloned): p.read_bytes() for p in cloned.rglob("*") if p.is_file()}
        result = self.imported(repository=clone)
        self.assertEqual(result["manifest_sha256"], self.snapshot_id)
        self.assertTrue(result["authenticated"])
        self.assertEqual(before, {p.relative_to(self.destination): p.read_bytes()
                                  for p in self.destination.rglob("*") if p.is_file()})
        for path in (self.destination, *self.destination.rglob("*")):
            self.assertEqual(stat.S_IMODE(path.stat().st_mode), 0o700 if path.is_dir() else 0o600)
        recovered = self.base / "restored" / "archive"
        backup.restore_backup(self.destination, recovered, self.cipher,
                              expected_manifest_sha256=self.snapshot_id)
        self.assertEqual(EventStore(recovered, self.cipher, None).read_events(), [self.event])
        with self.assertRaises(ValueError):
            backup.verify_backup(cloned, self.cipher)

    def test_public_checkout_nested_paths_and_shared_git_worktrees_are_rejected(self):
        worktree = self.base / "public-worktree"
        self.git(self.project, "worktree", "add", "--quiet", "--detach", str(worktree), "HEAD")
        nested = self.project / "nested"
        self.initialize(nested)
        for repository in (self.project, nested, worktree, self.project / ".git"):
            with self.subTest(repository=repository):
                with self.assertRaises(ValueError):
                    self.export(repository=repository)
                self.assertFalse((repository / "snapshots").exists())

    def test_repository_must_be_existing_exact_git_root_not_bare_or_subdirectory(self):
        unversioned = self.base / "unversioned"
        unversioned.mkdir(mode=0o755)
        subdirectory = self.repository / "subdirectory"
        subdirectory.mkdir(mode=0o755)
        bare = self.base / "bare"
        self.git(self.base, "init", "--bare", "--quiet", str(bare))
        for repository in (unversioned, subdirectory, bare, self.base / "missing"):
            with self.subTest(repository=repository):
                with self.assertRaises(ValueError):
                    self.export(repository=repository)
                self.assertFalse((repository / "snapshots").exists())

    def test_existing_export_and_import_destinations_are_never_replaced(self):
        self.export()
        marker = self.exported_path() / "user-file"
        marker.write_text("Synthetic existing export edit")
        with self.assertRaisesRegex(StoreError, "new destination"):
            self.export()
        self.assertEqual(marker.read_text(), "Synthetic existing export edit")
        marker.unlink()
        self.destination.parent.mkdir(mode=0o700)
        self.destination.mkdir(mode=0o700)
        local_marker = self.destination / "user-file"
        local_marker.write_text("Synthetic existing import edit")
        with self.assertRaisesRegex(StoreError, "new destination"):
            self.imported()
        self.assertEqual(local_marker.read_text(), "Synthetic existing import edit")

    def test_import_rejects_changed_extra_and_missing_files_without_publication(self):
        self.export()
        source = next((self.exported_path() / "archive").glob("*.age"))
        original = source.read_bytes()
        source.write_bytes(original[:-1])
        with self.assertRaises(StoreError):
            self.imported()
        source.write_bytes(original)
        source.unlink()
        with self.assertRaises(StoreError):
            self.imported()
        source.write_bytes(original)
        for directory in (self.exported_path(), self.exported_path() / "archive"):
            extra = directory / "private-key.txt"
            extra.write_text("Synthetic private key")
            with self.assertRaises(StoreError):
                self.imported()
            extra.unlink()
        self.assertFalse(self.destination.exists())

    def test_exact_snapshot_id_is_required_and_manifest_replacement_fails(self):
        self.export()
        for identifier in ("../escape", "A" * 64, "short", 3, self.snapshot_id + "/archive"):
            with self.subTest(identifier=identifier):
                with self.assertRaisesRegex(StoreError, "SHA-256"):
                    self.imported(snapshot_id=identifier)
        manifest_path = self.exported_path() / "manifest.json"
        manifest = json.loads(manifest_path.read_bytes())
        manifest["retention_days"] = 30
        manifest_path.write_text(json.dumps(manifest))
        with patch.object(self.cipher, "decrypt", side_effect=AssertionError("must reject digest first")):
            with self.assertRaisesRegex(StoreError, "expected digest"):
                self.imported()
        self.assertFalse(self.destination.exists())

    def test_export_and_import_require_decryption_and_reject_plaintext_disguised_as_age(self):
        with self.assertRaises(StoreError):
            self.export(cipher=None)
        source = next((self.snapshot / "archive").glob("*.age"))
        plaintext = b"age-encryption.org/v1\nSYNTHETIC-SECRET-KEY-DO-NOT-EXPORT"
        timestamp, identifier, _ = source.name.split("-")
        digest = hashlib.sha256(plaintext).hexdigest()
        name = f"{timestamp}-{identifier}-{digest}.age"
        manifest_path = self.snapshot / "manifest.json"
        manifest = json.loads(manifest_path.read_bytes())
        del manifest["files"][source.name]
        manifest["files"][name] = {"bytes": len(plaintext), "sha256": digest}
        manifest["ciphertext_bytes"] = len(plaintext)
        source.unlink()
        replacement = source.with_name(name)
        replacement.write_bytes(plaintext)
        replacement.chmod(0o600)
        manifest_path.write_text(json.dumps(manifest))
        self.assertFalse(backup.verify_backup(self.snapshot)["authenticated"])
        with self.assertRaises(StoreError):
            self.export()
        self.assertFalse((self.repository / "snapshots").exists())
        # Even a matching attacker-supplied manifest cannot turn key text into
        # an authenticated event. Import must decrypt before publishing too.
        new_id = hashlib.sha256(manifest_path.read_bytes()).hexdigest()
        shutil.copytree(self.snapshot, self.repository / "snapshots" / new_id)
        with self.assertRaises(StoreError):
            self.imported(snapshot_id=new_id)
        with self.assertRaises(StoreError):
            self.imported(snapshot_id=new_id, cipher=None)
        self.assertFalse(self.destination.exists())

    def test_snapshot_and_repository_symlinks_hardlinks_and_shared_writes_are_rejected(self):
        linked = self.base / "linked-repository"
        linked.symlink_to(self.repository, target_is_directory=True)
        with self.assertRaises(ValueError):
            self.export(repository=linked)
        self.repository.chmod(0o775)
        with self.assertRaises(ValueError):
            self.export()
        self.repository.chmod(0o755)
        self.export()
        source = next((self.exported_path() / "archive").glob("*.age"))
        original = source.read_bytes()
        external = self.base / "external-ciphertext"
        source.rename(external)
        source.symlink_to(external)
        with self.assertRaises(ValueError):
            self.imported()
        source.unlink()
        os.link(external, source)
        with self.assertRaises(ValueError):
            self.imported()
        source.unlink()
        source.write_bytes(original)
        source.chmod(0o664)
        with self.assertRaises(ValueError):
            self.imported()
        source.chmod(0o644)
        (self.repository / "snapshots").chmod(0o775)
        with self.assertRaises(ValueError):
            self.imported()
        self.assertFalse(self.destination.exists())

    def test_symlink_snapshots_directory_does_not_redirect_export(self):
        outside = self.base / "outside"
        outside.mkdir(mode=0o700)
        (self.repository / "snapshots").symlink_to(outside, target_is_directory=True)
        with self.assertRaises(StoreError):
            self.export()
        self.assertEqual(list(outside.iterdir()), [])

    def test_import_cannot_target_any_git_checkout_or_identity_directory(self):
        self.export()
        self.cipher.identity = self.base / "identities" / "synthetic.agekey"
        for destination in (self.repository / "imported", self.project / "imported",
                            self.cipher.identity.parent / "imported"):
            with self.subTest(destination=destination):
                with self.assertRaises(ValueError):
                    self.imported(destination=destination)
                self.assertFalse(destination.exists())

    def test_environment_injection_filters_and_hooks_are_not_executed(self):
        marker = self.base / "must-not-exist"
        executable = self.base / "synthetic-hook"
        executable.write_text(f"#!/bin/sh\ntouch '{marker}'\n")
        executable.chmod(0o700)
        self.git(self.repository, "config", "core.fsmonitor", str(executable))
        self.git(self.repository, "config", "filter.synthetic.clean", str(executable))
        (self.repository / ".gitattributes").write_text("* filter=synthetic\n")
        hook = self.repository / ".git" / "hooks" / "pre-commit"
        shutil.copyfile(executable, hook)
        hook.chmod(0o700)
        with patch.dict(os.environ, {"GIT_DIR": str(self.project / ".git"),
                                    "GIT_WORK_TREE": str(self.project),
                                    "GIT_CONFIG_COUNT": "1",
                                    "GIT_CONFIG_KEY_0": "core.fsmonitor",
                                    "GIT_CONFIG_VALUE_0": str(executable)}):
            self.export()
            self.imported()
        self.assertFalse(marker.exists())

    def test_failed_copy_cleans_partial_tree_and_leaves_existing_files(self):
        with patch("personal_context_mcp.backup_git.backup._write", side_effect=OSError("Synthetic full disk")):
            with self.assertRaises(StoreError):
                self.export()
        self.assertEqual(list((self.repository / "snapshots").iterdir()), [])
        self.assertEqual((self.repository / "README.md").read_text(), "Synthetic existing content\n")
        self.export()
        with patch("personal_context_mcp.backup_git.backup._write", side_effect=OSError("Synthetic full disk")):
            with self.assertRaises(StoreError):
                self.imported()
        self.assertFalse(self.destination.exists())
        self.assertEqual(list(self.destination.parent.iterdir()), [])

    @unittest.skipUnless(os.environ.get("PERSONAL_CONTEXT_AGE_TEST_BINARY"),
                         "set PERSONAL_CONTEXT_AGE_TEST_BINARY for real age Git integration")
    def test_real_age_git_roundtrip_and_wrong_recovery_identity(self):
        binary = Path(os.environ["PERSONAL_CONTEXT_AGE_TEST_BINARY"])
        keys = self.base / "recovery-keys"
        keys.mkdir(mode=0o700)
        identity, wrong_identity = keys / "synthetic.agekey", keys / "wrong.agekey"
        for key in (identity, wrong_identity):
            subprocess.run([str(binary.with_name("age-keygen")), "-o", str(key)],
                           check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            key.chmod(0o600)
        recipient = subprocess.run([str(binary.with_name("age-keygen")), "-y", str(identity)],
                                   check=True, stdout=subprocess.PIPE,
                                   stderr=subprocess.DEVNULL, text=True).stdout.strip()
        good = AgeCipher(binary, recipient, identity)
        wrong = AgeCipher(binary, recipient, wrong_identity)
        actual_store = EventStore(self.base / "real-age" / "archive", AgeCipher(binary, recipient), None)
        actual_store.append(self.event)
        snapshot = self.base / "real-snapshots" / "snapshot"
        created = backup.create_backup(actual_store, snapshot)
        with self.assertRaises(StoreError):
            self.export(snapshot=snapshot, cipher=wrong)
        self.assertFalse((self.repository / "snapshots").exists())
        self.export(snapshot=snapshot, cipher=good)
        self.git(self.repository, "add", "snapshots")
        self.git(self.repository, "commit", "--quiet", "-m", "Synthetic age snapshot")
        clone = self.base / "age-clone"
        self.git(self.base, "clone", "--quiet", "--no-hardlinks", str(self.repository), str(clone))
        with self.assertRaises(StoreError):
            self.imported(repository=clone, snapshot_id=created["manifest_sha256"], cipher=wrong)
        self.assertFalse(self.destination.exists())
        self.imported(repository=clone, snapshot_id=created["manifest_sha256"], cipher=good)
        restored = self.base / "age-restored" / "archive"
        backup.restore_backup(self.destination, restored, good,
                              expected_manifest_sha256=created["manifest_sha256"])
        self.assertEqual(EventStore(restored, good, None).read_events(), [self.event])


if __name__ == "__main__":
    unittest.main()
