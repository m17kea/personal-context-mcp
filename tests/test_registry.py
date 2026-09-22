"""Portable metadata, persona routing, concurrent updates and explicit clones."""

from concurrent.futures import ThreadPoolExecutor
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest
from unittest.mock import patch

from personal_context_mcp import registry
from personal_context_mcp.memory_store import StoreError


@unittest.skipUnless(shutil.which("git"), "Git is required")
class RegistryTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.vault = self.root / "vault"
        self.source = self.repo("source")

    def git(self, directory, *args):
        env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
        env.update(GIT_CONFIG_GLOBAL=os.devnull, GIT_CONFIG_NOSYSTEM="1")
        return subprocess.run([shutil.which("git"), "-c", "user.name=Synthetic Test", "-c",
                               "user.email=synthetic@example.invalid", "-c",
                               "core.hooksPath=" + os.devnull, *args], cwd=directory,
                              env=env, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                              timeout=10, check=True).stdout.decode().strip()

    def repo(self, name, origin=None):
        path = self.root / name
        path.mkdir(mode=0o700)
        self.git(path, "init", "--quiet", "--initial-branch=main")
        (path / "README.md").write_text("Synthetic project metadata fixture\n")
        self.git(path, "add", "README.md")
        self.git(path, "commit", "--quiet", "-m", "Synthetic fixture")
        self.git(path, "remote", "add", "origin", origin or f"https://example.invalid/owner/{name}.git")
        return path

    def register(self, **changes):
        args = {"repository": self.source, "vault": self.vault}
        args.update(changes)
        return registry.register_repository(**args)

    def test_canonical_store_refuses_legacy_registration_before_any_files_change(self):
        from personal_context_mcp.plugin_runtime import requirement_document
        from personal_context_mcp.memory_io import write_private
        write_private(self.vault / ".metadata/plugin-requirements.json", requirement_document(canonical=True))
        before = {p.relative_to(self.vault).as_posix(): p.read_bytes() for p in self.vault.rglob("*") if p.is_file()}
        with patch.object(registry, "_source", side_effect=AssertionError("No repository inspection before prerequisite guard")):
            with self.assertRaisesRegex(StoreError, "reviewed section put/apply"):
                self.register()
        after = {p.relative_to(self.vault).as_posix(): p.read_bytes() for p in self.vault.rglob("*") if p.is_file()}
        self.assertEqual(before, after)
        self.assertFalse((self.vault / "registry").exists())
        self.assertFalse((self.vault / ".local").exists())

    def test_unknown_store_contract_cannot_fall_back_to_legacy_registration(self):
        from personal_context_mcp.plugin_runtime import requirement_document
        from personal_context_mcp.memory_io import write_private
        requirement = requirement_document()
        requirement["runtime_contract"] = 999
        write_private(self.vault / ".metadata/plugin-requirements.json", requirement)
        with self.assertRaises(ValueError):
            self.register()
        self.assertFalse((self.vault / "registry").exists())
        self.assertFalse((self.vault / ".local").exists())

    def test_project_and_persona_have_distinct_concepts_and_no_portable_home_paths(self):
        project = self.register()
        other = self.repo("skills")
        persona = self.register(repository=other, role="skills")
        rows = registry.list_repositories(self.vault)["repositories"]
        self.assertEqual({r["kind"] for r in rows}, {"persona", "project"})
        self.assertIsNone(persona["project_id"])
        self.assertTrue((self.vault / ".okf/projects" / (project["project_id"] + ".md")).exists())
        self.assertTrue((self.vault / ".okf/persona" / (persona["repository_id"] + ".md")).exists())
        portable = (self.vault / "registry/catalog.json").read_text()
        self.assertNotIn(str(self.root), portable)
        self.assertIn(str(self.source), (self.vault / ".local/repository-bindings.json").read_text())
        for path in (self.vault / "registry/catalog.json", self.vault / ".local/repository-bindings.json"):
            self.assertEqual(path.stat().st_mode & 0o777, 0o600)

    def test_old_or_partial_store_layout_cannot_gain_operational_catalog(self):
        from personal_context_mcp.memory_io import write_private
        from personal_context_mcp.plugin_runtime import requirement_document
        for path in ("_system/plugin.json", ".metadata/export/inventory.json"):
            with self.subTest(path=path):
                write_private(self.vault / path, requirement_document(canonical=True))
                with self.assertRaisesRegex(ValueError, "Context stores require"):
                    self.register()
                self.assertFalse((self.vault / "registry/catalog.json").exists())
                shutil.rmtree(self.vault)

    def test_reference_repository_has_no_project_or_persona_setup(self):
        first = self.register(role="reference")
        self.assertEqual(first["kind"], "reference")
        self.assertIsNone(first["project_id"])
        self.assertFalse((self.vault / ".okf/projects").exists())
        self.assertFalse((self.vault / ".okf/persona").exists())
        note = self.vault / ".okf/repositories" / (first["repository_id"] + ".md")
        self.assertIn("type: Repository", note.read_text())
        second = self.register()
        self.assertEqual(second["role"], "reference")
        self.assertEqual(second["repository_id"], first["repository_id"])
        self.assertFalse(second["updated"])
        clone = registry.prepare_clone(self.vault, first["repository_id"], self.root / "destination")
        self.assertEqual(clone["role"], "reference")
        self.assertEqual(clone["kind"], "reference")
        with self.assertRaises(StoreError):
            self.register(project_id="not-implied")

    def test_remote_identity_survives_move_and_ssh_https_spelling(self):
        self.git(self.source, "remote", "set-url", "origin", "https://github.com/Owner/Context.git")
        first = self.register(role="context")
        moved = self.root / "moved"
        self.source.rename(moved)
        self.git(moved, "remote", "set-url", "origin", "git@github.com:owner/context.git")
        second = self.register(repository=moved)
        self.assertEqual(first["repository_id"], second["repository_id"])
        self.assertEqual(second["role"], "context")
        self.assertFalse(second["created"])
        self.assertEqual(len(registry.list_repositories(self.vault)["repositories"]), 1)

    def test_local_only_id_is_stable_and_later_origin_does_not_split_identity(self):
        self.git(self.source, "remote", "remove", "origin")
        first = self.register()
        second = self.register()
        self.assertEqual(first["repository_id"], second["repository_id"])
        self.assertFalse(second["updated"])
        self.git(self.source, "remote", "add", "origin", "https://example.invalid/owner/new.git")
        third = self.register()
        self.assertEqual(first["repository_id"], third["repository_id"])
        moved = self.root / "moved-local-then-remote"
        self.source.rename(moved)
        fourth = self.register(repository=moved)
        self.assertEqual(first["repository_id"], fourth["repository_id"])
        self.assertEqual(len(registry.list_repositories(self.vault)["repositories"]), 1)

    def test_descendant_cwd_preserves_known_persona(self):
        first = self.register(role="skills")
        child = self.source / "nested"
        child.mkdir()
        second = self.register(repository=child)
        self.assertEqual(first["repository_id"], second["repository_id"])
        self.assertEqual(second["kind"], "persona")
        self.assertFalse((self.vault / ".okf/projects").exists())

    def test_unsupported_role_is_not_reclassified_or_written(self):
        with self.assertRaisesRegex(StoreError, "Unknown repository role"):
            self.register(role="legacy-platform")
        self.assertFalse((self.vault / "registry/catalog.json").exists())
        self.assertFalse((self.vault / ".okf/projects").exists())

    def test_registration_preserves_user_markdown_and_existing_projects(self):
        first = self.register()
        path = self.vault / ".okf/projects" / (first["project_id"] + ".md")
        path.write_text(path.read_text() + "\nSynthetic user-owned notes\n")
        before = path.read_bytes()
        self.register()
        self.register(repository=self.repo("another"))
        self.assertEqual(path.read_bytes(), before)
        self.assertEqual(len(registry.list_repositories(self.vault)["repositories"]), 2)

    def test_multiple_repositories_can_share_one_project(self):
        self.register(project_id="shared-project")
        self.register(repository=self.repo("second"), project_id="shared-project")
        self.assertEqual(len(list((self.vault / ".okf/projects").glob("*.md"))), 1)
        self.assertEqual({r["project_id"] for r in registry.list_repositories(self.vault)["repositories"]},
                         {"shared-project"})

    def test_concurrent_registration_does_not_drop_entries(self):
        sources = [self.source, self.repo("two"), self.repo("three"), self.repo("four")]
        with ThreadPoolExecutor(max_workers=4) as pool:
            results = list(pool.map(lambda source: registry.register_repository(source, self.vault), sources))
        self.assertEqual(len(results), 4)
        self.assertEqual(len(registry.list_repositories(self.vault)["repositories"]), 4)

    def test_credentials_or_changed_origin_and_role_conflicts_are_rejected(self):
        self.git(self.source, "remote", "set-url", "origin",
                 "https://synthetic-secret@example.invalid/owner/context.git")
        with self.assertRaises(StoreError):
            self.register()
        self.assertFalse(self.vault.exists())
        self.git(self.source, "remote", "set-url", "origin", "https://example.invalid/owner/context.git")
        self.register(role="context")
        with self.assertRaises(StoreError):
            self.register(role="skills")
        with self.assertRaises(StoreError):
            self.register(project_id="incorrect-project")
        self.git(self.source, "remote", "set-url", "origin", "https://example.invalid/owner/changed.git")
        with self.assertRaises(StoreError):
            self.register()

    def test_catalog_schema_and_vault_boundary_are_enforced(self):
        with self.assertRaises(StoreError):
            self.register(vault=self.source / "vault")
        self.register()
        path = self.vault / "registry/catalog.json"
        data = json.loads(path.read_text())
        data["repositories"][0]["unexpected"] = "disallowed"
        path.write_text(json.dumps(data))
        with self.assertRaises(StoreError):
            registry.list_repositories(self.vault)

    def test_clone_plan_is_read_only_and_refuses_existing_destination(self):
        registered = self.register()
        target = self.root / "new-machine-checkout"
        result = registry.prepare_clone(self.vault, registered["repository_id"], target)
        self.assertFalse(result["executed"] or result["network_used"])
        self.assertFalse(target.exists())
        target.mkdir()
        with self.assertRaises(StoreError):
            registry.prepare_clone(self.vault, registered["repository_id"], target)

    def test_explicit_clone_restores_recorded_commit_with_local_transport_fixture(self):
        registered = self.register()
        target = self.root / "restored"
        expected = self.git(self.source, "rev-parse", "HEAD")
        real_git = registry._git
        calls = []

        def local_transport(directory, *arguments, **options):
            calls.append((arguments, dict(options)))
            if arguments[0] == "clone":
                args = list(arguments)
                args[args.index("--") + 1] = str(self.source)
                options["allow_network"] = False
                options.pop("auth_helper", None)
                return real_git(directory, *args, **options)
            return real_git(directory, *arguments, **options)

        with patch.object(registry, "_git", side_effect=local_transport):
            result = registry.clone_repository(self.vault, registered["repository_id"], target,
                                               auth_helper="github")
        self.assertTrue(result["cloned"])
        self.assertFalse(result["activated"])
        self.assertEqual(self.git(target, "rev-parse", "HEAD"), expected)
        self.assertEqual((target / "README.md").read_text(), "Synthetic project metadata fixture\n")
        self.assertEqual(sum(bool(options.get("allow_network")) for _, options in calls), 1)
        self.assertEqual([options["auth_helper"] for args, options in calls if args[0] == "clone"],
                         ["github"])
        self.assertTrue(all(not options.get("allow_network") for args, options in calls if args[0] != "clone"))
        self.assertEqual(self.git(target, "remote", "get-url", "origin"), "https://example.invalid/owner/source.git")
        with self.assertRaises(StoreError):
            registry.clone_repository(self.vault, registered["repository_id"], target)

    def test_failed_clone_does_not_publish_partial_destination(self):
        registered = self.register()
        target = self.root / "failed"
        with patch.object(registry, "_git", side_effect=StoreError("Synthetic transport failure")):
            with self.assertRaises(StoreError):
                registry.clone_repository(self.vault, registered["repository_id"], target)
        self.assertFalse(target.exists())

    def test_authentication_helper_is_a_fixed_allowlist(self):
        registered = self.register()
        with self.assertRaises(StoreError):
            registry.clone_repository(self.vault, registered["repository_id"], self.root / "new",
                                      auth_helper="!synthetic-arbitrary-command")


if __name__ == "__main__":
    unittest.main()
