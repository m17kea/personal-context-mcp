"""Storage fault tests are synthetic; FakeCipher is deliberately NOT encryption."""

from concurrent.futures import ProcessPoolExecutor
import base64
import hashlib
import json
import multiprocessing
import os
from pathlib import Path
import stat
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

from personal_context_mcp.memory_store import AgeCipher, EventStore, StoreError


class FakeCipher:
    """Reversible test encoding only, not evidence of cryptographic protection."""

    def encrypt(self, data):
        return b"TEST-ONLY:" + base64.b64encode(data)

    def decrypt(self, data):
        if not data.startswith(b"TEST-ONLY:"):
            raise StoreError("test encoding damaged")
        return base64.b64decode(data[10:], validate=True)


def _concurrent_append(root, number):
    store = EventStore(root, FakeCipher(), retention_days=30)
    return store.append({"event_id": "synthetic-session/same-revision", "text": "Synthetic note."})


_FIFO_CHECK = """
from pathlib import Path
import sys
from unittest.mock import patch
from personal_context_mcp.backup import create_backup
from personal_context_mcp.memory_store import AgeCipher, EventStore, StoreError

operation, source, destination = sys.argv[1:]
cipher = AgeCipher(recipient="age1" + "q" * 58,
                   identity=source if operation == "identity" else None)
with patch.object(cipher, "_run", side_effect=AssertionError("age must not run for a FIFO")):
    try:
        if operation == "identity":
            cipher.decrypt(b"synthetic ciphertext")
        else:
            store = EventStore(source, cipher, None)
            if operation == "status":
                store.status()
            else:
                create_backup(store, Path(destination))
    except StoreError as error:
        assert "owner-only" in str(error), str(error)
    else:
        raise AssertionError("FIFO must be rejected")
"""


def _check_fifo_without_hanging(operation, source, destination):
    environment = dict(os.environ, PYTHONPATH=str(Path(__file__).resolve().parents[1] / "src"))
    # A regression blocks only this disposable child; timeout kills and reaps
    # it, so a broken O_RDONLY open cannot hang the full test suite.
    return subprocess.run([sys.executable, "-c", _FIFO_CHECK, operation, str(source), str(destination)],
                          env=environment, capture_output=True, text=True, check=True, timeout=5)


class StoreTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.base = Path(self.temp.name)
        self.root = self.base / "private" / "archive"
        self.store = EventStore(self.root, FakeCipher(), retention_days=30)
        self.event = {"event_id": "synthetic-session/revision-001", "role": "user", "text": "Synthetic private sentence."}

    def test_roundtrip_opaque_names_and_private_permissions(self):
        self.assertEqual(self.store.append(self.event), "created")
        self.assertEqual(self.store.read_events(), [self.event])
        for directory in (self.root, self.root.parent):
            self.assertEqual(stat.S_IMODE(directory.stat().st_mode), 0o700)
        files = list(self.root.iterdir())
        for path in files:
            self.assertEqual(stat.S_IMODE(path.stat().st_mode), 0o600)
            self.assertNotIn("synthetic", path.name)
            self.assertNotIn(self.event["text"].encode(), path.read_bytes())
        report = self.store.status()
        self.assertEqual(report["events"], 1)
        self.assertEqual(report["pending_files"], 0)
        self.assertNotIn(self.event["event_id"], json.dumps(report))

    def test_replay_and_restart_are_idempotent(self):
        self.store.append(self.event)
        before = {p.name: p.read_bytes() for p in self.root.iterdir()}
        restarted = EventStore(self.root, FakeCipher(), retention_days=30)
        self.assertEqual(restarted.append(self.event), "duplicate")
        self.assertEqual(before, {p.name: p.read_bytes() for p in self.root.iterdir()})
        changed = dict(self.event, event_id="synthetic-session/revision-002", text="Synthetic correction.")
        self.assertEqual(restarted.append(changed), "created")
        self.assertEqual(restarted.read_events(), [self.event, changed])

    def test_concurrent_writers_create_one_receipt(self):
        with ProcessPoolExecutor(max_workers=4, mp_context=multiprocessing.get_context("fork")) as pool:
            results = list(pool.map(_concurrent_append, [str(self.root)] * 12, range(12)))
        self.assertEqual(results.count("created"), 1)
        self.assertEqual(results.count("duplicate"), 11)
        self.assertEqual(self.store.status()["events"], 1)

    def test_encryption_failure_writes_no_event_or_plaintext(self):
        with patch.object(self.store.cipher, "encrypt", side_effect=StoreError("cipher failed")):
            with self.assertRaisesRegex(StoreError, "cipher failed"):
                self.store.append(self.event)
        self.assertEqual(list(self.root.glob("*.age")), [])
        self.assertEqual(self.store.status()["events"], 0)
        for path in self.root.iterdir():
            self.assertNotIn(self.event["text"].encode(), path.read_bytes())

    def test_partial_write_is_not_acknowledged_and_can_retry(self):
        self.store.status()  # Establish the recipient binding before faulting an event write.
        with patch("personal_context_mcp.memory_store.os.replace", side_effect=OSError("synthetic failure")):
            with self.assertRaises(StoreError):
                self.store.append(self.event)
        self.assertEqual(self.store.status()["events"], 0)
        self.assertEqual(self.store.append(self.event), "created")

    def test_batch_deduplicates_with_one_inventory_scan(self):
        changed = dict(self.event, event_id="synthetic-session/revision-002")
        with patch.object(self.store, "_inventory", wraps=self.store._inventory) as inventory:
            self.assertEqual(self.store.append_many([self.event, changed, self.event]), {"created": 2, "duplicate": 1})
            inventory.assert_called_once()
        self.assertEqual(self.store.append_many([self.event, changed]), {"created": 0, "duplicate": 2})

    def test_invalid_batch_never_persists_partial_input(self):
        with self.assertRaises(StoreError):
            self.store.append_many([self.event, {"text": "Synthetic invalid event"}])
        self.assertEqual(list(self.root.iterdir()), [])

    def test_batch_failure_replays_already_durable_records(self):
        second = dict(self.event, event_id="synthetic-session/revision-002")
        real_encrypt = self.store.cipher.encrypt
        counter = 0

        def sometimes_fails(data):
            nonlocal counter
            counter += 1
            if counter == 2:
                raise StoreError("synthetic cipher failure")
            return real_encrypt(data)

        with patch.object(self.store.cipher, "encrypt", side_effect=sometimes_fails):
            with self.assertRaises(StoreError):
                self.store.append_many([self.event, second])
        self.assertEqual(self.store.status()["events"], 1)
        self.assertEqual(self.store.append_many([self.event, second]), {"created": 1, "duplicate": 1})

    def test_recipient_binding_blocks_mismatch_and_missing_binding(self):
        self.store.append(self.event)
        different = FakeCipher()
        different.recipient = "different-synthetic-recipient"
        other_store = EventStore(self.root, different, retention_days=30)
        for operation in (lambda: other_store.append(self.event), other_store.status, other_store.read_events):
            with self.assertRaisesRegex(StoreError, "recipient"):
                operation()
        self.assertEqual(self.store.status()["events"], 1)
        (self.root / ".recipient").unlink()
        with self.assertRaisesRegex(StoreError, "binding is missing"):
            self.store.status()

    def test_explicit_deletion_removes_only_selected_records(self):
        second = dict(self.event, event_id="synthetic-session/revision-002")
        self.store.append_many([self.event, second])
        self.assertEqual(self.store.delete_events([self.event["event_id"], "../../outside"]), 1)
        self.assertEqual(self.store.read_events(), [second])
        self.assertEqual(self.store.delete_events([self.event["event_id"]]), 0)
        self.assertTrue((self.root / ".recipient").exists())
        with self.assertRaises(StoreError):
            self.store.delete_events("not-a-list")

    def test_corrupt_receipt_fails_closed_for_append_read_prune_and_status(self):
        self.store.append(self.event)
        path = next(self.root.glob("*.age"))
        path.write_bytes(b"damaged ciphertext")
        for operation in (lambda: self.store.append(self.event), self.store.read_events, self.store.prune, self.store.status):
            with self.subTest(operation=operation):
                with self.assertRaisesRegex(StoreError, "checksum"):
                    operation()
        self.assertTrue(path.exists())

    def test_abandoned_ciphertext_temporary_is_reported_and_never_deduplicated(self):
        pending = self.root / (".pending-" + "a" * 32)
        pending.write_bytes(FakeCipher().encrypt(b"synthetic incomplete envelope"))
        pending.chmod(0o600)
        self.assertEqual(self.store.status()["pending_files"], 1)
        self.assertEqual(self.store.append(self.event), "created")
        self.assertTrue(pending.exists())

    def test_retention_uses_collection_time_and_none_disables_expiry(self):
        old_time = 1_000_000_000_000_000_000
        with patch("personal_context_mcp.memory_store.time.time_ns", return_value=old_time):
            self.store.append(dict(self.event, timestamp="2999-01-01T00:00:00Z"))
        indefinite = EventStore(self.root, FakeCipher(), retention_days=None)
        self.assertEqual(indefinite.status()["expired_events"], 0)
        self.assertEqual(indefinite.prune(), 0)
        self.assertEqual(self.store.status()["expired_events"], 1)
        self.store.append(dict(self.event, event_id="synthetic-session/current", timestamp="1900-01-01T00:00:00Z"))
        self.assertEqual(self.store.prune(), 1)
        self.assertEqual(self.store.status()["events"], 1)

    def test_git_worktrees_bare_repos_and_project_root_are_rejected(self):
        for marker in ("directory", "worktree", "bare"):
            with self.subTest(marker=marker):
                root = self.base / marker
                root.mkdir()
                if marker == "directory":
                    (root / ".git").mkdir()
                    (root / ".git" / "HEAD").write_text("ref: refs/heads/main")
                elif marker == "worktree":
                    (root / ".git").write_text("gitdir: /synthetic/common/worktrees/test")
                else:
                    (root / "HEAD").write_text("ref: refs/heads/main")
                    (root / "objects").mkdir()
                    (root / "refs").mkdir()
                with self.assertRaisesRegex(StoreError, "outside Git"):
                    EventStore(root / "private", FakeCipher(), 30)
                self.assertFalse((root / "private").exists())
        with self.assertRaises(StoreError):
            EventStore(self.base / "unversioned" / "private", FakeCipher(), 30, project_root=self.base / "unversioned")

    def test_symlinks_hardlinks_and_broad_permissions_are_rejected(self):
        link = self.base / "linked"
        link.symlink_to(self.root.parent, target_is_directory=True)
        with self.assertRaises(StoreError):
            EventStore(link / "elsewhere", FakeCipher(), 30)
        with self.assertRaises(StoreError):
            EventStore(self.root / ".." / "escape", FakeCipher(), 30)
        self.root.chmod(0o755)
        with self.assertRaises(StoreError):
            self.store.append(self.event)
        self.root.chmod(0o700)
        self.store.append(self.event)
        event_path = next(self.root.glob("*.age"))
        external = self.base / "external"
        event_path.rename(external)
        event_path.symlink_to(external)
        with self.assertRaises(StoreError):
            self.store.status()
        event_path.unlink()
        os.link(external, event_path)
        with self.assertRaises(StoreError):
            self.store.status()

    def test_lock_symlink_is_rejected_without_touching_target(self):
        target = self.base / "external"
        target.write_text("Synthetic existing file")
        (self.root / ".lock").symlink_to(target)
        with self.assertRaises(StoreError):
            self.store.append(self.event)
        self.assertEqual(target.read_text(), "Synthetic existing file")

    def test_event_and_pending_fifos_fail_status_and_backup_without_blocking(self):
        self.store.cipher.recipient = "age1" + "q" * 58
        self.store.status()  # Bind the recipient before introducing a bad file.
        for name in ("0" * 20 + "-" + "a" * 64 + "-" + "b" * 64 + ".age", ".pending-" + "a" * 32):
            source = self.root / name
            os.mkfifo(source, 0o600)
            try:
                for operation in ("status", "backup"):
                    with self.subTest(name=name, operation=operation):
                        result = _check_fifo_without_hanging(operation, self.root, self.base / "snapshot")
                        self.assertEqual(result.stdout, "")
                        self.assertFalse((self.base / "snapshot").exists())
            finally:
                source.unlink()

    def test_descriptor_walk_rejects_ancestor_swap_after_path_check(self):
        outside = self.base / "outside"
        outside.mkdir(mode=0o700)
        self.root.parent.rename(self.base / "original")
        self.root.parent.symlink_to(outside, target_is_directory=True)
        # Model the path changing immediately after the preliminary lstat.
        with patch("personal_context_mcp.memory_store._no_symlinks"):
            with self.assertRaises(StoreError):
                self.store.append(self.event)
        self.assertEqual(list(outside.iterdir()), [])

    def test_envelope_identity_mismatch_is_rejected(self):
        self.store.append(self.event)
        path = next(self.root.glob("*.age"))
        envelope = json.loads(FakeCipher().decrypt(path.read_bytes()))
        envelope["event"]["event_id"] = "synthetic-tampered-id"
        ciphertext = FakeCipher().encrypt(json.dumps(envelope).encode())
        receipt, identifier, _ = path.name.split("-")
        replacement = path.with_name(f"{receipt}-{identifier}-{hashlib.sha256(ciphertext).hexdigest()}.age")
        path.unlink()
        replacement.write_bytes(ciphertext)
        replacement.chmod(0o600)
        with self.assertRaisesRegex(StoreError, "envelope"):
            self.store.read_events()

    def test_invalid_events_and_retention_are_rejected(self):
        for value in (0, -1, True, "30", 3651):
            with self.assertRaises(StoreError):
                EventStore(self.root, FakeCipher(), value)
        for event in ({}, {"event_id": ""}, {"event_id": 1}, {"event_id": "x", "text": float("nan")}, {"event_id": "x", "text": "bad\ud800"}):
            with self.assertRaises(StoreError):
                self.store.append(event)
        self.assertEqual(self.store.status()["events"], 0)


