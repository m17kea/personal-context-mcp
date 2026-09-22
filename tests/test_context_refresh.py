"""Synthetic filesystem boundaries for guarded context replacement."""

import json
import os
from pathlib import Path
import stat
import tempfile
import unittest
from unittest.mock import patch

from personal_context_mcp import context_refresh as refresh


class ContextRefreshTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.base = Path(temporary.name)
        self.live = self.base / "live"
        self.candidate = self.base / "candidate"
        self.backup = self.base / "recovery"
        self.live.mkdir(mode=0o700)
        self.candidate.mkdir(mode=0o700)

    def put(self, root, relative, data=b"Synthetic context\n", mode=0o600):
        path = root / relative
        path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
        path.write_bytes(data)
        path.chmod(mode)
        return path

    def snapshot(self, root):
        return {path.relative_to(root).as_posix():
                (stat.S_IMODE(path.stat().st_mode), None if path.is_dir() else path.read_bytes())
                for path in root.rglob("*")}

    def plan(self, superseded=()):
        return refresh.plan_refresh(self.live, self.candidate, superseded)

    def test_explicit_overlay_preserves_unknown_files_and_git_and_backs_up_originals(self):
        self.put(self.live, "unchanged.md", b"Same bytes\n")
        self.put(self.live, "replace.md", b"Old description\n", 0o644)
        self.put(self.live, "obsolete/old.md", b"Superseded presentation\n")
        self.put(self.live, "persona/authored.md", b"Keep this owner note\n")
        self.put(self.live, ".metadata/export/record.age", b"OPAQUE\x00CIPHERTEXT")
        self.put(self.live, ".git/config", b"Synthetic Git metadata\n")
        self.put(self.candidate, "unchanged.md", b"Same bytes\n")
        self.put(self.candidate, "replace.md", b"New description\n", 0o640)
        self.put(self.candidate, "conversations/garden/transcript.md", b"Ordered synthetic transcript\n", 0o700)
        before, incoming = self.snapshot(self.live), self.snapshot(self.candidate)
        plan = self.plan(["obsolete/old.md"])
        self.assertEqual(before, self.snapshot(self.live))
        self.assertEqual(incoming, self.snapshot(self.candidate))
        self.assertEqual(["replace.md"], plan["replacements"])
        self.assertEqual(["conversations/garden/transcript.md"], plan["additions"])
        self.assertEqual([".metadata/export/record.age", "persona/authored.md"], plan["preserved"])
        self.assertFalse(any(".git" in path.split("/") for path in plan["live"]["files"]))
        result = refresh.apply_refresh(plan, self.backup)
        self.assertEqual({key: result[key] for key in ("applied", "additions", "replacements", "removed", "preserved", "published")},
                         {"applied": True, "additions": 1, "replacements": 1, "removed": 1, "preserved": 2, "published": False})
        self.assertEqual(incoming, self.snapshot(self.candidate))
        self.assertEqual(b"New description\n", (self.live / "replace.md").read_bytes())
        self.assertEqual(0o640, stat.S_IMODE((self.live / "replace.md").stat().st_mode))
        self.assertEqual(0o700, stat.S_IMODE((self.live / "conversations/garden/transcript.md").stat().st_mode))
        self.assertFalse((self.live / "obsolete/old.md").exists())
        self.assertTrue((self.live / "obsolete").is_dir())
        for path in ("persona/authored.md", ".metadata/export/record.age", ".git/config"):
            self.assertEqual(before[path], self.snapshot(self.live)[path])
        for path in ("replace.md", "obsolete/old.md"):
            restored = self.backup / "originals" / path
            self.assertEqual(before[path][1], restored.read_bytes())
            self.assertEqual(0o600, stat.S_IMODE(restored.stat().st_mode))
        self.assertEqual(0o700, stat.S_IMODE(self.backup.stat().st_mode))
        receipt = json.loads((self.backup / "receipt.json").read_bytes())
        self.assertEqual("applied", receipt["status"])
        self.assertEqual(plan, receipt["plan"])

    def test_absence_from_candidate_never_implies_deletion(self):
        self.put(self.live, "kept.md", b"Authored context")
        self.put(self.candidate, "new.md")
        plan = self.plan()
        self.assertEqual([], plan["superseded"])
        refresh.apply_refresh(plan, self.backup)
        self.assertEqual(b"Authored context", (self.live / "kept.md").read_bytes())

    def test_file_mode_change_is_a_backed_up_replacement(self):
        self.put(self.live, "setup.sh", mode=0o600)
        self.put(self.candidate, "setup.sh", mode=0o700)
        plan = self.plan()
        self.assertEqual(["setup.sh"], plan["replacements"])
        refresh.apply_refresh(plan, self.backup)
        self.assertEqual(0o700, stat.S_IMODE((self.live / "setup.sh").stat().st_mode))
        self.assertEqual(0o600, plan["live"]["files"]["setup.sh"]["mode"])

    def test_existing_directory_modes_preserved_new_directory_modes_are_exact(self):
        (self.live / "existing").mkdir(mode=0o750)
        self.put(self.candidate, "existing/new.md")
        self.put(self.candidate, "added/new.md")
        (self.candidate / "added").chmod(0o750)
        plan = self.plan()
        previous = os.umask(0o077)
        try:
            refresh.apply_refresh(plan, self.backup)
        finally:
            os.umask(previous)
        self.assertEqual(0o750, stat.S_IMODE((self.live / "existing").stat().st_mode))
        self.assertEqual(0o750, stat.S_IMODE((self.live / "added").stat().st_mode))

    def test_each_new_backup_directory_entry_is_synced_before_descending(self):
        self.backup.mkdir(mode=0o700)
        events = []
        real_fsync = os.fsync

        def synced_parent(descriptor):
            children = os.listdir(descriptor)
            self.assertEqual(1, len(children))
            child = os.open(children[0], os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW, dir_fd=descriptor)
            try:
                # A durable parent link must exist before the next directory
                # in the hierarchy is created beneath that child.
                events.append((children[0], os.listdir(child)))
            finally:
                os.close(child)
            real_fsync(descriptor)

        with refresh._root(self.backup) as root, patch.object(refresh.os, "fsync", side_effect=synced_parent):
            refresh._mkdirs(root, "originals/project/conversation")
        self.assertEqual([("originals", []), ("project", []), ("conversation", [])], events)

    def test_invalid_superseded_paths_and_overlaps_reject_without_mutation(self):
        self.put(self.live, "old.md")
        self.put(self.live, "retained.md")
        self.put(self.candidate, "retained.md")
        before = self.snapshot(self.live)
        for paths in (["absent.md"], ["retained.md"], ["old.md", "old.md"], ["../old.md"],
                      ["/old.md"], [".git/config"], [".Git/config"], ["old.md/child"], "old.md"):
            with self.subTest(paths=paths), self.assertRaises(refresh.RefreshError):
                self.plan(paths)
        self.assertEqual(before, self.snapshot(self.live))
        self.assertFalse(self.backup.exists())

    def test_changed_live_preimage_blocks_apply_without_backup_or_writes(self):
        self.put(self.live, "replace.md", b"Original")
        self.put(self.candidate, "replace.md", b"Incoming")
        plan = self.plan()
        self.put(self.live, "replace.md", b"New owner edit")
        before = self.snapshot(self.live)
        with self.assertRaisesRegex(refresh.RefreshError, "changed after planning"):
            refresh.apply_refresh(plan, self.backup)
        self.assertEqual(before, self.snapshot(self.live))
        self.assertFalse(self.backup.exists())

    def test_new_live_collision_and_new_unknown_member_invalidate_plan(self):
        for collision in (True, False):
            with self.subTest(collision=collision):
                self.put(self.candidate, "incoming.md")
                plan = self.plan()
                addition = "incoming.md" if collision else "new-owner-note.md"
                self.put(self.live, addition, b"Concurrent owner addition")
                before = self.snapshot(self.live)
                with self.assertRaises(refresh.RefreshError):
                    refresh.apply_refresh(plan, self.backup)
                self.assertEqual(before, self.snapshot(self.live))
                self.assertFalse(self.backup.exists())
                (self.live / addition).unlink()

    def test_candidate_bytes_modes_and_membership_are_all_bound(self):
        for variation in ("bytes", "mode", "new", "removed"):
            with self.subTest(variation=variation):
                self.put(self.live, "same.md", b"Identical")
                self.put(self.candidate, "same.md", b"Identical")
                plan = self.plan()
                if variation == "bytes":
                    self.put(self.candidate, "same.md", b"Different")
                elif variation == "mode":
                    (self.candidate / "same.md").chmod(0o700)
                elif variation == "new":
                    self.put(self.candidate, "extra.md")
                else:
                    (self.candidate / "same.md").unlink()
                before = self.snapshot(self.live)
                with self.assertRaises(refresh.RefreshError):
                    refresh.apply_refresh(plan, self.backup)
                self.assertEqual(before, self.snapshot(self.live))
                self.assertFalse(self.backup.exists())
                if (self.candidate / "extra.md").exists():
                    (self.candidate / "extra.md").unlink()

    def test_tampered_action_list_is_not_authorized_by_unchanged_inventories(self):
        self.put(self.live, "authored.md")
        self.put(self.candidate, "incoming.md")
        plan = self.plan()
        plan["preserved"] = []
        with self.assertRaises(refresh.RefreshError):
            refresh.apply_refresh(plan, self.backup)
        self.assertTrue((self.live / "authored.md").is_file())
        self.assertFalse(self.backup.exists())

    def test_symlinks_hardlinks_and_candidate_git_metadata_are_rejected(self):
        outside = self.put(self.base, "outside.md", b"Untouched outside content")
        for kind in ("file-symlink", "directory-symlink", "hardlink", "git"):
            with self.subTest(kind=kind):
                path = self.candidate / (".git" if kind == "git" else "unsafe")
                if kind == "hardlink":
                    os.link(outside, path)
                else:
                    path.symlink_to(self.base if kind == "directory-symlink" else outside)
                with self.assertRaises(refresh.RefreshError):
                    self.plan()
                path.unlink()
                self.assertEqual(b"Untouched outside content", outside.read_bytes())
        (self.live / "unsafe.md").symlink_to(outside)
        with self.assertRaises(refresh.RefreshError):
            self.plan()

    def test_symlink_parent_inserted_after_planning_cannot_escape(self):
        self.put(self.live, "nested/replace.md", b"Old")
        self.put(self.candidate, "nested/replace.md", b"New")
        outside = self.base / "outside"
        outside.mkdir(mode=0o700)
        self.put(outside, "replace.md", b"Outside preserved")
        plan = self.plan()
        (self.live / "nested").rename(self.live / "moved")
        (self.live / "nested").symlink_to(outside)
        with self.assertRaises(refresh.RefreshError):
            refresh.apply_refresh(plan, self.backup)
        self.assertEqual(b"Outside preserved", (outside / "replace.md").read_bytes())
        self.assertEqual(b"Old", (self.live / "moved/replace.md").read_bytes())

    def test_case_normalized_collision_and_file_directory_transition_reject(self):
        self.put(self.live, "Note.md")
        self.put(self.candidate, "note.md")
        with self.assertRaisesRegex(refresh.RefreshError, "collide"):
            self.plan()
        (self.candidate / "note.md").unlink()
        self.put(self.candidate, "Note.md/child.md")
        with self.assertRaisesRegex(refresh.RefreshError, "collide"):
            self.plan(["Note.md"])

    def test_backup_must_be_new_separate_and_outside_git(self):
        self.put(self.live, "note.md", b"Old")
        self.put(self.candidate, "note.md", b"New")
        self.backup.mkdir(mode=0o700)
        git = self.base / "another-repo"
        self.put(git, ".git/HEAD", b"ref: refs/heads/main\n")
        before = self.snapshot(self.live)
        for location in (self.backup, self.live / "backup", self.candidate / "backup", git / "backup", self.base):
            with self.subTest(location=location.name), self.assertRaises(refresh.RefreshError):
                refresh.apply_refresh(self.plan(), location)
            self.assertEqual(before, self.snapshot(self.live))

    def test_failure_after_partial_replacement_rolls_back_bytes_modes_and_additions(self):
        self.put(self.live, "a.md", b"Old A", 0o644)
        self.put(self.live, "b.md", b"Old B", 0o600)
        self.put(self.live, "obsolete.md", b"Old retained backup")
        self.put(self.candidate, "a.md", b"New A", 0o700)
        self.put(self.candidate, "b.md", b"New B")
        self.put(self.candidate, "added/child/new.md", b"Added")
        before, incoming = self.snapshot(self.live), self.snapshot(self.candidate)
        plan = self.plan(["obsolete.md"])
        real_install = refresh._install_file
        calls = []

        def failing_install(*args):
            calls.append(args[2])
            if len(calls) == 3:
                raise OSError("Synthetic failure")
            return real_install(*args)

        with patch.object(refresh, "_install_file", side_effect=failing_install):
            with self.assertRaisesRegex(refresh.RefreshError, "original files restored"):
                refresh.apply_refresh(plan, self.backup)
        self.assertEqual(before, self.snapshot(self.live))
        self.assertEqual(incoming, self.snapshot(self.candidate))
        self.assertEqual(b"Old retained backup", (self.backup / "originals/obsolete.md").read_bytes())
        self.assertEqual("rolled-back", json.loads((self.backup / "receipt.json").read_bytes())["status"])

    def test_failure_during_deletion_restores_already_deleted_files(self):
        self.put(self.live, "first-old.md", b"First")
        self.put(self.live, "second-old.md", b"Second", 0o640)
        self.put(self.candidate, "added.md", b"New")
        before = self.snapshot(self.live)
        real_unlink = refresh._unlink
        failed = False

        def failing_unlink(root, path):
            nonlocal failed
            if path == "second-old.md" and not failed:
                failed = True
                raise OSError("Synthetic deletion failure")
            return real_unlink(root, path)

        with patch.object(refresh, "_unlink", side_effect=failing_unlink):
            with self.assertRaisesRegex(refresh.RefreshError, "original files restored"):
                refresh.apply_refresh(self.plan(["first-old.md", "second-old.md"]), self.backup)
        self.assertEqual(before, self.snapshot(self.live))

    def test_candidate_change_during_backup_prevents_any_live_write(self):
        self.put(self.live, "note.md", b"Old")
        self.put(self.candidate, "note.md", b"New")
        before = self.snapshot(self.live)
        real_copy = refresh._copy_new

        def changing_copy(*args):
            result = real_copy(*args)
            if args[3].startswith("incoming/"):
                self.put(self.candidate, "note.md", b"Changed after copy")
            return result

        with patch.object(refresh, "_copy_new", side_effect=changing_copy):
            with self.assertRaisesRegex(refresh.RefreshError, "original files restored"):
                refresh.apply_refresh(self.plan(), self.backup)
        self.assertEqual(before, self.snapshot(self.live))

    def test_candidate_change_during_apply_triggers_rollback(self):
        self.put(self.live, "note.md", b"Old")
        self.put(self.candidate, "note.md", b"New")
        before = self.snapshot(self.live)
        real_install = refresh._install_file

        def changing_install(*args):
            real_install(*args)
            self.put(self.candidate, "note.md", b"Changed after install")

        with patch.object(refresh, "_install_file", side_effect=changing_install):
            with self.assertRaisesRegex(refresh.RefreshError, "original files restored"):
                refresh.apply_refresh(self.plan(), self.backup)
        self.assertEqual(before, self.snapshot(self.live))

    def test_rollback_preserves_conflicting_concurrent_edit_and_recovery_backup(self):
        self.put(self.live, "note.md", b"Original")
        self.put(self.candidate, "note.md", b"Incoming")
        real_install = refresh._install_file

        def concurrent_edit(*args):
            real_install(*args)
            self.put(self.live, "note.md", b"Concurrent owner edit")
            raise OSError("Synthetic failure after external edit")

        with patch.object(refresh, "_install_file", side_effect=concurrent_edit):
            with self.assertRaisesRegex(refresh.RefreshError, "recovery required") as error:
                refresh.apply_refresh(self.plan(), self.backup)
        self.assertNotIn("Concurrent owner edit", str(error.exception))
        self.assertEqual(b"Concurrent owner edit", (self.live / "note.md").read_bytes())
        self.assertEqual(b"Original", (self.backup / "originals/note.md").read_bytes())
        self.assertEqual("recovery-required", json.loads((self.backup / "receipt.json").read_bytes())["status"])

    def test_edit_during_copy_is_checked_again_before_atomic_replacement(self):
        self.put(self.live, "note.md", b"Original")
        self.put(self.candidate, "note.md", b"Incoming")
        real_consume = refresh._consume
        changed = False

        def concurrent_edit(parent, name, output=None):
            nonlocal changed
            result = real_consume(parent, name, output)
            receipt = self.backup / "receipt.json"
            if (output is not None and not changed and receipt.exists()
                    and json.loads(receipt.read_bytes())["status"] == "prepared"):
                changed = True
                self.put(self.live, "note.md", b"Concurrent edit while copy is prepared")
            return result

        with patch.object(refresh, "_consume", side_effect=concurrent_edit):
            with self.assertRaisesRegex(refresh.RefreshError, "recovery required"):
                refresh.apply_refresh(self.plan(), self.backup)
        self.assertTrue(changed)
        self.assertEqual(b"Concurrent edit while copy is prepared", (self.live / "note.md").read_bytes())
        self.assertEqual(b"Original", (self.backup / "originals/note.md").read_bytes())
        self.assertFalse((self.live / ".context-refresh-pending").exists())

    def test_reserved_temporary_paths_and_inventory_bounds_reject(self):
        self.put(self.candidate, ".context-refresh-pending", b"Owner content")
        with self.assertRaises(refresh.RefreshError):
            self.plan()
        (self.candidate / ".context-refresh-pending").unlink()
        self.put(self.candidate, "one.md")
        self.put(self.candidate, "two.md")
        with patch.object(refresh, "MAX_FILES", 1), self.assertRaises(refresh.RefreshError):
            self.plan()


if __name__ == "__main__":
    unittest.main()
