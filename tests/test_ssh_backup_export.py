"""Real encryption proves recovery assets survive the canonical store workflow."""

import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

from personal_context_mcp import canonical_context, section_commands, section_export, selective_export
from personal_context_mcp import ssh_backup
from personal_context_mcp.memory_store import AgeCipher
from test_section_export import fixture


@unittest.skipUnless(os.environ.get("PERSONAL_CONTEXT_AGE_TEST_BINARY") and shutil.which("ssh-keygen"),
                     "real age and ssh-keygen required for SSH export integration")
class SSHBackupExportTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.base = Path(temporary.name)
        self.vault = self.base / "vault"
        self.vault.mkdir(mode=0o700)
        for name, data in fixture().items():
            path = self.vault / name
            path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
            path.write_bytes(data)
            path.chmod(0o600)
        binary = Path(os.environ["PERSONAL_CONTEXT_AGE_TEST_BINARY"])
        identity = self.base / "identity"
        subprocess.run([str(binary.with_name("age-keygen")), "-o", str(identity)],
                       check=True, capture_output=True)
        identity.chmod(0o600)
        recipient = subprocess.run([str(binary.with_name("age-keygen")), "-y", str(identity)],
                                   check=True, capture_output=True, text=True).stdout.strip()
        self.cipher = AgeCipher(binary, recipient, identity)
        self.key = self.base / "synthetic-key"
        subprocess.run(["ssh-keygen", "-q", "-t", "ed25519", "-N", "", "-C", "synthetic", "-f", str(self.key)],
                       check=True, capture_output=True)
        self.asset = ".metadata/ssh-backups/workstation.age"
        self.backup = self.vault / self.asset
        self.prepared = self.base / "prepared"
        self.export = self.base / "export"

    def create(self):
        return ssh_backup.create(self.vault, "workstation", [self.key], self.cipher)

    def export_backup(self, cipher=None):
        section_export.prepare_export(self.vault, self.prepared)
        return section_export.export_plan(self.prepared / "plan.json", self.export,
                                          cipher=self.cipher if cipher is None else cipher)

    def test_full_export_and_restore_keeps_keys_encrypted_until_explicit_restore(self):
        self.create()
        encrypted = self.backup.read_bytes()
        self.export_backup()
        restored_vault = self.base / "restored-vault"
        selective_export.import_files(self.export, restored_vault)
        self.assertEqual(encrypted, (self.export / self.asset).read_bytes())
        self.assertEqual(encrypted, (restored_vault / self.asset).read_bytes())
        for path in self.export.rglob("*"):
            if path.is_file():
                self.assertNotIn(self.key.read_bytes(), path.read_bytes())
                self.assertNotIn(b"BEGIN OPENSSH PRIVATE KEY", path.read_bytes())
        report = section_commands.check(self.export, self.cipher)
        self.assertTrue(report["valid"])
        self.assertTrue(report["ssh_backups_verified"])
        self.assertEqual(1, report["ssh_backups"])
        self.assertFalse(section_commands.check(self.export)["ssh_backups_verified"])
        recovered = self.base / "recovered"
        ssh_backup.restore(restored_vault / self.asset, recovered, self.cipher)
        self.assertEqual(self.key.read_bytes(), (recovered / self.key.name).read_bytes())
        self.assertEqual(self.key.with_suffix(".pub").read_bytes(),
                         (recovered / (self.key.name + ".pub")).read_bytes())
        self.assertEqual(0o700, recovered.stat().st_mode & 0o777)
        self.assertEqual(0o600, (recovered / self.key.name).stat().st_mode & 0o777)

    def test_export_requires_recovery_authentication(self):
        self.create()
        section_export.prepare_export(self.vault, self.prepared)
        with self.assertRaises(ValueError):
            section_export.export_plan(self.prepared / "plan.json", self.export)
        self.assertFalse(self.export.exists())

    def test_corrupted_ciphertext_cannot_be_checked_or_exported(self):
        self.create()
        data = bytearray(self.backup.read_bytes())
        data[-1] ^= 1
        self.backup.write_bytes(data)
        with self.assertRaises(ValueError):
            section_commands.check(self.vault, self.cipher)
        section_export.prepare_export(self.vault, self.prepared)
        with self.assertRaises(ValueError):
            section_export.export_plan(self.prepared / "plan.json", self.export, self.cipher)
        self.assertFalse(self.export.exists())

    def test_asset_requires_capability_and_plaintext_never_qualifies(self):
        self.create()
        files, _ = section_commands.load_files(self.vault)
        requirement = json.loads(files[".metadata/plugin-requirements.json"])
        requirement["required_capabilities"].remove("ssh-key-backup-v1")
        files[".metadata/plugin-requirements.json"] = json.dumps(requirement).encode()
        self.assertFalse(canonical_context.validate_files(files)["valid"])
        requirement["required_capabilities"].append("ssh-key-backup-v1")
        files[".metadata/plugin-requirements.json"] = json.dumps(requirement).encode()
        files[self.asset] = self.key.read_bytes()
        self.assertFalse(canonical_context.validate_files(files)["valid"])


if __name__ == "__main__":
    unittest.main()
