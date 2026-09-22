"""Synthetic routing tests keep repository knowledge and private exports separate."""

import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

from personal_context_mcp import routing
from personal_context_mcp.context_scaffold import scaffold_files


@unittest.skipUnless(shutil.which("git"), "Git is required")
class RoutingTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.base = Path(self.temporary.name)
        self.store = self.base / "context"
        self.vault = self.base / "vault"
        self.settings = self.base / "settings"
        self.work = self.base / "work"
        for path in (self.store, self.vault, self.settings, self.work):
            path.mkdir(mode=0o700)
        self.git(self.store, "init", "--quiet", "--initial-branch=main")
        self.git(self.store, "remote", "add", "origin", "https://github.com/example/context.git")
        files = scaffold_files()
        for root in (self.store, self.vault):
            for path, content in files.items():
                target = root / path
                target.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
                target.write_bytes(content)
                target.chmod(0o600)
        self.encryption = self.settings / "encryption.json"
        self.encryption.write_text('{"synthetic_secret":"must-not-appear-in-routing-output"}\n')
        self.encryption.chmod(0o600)
        self.config = self.settings / "routing.json"
        self.document = {"format": routing.FORMAT, "context_repository": str(self.store),
            "context_origin": "git@github.com:example/context.git", "vault": str(self.vault),
            "encryption_config": str(self.encryption), "sync": "auto", "contexts": [],
            "project_overrides": [], "retired_origins": ["https://github.com/example/retired.git"]}
        self.save()

    @staticmethod
    def git(root, *args):
        environment = {key: value for key, value in os.environ.items() if not key.startswith("GIT_")}
        return subprocess.run(["git", "-C", str(root), *args], env=environment, capture_output=True, check=True, text=True)

    def save(self):
        self.config.write_text(json.dumps(self.document))
        self.config.chmod(0o600)

    def repository(self, name="project", origin=None):
        root = self.base / name
        root.mkdir()
        self.git(root, "init", "--quiet", "--initial-branch=main")
        if origin:
            self.git(root, "remote", "add", "origin", origin)
        return root

    def resolve(self, cwd=None, scope="auto"):
        return routing.resolve(cwd or self.work, self.config, scope)

    def snapshot(self):
        return {path.relative_to(self.base): path.read_bytes() for path in self.base.rglob("*") if path.is_file()}

    def test_personal_and_central_roots_use_vault_without_reading_encryption_contents(self):
        before = self.snapshot()
        project = self.repository()
        for cwd, scope in ((self.work, "personal"), (project, "personal"), (self.store, "auto"),
                           (self.store / "agents", "auto"), (self.vault / "tasks", "auto"), (self.settings, "auto")):
            with self.subTest(cwd=cwd, scope=scope):
                result = self.resolve(cwd, scope)
                self.assertEqual(result["route"], "personal")
                self.assertEqual(result["bundle_root"], str(self.vault))
                self.assertEqual(result["target_dir"], str(self.vault / "persona"))
                self.assertEqual(result["agent_dir"], str(self.vault / "agents"))
                self.assertEqual(result["export_repository"], str(self.store))
                self.assertEqual(result["encryption_config"], str(self.encryption))
                self.assertEqual(result["sync"], "auto")
                self.assertTrue(result["auto_sync_requires_review"])
                self.assertFalse(result["privacy_verified"])
                self.assertNotIn("must-not-appear", json.dumps(result))
        for path, content in before.items():
            self.assertEqual((self.base / path).read_bytes(), content)
        self.assertFalse((self.store / ".okf").exists())
        self.assertFalse((self.vault / ".okf").exists())

    def test_old_mixed_or_encrypted_vault_layout_cannot_route_to_plaintext(self):
        for root in (self.store, self.vault):
            marker = root / ".metadata/plugin-requirements.json"
            old = root / "_system/plugin.json"
            old.parent.mkdir(mode=0o700, exist_ok=True)
            old.write_bytes(marker.read_bytes())
            old.chmod(0o600)
            for mixed in (True, False):
                with self.subTest(root=root.name, mixed=mixed):
                    original = marker.read_bytes()
                    if not mixed:
                        marker.unlink()
                    with self.assertRaisesRegex(ValueError, "legacy-or-mixed"):
                        self.resolve(scope="personal")
                    marker.write_bytes(original)
                    marker.chmod(0o600)
            old.unlink()
        (self.vault / ".metadata/export").mkdir(mode=0o700)
        with self.assertRaisesRegex(ValueError, "decrypted-private-vault"):
            self.resolve(scope="personal")

    def test_repository_routes_actual_root_and_override_without_creating_bundle(self):
        root = self.repository()
        child = root / "source"
        child.mkdir()
        result = self.resolve(child)
        self.assertEqual(result["repo_root"], str(root))
        self.assertEqual(result["target_dir"], str(root / ".okf"))
        self.assertEqual(result["sync"], "project_workflow")
        self.document["project_overrides"] = [{"root": str(root), "bundle": "docs/knowledge"}]
        self.save()
        self.assertEqual(self.resolve(child)["bundle_root"], str(root / "docs/knowledge"))
        self.assertFalse((root / "docs").exists())
        self.assertFalse((root / ".okf").exists())

    def test_nested_repositories_and_linked_worktrees_remain_distinct(self):
        root = self.repository()
        nested = root / "nested"
        nested.mkdir()
        self.git(nested, "init", "--quiet")
        self.assertEqual(self.resolve(nested)["repo_root"], str(nested))
        (root / "example.txt").write_text("synthetic\n")
        self.git(root, "add", "example.txt")
        self.git(root, "-c", "user.name=Synthetic", "-c", "user.email=synthetic@example.invalid", "commit", "--quiet", "-m", "fixture")
        linked = self.base / "worktree"
        self.git(root, "worktree", "add", "--quiet", "--detach", str(linked))
        self.assertEqual(self.resolve(linked)["target_dir"], str(linked / ".okf"))

    def test_inherited_git_environment_cannot_redirect_repository_detection(self):
        project = self.repository()
        with patch.dict(os.environ, {"GIT_DIR": str(self.store / ".git"), "GIT_WORK_TREE": str(self.store),
                                     "GIT_CONFIG_COUNT": "1", "GIT_CONFIG_KEY_0": "remote.origin.url",
                                     "GIT_CONFIG_VALUE_0": "https://github.com/hostile/unrelated.git"}):
            self.assertEqual(self.resolve(project)["repo_root"], str(project))

    def test_git_worktree_inside_config_directory_keeps_repository_routing(self):
        root = self.repository()
        (root / "example.txt").write_text("synthetic\n")
        self.git(root, "add", "example.txt")
        self.git(root, "-c", "user.name=Synthetic", "-c", "user.email=synthetic@example.invalid", "commit", "--quiet", "-m", "fixture")
        worktrees = self.settings / "worktrees"
        worktrees.mkdir(mode=0o700)
        linked = worktrees / "example"
        self.git(root, "worktree", "add", "--quiet", "--detach", str(linked))
        result = self.resolve(linked)
        self.assertEqual(result["route"], "project")
        self.assertEqual(result["repo_root"], str(linked))
        self.assertEqual(result["target_dir"], str(linked / ".okf"))
        self.assertEqual(self.resolve(linked, "personal")["route"], "personal")
        self.assertEqual(self.resolve(self.settings)["route"], "personal")

    def test_longest_non_git_mapping_keeps_id_and_uses_existing_owner(self):
        deep = self.work / "specific"
        deep.mkdir()
        self.document["contexts"] = [
            {"id": "stable-root", "paths": [str(self.work)], "target": "agents/overview.md"},
            {"id": "stable-child", "paths": [str(deep)], "target": "projects" + "/early-idea"}]
        directory = self.vault / "projects/early-idea"
        directory.mkdir(mode=0o700)
        (directory / "index.md").write_text("# Synthetic project context\n")
        (directory / "index.md").chmod(0o600)
        self.save()
        self.assertEqual(self.resolve()["target_dir"], str(self.vault / "agents/overview.md"))
        result = self.resolve(deep)
        self.assertEqual(result["context_id"], "stable-child")
        self.assertEqual(result["target_dir"], str(directory))
        self.assertEqual(result["bundle_root"], str(self.vault))
        (directory / "index.md").unlink()
        self.assertEqual(self.resolve(deep)["target_dir"], str(directory))

    def test_missing_mapping_and_missing_config_do_not_invent_personal_destination(self):
        result = self.resolve()
        self.assertEqual(result["route"], "setup_required")
        self.assertIsNone(result["target_dir"])
        self.config.unlink()
        self.assertEqual(self.resolve()["route"], "setup_required")
        self.assertEqual(self.resolve(self.repository())["route"], "project")

    def test_retired_origin_blocks_auto_writes_but_explicit_personal_scope_is_allowed(self):
        retired = self.repository(origin="git@github.com:example/retired.git")
        result = self.resolve(retired)
        self.assertEqual(result["route"], "setup_required")
        self.assertIsNone(result["target_dir"])
        self.assertIn("retired-origin", result["setup_reasons"][0])
        self.assertEqual(self.resolve(retired, "personal")["route"], "personal")
        self.git(retired, "remote", "set-url", "origin", "https://example.invalid/reference.git")
        self.assertEqual(self.resolve(retired)["route"], "project")

    def test_fetch_and_push_origins_are_both_checked_without_network(self):
        self.git(self.store, "remote", "set-url", "--push", "origin", "https://github.com/example/wrong.git")
        with self.assertRaisesRegex(routing.RoutingError, "context-origin-mismatch"):
            self.resolve(scope="personal")

    def test_config_rejects_duplicate_fields_credentials_and_unsafe_target_paths(self):
        self.config.write_text('{"format":"one","format":"two"}')
        with self.assertRaisesRegex(routing.RoutingError, "invalid-private-routing-config"):
            self.resolve()
        self.save()
        self.document["context_origin"] = "https://SECRET_SENTINEL@github.com/example/context.git"
        self.save()
        with self.assertRaises(routing.RoutingError) as error:
            self.resolve()
        self.assertNotIn("SECRET_SENTINEL", str(error.exception))
        self.document["context_origin"] = "https://github.com/example/context.git"
        for target in ("../outside.md", "agents/../outside.md", ".okf/personal", "agents/index.md", "tasks/example.md"):
            self.document["contexts"] = [{"id": "safe", "paths": [str(self.work)], "target": target}]
            self.save()
            with self.subTest(target=target), self.assertRaises(routing.RoutingError):
                self.resolve()

    def test_config_and_selected_private_paths_require_safe_permissions(self):
        for target in (self.config, self.encryption, self.vault / "persona/index.md"):
            target.chmod(0o644)
            with self.subTest(target=target), self.assertRaises(routing.RoutingError):
                self.resolve()
            target.chmod(0o600)
        self.vault.chmod(0o755)
        with self.assertRaises(routing.RoutingError):
            self.resolve()

    def test_symlinks_and_git_contained_vaults_or_encryption_configs_fail(self):
        alias = self.base / "alias"
        alias.symlink_to(self.vault, target_is_directory=True)
        self.document["vault"] = str(alias)
        self.save()
        with self.assertRaises(routing.RoutingError):
            self.resolve()
        self.document["vault"] = str(self.store / "private-vault")
        self.save()
        with self.assertRaises(routing.RoutingError):
            self.resolve()
        self.document["vault"] = str(self.vault)
        self.document["encryption_config"] = str(self.store / "private-config.json")
        self.save()
        with self.assertRaises(routing.RoutingError):
            self.resolve()

    def test_unsafe_project_bundle_and_git_errors_fail_without_fallback(self):
        root = self.repository()
        (root / ".okf").symlink_to(self.vault, target_is_directory=True)
        with self.assertRaises(routing.RoutingError):
            self.resolve(root)
        failure = subprocess.CompletedProcess([], 128, "", "fatal: dubious ownership SECRET_SENTINEL")
        with patch.object(routing, "_git", return_value=failure), self.assertRaises(routing.RoutingError) as error:
            self.resolve(root)
        self.assertNotIn("SECRET_SENTINEL", str(error.exception))

    def test_default_config_uses_explicit_override_then_codex_home(self):
        from personal_context_mcp.plugin_runtime import requirement_document
        self.assertNotIn("memory-routing-v1", requirement_document()["required_capabilities"])
        self.assertNotIn("memory-routing-v1", requirement_document(canonical=True)["required_capabilities"])
        with patch.dict(os.environ, {"PERSONAL_CONTEXT_CONFIG": str(self.config)}):
            self.assertEqual(routing.default_config(), self.config)
        with patch.dict(os.environ, {"PERSONAL_CONTEXT_CONFIG": "", "CODEX_HOME": str(self.settings)}):
            self.assertEqual(routing.default_config(), self.settings / "personal-context.json")

    def test_relocated_plugin_routes_and_validates_repository_okf_without_site_packages(self):
        source = Path(__file__).resolve().parents[1]
        built = self.base / "built/personal-context"
        result = subprocess.run([sys.executable, "-I", str(source / "scripts/build_plugin.py"), "--output", str(built)], capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stderr)
        relocated = self.base / "relocated/personal-context"
        shutil.copytree(built, relocated)
        shutil.rmtree(built.parent)
        hostile = self.base / "hostile"
        hostile.mkdir()
        marker = self.base / "executed"
        poison = "from pathlib import Path\nPath(" + repr(str(marker)) + ").touch()\nraise RuntimeError('untrusted')\n"
        for name in ("json.py", "yaml.py", "sitecustomize.py"):
            (hostile / name).write_text(poison)
        environment = dict(os.environ, PYTHONPATH=str(hostile))
        result = subprocess.run([sys.executable, "-I", "-S", str(relocated / "scripts/cli.py"), "routing", "resolve",
            "--cwd", str(self.work), "--scope", "personal", "--config", str(self.config)], cwd=hostile, env=environment, capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(json.loads(result.stdout)["bundle_root"], str(self.vault))
        self.assertFalse(marker.exists())
        result = subprocess.run([sys.executable, "-I", "-S", str(relocated / "scripts/cli.py"), "routing", "resolve",
            "--cwd", str(self.work), "--config", str(self.config)], cwd=hostile, env=environment, capture_output=True, text=True)
        self.assertEqual(result.returncode, 2, result.stderr)
        self.assertEqual(json.loads(result.stdout)["route"], "setup_required")
        bundle = self.base / "synthetic-okf"
        bundle.mkdir()
        (bundle / "index.md").write_text('---\nokf_version: "0.2"\n---\n# Synthetic knowledge\n')
        validator = relocated / "skills/okf-memory/scripts/validate_bundle.py"
        result = subprocess.run([sys.executable, "-I", "-S", str(validator), str(bundle)], cwd=hostile, env=environment, capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stderr + result.stdout)
        self.assertFalse(marker.exists())


if __name__ == "__main__":
    unittest.main()
