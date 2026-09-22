"""Synthetic legacy snapshots become readable OKF with selective protection."""

import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

from personal_context_mcp import migration_bundle, readable_export, selective_export


class FakeCipher:
    """Reversible test framing only; not encryption or authentication."""

    recipient = "age1" + "q" * 58

    def encrypt(self, data):
        return b"SYNTHETIC:" + data[::-1]

    def decrypt(self, data):
        if not data.startswith(b"SYNTHETIC:"):
            raise ValueError("invalid synthetic payload")
        return data[10:][::-1]


class ReadableExportTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.base = Path(self.temp.name)
        self.inputs = self.base / "inputs"
        self.inputs.mkdir(mode=0o700)
        self.snapshot = self.base / "legacy"
        self.restored = self.base / "restored-legacy"
        self.prepared = self.base / "prepared"
        self.destination = self.base / "export"
        self.recovered = self.base / "recovered-export"
        self.public_root = Path(__file__).resolve().parents[1]
        self.cipher = FakeCipher()
        self.payloads = {
            "vault/conversations/ordinary-session/rollout.md": b"# Synthetic build conversation\nImplement a fast search interface.\n",
            "vault/conversations/ordinary-session/evidence.json": b'{"summary":"Implement a fast search interface."}\n',
            "vault/conversations/private-session/rollout.md": b"[PRIVATE]\nSynthetic confidential discussion.\n",
            "vault/conversations/private-session/evidence.json": b'{"summary":"An ordinary-looking related representation."}\n',
            "vault/conversations/credential-session/rollout.md": b"# Session containing a credential in related evidence\n",
            "vault/conversations/credential-session/evidence.json": b'{"api_key":"synthetic-credential-123456789"}\n',
            "vault/continuity/codex-index.json": b'{"sessions":["ordinary-session","private-session"]}\n',
            "vault/projects/example.md": b"# Synthetic work\nContinue the search project.\n",
            "vault/context/0/index.md": b'---\nokf_version: "0.2"\n---\n# Imported memory\n',
            "vault/context/0/ordinary/index.md": b'---\nokf_version: "0.2"\n---\n# Preferences\n',
            "vault/context/0/ordinary/theme.md": b'---\ntype: Preference\ncustom_field: preserved\n---\nI prefer dark mode.\n',
            "vault/context/0/private/note.md": b"[PRIVATE]\nSynthetic private preference.\n",
            "vault/persona/agent-setup.md": b"# Agent setup\nUse concise explanations.\n",
            "vault/catalog/.okf/index.md": b"# Catalog\n[Example](projects/example.md)\n",
            "vault/catalog/.okf/projects/example.md": b"---\ntype: Project\n---\n# Work\n[Data](../../registry/catalog.json)\n",
            "vault/catalog/registry/catalog.json": b'{"repositories":[]}\n',
            "repositories/skills.bundle": b"\x00\xffSYNTHETIC BINARY",
        }
        entries = []
        for index, (logical, data) in enumerate(self.payloads.items()):
            source = self.inputs / str(index)
            source.write_bytes(data)
            source.chmod(0o600)
            entries.append({"source": source, "path": logical, "sensitivity": "sensitive", "group": "synthetic"})
        migration_bundle.create_bundle(entries, self.snapshot, self.cipher)
        migration_bundle.restore_bundle(self.snapshot, self.restored, self.cipher)

    @property
    def plan_path(self):
        return self.prepared / "plan.json"

    def prepare(self):
        return readable_export.prepare_export(self.restored, self.prepared)

    def plan(self):
        return json.loads(self.plan_path.read_text())

    def save_plan(self, plan):
        self.plan_path.write_text(json.dumps(plan))

    def export(self):
        return readable_export.export_plan(self.plan_path, self.destination, self.cipher, self.public_root)

    def test_legacy_snapshot_prepare_export_restore_preserves_readable_ordinary_context(self):
        report = self.prepare()
        self.assertGreater(report["ordinary_files"], 0)
        self.assertGreater(report["sensitive_files"], 0)
        self.assertEqual(report["held_files"], 3)
        self.assertFalse(report["published"])
        created = self.export()
        self.assertEqual(created["ordinary_files"], report["ordinary_files"])
        self.assertEqual(created["sensitive_files"], report["sensitive_files"])
        ordinary = self.destination / "conversations/ordinary-session/rollout.md"
        self.assertIn(b"Implement a fast search interface.", ordinary.read_bytes())
        self.assertTrue(ordinary.read_bytes().startswith(b"---\ntype: Reference\n"))
        self.assertFalse((self.destination / "conversations/private-session/rollout.md").exists())
        self.assertFalse((self.destination / "conversations/credential-session/rollout.md").exists())
        self.assertFalse((self.destination / "repositories/skills.bundle").exists())
        self.assertEqual(selective_export.import_files(self.destination, self.recovered, self.cipher), created)
        for record in self.plan()["files"]:
            if record["sensitivity"] == "exclude":
                continue
            self.assertEqual((self.recovered / record["path"]).read_bytes(),
                             (self.prepared / "working" / record["path"]).read_bytes())
        for path in self.destination.rglob("*"):
            if path.is_file():
                self.assertNotIn(b"synthetic-credential-123456789", path.read_bytes())
                self.assertNotIn(b"Synthetic confidential discussion", path.read_bytes())

    def test_legacy_machine_setup_is_held_instead_of_reintroduced_into_context(self):
        source = self.restored / "vault/persona/machine-setup.md"
        source.write_text("# Machine setup\nSYNTHETIC_OS_CONFIGURATION\n")
        source.chmod(0o600)
        self.prepare()
        record = next(r for r in self.plan()["files"] if r["source"] == "vault/persona/machine-setup.md")
        self.assertEqual(record["sensitivity"], "exclude")
        self.assertIsNone(record["path"])
        self.assertIn("unsupported-source-review-required", record["reasons"])
        self.export()
        self.assertFalse((self.destination / "machines").exists())
        self.assertEqual(source.read_text(), "# Machine setup\nSYNTHETIC_OS_CONFIGURATION\n")

    def test_related_evidence_and_indexes_inherit_sensitive_or_credential_hold(self):
        self.prepare()
        records = {r["source"]: r for r in self.plan()["files"]}
        self.assertEqual(records["vault/conversations/private-session/evidence.json"]["sensitivity"], "sensitive")
        self.assertIn("related-representation", records["vault/conversations/private-session/evidence.json"]["reasons"])
        self.assertEqual(records["vault/conversations/credential-session/rollout.md"]["sensitivity"], "exclude")
        self.assertEqual(records["vault/continuity/codex-index.json"]["sensitivity"], "sensitive")
        self.assertEqual(records["vault/projects/example.md"]["sensitivity"], "sensitive")
        self.assertEqual(records["vault/context/0/index.md"]["sensitivity"], "sensitive")
        self.assertEqual(records["vault/context/0/ordinary/theme.md"]["sensitivity"], "ordinary")

    def test_imported_markdown_keeps_existing_type_and_nested_indexes_are_not_bundle_roots(self):
        self.prepare()
        working = self.prepared / "working"
        original = self.payloads["vault/context/0/ordinary/theme.md"]
        self.assertEqual((working / "persona/imported-context/ordinary/theme.md").read_bytes(), original)
        for relative in ("persona/imported-context/index.md", "persona/imported-context/ordinary/index.md"):
            self.assertNotIn("okf_version:", (working / relative).read_text())
        self.assertTrue((working / "agents/imported-setup.md").read_text().startswith("---\ntype: Reference\n"))
        catalog_reference = working / "repositories/imported/projects/example.md"
        target = catalog_reference.read_text().split("[Data](", 1)[1].split(")", 1)[0]
        self.assertEqual((catalog_reference.parent / target).resolve(), (working / "_system/catalog/catalog.json").resolve())
        self.assertTrue((catalog_reference.parent / target).is_file())

    def test_modified_working_bytes_require_new_preparation_and_review(self):
        self.prepare()
        source = self.prepared / "working/conversations/ordinary-session/rollout.md"
        source.write_text("# Changed ordinary content after review\n")
        with self.assertRaisesRegex(ValueError, "revision changed"):
            self.export()
        self.assertFalse(self.destination.exists())

    def test_direct_and_related_sensitivity_downgrades_are_rejected(self):
        self.prepare()
        original = self.plan()
        for logical in ("conversations/private-session/rollout.md", "_system/sources/conversations/private-session/evidence.json"):
            plan = json.loads(json.dumps(original))
            next(r for r in plan["files"] if r["path"] == logical)["sensitivity"] = "ordinary"
            self.save_plan(plan)
            with self.subTest(logical=logical):
                with self.assertRaisesRegex(ValueError, "downgrade"):
                    self.export()
                self.assertFalse(self.destination.exists())
        self.save_plan(original)

    def test_plan_cannot_remove_family_protection_by_changing_group(self):
        self.prepare()
        plan = self.plan()
        record = next(r for r in plan["files"] if r["path"] == "_system/sources/conversations/private-session/evidence.json")
        record.update(group="unrelated", sensitivity="ordinary")
        self.save_plan(plan)
        with self.assertRaises(ValueError):
            self.export()
        self.assertFalse(self.destination.exists())

    def test_frozen_transport_sources_survive_later_working_file_changes(self):
        self.prepare()
        working = self.prepared / "working/conversations/ordinary-session/rollout.md"
        reviewed = working.read_bytes()
        original_export = selective_export.export_files

        def mutate_after_freeze(entries, destination, cipher, public_root):
            working.write_text("# Concurrent edit after freezing\n")
            for entry in entries:
                self.assertFalse(Path(entry["source"]).is_relative_to(self.prepared))
            return original_export(entries, destination, cipher, public_root)

        with patch.object(selective_export, "export_files", side_effect=mutate_after_freeze):
            self.export()
        self.assertEqual((self.destination / "conversations/ordinary-session/rollout.md").read_bytes(), reviewed)

    def test_binary_mapped_content_is_held_even_with_markdown_extension(self):
        path = self.restored / "vault/persona/agent-setup.md"
        path.write_bytes(b"\xff\x00SYNTHETIC")
        self.prepare()
        record = next(r for r in self.plan()["files"] if r["source"] == "vault/persona/agent-setup.md")
        self.assertEqual(record["sensitivity"], "exclude")
        self.assertIn("binary-review-required", record["reasons"])
        self.assertFalse((self.prepared / "working/agents/imported-setup.md").exists())

    def test_links_to_sensitive_context_propagate_without_protecting_unrelated_siblings(self):
        directory = self.restored / "vault/context/0/ordinary"
        for name, body in {
            "backlink.md": "# Linked note\n[Related note](../private/note.md)\n",
            "chain.md": "# Continuation\n[Earlier note](backlink.md)\n",
            "unrelated.md": "# Ordinary choice\nI prefer concise release notes.\n",
        }.items():
            path = directory / name
            path.write_text(body)
            path.chmod(0o600)
        self.prepare()
        records = {r["source"]: r for r in self.plan()["files"]}
        for name in ("backlink.md", "chain.md"):
            self.assertEqual(records["vault/context/0/ordinary/" + name]["sensitivity"], "sensitive")
        self.assertEqual(records["vault/context/0/ordinary/unrelated.md"]["sensitivity"], "ordinary")
        self.export()
        self.assertFalse((self.destination / "persona/imported-context/ordinary/backlink.md").exists())
        self.assertFalse((self.destination / "persona/imported-context/ordinary/chain.md").exists())
        self.assertTrue((self.destination / "persona/imported-context/ordinary/unrelated.md").is_file())

    def test_link_protection_reaches_related_json_and_bundle_root_links(self):
        conversation = self.restored / "vault/conversations/ordinary-session/rollout.md"
        conversation.write_text("# Conversation\n[Related context](../../persona/imported-context/private/note.md)\n")
        root_link = self.restored / "vault/context/0/ordinary/root-link.md"
        root_link.write_text("# Linked context\n[Related note](/persona/imported-context/private/note.md)\n")
        root_link.chmod(0o600)
        self.prepare()
        records = {r["source"]: r for r in self.plan()["files"]}
        self.assertEqual(records["vault/conversations/ordinary-session/rollout.md"]["sensitivity"], "sensitive")
        self.assertEqual(records["vault/conversations/ordinary-session/evidence.json"]["sensitivity"], "sensitive")
        self.assertEqual(records["vault/context/0/ordinary/root-link.md"]["sensitivity"], "sensitive")

    def test_existing_preparation_and_export_are_preserved_and_public_export_refused(self):
        self.prepare()
        original = self.plan_path.read_bytes()
        with self.assertRaises(ValueError):
            self.prepare()
        self.assertEqual(self.plan_path.read_bytes(), original)
        with self.assertRaises(ValueError):
            readable_export.export_plan(self.plan_path, self.destination, self.cipher, self.base)
        self.assertFalse(self.destination.exists())
        self.export()
        before = (self.destination / "conversations/ordinary-session/rollout.md").read_bytes()
        with self.assertRaises(ValueError):
            self.export()
        self.assertEqual((self.destination / "conversations/ordinary-session/rollout.md").read_bytes(), before)

    def test_cli_ordinary_prepare_export_verify_import_needs_no_key(self):
        ordinary_restore = self.base / "ordinary-restored"
        path = ordinary_restore / "vault/persona/agent-setup.md"
        path.parent.mkdir(mode=0o700, parents=True)
        path.write_text("# Synthetic agent setup\nUse British spelling.\n")
        path.chmod(0o600)
        prepared = self.base / "ordinary-prepared"
        destination = self.base / "ordinary-export"
        imported = self.base / "ordinary-import"
        environment = dict(os.environ, PYTHONPATH=str(self.public_root / "src"))

        def cli(*arguments):
            result = subprocess.run([sys.executable, "-m", "personal_context_mcp", "context", *map(str, arguments)],
                                    cwd=self.base, env=environment, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
            self.assertEqual(result.returncode, 0, result.stderr.decode())
            return json.loads(result.stdout)

        self.assertEqual(cli("prepare-export", "--restored-root", ordinary_restore, "--output", prepared)["ordinary_files"], 1)
        self.assertEqual(cli("export", "--plan", prepared / "plan.json", "--destination", destination,
                             "--public-root", self.public_root)["sensitive_files"], 0)
        self.assertEqual(cli("verify-export", "--export", destination)["ordinary_files"], 1)
        self.assertEqual(cli("import-export", "--export", destination, "--destination", imported)["ordinary_files"], 1)
        self.assertIn("British spelling", (imported / "agents/imported-setup.md").read_text())


if __name__ == "__main__":
    unittest.main()
