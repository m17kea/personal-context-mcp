"""Synthetic host-project catalog seeding; no network or machine state."""

import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest
from unittest.mock import patch

from personal_context_mcp.memory_io import write_private
from personal_context_mcp.migration_catalog import stage_catalog
from personal_context_mcp.registry import register_repository


@unittest.skipUnless(shutil.which("git"), "Git is required")
class MigrationCatalogTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.stage = self.root / "catalog"

    def repo(self, name, origin=None):
        root = self.root / name
        root.mkdir(mode=0o700)
        self.git(root, "init", "--quiet", "--initial-branch=main")
        (root / "README.md").write_text("Synthetic source; not copied into catalog")
        self.git(root, "add", "README.md")
        self.git(root, "commit", "--quiet", "-m", "Synthetic fixture")
        self.git(root, "remote", "add", "origin", origin or f"https://example.invalid/owner/{name}.git")
        return root

    def git(self, root, *args):
        environment = {key: value for key, value in os.environ.items() if not key.startswith("GIT_")}
        environment.update(GIT_CONFIG_GLOBAL=os.devnull, GIT_CONFIG_NOSYSTEM="1")
        return subprocess.run(["git", "-c", "user.name=Synthetic Test", "-c", "user.email=synthetic@example.invalid", "-c", "core.hooksPath=" + os.devnull, *args], cwd=root, env=environment, check=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE).stdout.decode().strip()

    def plan(self, *, declared=(), roots=(), threads=()):
        index = self.root / "input/index.json"
        write_private(index, {"schema": "personal-context-host-continuity/v1", "projects": [], "project_roots": list(roots), "threads": list(threads)})
        return {"entries": [{"source": str(index), "path": "vault/continuity/codex-index.json", "sensitivity": "sensitive", "group": "conversations"}], "repository_sources": list(declared)}

    def catalog(self):
        return json.loads((self.stage / "registry/catalog.json").read_text())["repositories"]

    def test_persona_first_descendant_and_work_roots_are_portable(self):
        skills, work = self.repo("skills"), self.repo("work")
        (skills / "nested").mkdir()
        (work / "nested").mkdir()
        plan = self.plan(declared=[{"role": "skills", "path": str(skills)}], roots=[{"project_id": "work-host", "path": str(work)}], threads=[{"project_id": "skills-host", "cwd": str(skills / "nested")}, {"project_id": "work-host", "cwd": str(work / "nested")}])
        result = stage_catalog(plan, self.stage)
        self.assertEqual(result["counts"]["repositories"], 2)
        self.assertEqual({row["role"] for row in self.catalog()}, {"skills", "project"})
        self.assertFalse(any(".local" in entry["path"] or entry["path"].endswith(".lock") for entry in result["entries"]))
        for entry in result["entries"]:
            content = Path(entry["source"]).read_text()
            self.assertNotIn(str(self.root), content)
            self.assertNotIn("Synthetic source; not copied", content)
            self.assertEqual(entry["sensitivity"], "sensitive")
            self.assertTrue(entry["path"].startswith("vault/catalog/"))
        self.assertIn(str(skills), (self.stage / ".local/repository-bindings.json").read_text())

    def test_two_repositories_share_host_project_and_second_checkout_keeps_persona(self):
        one, two = self.repo("one"), self.repo("two")
        skills = self.repo("skills")
        copy = self.repo("skills-copy", "https://example.invalid/owner/skills.git")
        plan = self.plan(declared=[{"role": "skills", "path": str(skills)}], roots=[{"project_id": "one-project", "path": str(one)}, {"project_id": "one-project", "path": str(two)}, {"project_id": "not-work", "path": str(copy)}])
        stage_catalog(plan, self.stage)
        work = [row for row in self.catalog() if row["role"] == "project"]
        self.assertEqual(len(work), 2)
        self.assertEqual(work[0]["project_id"], work[1]["project_id"])
        self.assertEqual(len([row for row in self.catalog() if row["role"] == "skills"]), 1)

    def test_missing_non_git_symlink_and_credentialed_candidates_are_safe_gaps(self):
        unsafe = self.repo("unsafe", "https://SYNTHETIC_SECRET@example.invalid/owner/repo.git")
        directory = self.root / "not-git"
        directory.mkdir()
        alias = self.root / "alias"
        alias.symlink_to(unsafe, target_is_directory=True)
        plan = self.plan(roots=[{"path": str(path)} for path in (self.root / "missing", directory, alias, unsafe)])
        result = stage_catalog(plan, self.stage)
        self.assertEqual(self.catalog(), [])
        codes = {gap["code"] for gap in result["gaps"]}
        self.assertIn("repository-candidate-absent-or-unavailable", codes)
        self.assertIn("invalid-or-symlink-repository-candidate", codes)
        self.assertIn("repository-registration-unavailable", codes)
        self.assertNotIn("SYNTHETIC_SECRET", json.dumps(result))

    def test_unique_candidates_bounded_without_home_crawl(self):
        repos = [self.repo("one"), self.repo("two"), self.repo("three")]
        plan = self.plan(threads=[{"cwd": str(path)} for path in repos])
        with patch("personal_context_mcp.migration_catalog.MAX_CANDIDATES", 2):
            result = stage_catalog(plan, self.stage)
        self.assertEqual(result["counts"]["repositories"], 2)
        self.assertIn("repository-candidate-limit-exceeded", {gap["code"] for gap in result["gaps"]})

    def test_same_path_in_multiple_host_projects_retains_associations(self):
        repo = self.repo("shared")
        plan = self.plan(roots=[{"project_id": host, "path": str(repo)} for host in ("first", "second")])
        result = stage_catalog(plan, self.stage)
        self.assertEqual(result["counts"]["repositories"], 1)
        links = json.loads((self.stage / "registry/host-projects.json").read_text())
        self.assertEqual({row["host_project_id"] for row in links["projects"]}, {"first", "second"})

    def test_reference_role_survives_catalog_seed_and_host_discovery(self):
        repo = self.repo("external-source")
        plan = self.plan(declared=[{"role": "reference", "path": str(repo)}],
                         roots=[{"project_id": "host-entry", "path": str(repo)}])
        result = stage_catalog(plan, self.stage)
        record = self.catalog()[0]
        self.assertEqual(record["role"], "reference")
        self.assertEqual(record["kind"], "reference")
        self.assertIsNone(record["project_id"])
        self.assertEqual(result["counts"]["reference_repositories"], 1)
        self.assertEqual(result["counts"]["work_repositories"], 0)
        self.assertEqual(result["counts"]["persona_repositories"], 0)
        self.assertFalse((self.stage / ".okf/projects").exists())
        links = json.loads((self.stage / "registry/host-projects.json").read_text())
        self.assertEqual(links["projects"][0]["repositories"][0]["kind"], "reference")
        portable = next(e for e in result["entries"] if e["path"].startswith("vault/catalog/.okf/repositories/"))
        self.assertIn("type: Repository", Path(portable["source"]).read_text())
        reseeded = self.root / "reseeded"
        stage_catalog({"entries": []}, reseeded, vault=self.stage)
        self.assertEqual(json.loads((reseeded / "registry/catalog.json").read_text())["repositories"], [record])

    def test_missing_index_still_registers_persona_and_preserves_existing_destination(self):
        repo = self.repo("agent-settings")
        result = stage_catalog({"entries": [], "repository_sources": {"skills": str(repo)}}, self.stage)
        self.assertEqual(self.catalog()[0]["role"], "skills")
        self.assertIn("host-project-index-unavailable", {gap["code"] for gap in result["gaps"]})
        with self.assertRaises(FileExistsError):
            stage_catalog({"entries": []}, self.stage)

    def test_unsupported_declared_role_cannot_be_rediscovered_as_project(self):
        repo = self.repo("legacy-platform")
        plan = self.plan(declared=[{"role": "legacy-platform", "path": str(repo)}],
                         roots=[{"project_id": "host-settings", "path": str(repo)}])
        with self.assertRaisesRegex(ValueError, "Unsupported declared repository role"):
            stage_catalog(plan, self.stage)
        self.assertFalse(self.stage.exists())

    def test_persistent_catalog_keeps_unreferenced_repos_and_authored_notes(self):
        persistent = self.root / "persistent"
        extra, refreshed = self.repo("extra"), self.repo("refreshed")
        extra_result = register_repository(extra, persistent, role="skills")
        fresh_result = register_repository(refreshed, persistent)
        note = persistent / ".okf/projects" / (fresh_result["project_id"] + ".md")
        custom = note.read_bytes() + b"\nAuthored continuation notes survive checkpoints.\n"
        note.write_bytes(custom)
        # The current host's open work references only one repository. A new
        # commit proves seeding does not skip refreshing already-known records.
        (refreshed / "next.md").write_text("Synthetic later change")
        self.git(refreshed, "add", "next.md")
        self.git(refreshed, "commit", "--quiet", "-m", "Later synthetic commit")
        head = self.git(refreshed, "rev-parse", "HEAD")
        plan = self.plan(threads=[{"cwd": str(refreshed)}])
        result = stage_catalog(plan, self.stage, vault=persistent)
        self.assertEqual(result["counts"]["repositories"], 2)
        self.assertEqual(result["counts"]["persona_repositories"], 1)
        self.assertEqual(result["counts"]["work_repositories"], 1)
        catalog = {row["id"]: row for row in self.catalog()}
        self.assertIn(extra_result["repository_id"], catalog)
        self.assertEqual(catalog[fresh_result["repository_id"]]["commit"], head)
        self.assertEqual((self.stage / note.relative_to(persistent)).read_bytes(), custom)
        self.assertEqual(note.read_bytes(), custom)
        self.assertTrue((self.stage / ".local/repository-bindings.json").exists())
        self.assertFalse(any(".local" in e["path"] or e["path"].endswith(".lock") for e in result["entries"]))

    def test_persistent_catalog_rejects_symlinks_and_oversized_notes(self):
        persistent = self.root / "persistent"
        repo = self.repo("source")
        register_repository(repo, persistent)
        outside = self.root / "outside.md"
        outside.write_text("Synthetic outside data")
        link = persistent / ".okf/linked.md"
        link.symlink_to(outside)
        with self.assertRaises(ValueError):
            stage_catalog({"entries": []}, self.stage, vault=persistent)
        link.unlink()
        with patch("personal_context_mcp.migration_catalog.MAX_SEED_BYTES", 10):
            with self.assertRaises(ValueError):
                stage_catalog({"entries": []}, self.root / "other-stage", vault=persistent)
        self.assertEqual(outside.read_text(), "Synthetic outside data")

    def test_archive_alias_is_a_context_component_with_no_remote(self):
        archive = self.repo("archive")
        self.git(archive, "remote", "remove", "origin")
        result = stage_catalog({"entries": [], "repository_sources": [{"role": "archive", "path": str(archive)}]}, self.stage)
        self.assertEqual(result["counts"]["persona_repositories"], 1)
        self.assertEqual(self.catalog()[0]["role"], "context")
        self.assertIsNone(self.catalog()[0]["origin"])


if __name__ == "__main__":
    unittest.main()
