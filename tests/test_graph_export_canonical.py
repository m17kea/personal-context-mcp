"""Canonical graph dispatch and strict physical-source coverage boundaries."""

import hashlib
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from personal_context_mcp import canonical_context as canonical
from personal_context_mcp import canonical_migration as migration
from personal_context_mcp import graph_export
from personal_context_mcp import migration_bundle as boundary
from personal_context_mcp import selective_export as transport
from personal_context_mcp.plugin_runtime import requirement_document


class FakeCipher:
    """Synthetic framing only; does not provide encryption."""
    recipient = "age1" + "q" * 58

    def encrypt(self, data):
        return b"SYNTHETIC:" + data[::-1]

    def decrypt(self, data):
        if not data.startswith(b"SYNTHETIC:"):
            raise ValueError("invalid test frame")
        return data[10:][::-1]


def fixture():
    files = {"index.md": b'---\nokf_version: "0.2"\n---\n# Context\n',
             ".metadata/plugin-requirements.json": json.dumps(requirement_document(canonical=True)).encode()}
    files.update({section + "/index.md": ("# " + section + "\n").encode()
                  for section in canonical.SECTIONS})
    for name, sensitivity in (("ordinary-goal", "ordinary"), ("quiet-goal", "sensitive")):
        files["tasks/" + name + ".md"] = canonical.render_note({
            "type": "Task", "title": name, "pc_schema_version": 2,
            "pc_id": "task:" + name, "pc_section": "tasks", "pc_sensitivity": sensitivity,
            "owner_extension": {"preserve": [1, None, True]},
        }, "# " + name + "\n\nKeep these exact authored bytes.\n")
    return files


class CanonicalGraphExportTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.base = Path(temporary.name)
        self.repository = self.base / "repository"
        self.destination = self.base / "destination"
        self.cipher = FakeCipher()
        self.files = fixture()
        self.export(self.files, self.repository, {"tasks/quiet-goal.md"})

    def export(self, files, destination, protected=()):
        with tempfile.TemporaryDirectory(dir=self.base) as inputs:
            entries = []
            for ordinal, (path, content) in enumerate(files.items()):
                source = Path(inputs) / str(ordinal)
                source.write_bytes(content)
                source.chmod(0o600)
                entries.append({"source": source, "path": path, "group": "synthetic",
                                "sensitivity": "sensitive" if path in protected else "ordinary"})
            transport.export_files(entries, destination, self.cipher)

    def write(self, relative, data):
        target = self.repository / relative
        target.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
        target.write_bytes(data)
        target.chmod(0o600)
        return target

    def test_canonical_dispatch_preserves_logical_bytes_and_protection_without_legacy_builder(self):
        with patch("personal_context_mcp.knowledge_graph.build_graph", side_effect=AssertionError("legacy builder used")):
            result = graph_export.graph_export(self.repository, self.destination, self.cipher)
        self.assertTrue(result["canonical"])
        self.assertFalse(result["source_modified"])
        self.assertFalse(result["published"])
        self.assertFalse((self.destination / "_system/graph").exists())
        self.assertFalse((self.destination / "_system/catalog").exists())
        actual, protected = migration._load(self.destination, self.cipher)
        self.assertEqual(self.files, actual)
        self.assertEqual({"tasks/quiet-goal.md"}, protected)
        self.assertEqual(self.files, migration._load(self.repository, self.cipher)[0])

    def test_every_legacy_flag_is_refused_before_candidate_creation(self):
        for kwargs in ({"reviewed_concepts": self.base / "absent-review.json"},
                       {"consolidate_conversations": True}, {"nest_conversations": True},
                       {"conversation_renames": self.base / "absent-renames.json"},
                       {"conversation_files": self.base / "absent-bindings.json"}):
            with self.subTest(kwargs=kwargs):
                with self.assertRaisesRegex(ValueError, "legacy graph"):
                    graph_export.graph_export(self.repository, self.destination, self.cipher, **kwargs)
                self.assertFalse(self.destination.exists())

    def test_reexport_refuses_ordinary_metadata_relation_to_protected_note(self):
        files = fixture()
        metadata, body = canonical.parse_note(files["tasks/ordinary-goal.md"])
        metadata["pc_relations"] = [{"target": "tasks/quiet-goal.md", "relation": "depends on"}]
        files["tasks/ordinary-goal.md"] = canonical.render_note(metadata, body)
        repository = self.base / "underprotected-metadata"
        self.export(files, repository, {"tasks/quiet-goal.md"})
        with self.assertRaisesRegex(ValueError, "sensitivity review"):
            graph_export.graph_export(repository, self.destination, self.cipher)
        self.assertFalse(self.destination.exists())

    def test_reexport_refuses_ordinary_link_to_protected_transport_without_marker(self):
        files = fixture()
        metadata, body = canonical.parse_note(files["tasks/quiet-goal.md"])
        metadata["pc_sensitivity"] = "ordinary"
        files["tasks/quiet-goal.md"] = canonical.render_note(metadata, body)
        files["tasks/index.md"] += b"\n[Quiet goal](quiet-goal.md)\n"
        repository = self.base / "underprotected-links"
        self.export(files, repository, {"tasks/quiet-goal.md"})
        with self.assertRaisesRegex(ValueError, "sensitivity review"):
            graph_export.graph_export(repository, self.destination, self.cipher)
        self.assertFalse(self.destination.exists())

    def test_reexport_refuses_quoted_sensitive_metadata_in_ordinary_transport(self):
        files = fixture()
        files["tasks/quiet-goal.md"] = files["tasks/quiet-goal.md"].replace(
            b"pc_sensitivity: sensitive", b'"pc_sensitivity": "sensitive"')
        repository = self.base / "underprotected-declaration"
        self.export(files, repository)
        with self.assertRaisesRegex(ValueError, "sensitivity review"):
            graph_export.graph_export(repository, self.destination, self.cipher)
        self.assertFalse(self.destination.exists())

    def test_unindexed_authored_markdown_and_json_fail_instead_of_silent_drop(self):
        for name in ("tasks/owner-note.md", "_system/owner-state.json"):
            with self.subTest(name=name):
                added = self.write(name, b"Owner data absent from the old manifest\n")
                with self.assertRaisesRegex(ValueError, "unindexed"):
                    graph_export.graph_export(self.repository, self.destination, self.cipher)
                self.assertFalse(self.destination.exists())
                self.assertEqual(b"Owner data absent from the old manifest\n", added.read_bytes())
                added.unlink()

    def test_root_git_metadata_is_ignored_and_ignore_rules_are_preserved(self):
        self.write(".git/config", b"Synthetic Git metadata\n")
        self.write(".gitignore", b".local/\n")
        graph_export.graph_export(self.repository, self.destination, self.cipher)
        self.assertEqual(b".local/\n", (self.destination / ".gitignore").read_bytes())
        self.assertFalse((self.destination / ".git").exists())
        self.assertEqual(b"Synthetic Git metadata\n", (self.repository / ".git/config").read_bytes())

    def test_symlink_or_special_unindexed_entry_fails(self):
        outside = self.base / "outside.md"
        outside.write_bytes(b"Owner data\n")
        link = self.repository / "tasks/alias.md"
        link.symlink_to(outside)
        with self.assertRaises(ValueError):
            graph_export.graph_export(self.repository, self.destination, self.cipher)
        self.assertFalse(self.destination.exists())

    def test_canonical_sources_cannot_silently_carry_legacy_pointer(self):
        self.write("_system/LATEST.json", b'{"format":"personal-context-recovery-pointer/v1"}\n')
        with self.assertRaisesRegex(ValueError, "unindexed"):
            graph_export.graph_export(self.repository, self.destination, self.cipher)
        self.assertFalse(self.destination.exists())


class LegacyPhysicalCoverageTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.base = Path(temporary.name)
        self.repository = self.base / "legacy"
        self.cipher = FakeCipher()
        self.source = self.base / "source.md"
        self.source.write_bytes(b"# Synthetic historical data\n")
        self.source.chmod(0o600)
        self.entries = [{"source": self.source, "path": "index.md", "group": "synthetic", "sensitivity": "ordinary"}]
        transport.export_files(self.entries, self.repository)
        self.snapshot = self.repository / "_system/snapshots/earlier-run"
        boundary.create_bundle(self.entries, self.snapshot, self.cipher)
        manifest = self.snapshot / "manifest.json"
        self.pointer = self.repository / "_system/LATEST.json"
        self.pointer.write_text(json.dumps({"format": "personal-context-recovery-pointer/v1",
                                           "snapshot": "_system/snapshots/earlier-run",
                                           "manifest_sha256": hashlib.sha256(manifest.read_bytes()).hexdigest()}))
        self.pointer.chmod(0o600)

    def test_verified_legacy_snapshot_transport_and_pointer_are_tolerated(self):
        files, protected = migration._load(self.repository, self.cipher)
        self.assertEqual({"index.md": self.source.read_bytes()}, files)
        self.assertEqual(set(), protected)
        self.assertTrue(self.snapshot.exists())
        self.assertTrue(self.pointer.exists())

    def test_arbitrary_snapshot_sidecar_is_never_discarded(self):
        authored = self.snapshot / "owner-note.md"
        authored.write_bytes(b"Unique owner note\n")
        authored.chmod(0o600)
        with self.assertRaises(ValueError):
            migration._load(self.repository, self.cipher)
        self.assertEqual(b"Unique owner note\n", authored.read_bytes())

    def test_unindexed_object_with_valid_filename_is_not_treated_as_transport(self):
        extra = self.snapshot / "objects" / ("f" * 32 + ".bin")
        extra.write_bytes(b"Unindexed object content\n")
        extra.chmod(0o600)
        with self.assertRaises(ValueError):
            migration._load(self.repository, self.cipher)

    def test_stale_pointer_manifest_or_unknown_pointer_field_fails(self):
        original = json.loads(self.pointer.read_text())
        for changes in ({"manifest_sha256": "0" * 64}, {"snapshot": "_system/snapshots/absent"},
                        {"owner_annotation": "Unique information"}):
            with self.subTest(changes=changes):
                self.pointer.write_text(json.dumps({**original, **changes}))
                with self.assertRaisesRegex(ValueError, "recovery pointer"):
                    migration._load(self.repository, self.cipher)


if __name__ == "__main__":
    unittest.main()
