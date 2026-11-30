"""An ordinary context refresh cannot remove or replace an SSH recovery snapshot."""

import copy
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from personal_context_mcp import section_refresh as refresh


BACKUP = ".metadata/ssh-backups/first-snapshot.age"
NEXT_BACKUP = ".metadata/ssh-backups/next-snapshot.age"


def snapshot(files, protected=()):
    """Represent the already-validated logical inventories passed to the guard."""
    return ({path: {"sha256": digest, "bytes": length, "protected": path in protected,
                    "pc_id": None}
             for path, (digest, length) in files.items()}, {}, set(protected))


class SSHBackupRefreshTests(unittest.TestCase):
    def setUp(self):
        self.old = snapshot({BACKUP: ("a" * 64, 256), "persona/index.md": ("b" * 64, 40)})

    def test_missing_snapshot_is_rejected_even_when_no_note_links_to_it(self):
        candidate = snapshot({"persona/index.md": ("b" * 64, 40)})
        with self.assertRaisesRegex(ValueError, "cannot-remove-ssh-backups"):
            refresh._preservation(self.old, candidate)

    def test_existing_name_cannot_be_reused_for_different_ciphertext(self):
        candidate = copy.deepcopy(self.old)
        candidate[0][BACKUP]["sha256"] = "c" * 64
        with self.assertRaisesRegex(ValueError, "cannot-replace-ssh-backups"):
            refresh._preservation(self.old, candidate)

    def test_size_mismatch_is_rejected_independently_of_digest(self):
        candidate = copy.deepcopy(self.old)
        candidate[0][BACKUP]["bytes"] += 1
        with self.assertRaisesRegex(ValueError, "cannot-replace-ssh-backups"):
            refresh._preservation(self.old, candidate)

    def test_rename_cannot_discard_old_recovery_location(self):
        candidate = copy.deepcopy(self.old)
        candidate[0][NEXT_BACKUP] = candidate[0].pop(BACKUP)
        with self.assertRaisesRegex(ValueError, "cannot-remove-ssh-backups"):
            refresh._preservation(self.old, candidate)

    def test_new_snapshot_and_unrelated_note_edits_are_allowed(self):
        candidate = copy.deepcopy(self.old)
        candidate[0][NEXT_BACKUP] = {"sha256": "c" * 64, "bytes": 300,
                                    "protected": False, "pc_id": None}
        candidate[0]["persona/index.md"]["sha256"] = "d" * 64
        refresh._preservation(self.old, candidate)

    def test_identical_ciphertext_can_receive_extra_transport_protection(self):
        candidate = copy.deepcopy(self.old)
        candidate[0][BACKUP]["protected"] = True
        candidate[2].add(BACKUP)
        refresh._preservation(self.old, candidate)

    def test_existing_note_and_transport_protection_still_applies(self):
        old = snapshot({BACKUP: ("a" * 64, 256)}, {BACKUP})
        candidate = snapshot({BACKUP: ("a" * 64, 256)})
        with self.assertRaisesRegex(ValueError, "cannot-lower-existing-protection"):
            refresh._preservation(old, candidate)

    def test_refresh_cannot_use_structural_only_backup_validation(self):
        # The section reader may perform a structural-only read for browsing.
        # A mutation must demand authenticated recovery even for an all-ordinary
        # selective export whose transport itself needs no decryption key.
        with tempfile.TemporaryDirectory() as temporary:
            repository = Path(temporary)
            manifest = repository / ".metadata/export/manifest.json"
            manifest.parent.mkdir(parents=True)
            manifest.write_text("{}")
            with patch("personal_context_mcp.section_commands.load_files",
                       return_value=({BACKUP: b"opaque encrypted object"}, set())):
                with self.assertRaisesRegex(ValueError, "ssh-backups-require-authentication"):
                    refresh._logical(repository, None)


if __name__ == "__main__":
    unittest.main()