class AgeCipherTests(unittest.TestCase):
    recipient = "age1" + "q" * 58

    def test_missing_binary_and_missing_identity_are_content_free(self):
        cipher = AgeCipher("/not/a/synthetic-age-binary", self.recipient)
        with self.assertRaises(StoreError) as error:
            cipher.encrypt(b"Synthetic secret")
        self.assertNotIn("Synthetic secret", str(error.exception))
        with self.assertRaisesRegex(StoreError, "identity"):
            cipher.decrypt(b"ciphertext")

    def test_child_failure_does_not_expose_stderr(self):
        cipher = AgeCipher("age", self.recipient)
        with patch("personal_context_mcp.memory_store.subprocess.run", side_effect=subprocess.CalledProcessError(1, ["age"], stderr=b"Synthetic secret")):
            with self.assertRaises(StoreError) as error:
                cipher.encrypt(b"Synthetic secret")
        self.assertNotIn("Synthetic secret", str(error.exception))

    def test_identity_fifo_is_rejected_without_blocking_or_starting_age(self):
        with tempfile.TemporaryDirectory() as temporary:
            identity = Path(temporary) / "synthetic-identity.fifo"
            os.mkfifo(identity, 0o600)
            result = _check_fifo_without_hanging("identity", identity, Path(temporary) / "unused")
            self.assertEqual(result.stdout, "")
            self.assertTrue(stat.S_ISFIFO(identity.stat().st_mode))

    @unittest.skipUnless(os.environ.get("PERSONAL_CONTEXT_AGE_TEST_BINARY"), "set PERSONAL_CONTEXT_AGE_TEST_BINARY for real age integration")
    def test_real_age_roundtrip_and_wrong_identity(self):
        binary = Path(os.environ["PERSONAL_CONTEXT_AGE_TEST_BINARY"])
        keygen = binary.with_name("age-keygen")
        with tempfile.TemporaryDirectory() as temporary:
            base = Path(temporary)
            identities = []
            for number in (1, 2):
                identity = base / f"synthetic-identity-{number}.txt"
                subprocess.run([str(keygen), "-o", str(identity)], check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
                identity.chmod(0o600)
                identities.append(identity)
            recipient = subprocess.run([str(keygen), "-y", str(identities[0])], check=True, capture_output=True, text=True).stdout.strip()
            writer = EventStore(base / "archive", AgeCipher(binary, recipient), retention_days=None)
            event = {"event_id": "synthetic-age-session/item-001", "text": "Synthetic confidential example."}
            self.assertEqual(writer.append(event), "created")
            path = next((base / "archive").glob("*.age"))
            self.assertTrue(path.read_bytes().startswith(b"age-encryption.org/v1\n"))
            self.assertNotIn(event["text"].encode(), path.read_bytes())
            self.assertEqual(writer.append(event), "duplicate")
            with self.assertRaises(StoreError):
                writer.read_events()
            reader = EventStore(base / "archive", AgeCipher(binary, recipient, identities[0]), None)
            self.assertEqual(reader.read_events(), [event])
            wrong = EventStore(base / "archive", AgeCipher(binary, recipient, identities[1]), None)
            with self.assertRaises(StoreError):
                wrong.read_events()
            with self.assertRaises(StoreError):
                EventStore(base / "archive", AgeCipher(binary, recipient, base / "archive" / "identity.txt"), None)


if __name__ == "__main__":
    unittest.main()
