"""Synthetic offline repository/persona round trips and exclusion boundaries."""

import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest
from unittest.mock import patch

from personal_context_mcp import migration_repos
from personal_context_mcp.memory_store import StoreError


@unittest.skipUnless(shutil.which("git"), "Git is required")
class RepositoryMigrationTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.source = self.root / "source"
        self.source.mkdir(mode=0o700)
        self.git(self.source, "init", "--quiet", "--initial-branch=main")
        (self.source / "preferences.md").write_text("Synthetic persona preferences\n")
        self.git(self.source, "add", "preferences.md")
        self.git(self.source, "commit", "--quiet", "-m", "Synthetic initial version")
        self.git(self.source, "remote", "add", "origin", "git@example.invalid:owner/persona.git")
        self.staging = self.root / "prepared"
        self.restored = self.root / "restored"

    def git(self, directory, *args):
        env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
        env.update(GIT_CONFIG_GLOBAL=os.devnull, GIT_CONFIG_NOSYSTEM="1")
        return subprocess.run([shutil.which("git"), "-c", "user.name=Synthetic Test", "-c",
                               "user.email=synthetic@example.invalid", "-c",
                               "core.hooksPath=" + os.devnull, *args], cwd=directory,
                              env=env, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                              timeout=10, check=True).stdout.decode().strip()

    def prepare(self):
        return migration_repos.prepare_repositories({"skills": self.source}, self.staging)

    def edit_index(self, change):
        path = self.staging / "repositories/index.json"
        value = json.loads(path.read_text())
        change(value)
        path.write_text(json.dumps(value))

    def test_clean_history_roundtrip_offline_without_source_config(self):
        self.git(self.source, "branch", "second-branch")
        self.git(self.source, "tag", "v0.1")
        self.git(self.source, "config", "credential.helper", "dangerous synthetic helper")
        before = self.git(self.source, "rev-parse", "HEAD")
        prepared = self.prepare()
        self.assertEqual(prepared["gaps"], [])
        self.assertEqual(prepared["repositories"][0]["kind"], "persona")
        self.assertEqual(len(prepared["entries"]), 2)
        self.assertTrue(all(e["sensitivity"] == "sensitive" for e in prepared["entries"]))
        self.assertNotIn(str(self.source), (self.staging / "repositories/index.json").read_text())
        shutil.rmtree(self.source)
        result = migration_repos.restore_repositories(self.staging, self.restored)
        target = self.restored / "skills"
        self.assertEqual(self.git(target, "rev-parse", "HEAD"), before)
        self.assertEqual(self.git(target, "symbolic-ref", "--short", "HEAD"), "main")
        self.assertEqual(self.git(target, "rev-parse", "second-branch"), before)
        self.assertEqual(self.git(target, "rev-parse", "v0.1"), before)
        self.assertEqual((target / "preferences.md").read_text(), "Synthetic persona preferences\n")
        self.assertNotIn("credential", (target / ".git/config").read_text())
        self.assertEqual(self.git(target, "remote", "get-url", "origin"),
                         "git@example.invalid:owner/persona.git")
        self.assertFalse(result["activated"] or result["network_used"])

    def test_dirty_and_untracked_are_reported_without_mutating_or_capturing_them(self):
        (self.source / "preferences.md").write_text("UNCOMMITTED SYNTHETIC CHANGE")
        (self.source / "scratch.md").write_text("UNTRACKED SYNTHETIC CHANGE")
        before = (self.source / ".git/index").read_bytes()
        prepared = self.prepare()
        self.assertEqual({g["code"] for g in prepared["gaps"]},
                         {"uncommitted-files-not-captured", "untracked-files-not-captured"})
        self.assertEqual(prepared["repositories"][0]["dirty_count"], 1)
        self.assertEqual(prepared["repositories"][0]["untracked_count"], 1)
        self.assertEqual((self.source / ".git/index").read_bytes(), before)
        self.assertEqual((self.source / "preferences.md").read_text(), "UNCOMMITTED SYNTHETIC CHANGE")
        migration_repos.restore_repositories(self.staging, self.restored)
        self.assertEqual((self.restored / "skills/preferences.md").read_text(),
                         "Synthetic persona preferences\n")
        self.assertFalse((self.restored / "skills/scratch.md").exists())

    def test_detached_head_and_all_refs_are_preserved(self):
        self.git(self.source, "checkout", "--quiet", "--detach")
        (self.source / "detached.md").write_text("Detached synthetic work")
        self.git(self.source, "add", "detached.md")
        self.git(self.source, "commit", "--quiet", "-m", "Detached fixture")
        prepared = self.prepare()
        self.assertIsNone(prepared["repositories"][0]["branch"])
        migration_repos.restore_repositories(self.staging, self.restored)
        self.assertTrue((self.restored / "skills/detached.md").exists())
        self.assertEqual(self.git(self.restored / "skills", "rev-parse", "HEAD"),
                         self.git(self.source, "rev-parse", "HEAD"))

    def test_worktree_capture_records_worktree_head(self):
        worktree = self.root / "worktree"
        self.git(self.source, "worktree", "add", "--quiet", "-b", "alternate", str(worktree))
        result = migration_repos.prepare_repositories({"context": worktree}, self.staging)
        self.assertEqual(result["repositories"][0]["branch"], "alternate")
        migration_repos.restore_repositories(self.staging, self.restored)
        self.assertEqual(self.git(self.restored / "context", "symbolic-ref", "--short", "HEAD"),
                         "alternate")

    def test_credentialed_origin_is_omitted(self):
        self.git(self.source, "remote", "set-url", "origin",
                 "https://synthetic-token@example.invalid/owner/persona.git")
        result = self.prepare()
        self.assertIsNone(result["repositories"][0]["origin"])
        self.assertIn("nonportable-or-credentialed-origin-omitted", [g["code"] for g in result["gaps"]])
        self.assertNotIn("synthetic-token", (self.staging / "repositories/index.json").read_text())

    def test_checksum_mismatch_fails_before_publishing(self):
        self.prepare()
        with (self.staging / "repositories/skills.bundle").open("ab") as stream:
            stream.write(b"damage")
        with self.assertRaises(StoreError):
            migration_repos.restore_repositories(self.staging, self.restored)
        self.assertFalse(self.restored.exists())

    def test_rejects_role_and_manifest_path_traversal(self):
        for role in ("../bad", "Bad", "a/b", "-flag"):
            with self.subTest(role=role), self.assertRaises(StoreError):
                migration_repos.prepare_repositories({role: self.source}, self.staging)
        self.prepare()
        self.edit_index(lambda index: index["repositories"][0].update(bundle="../skills.bundle"))
        with self.assertRaises(StoreError):
            migration_repos.restore_repositories(self.staging, self.restored)
        self.assertFalse(self.restored.exists())

    def test_new_capture_rejects_unsupported_role_before_creating_staging(self):
        with self.assertRaisesRegex(StoreError, "Unsupported capture role"):
            migration_repos.prepare_repositories({"legacy-platform": self.source}, self.staging)
        self.assertFalse(self.staging.exists())

    def test_new_capture_cannot_reembed_plugin_implementation(self):
        before = {str(path.relative_to(self.source)): path.read_bytes()
                  for path in self.source.rglob("*") if path.is_file()}
        with self.assertRaisesRegex(StoreError, "Unsupported capture role"):
            migration_repos.prepare_repositories({"implementation": self.source}, self.staging)
        self.assertFalse(self.staging.exists())
        self.assertEqual({str(path.relative_to(self.source)): path.read_bytes()
                          for path in self.source.rglob("*") if path.is_file()}, before)

    def test_legacy_implementation_bundle_remains_readable_for_reviewed_recovery(self):
        self.prepare()
        (self.staging / "repositories/skills.bundle").rename(
            self.staging / "repositories/implementation.bundle")
        self.edit_index(lambda index: index["repositories"][0].update(
            role="implementation", kind="tooling", bundle="repositories/implementation.bundle"))
        result = migration_repos.restore_repositories(self.staging, self.restored)
        self.assertEqual(result["repositories"][0]["role"], "implementation")
        self.assertTrue((self.restored / "implementation/preferences.md").exists())
        self.assertFalse(result["activated"])
        self.assertFalse(result["network_used"])

    def test_legacy_bundle_roles_remain_recoverable_without_reclassification(self):
        self.prepare()
        (self.staging / "repositories/skills.bundle").rename(self.staging / "repositories/legacy-platform.bundle")
        self.edit_index(lambda index: index["repositories"][0].update(
            role="legacy-platform", bundle="repositories/legacy-platform.bundle"))
        result = migration_repos.restore_repositories(self.staging, self.restored)
        self.assertEqual(result["repositories"][0]["role"], "legacy-platform")
        self.assertTrue((self.restored / "legacy-platform/preferences.md").exists())
        self.assertFalse((self.restored / "project").exists())

    def test_refuses_existing_destinations(self):
        self.prepare()
        with self.assertRaises(StoreError):
            self.prepare()
        self.restored.mkdir(mode=0o700)
        (self.restored / "precious.md").write_text("Keep existing content")
        with self.assertRaises(StoreError):
            migration_repos.restore_repositories(self.staging, self.restored)
        self.assertEqual((self.restored / "precious.md").read_text(), "Keep existing content")

    def test_symlink_source_or_bundle_is_rejected(self):
        linked = self.root / "linked"
        linked.symlink_to(self.source, target_is_directory=True)
        with self.assertRaises((StoreError, ValueError)):
            migration_repos.prepare_repositories({"skills": linked}, self.staging)
        self.prepare()
        bundle = self.staging / "repositories/skills.bundle"
        moved = self.root / "moved.bundle"
        bundle.rename(moved)
        bundle.symlink_to(moved)
        with self.assertRaises(StoreError):
            migration_repos.restore_repositories(self.staging, self.restored)

    def test_empty_repository_is_a_gap(self):
        empty = self.root / "empty"
        empty.mkdir(mode=0o700)
        self.git(empty, "init", "--quiet")
        result = migration_repos.prepare_repositories({"context": empty}, self.staging)
        self.assertEqual(result["repositories"], [])
        self.assertEqual(result["gaps"], [{"code": "empty-repository", "group": "persona-context", "count": 1}])

    def test_user_global_hooks_and_filters_do_not_execute_on_restore(self):
        (self.source / ".gitattributes").write_text("*.md filter=synthetic\n")
        self.git(self.source, "add", ".gitattributes")
        self.git(self.source, "commit", "--quiet", "-m", "Synthetic filter name")
        self.prepare()
        marker = self.root / "must-not-exist"
        global_config = self.root / "global-config"
        global_config.write_text('[filter "synthetic"]\n smudge = touch ' + str(marker) + '\n')
        with patch.dict(os.environ, {"GIT_CONFIG_GLOBAL": str(global_config)}):
            migration_repos.restore_repositories(self.staging, self.restored)
        self.assertFalse(marker.exists())


if __name__ == "__main__":
    unittest.main()
