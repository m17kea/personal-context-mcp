"""A separately built trusted plugin recovers data without store-owned code."""

import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

from personal_context_mcp import plugin_runtime, selective_export


class PluginRecoveryTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temporary = tempfile.TemporaryDirectory()
        cls.addClassCleanup(cls.temporary.cleanup)
        cls.root = Path(cls.temporary.name)
        cls.source = Path(__file__).resolve().parents[1]
        built = cls.root / "build/personal-context"
        cls.build(built)
        # The original artifact directory is removed: nothing can rely on it.
        cls.plugin = cls.root / "relocated/personal-context"
        shutil.copytree(built, cls.plugin)
        shutil.rmtree(built.parent)

    @classmethod
    def build(cls, destination):
        result = subprocess.run([sys.executable, "-I", str(cls.source / "scripts/build_plugin.py"), "--output", str(destination)], capture_output=True, text=True)
        if result.returncode:
            raise AssertionError(result.stderr)

    def setUp(self):
        self.temporary_case = tempfile.TemporaryDirectory(dir=self.root)
        self.addCleanup(self.temporary_case.cleanup)
        self.work = Path(self.temporary_case.name)
        self.marker = self.work / "untrusted-code-executed"
        self.hostile = self.work / "hostile"
        self.hostile.mkdir()
        poison = "from pathlib import Path\nPath(" + repr(str(self.marker)) + ").write_text('executed')\nraise RuntimeError('Untrusted code ran')\n"
        (self.hostile / "sitecustomize.py").write_text(poison)
        (self.hostile / "json.py").write_text(poison)
        (self.hostile / "personal_context_mcp").mkdir()
        (self.hostile / "personal_context_mcp/__init__.py").write_text(poison)
        self.environment = dict(os.environ, PYTHONPATH=str(self.hostile), PYTHONUSERBASE=str(self.hostile))

    def run_plugin(self, *args, plugin=None):
        result = subprocess.run([sys.executable, "-I", str((plugin or self.plugin) / "scripts/cli.py"), *map(str, args)], cwd=self.hostile, env=self.environment, capture_output=True, text=True)
        self.assertFalse(self.marker.exists(), "Context or environment code must never execute")
        return result

    def requirement(self, value=None):
        path = self.work / "plugin.json"
        path.write_text(json.dumps(value if value is not None else plugin_runtime.requirement_document()))
        path.chmod(0o644)  # Ordinary passive metadata is not a private credential.
        return path

    def test_relocated_artifact_checks_passive_contract_in_isolation(self):
        result = self.run_plugin("plugin", "status", "--requirement", self.requirement())
        self.assertEqual(result.returncode, 0, result.stderr)
        status = json.loads(result.stdout)
        self.assertTrue(status["compatible"])
        self.assertTrue(status["requirement_checked"])
        self.assertEqual(status["release_status"], "prototype")
        self.assertEqual(status["version"], json.loads((self.plugin / ".codex-plugin/plugin.json").read_text())["version"].split("+", 1)[0])
        self.assertEqual(status["supported_formats"], list(plugin_runtime.FORMATS))
        self.assertIn("repository-restore-v1", status["capabilities"])
        self.assertNotIn(str(self.source), result.stdout)
        self.assertFalse(list(self.plugin.rglob("__pycache__")))

    def test_default_plugin_has_no_automatic_legacy_hooks(self):
        self.assertFalse((self.plugin / "hooks").exists())
        manifest = json.loads((self.plugin / "runtime-manifest.json").read_bytes())
        self.assertFalse(any(path.startswith("hooks/") for path in manifest["files"]))

    def test_relocated_plugin_carries_exact_pinned_okf_specification_and_license(self):
        reference = self.plugin / "skills/okf-memory/references/okf"
        provenance = json.loads((reference / "upstream.json").read_bytes())
        self.assertEqual(provenance["version"], "0.2")
        self.assertEqual(provenance["license"], "Apache-2.0")
        self.assertRegex(provenance["revision"], r"^[a-f0-9]{40}$")
        self.assertEqual(set(provenance["files"]), {"specification.md", "LICENSE.md"})
        build = json.loads((self.plugin / "runtime-manifest.json").read_bytes())
        for name, entry in provenance["files"].items():
            content = (reference / name).read_bytes()
            self.assertEqual(len(content), entry["bytes"])
            self.assertEqual(hashlib.sha256(content).hexdigest(), entry["sha256"])
            self.assertEqual(build["files"][(reference / name).relative_to(self.plugin).as_posix()]["sha256"],
                             entry["sha256"])
        self.assertIn(b"Version 0.2", (reference / "specification.md").read_bytes())
        self.assertIn(b"Apache License", (reference / "LICENSE.md").read_bytes())

    def test_packaged_okf_validation_works_with_network_operations_disabled(self):
        bundle = self.work / "offline-bundle"
        bundle.mkdir()
        (bundle / "minimal.md").write_text("---\ntype: Reference\n---\nA minimal concept.\n")
        (bundle / "reviewed.md").write_text(
            "---\ntype: Decision\nstatus: stable\n"
            "generated: {by: 'process:synthetic', at: '2026-09-01T10:00:00Z'}\n"
            "verified: {by: 'human:synthetic-reviewer', at: '2026-09-02T10:00:00Z'}\n"
            "sources: [{id: evidence, resource: 'https://example.invalid/evidence'}]\n"
            "---\nA synthetic claim.[^evidence]\n\n[^evidence]: Synthetic source.\n"
            "[Future knowledge](/not-written.md) is allowed in a generic bundle.\n")
        (bundle / "several-checks.md").write_text(
            "---\ntype: Reference\nverified:\n"
            "- {by: 'process:synthetic-check', at: '2026-09-02T10:00:00Z'}\n"
            "- {by: 'human:synthetic-reviewer', at: '2026-09-03T10:00:00Z'}\n---\n"
            "Synthetic mapping/list compatibility.\n")
        validator = self.plugin / "skills/okf-memory/scripts/validate_bundle.py"
        wrapper = (
            "import runpy, socket, sys\n"
            "def disabled(*args, **kwargs):\n"
            "    raise AssertionError('Network access attempted during offline validation')\n"
            "socket.socket = socket.create_connection = socket.getaddrinfo = disabled\n"
            "sys.argv = [sys.argv[1], sys.argv[2]]\n"
            "runpy.run_path(sys.argv[0], run_name='__main__')\n")
        result = subprocess.run([sys.executable, "-I", "-S", "-c", wrapper, str(validator), str(bundle)],
                                cwd=self.hostile, env=self.environment, capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("not full conformance", result.stdout)
        self.assertIn("Checked 3 Markdown files; 0 errors; 0 warnings", result.stdout)
        self.assertFalse(self.marker.exists())

    def test_status_without_requirement_does_not_claim_store_compatible(self):
        result = self.run_plugin("plugin", "status")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIsNone(json.loads(result.stdout)["compatible"])

    def test_project_folder_contract_is_supported_but_only_explicitly_required(self):
        legacy = plugin_runtime.requirement_document()["required_capabilities"]
        canonical = plugin_runtime.requirement_document(canonical=True)["required_capabilities"]
        self.assertNotIn("canonical-okf-v1", legacy)
        self.assertNotIn("project-folders-v1", legacy)
        self.assertIn("canonical-okf-v1", canonical)
        self.assertNotIn("project-folders-v1", canonical)
        requirement = plugin_runtime.requirement_document(["canonical-okf-v1", "project-folders-v1"])
        result = self.run_plugin("plugin", "status", "--requirement", self.requirement(requirement))
        self.assertEqual(result.returncode, 0, result.stderr)
        status = json.loads(result.stdout)
        self.assertTrue(status["compatible"])
        self.assertEqual(status["version"], "0.2.5")
        self.assertIn("project-folders-v1", status["capabilities"])

    def test_distilled_profile_is_supported_without_implicitly_upgrading_requirements(self):
        for requirement in (plugin_runtime.requirement_document(), plugin_runtime.requirement_document(canonical=True)):
            self.assertNotIn("distilled-context-v1", requirement["required_capabilities"])
        required = plugin_runtime.requirement_document(["canonical-okf-v1", "distilled-context-v1"])
        result = self.run_plugin("plugin", "status", "--requirement", self.requirement(required))
        self.assertEqual(result.returncode, 0, result.stderr)
        status = json.loads(result.stdout)
        self.assertTrue(status["compatible"])
        self.assertIn("distilled-context-v1", status["capabilities"])

    def test_owned_decision_profile_checks_prerequisites_without_upgrading_legacy_defaults(self):
        for requirement in (plugin_runtime.requirement_document(), plugin_runtime.requirement_document(canonical=True)):
            self.assertNotIn("owned-decisions-v1", requirement["required_capabilities"])
        capabilities = ["canonical-okf-v1", "project-folders-v1", "distilled-context-v1", "owned-decisions-v1"]
        required = plugin_runtime.requirement_document(capabilities)
        result = self.run_plugin("plugin", "status", "--requirement", self.requirement(required))
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertTrue(json.loads(result.stdout)["compatible"])
        for missing in capabilities[:-1]:
            incomplete = [value for value in capabilities if value != missing]
            with self.subTest(missing=missing), self.assertRaises(plugin_runtime.PluginRequirementError):
                plugin_runtime.requirement_document(incomplete)
            result = self.run_plugin("plugin", "status", "--requirement", self.requirement(
                {**required, "required_capabilities": incomplete}))
            self.assertEqual(result.returncode, 2)
            self.assertIn("unsupported", result.stderr)

    def test_unknown_contract_and_capabilities_fail_without_echoing_payload(self):
        for update in ({"required_capabilities": ["selective-export-v1"]}, {"runtime_contract": 2}, {"runtime_contract": True}, {"required_capabilities": ["SYNTHETIC_SECRET"]}, {"plugin": "SYNTHETIC_SECRET"}, {"required_capabilities": ["selective-export-v2"] * 2}, {"unexpected": "SYNTHETIC_SECRET"}):
            with self.subTest(update=update):
                result = self.run_plugin("plugin", "status", "--requirement", self.requirement({**plugin_runtime.requirement_document(), **update}))
                self.assertEqual(result.returncode, 2)
                self.assertIn("unsupported", result.stderr)
                self.assertNotIn("SYNTHETIC_SECRET", result.stderr + result.stdout)

    def test_invalid_unbounded_duplicate_symlink_and_missing_requirements_rejected(self):
        path = self.requirement()
        for data in (b"{", b" " * 16385, b'{"format":1,"format":2}'):
            path.write_bytes(data)
            self.assertEqual(self.run_plugin("plugin", "status", "--requirement", path).returncode, 2)
        target = self.requirement()
        link = self.work / "linked.json"
        link.symlink_to(target)
        self.assertEqual(self.run_plugin("plugin", "status", "--requirement", link).returncode, 2)
        self.assertEqual(self.run_plugin("plugin", "status", "--requirement", self.work).returncode, 2)
        self.assertEqual(self.run_plugin("plugin", "status", "--requirement", self.work / "missing.json").returncode, 2)

    def test_standalone_export_verification_and_restore_ignore_store_code(self):
        source = self.work / "source.md"
        source.write_bytes(b'---\nokf_version: "0.2"\n---\n# Synthetic work context\n')
        store = self.work / "context"
        selective_export.export_files([{"source": str(source), "path": "index.md", "group": "context", "sensitivity": "ordinary"}], store)
        (store / "_system/recovery").mkdir(parents=True)
        (store / "_system/recovery/personal-context.py").write_text("raise RuntimeError('Never run store-owned code')\n")
        verified = self.run_plugin("context", "verify-export", "--export", store)
        self.assertEqual(verified.returncode, 0, verified.stderr)
        self.assertEqual(json.loads(verified.stdout)["files"], 1)
        destination = self.work / "restored"
        restored = self.run_plugin("context", "import-export", "--export", store, "--destination", destination)
        self.assertEqual(restored.returncode, 0, restored.stderr)
        self.assertEqual((destination / "index.md").read_bytes(), source.read_bytes())
        self.assertFalse((destination / "_system/recovery").exists())

    def test_missing_packaged_runtime_explains_prerequisite_without_fallback(self):
        broken = self.work / "personal-context"
        shutil.copytree(self.plugin, broken)
        shutil.rmtree(broken / "runtime")
        result = self.run_plugin("plugin", "status", plugin=broken)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("packaged plugin runtime is missing", result.stderr)
        self.assertNotIn("Traceback", result.stderr)

    def test_incomplete_packaged_runtime_explains_prerequisite(self):
        broken = self.work / "personal-context"
        shutil.copytree(self.plugin, broken)
        (broken / "runtime/personal_context_mcp/migration.py").unlink()
        result = self.run_plugin("plugin", "status", plugin=broken)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("packaged plugin runtime is incomplete", result.stderr)
        self.assertNotIn("Traceback", result.stderr)

    def test_launcher_requires_isolation(self):
        # Without -I, Python startup itself can run sitecustomize, so only test
        # this diagnostic with a clean environment. Documented invocation is -I.
        environment = {key: value for key, value in os.environ.items() if not key.startswith("PYTHON")}
        result = subprocess.run([sys.executable, str(self.plugin / "scripts/cli.py"), "plugin", "status"], cwd=self.work, env=environment, capture_output=True, text=True)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("python3 -I", result.stderr)

    def test_build_manifest_is_deterministic_relative_and_covers_license_and_runtime(self):
        second = self.work / "second/personal-context"
        self.build(second)
        original = (self.plugin / "runtime-manifest.json").read_bytes()
        self.assertEqual(original, (second / "runtime-manifest.json").read_bytes())
        manifest = json.loads(original)
        self.assertIn("LICENSE", manifest["files"])
        self.assertIn("runtime/personal_context_mcp/plugin_runtime.py", manifest["files"])
        self.assertIn("scripts/cli.py", manifest["files"])
        self.assertNotIn(str(self.source).encode(), original)
        for path, record in manifest["files"].items():
            data = (self.plugin / path).read_bytes()
            self.assertEqual(len(data), record["bytes"])
            self.assertEqual(hashlib.sha256(data).hexdigest(), record["sha256"])
        payload = (json.dumps(manifest["files"], sort_keys=True, separators=(",", ":")) + "\n").encode()
        self.assertEqual(hashlib.sha256(payload).hexdigest(), manifest["content_sha256"])


if __name__ == "__main__":
    unittest.main()
