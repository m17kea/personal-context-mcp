"""Synthetic SSH backup boundaries and opt-in real age recovery tests."""

import argparse
import base64
import json
import os
from pathlib import Path
import shutil
import stat
import struct
import subprocess
import tempfile
import unittest
from unittest.mock import patch

from personal_context_mcp import canonical_context as canonical
from personal_context_mcp import ssh_backup as backup
from personal_context_mcp.memory_store import AgeCipher
from personal_context_mcp.plugin_runtime import requirement_document


def _string(value):
    return struct.pack(">I", len(value)) + value


def synthetic_pair():
    """Structurally valid synthetic data, not a functional authentication key."""
    public = bytes(range(32))
    blob = _string(b"ssh-ed25519") + _string(public)
    private = (bytes(8) + _string(b"ssh-ed25519") + _string(public)
               + _string(bytes(range(32, 64)) + public) + _string(b"synthetic fixture"))
    padding = (-len(private)) % 8
    private += bytes(range(1, padding + 1))
    raw = (b"openssh-key-v1\x00" + _string(b"none") + _string(b"none") + _string(b"")
           + struct.pack(">I", 1) + _string(blob) + _string(private))
    encoded = base64.b64encode(raw)
    private_file = (b"-----BEGIN OPENSSH PRIVATE KEY-----\n"
                    + b"\n".join(encoded[i:i + 70] for i in range(0, len(encoded), 70))
                    + b"\n-----END OPENSSH PRIVATE KEY-----\n")
    return private_file, b"ssh-ed25519 " + base64.b64encode(blob) + b" synthetic fixture\n"


class FakeCipher:
    """Structural framing only; deliberately not cryptographic protection."""

    recipient = "age1" + "q" * 58
    identity = None
    token = base64.b64encode(bytes(32)).rstrip(b"=")
    header = (b"age-encryption.org/v1\n-> X25519 " + token + b"\n" + token
              + b"\n--- " + token + b"\n")

    def encrypt(self, data):
        return self.header + bytes(32) + data[::-1]

    def decrypt(self, data):
        if not data.startswith(self.header + bytes(32)):
            raise ValueError("synthetic frame rejected")
        return data[len(self.header) + 32:][::-1]


def fixture():
    files = {"index.md": b'---\nokf_version: "0.2"\n---\n# Context\n',
             ".metadata/plugin-requirements.json":
             json.dumps(requirement_document(canonical=True)).encode()}
    files.update({section + "/index.md": ("# " + section + "\n").encode()
                  for section in canonical.SECTIONS})
    return files


class SSHBackupTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.base = Path(temporary.name)
        self.vault = self.base / "vault"
        self.vault.mkdir(mode=0o700)
        for name, contents in fixture().items():
            self.write(self.vault / name, contents)
        self.key = self.base / "ssh" / "id_example"
        self.private, self.public = synthetic_pair()
        self.write(self.key, self.private)
        self.write(self.key.with_suffix(".pub"), self.public, mode=0o644)
        self.cipher = FakeCipher()
        self.asset = self.vault / ".metadata/ssh-backups/example.age"

    def write(self, path, data, mode=0o600):
        path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
        path.write_bytes(data)
        path.chmod(mode)
        return path

    def create(self, **kwargs):
        return backup.create(self.vault, "example", [self.key], self.cipher, **kwargs)

    def payload(self):
        return json.loads(self.cipher.decrypt(self.asset.read_bytes()))

    def replace_payload(self, function):
        value = self.payload()
        function(value)
        self.asset.write_bytes(self.cipher.encrypt(json.dumps(value).encode()))

    def test_create_adds_only_encrypted_asset_and_capability(self):
        original = {str(p.relative_to(self.vault)): p.read_bytes()
                    for p in self.vault.rglob("*") if p.is_file()}
        report = self.create()
        self.assertEqual((report["keys"], report["public_keys"]), (1, 1))
        self.assertTrue(report["verified"])
        self.assertFalse(report["published"])
        self.assertFalse(report["exported"])
        self.assertEqual(stat.S_IMODE(self.asset.stat().st_mode), 0o600)
        self.assertEqual(stat.S_IMODE(self.asset.parent.stat().st_mode), 0o700)
        requirement = json.loads((self.vault / ".metadata/plugin-requirements.json").read_bytes())
        self.assertIn(backup.CAPABILITY, requirement["required_capabilities"])
        for path, data in original.items():
            if path != ".metadata/plugin-requirements.json":
                self.assertEqual(data, (self.vault / path).read_bytes())
        for data in (self.asset.read_bytes(), json.dumps(report).encode()):
            for hidden in (self.private, self.public, self.key.name.encode(), str(self.base).encode()):
                self.assertNotIn(hidden, data)
        self.assertEqual(self.key.read_bytes(), self.private)

    def test_verify_and_restore_preserve_exact_bytes_in_new_private_directory(self):
        self.create()
        self.assertTrue(backup.verify(self.asset, self.cipher)["verified"])
        destination = self.base / "recovered"
        result = backup.restore(self.asset, destination, self.cipher)
        self.assertTrue(result["restored"])
        self.assertFalse(result["overwrote_existing"])
        self.assertEqual(stat.S_IMODE(destination.stat().st_mode), 0o700)
        self.assertEqual((destination / self.key.name).read_bytes(), self.private)
        self.assertEqual((destination / (self.key.name + ".pub")).read_bytes(), self.public)
        self.assertTrue(all(stat.S_IMODE(p.stat().st_mode) == 0o600 for p in destination.iterdir()))

    def test_no_public_option_and_absent_companion(self):
        result = self.create(include_public=False)
        self.assertEqual(result["public_keys"], 0)
        self.key.with_suffix(".pub").unlink()
        second = backup.create(self.vault, "second", [self.key], self.cipher)
        self.assertEqual(second["public_keys"], 0)

    def test_existing_snapshot_is_immutable_and_requirement_not_duplicated(self):
        self.create()
        original = self.asset.read_bytes()
        requirement = (self.vault / ".metadata/plugin-requirements.json").read_bytes()
        with self.assertRaisesRegex(ValueError, "already-exists"):
            self.create()
        self.assertEqual(self.asset.read_bytes(), original)
        self.assertEqual((self.vault / ".metadata/plugin-requirements.json").read_bytes(), requirement)
        backup.create(self.vault, "second", [self.key], self.cipher)
        self.assertEqual(json.loads(requirement)["required_capabilities"].count(backup.CAPABILITY), 1)

    def test_invalid_key_names_duplicate_keys_and_unbounded_lists_rejected(self):
        for keys in ([], [self.key] * (backup.MAX_KEYS + 1), [self.key, self.key]):
            with self.subTest(count=len(keys)), self.assertRaises(ValueError):
                backup.create(self.vault, "example", keys, self.cipher)
        for name in ("../escape", "Example", ".hidden", "x/y", "x" * 81, ""):
            with self.subTest(name=name), self.assertRaises(ValueError):
                backup.create(self.vault, name, [self.key], self.cipher)
        self.assertFalse(self.asset.exists())

    def test_symlink_private_and_public_keys_are_rejected(self):
        linked = self.key.with_name("linked")
        linked.symlink_to(self.key)
        with self.assertRaises(ValueError):
            backup.create(self.vault, "example", [linked], self.cipher)
        public = self.key.with_suffix(".pub")
        public.unlink()
        public.symlink_to(self.key)
        with self.assertRaises(ValueError):
            self.create()
        self.assertFalse(self.asset.exists())

    def test_hardlinked_and_publicly_readable_private_keys_rejected(self):
        link = self.key.with_name("another")
        os.link(self.key, link)
        with self.assertRaises(ValueError):
            self.create()
        link.unlink()
        self.key.chmod(0o644)
        with self.assertRaises(ValueError):
            self.create()
        self.assertFalse(self.asset.exists())

    def test_unsafe_directory_oversized_and_nonkey_sources_rejected(self):
        self.key.parent.chmod(0o755)
        with self.assertRaises(ValueError):
            self.create()
        self.key.parent.chmod(0o700)
        for contents in (b"not a key", b"x" * (backup.MAX_KEY_BYTES + 1),
                         b"-----BEGIN RSA PRIVATE KEY-----\ninvalid\n-----END RSA PRIVATE KEY-----\n"):
            self.key.write_bytes(contents)
            with self.assertRaises(ValueError):
                self.create()
        self.assertFalse(self.asset.exists())

    def test_mismatched_public_key_rejected_without_secret_diagnostics(self):
        self.key.with_suffix(".pub").write_bytes(b"ssh-ed25519 AAAA mismatched\n")
        with self.assertRaisesRegex(ValueError, "does-not-match") as error:
            self.create()
        self.assertNotIn(self.key.name, str(error.exception))
        self.assertNotIn("mismatched", str(error.exception))
        self.assertFalse(self.asset.exists())

    def test_source_inside_git_is_rejected(self):
        git = self.key.parent / ".git"
        git.mkdir()
        (git / "HEAD").write_text("ref: refs/heads/main\n")
        with self.assertRaises(ValueError):
            self.create()

    def test_cipher_failure_and_inexact_roundtrip_do_not_mutate_vault(self):
        requirement = (self.vault / ".metadata/plugin-requirements.json").read_bytes()
        for method, value in (("encrypt", b"invalid"), ("decrypt", b"{}")):
            with patch.object(self.cipher, method, return_value=value), self.assertRaises(ValueError):
                self.create()
        self.assertFalse(self.asset.exists())
        self.assertEqual((self.vault / ".metadata/plugin-requirements.json").read_bytes(), requirement)

    def test_asset_write_failure_rolls_back_requirement(self):
        requirement = (self.vault / ".metadata/plugin-requirements.json").read_bytes()
        original_write = backup.write_private
        def fail_asset(path, data, **kwargs):
            if str(path).endswith(".age"):
                raise OSError("synthetic write failure")
            return original_write(path, data, **kwargs)
        with patch.object(backup, "write_private", side_effect=fail_asset), self.assertRaises(OSError):
            self.create()
        self.assertFalse(self.asset.exists())
        self.assertEqual((self.vault / ".metadata/plugin-requirements.json").read_bytes(), requirement)

    def test_structural_ciphertext_validation_rejects_headers_and_plaintext(self):
        valid = self.cipher.encrypt(b"synthetic input")
        self.assertTrue(backup.validate_ciphertext(valid))
        for data in (b"", b"age-encryption.org/v1\n", valid[:-40],
                     valid.replace(b"X25519", b"scrypt"),
                     valid + b"-----BEGIN OPENSSH PRIVATE KEY-----",
                     valid + b"AGE-SECRET-KEY-SYNTHETIC", b"x" * (backup.MAX_CIPHERTEXT_BYTES + 1)):
            with self.subTest(length=len(data)), self.assertRaises(ValueError):
                backup.validate_ciphertext(data)

    def test_tampered_payload_records_fail_before_restore_creation(self):
        self.create()
        original = self.asset.read_bytes()
        changes = [lambda p: p.update(format="unknown"),
                   lambda p: p.update(extra="unexpected"),
                   lambda p: p["files"][0].update(name="../escaped"),
                   lambda p: p["files"][0].update(sha256="0" * 64),
                   lambda p: p["files"].append(dict(p["files"][0])),
                   lambda p: p.update(created_at="invalid"),
                   lambda p: p["files"][0].update(data="not base64!")]
        destination = self.base / "never-created"
        for change in changes:
            self.asset.write_bytes(original)
            self.replace_payload(change)
            with self.assertRaises(ValueError):
                backup.restore(self.asset, destination, self.cipher)
            self.assertFalse(destination.exists())

    def test_restore_never_overwrites_or_writes_inside_context_or_git(self):
        self.create()
        existing = self.base / "existing"
        existing.mkdir()
        marker = self.write(existing / "marker", b"preserved")
        with self.assertRaises(ValueError):
            backup.restore(self.asset, existing, self.cipher)
        self.assertEqual(marker.read_bytes(), b"preserved")
        with self.assertRaisesRegex(ValueError, "outside-context"):
            backup.restore(self.asset, self.vault / "new-output", self.cipher)
        git = self.base / "repo"
        (git / ".git").mkdir(parents=True)
        (git / ".git/HEAD").write_text("ref: refs/heads/main\n")
        with self.assertRaises(ValueError):
            backup.restore(self.asset, git / "new-output", self.cipher)
        linked = self.base / "linked"
        linked.symlink_to(existing)
        with self.assertRaises(ValueError):
            backup.restore(self.asset, linked / "new-output", self.cipher)

    def test_restore_failure_leaves_no_partial_plaintext_destination(self):
        self.create()
        destination = self.base / "recovered"
        with patch.object(boundary := backup.boundary, "_write", side_effect=OSError("synthetic failure")):
            with self.assertRaises(OSError):
                backup.restore(self.asset, destination, self.cipher)
        self.assertFalse(destination.exists())
        self.assertEqual(list(self.base.glob(".migration-pending-*")), [])

    def test_identity_only_cli_dispatch_uses_recovery_cipher(self):
        parser = argparse.ArgumentParser()
        commands = parser.add_subparsers(dest="command", required=True)
        backup.add_commands(commands)
        args = parser.parse_args(["ssh-backup", "verify", "--backup", "example.age",
                                  "--identity", "/tmp/independent-identity", "--age-binary", "/bin/age"])
        with patch.object(backup, "verify", return_value={"verified": True}) as verify:
            backup.run(args)
        cipher = verify.call_args.args[1]
        self.assertIsNone(cipher.recipient)
        with self.assertRaises(ValueError):
            cipher.encrypt(b"forbidden")


