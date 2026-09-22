"""Synthetic backup damage, restore and concurrency tests."""

import base64
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
import os
from pathlib import Path
import stat
import subprocess
import tempfile
import threading
import unittest
from unittest.mock import patch

from personal_context_mcp import backup
from personal_context_mcp.memory_store import AgeCipher, EventStore, StoreError


class FakeCipher:
    """Deliberately NOT encryption; real age validation is a separate test."""

    recipient = "age1" + "q" * 58

    def encrypt(self, data):
        return b"TEST-ONLY:" + base64.b64encode(data)

    def decrypt(self, data):
        if not data.startswith(b"TEST-ONLY:"):
            raise StoreError("synthetic ciphertext is invalid")
        return base64.b64decode(data[10:], validate=True)


class BackupTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.base = Path(self.temp.name)
        self.store = EventStore(self.base / "active" / "archive", FakeCipher(), None)
        self.event = {"event_id": "synthetic-session/item-001", "text": "Synthetic confidential source."}
        self.store.append(self.event)
        self.snapshot = self.base / "backups" / "snapshot-one"
        self.destination = self.base / "restored" / "archive"

    def create(self):
        return backup.create_backup(self.store, self.snapshot)

    def manifest(self):
        return json.loads((self.snapshot / "manifest.json").read_bytes())

    def write_manifest(self, manifest):
        (self.snapshot / "manifest.json").write_text(json.dumps(manifest))

    def test_snapshot_copies_only_ciphertext_and_minimal_public_recovery_metadata(self):
        metadata = {"recipient": self.store.cipher.recipient, "retention_days": None,
                    "excluded_roots": [self.base / "identity"]}
        result = backup.create_backup(self.store, self.snapshot, metadata)
        self.assertEqual(result["events"], 1)
        self.assertFalse(result["authenticated"])
        self.assertEqual(set(p.name for p in self.snapshot.iterdir()), {"archive", "manifest.json"})
        self.assertEqual(set(p.name for p in (self.snapshot / "archive").iterdir()),
                         {p.name for p in self.store.root.iterdir()} - {".lock"})
        encoded = (self.snapshot / "manifest.json").read_text()
        for forbidden in (str(self.base), "identity", "excluded_roots", self.event["event_id"], self.event["text"], "AGE-SECRET-KEY"):
            self.assertNotIn(forbidden, encoded)
        for path in self.snapshot.rglob("*"):
            self.assertEqual(stat.S_IMODE(path.stat().st_mode), 0o700 if path.is_dir() else 0o600)
        before = {p.relative_to(self.snapshot): p.read_bytes() for p in self.snapshot.rglob("*") if p.is_file()}
        self.assertTrue(backup.verify_backup(self.snapshot, self.store.cipher)["authenticated"])
        self.assertEqual(before, {p.relative_to(self.snapshot): p.read_bytes() for p in self.snapshot.rglob("*") if p.is_file()})

    def test_restore_roundtrip_does_not_switch_active_archive_or_persist_plaintext(self):
        self.create()
        self.store.append({"event_id": "synthetic-session/later", "text": "Synthetic later message."})
        result = backup.restore_backup(self.snapshot, self.destination, self.store.cipher)
        self.assertTrue(result["authenticated"])
        self.assertIsNone(result["retention_days"])
        self.assertEqual(self.store.status()["events"], 2)
        self.assertFalse((self.destination / ".lock").exists())
        restored = EventStore(self.destination, self.store.cipher, result["retention_days"])
        self.assertEqual(restored.read_events(), [self.event])
        for path in self.destination.iterdir():
            self.assertNotIn(self.event["text"].encode(), path.read_bytes())

    def test_pending_and_unrecognized_source_files_fail_without_snapshot(self):
        for name in (".pending-" + "a" * 32, "identity.txt", "raw-transcript.json", "config.json"):
            with self.subTest(name=name):
                path = self.store.root / name
                path.write_bytes(b"Synthetic source debris")
                path.chmod(0o600)
                with self.assertRaises(StoreError):
                    self.create()
                self.assertFalse(self.snapshot.exists())
                self.assertTrue(path.exists())
                path.unlink()

    def test_missing_extra_and_corrupt_snapshot_files_fail_closed(self):
        self.create()
        source = next((self.snapshot / "archive").glob("*.age"))
        original = source.read_bytes()
        source.unlink()
        with self.assertRaisesRegex(StoreError, "missing"):
            backup.verify_backup(self.snapshot)
        source.write_bytes(original)
        source.chmod(0o600)
        extra = self.snapshot / "archive" / "extra.age"
        extra.write_bytes(b"unexpected")
        with self.assertRaisesRegex(StoreError, "unexpected"):
            backup.verify_backup(self.snapshot)
        extra.unlink()
        extra = self.snapshot / "private-key.txt"
        extra.write_bytes(b"synthetic")
        with self.assertRaisesRegex(StoreError, "top-level"):
            backup.verify_backup(self.snapshot)
        extra.unlink()
        for corrupt in (original[:-1], b"damaged", original[:-1] + bytes([original[-1] ^ 1])):
            source.write_bytes(corrupt)
            with self.assertRaises(StoreError):
                backup.restore_backup(self.snapshot, self.destination, self.store.cipher)
            self.assertFalse(self.destination.exists())

    def test_wrong_recipient_and_decryption_failure_prevent_restore(self):
        self.create()
        wrong = FakeCipher()
        wrong.recipient = "age1" + "p" * 58
        with self.assertRaisesRegex(StoreError, "recipient"):
            backup.restore_backup(self.snapshot, self.destination, wrong)
        with patch.object(self.store.cipher, "decrypt", side_effect=StoreError("Synthetic crypto failure")):
            self.assertFalse(backup.verify_backup(self.snapshot)["authenticated"])
            with self.assertRaisesRegex(StoreError, "authenticated"):
                backup.restore_backup(self.snapshot, self.destination, self.store.cipher)
        self.assertFalse(self.destination.exists())

    def test_rehashed_invalid_envelope_passes_checksums_but_fails_authentication(self):
        self.create()
        source = next((self.snapshot / "archive").glob("*.age"))
        envelope = json.loads(self.store.cipher.decrypt(source.read_bytes()))
        envelope["event"]["event_id"] = "synthetic-other-event"
        data = self.store.cipher.encrypt(json.dumps(envelope).encode())
        timestamp, identifier, _ = source.name.split("-")
        replacement = source.with_name(f"{timestamp}-{identifier}-{hashlib.sha256(data).hexdigest()}.age")
        manifest = self.manifest()
        del manifest["files"][source.name]
        manifest["files"][replacement.name] = {"bytes": len(data), "sha256": hashlib.sha256(data).hexdigest()}
        manifest["ciphertext_bytes"] = len(data)
        source.unlink()
        replacement.write_bytes(data)
        replacement.chmod(0o600)
        self.write_manifest(manifest)
        self.assertFalse(backup.verify_backup(self.snapshot)["authenticated"])
        with self.assertRaisesRegex(StoreError, "authenticated"):
            backup.restore_backup(self.snapshot, self.destination, self.store.cipher)
        self.assertFalse(self.destination.exists())

    def test_malformed_manifest_and_traversal_names_are_rejected(self):
        self.create()
        original = self.manifest()
        variants = [{**original, "identity": "synthetic-private-key"}, {**original, "events": True},
                    {**original, "created_at": "invalid"}, {**original, "retention_days": True},
                    {**original, "files": {"../../escape": {"bytes": 1, "sha256": "a" * 64}}},
                    {**original, "ciphertext_bytes": original["ciphertext_bytes"] + 1}]
        for manifest in variants:
            with self.subTest(manifest=manifest):
                self.write_manifest(manifest)
                with self.assertRaises(StoreError):
                    backup.verify_backup(self.snapshot)
        (self.snapshot / "manifest.json").write_text('{"version":1,"version":1}')
        with self.assertRaises(StoreError):
            backup.verify_backup(self.snapshot)

    def test_destination_path_boundaries_and_no_overwrites(self):
        identities = self.base / "identities"
        identities.mkdir(mode=0o700)
        cipher = self.store.cipher
        cipher.identity = identities / "synthetic.agekey"
        repo = self.base / "repo"
        repo.mkdir(mode=0o700)
        (repo / ".git").write_text("gitdir: /synthetic/worktree")
        linked = self.base / "linked"
        linked.symlink_to(self.base / "backups", target_is_directory=True)
        for destination in (self.store.root / "backup", identities / "backup", repo / "backup",
                            linked / "backup", self.base / ".." / "escape"):
            with self.subTest(destination=destination):
                with self.assertRaises(ValueError):
                    backup.create_backup(self.store, destination)
        self.create()
        for operation in (self.create, lambda: backup.restore_backup(self.snapshot, self.snapshot / "inside", cipher)):
            with self.assertRaises(StoreError):
                operation()
        self.destination.parent.mkdir(mode=0o700)
        self.destination.mkdir(mode=0o700)
        marker = self.destination / "user-file"
        marker.write_text("Synthetic existing data")
        with self.assertRaises(StoreError):
            backup.restore_backup(self.snapshot, self.destination, cipher)
        self.assertEqual(marker.read_text(), "Synthetic existing data")
        with self.assertRaises(StoreError):
            backup.create_backup(self.store, self.base / "excluded" / "snapshot", {"excluded_roots": [self.base / "excluded"]})
        with self.assertRaises(StoreError):
            backup.create_backup(self.store, self.base / "new", {"identity_path": "synthetic"})

    def test_snapshot_symlink_hardlink_fifo_and_unsafe_permissions_are_rejected(self):
        self.create()
        source = next((self.snapshot / "archive").glob("*.age"))
        original = source.read_bytes()
        external = self.base / "external"
        source.rename(external)
        source.symlink_to(external)
        with self.assertRaises(ValueError):
            backup.verify_backup(self.snapshot)
        source.unlink()
        os.link(external, source)
        with self.assertRaises(ValueError):
            backup.verify_backup(self.snapshot)
        source.unlink()
        os.mkfifo(source, 0o600)
        with self.assertRaises(ValueError):
            backup.verify_backup(self.snapshot)
        source.unlink()
        source.write_bytes(original)
        source.chmod(0o644)
        with self.assertRaises(ValueError):
            backup.verify_backup(self.snapshot)

    def test_write_failure_is_not_published_and_can_retry(self):
        with patch("personal_context_mcp.backup._write", side_effect=OSError("Synthetic full disk")):
            with self.assertRaises(StoreError):
                self.create()
        self.assertFalse(self.snapshot.exists())
        self.assertEqual(list(self.snapshot.parent.iterdir()), [])
        self.create()
        self.assertEqual(backup.verify_backup(self.snapshot)["events"], 1)

    def test_pinned_manifest_digest_detects_inventory_rewriting_before_decryption(self):
        created = self.create()
        digest = created["manifest_sha256"]
        self.assertEqual(backup.verify_backup(self.snapshot, expected_manifest_sha256=digest)["manifest_sha256"], digest)
        manifest = self.manifest()
        manifest["retention_days"] = 30
        self.write_manifest(manifest)
        with patch.object(self.store.cipher, "decrypt", side_effect=AssertionError("must not decrypt")):
            with self.assertRaisesRegex(StoreError, "expected digest"):
                backup.restore_backup(self.snapshot, self.destination, self.store.cipher,
                                      expected_manifest_sha256=digest)
        self.assertFalse(self.destination.parent.exists())
        for invalid in ("short", "G" * 64, 42):
            with self.assertRaisesRegex(StoreError, "SHA-256"):
                backup.verify_backup(self.snapshot, expected_manifest_sha256=invalid)

    def test_capacity_limits_fail_before_inventory_or_ciphertext_reads(self):
        for limit, maximum in (("MAX_EVENTS", 0), ("MAX_CIPHERTEXT_BYTES", 1)):
            with patch.object(backup, limit, maximum), patch.object(self.store, "_inventory", side_effect=AssertionError("must not inventory")):
                with self.assertRaisesRegex(StoreError, "capacity"):
                    self.create()
            self.assertFalse(self.snapshot.exists())
        self.create()
        with patch.object(backup, "MAX_CIPHERTEXT_BYTES", 1), patch.object(self.store.cipher, "decrypt", side_effect=AssertionError("must not decrypt")):
            with self.assertRaisesRegex(StoreError, "manifest"):
                backup.verify_backup(self.snapshot, self.store.cipher)

    def test_larger_actual_file_is_rejected_before_reading_its_body(self):
        self.create()
        source = next((self.snapshot / "archive").glob("*.age"))
        expected = source.stat().st_size
        source.write_bytes(source.read_bytes() + b"Synthetic excess ciphertext")
        original = backup._read

        def guard(fd, name, **options):
            if name == source.name:
                self.assertEqual(options["expected_bytes"], expected)
                with patch("personal_context_mcp.backup.os.fdopen", side_effect=AssertionError("must reject before body read")):
                    return original(fd, name, **options)
            return original(fd, name, **options)

        with patch("personal_context_mcp.backup._read", side_effect=guard):
            with self.assertRaisesRegex(StoreError, "size does not match manifest"):
                backup.verify_backup(self.snapshot)

    def test_source_growth_after_preflight_is_rejected_before_snapshot_creation(self):
        with self.store._locked() as source_fd:
            records, _ = self.store._inventory(source_fd)
        name, received, identifier, data = records[0]
        grown_records = [(name, received, identifier, data * 2)]
        with patch.object(backup, "MAX_CIPHERTEXT_BYTES", len(data)), patch.object(self.store, "_inventory", return_value=(grown_records, 0)):
            with self.assertRaisesRegex(StoreError, "capacity"):
                self.create()
        self.assertFalse(self.snapshot.parent.exists())

    def test_atomic_publication_refuses_destination_created_during_backup(self):
        original = backup._publish

        def compete(parent_fd, temporary, name):
            os.mkdir(name, 0o700, dir_fd=parent_fd)
            return original(parent_fd, temporary, name)

        with patch("personal_context_mcp.backup._publish", side_effect=compete):
            with self.assertRaises(StoreError):
                self.create()
        self.assertTrue(self.snapshot.is_dir())
        self.assertEqual(list(self.snapshot.iterdir()), [])
        self.assertEqual(list(self.snapshot.parent.iterdir()), [self.snapshot])

    def test_capture_waits_for_consistent_snapshot_lock(self):
        copying = threading.Event()
        release = threading.Event()
        started = threading.Event()
        original = backup._write

        def pause_copy(fd, name, data):
            if name == ".recipient":
                copying.set()
                if not release.wait(5):
                    raise RuntimeError("Synthetic synchronization timeout")
            return original(fd, name, data)

        def append():
            started.set()
            return self.store.append({"event_id": "synthetic-session/during-backup"})

        with ThreadPoolExecutor(max_workers=2) as pool, patch("personal_context_mcp.backup._write", side_effect=pause_copy):
            creating = pool.submit(self.create)
            self.assertTrue(copying.wait(5))
            writing = pool.submit(append)
            self.assertTrue(started.wait(5))
            self.assertFalse(writing.done())
            release.set()
            self.assertEqual(creating.result(timeout=5)["events"], 1)
            self.assertEqual(writing.result(timeout=5), "created")
        self.assertEqual(backup.verify_backup(self.snapshot, self.store.cipher)["events"], 1)
        self.assertEqual(self.store.status()["events"], 2)

    @unittest.skipUnless(os.environ.get("PERSONAL_CONTEXT_AGE_TEST_BINARY"), "set PERSONAL_CONTEXT_AGE_TEST_BINARY for real age backup integration")
    def test_real_age_backup_restore_and_wrong_identity(self):
        binary = Path(os.environ["PERSONAL_CONTEXT_AGE_TEST_BINARY"])
        identities = self.base / "keys"
        identities.mkdir(mode=0o700)
        keys = [identities / f"synthetic-{number}.agekey" for number in (1, 2)]
        for key in keys:
            subprocess.run([str(binary.with_name("age-keygen")), "-o", str(key)], check=True,
                           stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            key.chmod(0o600)
        recipient = subprocess.run([str(binary.with_name("age-keygen")), "-y", str(keys[0])],
                                   check=True, capture_output=True, text=True).stdout.strip()
        writer = EventStore(self.base / "age-archive", AgeCipher(binary, recipient), None)
        writer.append(self.event)
        backup.create_backup(writer, self.snapshot, {"excluded_roots": [identities]})
        good = AgeCipher(binary, recipient, keys[0])
        wrong = AgeCipher(binary, recipient, keys[1])
        with self.assertRaises(StoreError):
            backup.restore_backup(self.snapshot, self.destination, wrong)
        self.assertFalse(self.destination.exists())
        self.assertTrue(backup.verify_backup(self.snapshot, good)["authenticated"])
        backup.restore_backup(self.snapshot, self.destination, good)
        self.assertEqual(EventStore(self.destination, good, None).read_events(), [self.event])


if __name__ == "__main__":
    unittest.main()
