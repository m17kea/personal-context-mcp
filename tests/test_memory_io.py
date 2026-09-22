from pathlib import Path
import os
import stat
import tempfile
import unittest
from unittest.mock import patch

from personal_context_mcp.memory_io import (
    open_regular, outside_repositories, read_json, safe_path, write_private,
)


class MemoryIOTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        self.target = self.root / "private" / "nested" / "config.json"

    def test_write_creates_only_protected_parents_and_file(self):
        write_private(self.target, {"synthetic": "configuration"})
        self.assertEqual(read_json(self.target, private=True), {"synthetic": "configuration"})
        self.assertEqual(stat.S_IMODE(self.target.stat().st_mode), 0o600)
        self.assertEqual(stat.S_IMODE(self.target.parent.stat().st_mode), 0o700)
        self.assertEqual(stat.S_IMODE(self.target.parent.parent.stat().st_mode), 0o700)
        self.assertEqual(self.target.stat().st_nlink, 1)
        self.assertEqual(list(self.target.parent.iterdir()), [self.target])

    def test_create_preserves_existing_files_and_replace_is_atomic(self):
        write_private(self.target, b'{"synthetic": 1}\n')
        with self.assertRaises(FileExistsError):
            write_private(self.target, {"synthetic": 2})
        self.assertEqual(read_json(self.target, private=True), {"synthetic": 1})
        old_inode = self.target.stat().st_ino
        write_private(self.target, {"synthetic": 2}, replace=True)
        self.assertEqual(read_json(self.target, private=True), {"synthetic": 2})
        self.assertNotEqual(old_inode, self.target.stat().st_ino)
        self.assertEqual(list(self.target.parent.iterdir()), [self.target])

    def test_replace_failure_preserves_original_and_cleans_temporary(self):
        write_private(self.target, {"synthetic": 1})
        with patch("personal_context_mcp.memory_io.os.replace", side_effect=OSError("synthetic failure")):
            with self.assertRaises(OSError):
                write_private(self.target, {"synthetic": 2}, replace=True)
        self.assertEqual(read_json(self.target, private=True), {"synthetic": 1})
        self.assertEqual(list(self.target.parent.iterdir()), [self.target])

    def test_private_permissions_and_hard_links_fail(self):
        write_private(self.target, {"synthetic": 1})
        self.target.chmod(0o644)
        with self.assertRaises(ValueError):
            read_json(self.target, private=True)
        with self.assertRaises(ValueError):
            write_private(self.target, {}, replace=True)
        self.target.chmod(0o600)
        extra_link = self.target.parent / "linked.json"
        os.link(self.target, extra_link)
        with self.assertRaises(ValueError):
            read_json(self.target, private=True)
        with self.assertRaises(ValueError):
            write_private(self.target, {}, replace=True)
        extra_link.unlink()
        self.target.parent.chmod(0o755)
        with self.assertRaises(ValueError):
            read_json(self.target, private=True)
        with self.assertRaises(ValueError):
            write_private(self.target, {}, replace=True)

    def test_wrong_private_ownership_fails(self):
        write_private(self.target, {"synthetic": 1})
        with patch("personal_context_mcp.memory_io.os.getuid", return_value=os.getuid() + 1):
            with self.assertRaises(ValueError):
                read_json(self.target, private=True)
            with self.assertRaises(ValueError):
                write_private(self.target, {}, replace=True)

    def test_transcript_read_permits_host_permissions_and_header_first(self):
        self.target.parent.mkdir(parents=True)
        self.target.write_bytes(b'{"synthetic_header": true}\nsynthetic-body\n')
        self.target.chmod(0o644)
        with open_regular(self.target) as stream:
            self.assertEqual(stream.readline(), b'{"synthetic_header": true}\n')
            self.assertEqual(os.lseek(stream.fileno(), 0, os.SEEK_CUR),
                             len(b'{"synthetic_header": true}\n'))
            self.assertEqual(stream.read(), b"synthetic-body\n")

    def test_symlinks_and_traversal_rejected(self):
        write_private(self.target, {"synthetic": 1})
        outside = self.root / "outside.json"
        outside.write_text("Keep synthetic target.\n")
        self.target.unlink()
        self.target.symlink_to(outside)
        for operation in (
                lambda: read_json(self.target),
                lambda: write_private(self.target, {}, replace=True),
                lambda: safe_path(self.target.parent / ".." / "escape")):
            with self.assertRaises(ValueError):
                operation()
        self.assertEqual(outside.read_text(), "Keep synthetic target.\n")
        self.target.unlink()
        link = self.root / "linked-parent"
        link.symlink_to(self.target.parent, target_is_directory=True)
        with self.assertRaises(ValueError):
            write_private(link / "config.json", {})

    def test_ancestor_substitution_after_path_check_is_not_followed(self):
        parent = self.root / "enrolled-parent"
        parent.mkdir(mode=0o700)
        outside = self.root / "outside-parent"
        outside.mkdir(mode=0o700)
        (outside / "config.json").write_text('{"synthetic": "outside"}')
        original_open = os.open

        def substitute(path, flags, *args, **kwargs):
            if path == "enrolled-parent":
                parent.rmdir()
                parent.symlink_to(outside, target_is_directory=True)
            return original_open(path, flags, *args, **kwargs)

        with patch("personal_context_mcp.memory_io.os.open", side_effect=substitute):
            with self.assertRaises(OSError):
                write_private(parent / "config.json", {"synthetic": "replacement"}, replace=True)
        self.assertEqual((outside / "config.json").read_text(), '{"synthetic": "outside"}')

    def test_ancestor_substitution_after_open_cannot_redirect_write(self):
        parent = self.root / "enrolled-parent"
        parent.mkdir(mode=0o700)
        pinned = self.root / "pinned-parent"
        outside = self.root / "outside-parent"
        outside.mkdir(mode=0o700)
        original_open = os.open

        def substitute(path, flags, *args, **kwargs):
            result = original_open(path, flags, *args, **kwargs)
            if path == "enrolled-parent":
                parent.rename(pinned)
                parent.symlink_to(outside, target_is_directory=True)
            return result

        with patch("personal_context_mcp.memory_io.os.open", side_effect=substitute):
            write_private(parent / "config.json", {"synthetic": "private"})
        self.assertEqual(list(outside.iterdir()), [])
        self.assertEqual(read_json(pinned / "config.json", private=True), {"synthetic": "private"})

    def test_fifo_and_directory_rejected_without_blocking(self):
        self.target.parent.mkdir(parents=True, mode=0o700)
        os.mkfifo(self.target, mode=0o600)
        original_open = os.open

        def inspect(path, flags, *args, **kwargs):
            if path == self.target.name:
                self.assertTrue(flags & os.O_NONBLOCK)
            return original_open(path, flags, *args, **kwargs)

        with patch("personal_context_mcp.memory_io.os.open", side_effect=inspect):
            with self.assertRaises(ValueError):
                read_json(self.target)
            with self.assertRaises(ValueError):
                write_private(self.target, {}, replace=True)
        self.target.unlink()
        self.target.mkdir()
        with self.assertRaises(ValueError):
            read_json(self.target)

    def test_json_is_bounded_and_ambiguous_fields_fail(self):
        write_private(self.target, b'{"synthetic": 1, "synthetic": 2}')
        with self.assertRaisesRegex(ValueError, "Duplicate"):
            read_json(self.target)
        write_private(self.target, b'{"synthetic": NaN}', replace=True)
        with self.assertRaisesRegex(ValueError, "Nonfinite"):
            read_json(self.target)
        with self.assertRaisesRegex(ValueError, "size limit"):
            read_json(self.target, max_bytes=2)

    def test_repository_checks_accept_empty_sentinel_and_reject_real_git(self):
        project = self.root / "project"
        project.mkdir()
        with self.assertRaises(ValueError):
            outside_repositories(project / "private", project)
        other = self.root / "other"
        (other / ".git").mkdir(parents=True)
        self.assertEqual(outside_repositories(other / "private", project), other / "private")
        (other / ".git" / "HEAD").write_text("ref: refs/heads/synthetic\n")
        with self.assertRaises(ValueError):
            outside_repositories(other / "private", project)
        (other / ".git" / "HEAD").unlink()
        (other / ".git").rmdir()
        (other / ".git").write_text("gitdir: /synthetic/worktree\n")
        with self.assertRaises(ValueError):
            outside_repositories(other / "private", project)


if __name__ == "__main__":
    unittest.main()