@unittest.skipUnless(os.environ.get("PERSONAL_CONTEXT_AGE_TEST_BINARY") and shutil.which("ssh-keygen"),
                     "real age and ssh-keygen integration requested through test binary setting")
class SSHBackupRealAgeTests(SSHBackupTests):
    """Run the core success paths again with fresh runtime-only SSH/age keys."""

    def setUp(self):
        super().setUp()
        binary = Path(os.environ["PERSONAL_CONTEXT_AGE_TEST_BINARY"]).absolute()
        identity_dir = self.base / "identity"
        identity_dir.mkdir(mode=0o700)
        self.identity = identity_dir / "age.txt"
        generated = subprocess.run([str(binary.with_name("age-keygen"))], capture_output=True, check=True)
        self.write(self.identity, generated.stdout)
        recipient = subprocess.run([str(binary.with_name("age-keygen")), "-y"],
                                   input=generated.stdout, capture_output=True, check=True).stdout.decode().strip()
        self.cipher = AgeCipher(str(binary), recipient, self.identity)
        self.binary = binary
        self.key.unlink()
        self.key.with_suffix(".pub").unlink()
        subprocess.run(["ssh-keygen", "-q", "-t", "ed25519", "-N", "", "-C", "synthetic fixture",
                        "-f", str(self.key)], check=True, capture_output=True)
        self.private = self.key.read_bytes()
        self.public = self.key.with_suffix(".pub").read_bytes()

    def test_wrong_identity_and_corrupt_ciphertext_fail_without_output(self):
        self.create()
        wrong = self.identity.parent / "wrong-age.txt"
        generated = subprocess.run([str(self.binary.with_name("age-keygen"))], capture_output=True, check=True)
        self.write(wrong, generated.stdout)
        cipher = backup._RecoveryCipher(str(self.binary), wrong)
        destination = self.base / "never-created"
        with self.assertRaisesRegex(ValueError, "decryption-failed"):
            backup.restore(self.asset, destination, cipher)
        self.assertFalse(destination.exists())
        data = bytearray(self.asset.read_bytes())
        data[-1] ^= 1
        self.asset.write_bytes(data)
        with self.assertRaisesRegex(ValueError, "decryption-failed"):
            backup.restore(self.asset, destination, self.cipher)
        self.assertFalse(destination.exists())

    def test_passphrase_encrypted_openssh_key_is_preserved(self):
        encrypted = self.key.with_name("encrypted-example")
        subprocess.run(["ssh-keygen", "-q", "-t", "ed25519", "-N", "synthetic-test-passphrase",
                        "-C", "synthetic fixture", "-f", str(encrypted)], check=True, capture_output=True)
        result = backup.create(self.vault, "encrypted", [encrypted], self.cipher)
        self.assertEqual(result["keys"], 1)
        destination = self.base / "recovered-encrypted"
        backup.restore(self.vault / result["backup"], destination, self.cipher)
        self.assertEqual((destination / encrypted.name).read_bytes(), encrypted.read_bytes())

    def test_real_cli_identity_only_verify_and_restore(self):
        self.create()
        for action in ("verify", "restore"):
            args = ["python3", "-m", "personal_context_mcp", "ssh-backup", action,
                    "--backup", str(self.asset), "--identity", str(self.identity),
                    "--age-binary", str(self.binary)]
            if action == "restore":
                args.extend(["--destination", str(self.base / "cli-restored")])
            result = subprocess.run(args, capture_output=True, text=True, env=dict(os.environ, PYTHONPATH="src"))
            self.assertEqual(result.returncode, 0, result.stderr)
            report = json.loads(result.stdout)
            self.assertTrue(report["verified"])
            self.assertNotIn(self.key.name, result.stdout)
        self.assertEqual((self.base / "cli-restored" / self.key.name).read_bytes(), self.private)


if __name__ == "__main__":
    unittest.main()
