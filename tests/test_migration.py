"""Synthetic integration tests for portable planning and standalone recovery."""

from contextlib import contextmanager
import io
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

from personal_context_mcp import migration
from personal_context_mcp.memory_io import read_json, write_private
from personal_context_mcp.memory_store import AgeCipher
from personal_context_mcp.migration_bundle import verify_bundle, restore_bundle
from personal_context_mcp.migration_repos import restore_repositories


class FakeCipher:
    """Reversible test framing only; not production cryptography."""

    recipient = "age1" + "q" * 58

    def encrypt(self, data):
        return b"SYNTHETIC:" + data[::-1]

    def decrypt(self, data):
        if not data.startswith(b"SYNTHETIC:"):
            raise ValueError("Invalid synthetic ciphertext")
        return data[10:][::-1]


@unittest.skipUnless(shutil.which("git"), "Git executable is required")
class MigrationIntegrationTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.base = Path(self.temporary.name)
        self.home = self.base / "source-home"
        self.codex = self.home / ".codex"
        self.codex.mkdir(parents=True, mode=0o700)
        self.plan = self.base / "private" / "plan.json"
        self.private_repository = self.base / "private-context"
        self.initialize(self.private_repository)
        self.snapshot = self.private_repository / "snapshots" / "synthetic"
        self.restored = self.base / "rehearsal" / "context"
        self.public_root = Path(__file__).resolve().parents[1]
        self.cipher = FakeCipher()
        self.file("skills/demo/SKILL.md", "# Synthetic personal skill\n")
        self.file("AGENTS.md", "# Synthetic personal instructions\n")
        self.file("config.toml", 'model = "synthetic-model"\napi_key = "SYNTHETIC_CONFIG_SECRET"\n')
        self.file("auth.json", '{"token":"SYNTHETIC_AUTH_SECRET"}')
        records = [
            {"type": "session_meta", "payload": {"id": "synthetic-thread", "cwd": "/old/work"}},
            {"type": "response_item", "payload": {"type": "message", "role": "user", "content": [{"type": "input_text", "text": "SYNTHETIC_VISIBLE_USER"}]}},
            {"type": "response_item", "payload": {"type": "message", "role": "assistant", "channel": "final", "content": [{"type": "output_text", "text": "SYNTHETIC_VISIBLE_ANSWER"}]}},
            {"type": "response_item", "payload": {"type": "message", "role": "assistant", "channel": "analysis", "content": [{"type": "output_text", "text": "SYNTHETIC_HIDDEN_REASONING"}]}},
        ]
        self.file("sessions/synthetic.jsonl", "".join(json.dumps(record) + "\n" for record in records))

    def file(self, relative, content):
        path = self.codex / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content)
        return path

    @staticmethod
    def initialize(path):
        path.mkdir(parents=True, mode=0o700)
        subprocess.run(["git", "init", "--quiet", "--initial-branch=main", str(path)], check=True,
                       stdout=subprocess.PIPE, stderr=subprocess.PIPE)

    @staticmethod
    def commit(path, filename, content):
        (path / filename).write_text(content)
        subprocess.run(["git", "-C", str(path), "add", "--", filename], check=True,
                       stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        subprocess.run(["git", "-C", str(path), "-c", "user.name=Synthetic", "-c",
                        "user.email=synthetic@example.invalid", "commit", "--quiet", "-m", "Synthetic fixture"],
                       check=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        return subprocess.run(["git", "-C", str(path), "rev-parse", "HEAD"], check=True,
                              stdout=subprocess.PIPE, stderr=subprocess.PIPE).stdout.decode().strip()

    def write_plan(self, **kwargs):
        return migration.write_plan(home=self.home, output=self.plan, **kwargs)

    def snapshot_plan(self):
        return migration.create_snapshot(self.plan, self.snapshot, self.cipher, self.public_root)

    def restored_text(self):
        return "\n".join(path.read_text() for path in self.restored.rglob("*")
                         if path.is_file() and path.suffix in {".md", ".json"})

    def build_plugin(self):
        build = self.base / "built-plugin"
        subprocess.run([sys.executable, str(self.public_root / "scripts/build_plugin.py"),
                        "--output", str(build)], check=True,
                       stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        # Relocate the built package before use so tests cannot rely on the
        # source/build location or an import path inherited from this test run.
        self.plugin = self.base / "relocated-plugin"
        build.rename(self.plugin)
        return self.plugin

    def context_files(self):
        return {str(path.relative_to(self.private_repository)): path.read_bytes()
                for path in self.private_repository.rglob("*") if path.is_file()}

    def launch(self, *arguments, check=True):
        unrelated = self.base / "unrelated-working-directory"
        unrelated.mkdir(exist_ok=True)
        env = {key: value for key, value in os.environ.items() if key not in {"PYTHONPATH", "PYTHONHOME"}}
        return subprocess.run([sys.executable, "-I", str(self.plugin / "scripts/cli.py"),
                               *arguments], cwd=unrelated, env=env, check=check,
                              stdout=subprocess.PIPE, stderr=subprocess.PIPE)

    def test_rollout_parser_buffers_authorized_source_reads(self):
        from personal_context_mcp import migration_discovery as discovery
        transcript = self.file("sessions/large-synthetic.jsonl", "\n".join([
            json.dumps({"type": "session_meta", "payload": {"id": "synthetic-buffer-test"}}),
            json.dumps({"type": "response_item", "payload": {"type": "message", "role": "user",
                        "content": [{"type": "input_text", "text": "x" * 32768}]}}),
        ]) + "\n")
        original = discovery.open_regular
        reads = []

        class CountingRaw(io.RawIOBase):
            def __init__(self, stream):
                self.stream = stream

            def readable(self):
                return True

            def fileno(self):
                return self.stream.fileno()

            def readinto(self, buffer):
                reads.append(len(buffer))
                return self.stream.readinto(buffer)

        @contextmanager
        def counted(path):
            with original(path) as stream:
                with CountingRaw(stream) as raw:
                    yield raw

        with patch.object(discovery, "open_regular", side_effect=counted):
            result = discovery._rollout({"source": str(transcript), "archived": False}, {"gaps": []})
        self.assertEqual(result["messages"][0]["text"], "x" * 32768)
        # Raw FileIO.readline previously made ~33k byte-sized reads. Check the
        # operation count, not timing, so this stays reliable on slow CI hosts.
        self.assertLess(len(reads), 16)
        self.assertGreaterEqual(max(reads), 8192)

    def test_plan_snapshot_verify_restore_keeps_visible_history_and_reports_limits(self):
        report = self.write_plan()
        self.assertGreater(report["entries"], 0)
        for secret in ("SYNTHETIC_VISIBLE_USER", "SYNTHETIC_AUTH_SECRET", "SYNTHETIC_CONFIG_SECRET"):
            self.assertNotIn(secret, self.plan.read_text())
            self.assertNotIn(secret, json.dumps(report))
        self.assertEqual(self.plan.stat().st_mode & 0o777, 0o600)
        before = (self.codex / "AGENTS.md").read_bytes()
        snapshot_report = self.snapshot_plan()
        self.assertFalse(snapshot_report["complete_machine_clone"])
        self.assertTrue(snapshot_report["authenticated"])
        self.assertGreater(snapshot_report["files"], 2)
        self.assertTrue(verify_bundle(self.snapshot, self.cipher)["authenticated"])
        restore_bundle(self.snapshot, self.restored, self.cipher, public_root=self.public_root)
        text = self.restored_text()
        self.assertIn("SYNTHETIC_VISIBLE_USER", text)
        self.assertIn("SYNTHETIC_VISIBLE_ANSWER", text)
        self.assertIn("synthetic-model", text)
        for secret in ("SYNTHETIC_HIDDEN_REASONING", "SYNTHETIC_AUTH_SECRET", "SYNTHETIC_CONFIG_SECRET"):
            self.assertNotIn(secret, text)
            self.assertNotIn(secret, json.dumps(snapshot_report))
        self.assertEqual((self.restored / "home/.codex/AGENTS.md").read_bytes(), before)
        self.assertEqual((self.codex / "AGENTS.md").read_bytes(), before)
        self.assertTrue((self.restored / "home/.codex/skills/demo/SKILL.md").is_file())
        self.assertFalse((self.restored / "home/.codex/auth.json").exists())
        coverage = json.loads((self.restored / "recovery/coverage.json").read_text())
        self.assertFalse(coverage["complete_machine_clone"])
        self.assertIn("cloud-chatgpt-history-not-exported", {gap["code"] for gap in coverage["gaps"]})
        self.assertTrue((self.restored / "vault/persona/profile.md").exists())
        self.assertFalse(any(path.suffix == ".sqlite" for path in self.restored.rglob("*")))

    def test_explicitly_ordinary_context_is_readable_in_transport_and_preserved(self):
        context = self.home / "context"
        context.mkdir()
        ordinary = context / "ordinary.md"
        ordinary.write_text("SYNTHETIC_ORDINARY_CONTEXT")
        self.write_plan(context_roots=[context])
        envelope = read_json(self.plan, private=True)
        for entry in envelope["plan"]["entries"]:
            if entry["source"] == str(ordinary):
                entry["sensitivity"] = "ordinary"
        write_private(self.plan, envelope, replace=True)
        result = self.snapshot_plan()
        self.assertGreaterEqual(result["ordinary_files"], 2)
        self.assertTrue(any(b"SYNTHETIC_ORDINARY_CONTEXT" in path.read_bytes()
                            for path in (self.snapshot / "objects").iterdir()))
        restore_bundle(self.snapshot, self.restored, self.cipher)
        self.assertEqual((self.restored / "vault/context/0/ordinary.md").read_text(), ordinary.read_text())

    def test_repository_roles_survive_plan_snapshot_and_offline_recovery(self):
        skills = self.base / "canonical-skills"
        self.initialize(skills)
        commit = self.commit(skills, "README.md", "# Synthetic canonical skill source\n")
        self.write_plan(repository_sources={"skills": str(skills)})
        result = self.snapshot_plan()
        self.assertFalse(result["complete_machine_clone"])
        restore_bundle(self.snapshot, self.restored, self.cipher)
        self.assertFalse((self.restored / "home/.codex/skills/demo/SKILL.md").exists())
        catalog = json.loads((self.restored / "repositories/index.json").read_text())
        self.assertEqual(catalog["repositories"][0]["role"], "skills")
        self.assertEqual(catalog["repositories"][0]["commit"], commit)
        target = self.base / "rehearsal" / "repositories"
        restored = restore_repositories(self.restored, target)
        self.assertFalse(restored["activated"])
        self.assertFalse(restored["network_used"])
        self.assertEqual((target / "skills/README.md").read_text(), "# Synthetic canonical skill source\n")

    def test_new_plan_rejects_implementation_capture_without_creating_inventory(self):
        with self.assertRaises(ValueError):
            self.write_plan(repository_sources={"implementation": str(self.public_root)})
        self.assertFalse(self.plan.exists())

    def test_plan_and_snapshot_do_not_overwrite_existing_outputs(self):
        self.write_plan()
        before = self.plan.read_bytes()
        with self.assertRaises((ValueError, OSError)):
            self.write_plan()
        self.assertEqual(self.plan.read_bytes(), before)
        self.snapshot_plan()
        before = (self.snapshot / "manifest.json").read_bytes()
        with self.assertRaises((ValueError, OSError)):
            self.snapshot_plan()
        self.assertEqual((self.snapshot / "manifest.json").read_bytes(), before)

    def test_retired_bootstrap_preserves_existing_context_and_authored_instructions(self):
        instructions = self.private_repository / "AGENTS.md"
        instructions.write_text("# Synthetic user instructions\nPreserve this file.\n")
        (self.private_repository / "index.md").write_text("# Synthetic authored context\n")
        before = self.context_files()
        with self.assertRaisesRegex(migration.BootstrapRetiredError, "plugin separately"):
            migration.install_bootstrap(self.private_repository, self.public_root)
        self.assertEqual(self.context_files(), before)
        self.assertFalse((self.private_repository / "_system").exists())

    def test_retired_bootstrap_does_not_create_missing_repository_or_pointer(self):
        target = self.base / "absent-context"
        with self.assertRaisesRegex(migration.BootstrapRetiredError, "No files were changed"):
            migration.install_bootstrap(target, self.public_root)
        self.assertFalse(target.exists())
        with self.assertRaises(migration.BootstrapRetiredError):
            migration.install_bootstrap(self.private_repository, self.private_repository)
        self.assertFalse((self.private_repository / "AGENTS.md").exists())
        self.assertFalse((self.private_repository / "_system").exists())

    def test_retired_bootstrap_cli_fails_with_plugin_guidance_without_writes(self):
        self.build_plugin()
        before = self.context_files()
        result = self.launch("migration", "bootstrap", "--repository", str(self.private_repository),
                             "--public-root", str(self.public_root), check=False)
        self.assertEqual(result.returncode, 2)
        self.assertEqual(result.stdout, b"")
        self.assertIn(b"bootstrap is retired", result.stderr)
        self.assertIn(b"separately built Personal Context plugin", result.stderr)
        self.assertNotIn(b"Traceback", result.stderr)
        self.assertEqual(self.context_files(), before)
        self.assertFalse((self.private_repository / "_system").exists())

    def test_scaffold_cli_rejects_copied_runtime_with_review_guidance_before_writes(self):
        self.build_plugin()
        legacy = self.private_repository / "recovery"
        legacy.mkdir()
        (legacy / "personal-context.py").write_text('print("synthetic old runtime")\n')
        before = self.context_files()
        result = self.launch("context", "scaffold", "--repository", str(self.private_repository),
                             "--public-root", str(self.public_root), "--migrate-support", check=False)
        self.assertEqual(result.returncode, 2)
        self.assertEqual(result.stdout, b"")
        self.assertIn(b"reviewed retirement", result.stderr)
        self.assertNotIn(b"Traceback", result.stderr)
        self.assertEqual(self.context_files(), before)
        self.assertFalse((self.private_repository / "_system").exists())

    def test_relocated_plugin_plans_without_copied_context_runtime(self):
        self.build_plugin()
        before = self.context_files()
        help_result = self.launch("migration", "--help")
        self.assertIn(b"restore-repositories", help_result.stdout)
        relocated_plan = self.base / "standalone-private" / "plan.json"
        result = self.launch("migration", "plan", "--home", str(self.home),
                             "--output", str(relocated_plan))
        self.assertGreater(json.loads(result.stdout)["entries"], 0)
        self.assertTrue(relocated_plan.exists())
        self.assertNotIn(b"SYNTHETIC_VISIBLE_USER", result.stdout)
        self.assertEqual(result.stderr, b"")
        self.assertEqual(self.context_files(), before)
        self.assertFalse((self.private_repository / "_system").exists())

    def test_built_plugin_cli_and_hook_run_outside_checkout_without_message_capture(self):
        plugin = self.base / "standalone-plugin"
        subprocess.run([sys.executable, str(self.public_root / "scripts/build_plugin.py"),
                        "--output", str(plugin)], check=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        unrelated = self.base / "plugin-cwd"
        unrelated.mkdir()
        env = {key: value for key, value in os.environ.items() if key not in {"PYTHONPATH", "PYTHONHOME", "PERSONAL_CONTEXT_VAULT"}}
        cli = subprocess.run([sys.executable, "-I", str(plugin / "scripts/cli.py"), "catalog", "--help"],
                             cwd=unrelated, env=env, check=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        self.assertIn(b"register", cli.stdout)
        vault = self.base / "local-vault"
        env["PERSONAL_CONTEXT_VAULT"] = str(vault)
        payload = json.dumps({"hook_event_name": "SessionStart", "cwd": str(self.private_repository),
                              "prompt": "SYNTHETIC_MESSAGE_NOT_FOR_REGISTRY"}).encode()
        hook = subprocess.run([sys.executable, "-I", str(plugin / "scripts/track_project.py")],
                              cwd=unrelated, env=env, input=payload, check=True,
                              stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        self.assertEqual(hook.stdout, b"")
        self.assertEqual(hook.stderr, b"")
        catalog = json.loads((vault / "registry/catalog.json").read_text())
        self.assertEqual(len(catalog["repositories"]), 1)
        for path in vault.rglob("*"):
            if path.is_file():
                self.assertNotIn(b"SYNTHETIC_MESSAGE_NOT_FOR_REGISTRY", path.read_bytes())
        malformed = subprocess.run([sys.executable, "-I", str(plugin / "scripts/track_project.py")],
                                   cwd=unrelated, env=env, input=b"{synthetic malformed", check=True,
                                   stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        self.assertEqual(malformed.stdout, b"")
        self.assertNotIn(b"Traceback", malformed.stderr)
        self.assertNotIn(b"synthetic malformed", malformed.stderr)

    @unittest.skipUnless(os.environ.get("PERSONAL_CONTEXT_AGE_TEST_BINARY"), "set PERSONAL_CONTEXT_AGE_TEST_BINARY for standalone real-age recovery")
    def test_relocated_plugin_verifies_and_restores_legacy_snapshot_with_recovered_key(self):
        binary = Path(os.environ["PERSONAL_CONTEXT_AGE_TEST_BINARY"])
        keygen = binary.with_name("age-keygen")
        keys = self.base / "keys"
        keys.mkdir(mode=0o700)
        identity = keys / "synthetic.agekey"
        subprocess.run([str(keygen), "-o", str(identity)], check=True,
                       stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        identity.chmod(0o600)
        recipient = subprocess.run([str(keygen), "-y", str(identity)], check=True,
                                   stdout=subprocess.PIPE, stderr=subprocess.PIPE).stdout.decode().strip()
        self.cipher = AgeCipher(binary=binary, recipient=recipient, identity=identity)
        source_repository = self.base / "source-skills"
        self.initialize(source_repository)
        source_commit = self.commit(source_repository, "README.md", "# Synthetic portable skills source\n")
        self.write_plan(repository_sources={"skills": str(source_repository)})
        self.snapshot_plan()
        self.build_plugin()
        arguments = ["--bundle", str(self.snapshot), "--identity", str(identity), "--age-binary", str(binary)]
        before = self.context_files()
        verified = self.launch("migration", "verify", *arguments)
        self.assertTrue(json.loads(verified.stdout)["authenticated"])
        restored = self.launch("migration", "restore", *arguments, "--destination", str(self.restored))
        self.assertTrue(json.loads(restored.stdout)["authenticated"])
        self.assertEqual(self.context_files(), before)
        self.assertFalse((self.private_repository / "_system/recovery").exists())
        self.assertIn("SYNTHETIC_VISIBLE_USER", self.restored_text())
        self.assertNotIn(b"SYNTHETIC_VISIBLE_USER", restored.stdout)
        recovered_repositories = self.base / "offline-repositories"
        repositories = self.launch("migration", "restore-repositories", "--recovery-root", str(self.restored),
                                   "--destination", str(recovered_repositories))
        repository_result = json.loads(repositories.stdout)
        self.assertFalse(repository_result["network_used"])
        self.assertFalse(repository_result["activated"])
        recovered_commit = subprocess.run(["git", "-C", str(recovered_repositories / "skills"),
                                            "rev-parse", "HEAD"], check=True, stdout=subprocess.PIPE,
                                           stderr=subprocess.PIPE).stdout.decode().strip()
        self.assertEqual(recovered_commit, source_commit)
        self.assertEqual(self.context_files(), before)
        repeated = self.launch("migration", "restore", *arguments, "--destination", str(self.restored), check=False)
        self.assertEqual(repeated.returncode, 2)
        self.assertNotIn(b"Traceback", repeated.stderr)
        self.assertIn("SYNTHETIC_VISIBLE_USER", self.restored_text())


if __name__ == "__main__":
    unittest.main()
