"""Synthetic file exports keep ordinary OKF readable at its original paths."""

import hashlib
import json
import os
from pathlib import Path
import stat
import subprocess
import tempfile
import unittest
from unittest.mock import patch

from personal_context_mcp import selective_export as export
from personal_context_mcp import store_layout as layout
from personal_context_mcp.memory_store import AgeCipher


class FakeCipher:
    """Reversible test framing; not actual encryption or authentication."""

    recipient = "age1" + "q" * 58

    def encrypt(self, data):
        return b"SYNTHETIC:" + data[::-1]

    def decrypt(self, data):
        if not data.startswith(b"SYNTHETIC:"):
            raise ValueError("invalid synthetic payload")
        return data[10:][::-1]


class SelectiveExportTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.base = Path(self.temp.name)
        self.sources = self.base / "sources"
        self.sources.mkdir(mode=0o700)
        self.destination = self.base / "transport"
        self.restored = self.base / "restored"
        self.cipher = FakeCipher()
        self.entries = [
            self.entry("root.md", b'---\nokf_version: "0.2"\n---\n# Synthetic context\n', "index.md"),
            self.entry("project.md", b"# Ordinary synthetic project\n", "projects/example.md"),
            self.entry("private.md", b"# Sensitive synthetic context\n", "persona/private.md", "sensitive"),
            self.entry("empty.md", b"", "persona/empty.md", "sensitive"),
        ]

    def entry(self, name, data, path, sensitivity="ordinary"):
        source = self.sources / name
        source.write_bytes(data)
        source.chmod(0o600)
        return {"source": source, "path": path, "sensitivity": sensitivity, "group": "synthetic"}

    def create(self):
        return export.export_files(self.entries, self.destination, self.cipher)

    def replace_index(self, change):
        protected = self.destination / ".metadata/export"
        index = json.loads(self.cipher.decrypt((protected / "inventory.age").read_bytes()))
        change(index)
        data = self.cipher.encrypt(json.dumps(index).encode())
        (protected / "inventory.age").write_bytes(data)
        manifest = json.loads((protected / "manifest.json").read_text())
        manifest["inventory"].update(bytes=len(data), sha256=hashlib.sha256(data).hexdigest())
        (protected / "manifest.json").write_text(json.dumps(manifest))

    def test_readable_ordinary_paths_sensitive_bytes_hidden_and_full_roundtrip(self):
        created = self.create()
        self.assertEqual(created["ordinary_files"], 2)
        self.assertEqual(created["sensitive_files"], 2)
        self.assertEqual(created["format"], "personal-context-selective-files")
        for entry in self.entries:
            path = self.destination / entry["path"]
            if entry["sensitivity"] == "ordinary":
                self.assertEqual(path.read_bytes(), entry["source"].read_bytes())
            else:
                self.assertFalse(path.exists())
        public_bytes = b"".join(p.read_bytes() for p in self.destination.rglob("*") if p.is_file())
        self.assertNotIn(b"persona/private.md", public_bytes)
        self.assertNotIn(b"Sensitive synthetic context", public_bytes)
        self.assertEqual(export.verify_export(self.destination, self.cipher), created)
        self.assertEqual(export.import_files(self.destination, self.restored, self.cipher), created)
        for entry in self.entries:
            target = self.restored / entry["path"]
            self.assertEqual(target.read_bytes(), entry["source"].read_bytes())
            self.assertEqual(stat.S_IMODE(target.stat().st_mode), 0o600)
        self.assertFalse((self.restored / ".metadata/export").exists())
        manifest = export.inspect_manifest(self.destination)
        self.assertEqual(manifest["version"], 2)
        self.assertNotIn("index", manifest)
        self.assertEqual(manifest["inventory"]["path"], layout.ENCRYPTED_INVENTORY_PATH)
        self.assertFalse((self.destination / layout.INVENTORY_PATH).exists())
        encrypted = (self.destination / layout.ENCRYPTED_INVENTORY_PATH).read_bytes()
        readable = self.cipher.decrypt(encrypted)
        inventory = json.loads(readable)
        self.assertEqual(inventory["version"], 2)
        self.assertEqual(readable, (json.dumps(inventory, indent=2, sort_keys=True,
                                             ensure_ascii=False) + "\n").encode())
        for record in inventory["files"]:
            if record["sensitivity"] == "sensitive":
                self.assertRegex(record["stored"]["path"], layout.PAYLOAD_PATTERN)

    def test_ordinary_only_needs_no_cipher_and_retains_binary_and_executable(self):
        self.entries = self.entries[:2] + [self.entry("asset.bin", b"\0\xff\x01", "assets/data.bin")]
        self.entries[1]["source"].chmod(0o755)
        created = export.export_files(self.entries, self.destination)
        self.assertEqual(export.inspect_manifest(self.destination)["recipient"], None)
        self.assertFalse((self.destination / ".metadata/export/inventory.age").exists())
        self.assertTrue((self.destination / ".metadata/export/inventory.json").exists())
        self.assertEqual((self.destination / "assets/data.bin").read_bytes(), b"\0\xff\x01")
        self.assertEqual(export.import_files(self.destination, self.restored), created)
        self.assertEqual(stat.S_IMODE((self.restored / "projects/example.md").stat().st_mode), 0o700)

    def test_readable_unicode_inventory_is_sorted_deterministic_and_hashes_formatted_bytes(self):
        self.entries = self.entries[:2] + [
            self.entry("unicode.md", "# Café\n".encode(), "persona/café.md"),
            self.entry("requirement.json", b'{"synthetic": true}\n', layout.REQUIREMENT_PATH),
        ]
        export.export_files(self.entries, self.destination)
        second = self.base / "second-export"
        export.export_files(list(reversed(self.entries)), second)
        for relative in (layout.INVENTORY_PATH, layout.MANIFEST_PATH):
            data = (self.destination / relative).read_bytes()
            self.assertEqual(data, (second / relative).read_bytes())
            self.assertEqual(data, (json.dumps(json.loads(data), ensure_ascii=False,
                                              indent=2, sort_keys=True) + "\n").encode())
        data = (self.destination / layout.INVENTORY_PATH).read_bytes()
        self.assertIn('persona/café.md'.encode(), data)
        self.assertNotIn(b'caf\\u00e9', data)
        records = json.loads(data)["files"]
        self.assertEqual([row["path"] for row in records], sorted(entry["path"] for entry in self.entries))
        descriptor = export.inspect_manifest(self.destination)["inventory"]
        self.assertEqual(descriptor["bytes"], len(data))
        self.assertEqual(descriptor["sha256"], hashlib.sha256(data).hexdigest())
        export.import_files(self.destination, self.restored)
        self.assertEqual((self.restored / layout.REQUIREMENT_PATH).read_bytes(), b'{"synthetic": true}\n')

    def test_legacy_source_evidence_is_data_and_not_a_retired_transport(self):
        self.entries = [self.entry("source.md", b"# Historical synthetic source\n", "_system/sources/example.md")]
        created = export.export_files(self.entries, self.destination)
        self.assertFalse(layout.legacy_layout_present(self.destination))
        self.assertTrue(layout.transport_present(self.destination))
        self.assertEqual(export.import_files(self.destination, self.restored), created)
        self.assertEqual((self.restored / "_system/sources/example.md").read_bytes(), self.entries[0]["source"].read_bytes())

    def test_existing_scaffold_and_git_metadata_are_tolerated_but_owned_changes_fail(self):
        created = self.create()
        (self.destination / "authored.md").write_text("# Authored ordinary concept\n")
        (self.destination / ".git").mkdir()
        (self.destination / ".git/config").write_text("synthetic git metadata")
        (self.destination / ".metadata/README.md").write_text("Synthetic support docs")
        self.assertEqual(export.verify_export(self.destination, self.cipher), created)
        (self.destination / "projects/example.md").write_text("tampered source")
        with self.assertRaises(export.ExportError):
            export.import_files(self.destination, self.restored, self.cipher)
        self.assertFalse(self.restored.exists())

    def test_missing_cipher_unknown_sensitivity_and_private_key_source_are_rejected(self):
        with self.assertRaises(export.ExportError):
            export.export_files(self.entries, self.destination)
        with self.assertRaises(export.ExportError):
            export.export_files([{**self.entries[0], "sensitivity": "unclassified"}], self.destination)
        self.cipher.identity = self.entries[0]["source"]
        with self.assertRaises(export.ExportError):
            self.create()
        self.assertFalse(self.destination.exists())

    def test_reserved_traversal_and_colliding_logical_paths_are_rejected(self):
        for path in ("_system", ".metadata", ".metadata/export", ".metadata/export/leak.md",
                     layout.MANIFEST_PATH, layout.INVENTORY_PATH, layout.ENCRYPTED_INVENTORY_PATH,
                     ".METADATA/export/leak.md", ".metadata/EXPORT/leak.md", ".metadata/ｅxport/leak.md",
                     "．metadata/export/leak.md", "_system/plugin.json", "_system/protected/leak.age",
                     "_system/export/manifest.json", "_SYSTEM/sources/example.md", ".metadata/plugin.json",
                     ".metadata/protected/leak.age", "../leak", ".git/config", "a//b"):
            with self.subTest(path=path):
                with self.assertRaises(export.ExportError):
                    export.export_files([{**self.entries[0], "path": path}], self.destination)
                self.assertFalse(self.destination.exists())
        for paths in (("a", "a"), ("a", "a/b"), ("a/b", "a")):
            with self.subTest(paths=paths):
                with self.assertRaises(export.ExportError):
                    export.export_files([{**e, "path": p} for e, p in zip(self.entries, paths)], self.destination)

    def test_old_mixed_and_aliased_layouts_fail_without_restore_or_fallback(self):
        markers = ["_system/plugin.json", "_system/plugin-requirements.json",
                   "_system/protected/manifest.json", "_system/export/manifest.json",
                   ".metadata/plugin.json", ".metadata/protected/index.json",
                   "_system/PROTECTED/index.json", ".metadata/EXPORT/manifest.json",
                   ".metadata/ｅxport/manifest.json", ".METADATA/export/manifest.json"]
        for ordinal, marker in enumerate(markers):
            for mixed in (False, True):
                with self.subTest(marker=marker, mixed=mixed):
                    destination = self.base / f"layout-{ordinal}-{mixed}"
                    if mixed:
                        export.export_files(self.entries[:2], destination)
                    else:
                        destination.mkdir(mode=0o700)
                    path = destination / marker
                    path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
                    path.write_text('{"format":"personal-context-selective-files","version":1}')
                    self.assertTrue(layout.transport_present(destination))
                    for operation in (export.inspect_manifest, export.verify_export):
                        with self.assertRaises(export.ExportError):
                            operation(destination)
                    with self.assertRaises(export.ExportError):
                        export.import_files(destination, self.restored)
                    self.assertFalse(self.restored.exists())

    def test_legacy_versions_and_manifest_key_are_rejected_at_current_paths(self):
        self.create()
        path = self.destination / layout.MANIFEST_PATH
        original = path.read_bytes()
        for version in (1, True, "2", 3):
            manifest = json.loads(original)
            manifest["version"] = version
            path.write_text(json.dumps(manifest))
            with self.assertRaises(export.ExportError):
                export.import_files(self.destination, self.restored, self.cipher)
            self.assertFalse(self.restored.exists())
        manifest = json.loads(original)
        manifest["index"] = manifest.pop("inventory")
        path.write_text(json.dumps(manifest))
        with self.assertRaises(export.ExportError):
            export.inspect_manifest(self.destination)
        path.write_bytes(original)
        self.replace_index(lambda inventory: inventory.update(version=1))
        with self.assertRaises(export.ExportError):
            export.import_files(self.destination, self.restored, self.cipher)
        self.assertFalse(self.restored.exists())

    def test_inventory_paths_are_sorted_and_reserved_aliases_cannot_be_injected(self):
        self.create()
        inventory = (self.destination / layout.ENCRYPTED_INVENTORY_PATH).read_bytes()
        manifest = (self.destination / layout.MANIFEST_PATH).read_bytes()
        changes = [lambda data: data["files"].reverse(),
                   lambda data: data["files"][0].update(path=".metadata/EXPORT/leak.md"),
                   lambda data: data["files"][0].update(path="_system/plugin.json")]
        for change in changes:
            self.replace_index(change)
            with self.assertRaises(export.ExportError):
                export.import_files(self.destination, self.restored, self.cipher)
            self.assertFalse(self.restored.exists())
            (self.destination / layout.ENCRYPTED_INVENTORY_PATH).write_bytes(inventory)
            (self.destination / layout.MANIFEST_PATH).write_bytes(manifest)

    def test_transport_json_bounds_apply_after_pretty_formatting(self):
        self.entries = self.entries[:2]
        export.export_files(self.entries, self.destination)
        data = (self.destination / layout.INVENTORY_PATH).read_bytes()
        compact = json.dumps(json.loads(data), separators=(",", ":")).encode()
        self.assertGreater(len(data), len(compact))
        with patch.object(export.boundary, "MAX_INDEX_BYTES", len(compact)):
            with self.assertRaises(export.ExportError):
                export.export_files(self.entries, self.base / "too-small")
        self.assertFalse((self.base / "too-small").exists())

    def test_export_and_restore_never_replace_existing_content(self):
        self.create()
        before = (self.destination / "index.md").read_bytes()
        with self.assertRaises(export.ExportError):
            self.create()
        self.assertEqual((self.destination / "index.md").read_bytes(), before)
        self.restored.mkdir()
        authored = self.restored / "authored.md"
        authored.write_text("synthetic user edit")
        with self.assertRaises(export.ExportError):
            export.import_files(self.destination, self.restored, self.cipher)
        self.assertEqual(authored.read_text(), "synthetic user edit")

    def test_bounds_public_overlap_and_restore_inside_git_are_rejected(self):
        with patch.object(export, "MAX_FILE_BYTES", 1):
            with self.assertRaises(export.ExportError):
                self.create()
        self.assertFalse(self.destination.exists())
        with self.assertRaises(export.ExportError):
            export.export_files(self.entries, self.destination, self.cipher, public_root=self.base)
        self.create()
        gitroot = self.base / "repo"
        subprocess.run(["git", "init", "-q", str(gitroot)], check=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        with self.assertRaises(export.ExportError):
            export.import_files(self.destination, gitroot / "plain", self.cipher)

    def test_symlink_hardlink_and_fifo_source_fail_without_publication(self):
        link = self.sources / "link"
        link.symlink_to(self.entries[0]["source"])
        hard = self.sources / "hard"
        os.link(self.entries[1]["source"], hard)
        fifo = self.sources / "fifo"
        os.mkfifo(fifo)
        for source in (link, hard, fifo):
            with self.subTest(source=source.name):
                with self.assertRaises(export.ExportError):
                    export.export_files([{**self.entries[0], "source": source}], self.destination)
                self.assertFalse(self.destination.exists())

    def test_protected_corruption_wrong_key_unexpected_file_and_symlink_fail_closed(self):
        self.create()
        with patch.object(self.cipher, "decrypt", side_effect=ValueError("synthetic wrong key")):
            with self.assertRaises(export.ExportError):
                export.import_files(self.destination, self.restored, self.cipher)
        self.assertFalse(self.restored.exists())
        extra = self.destination / ".metadata/export/unexpected.md"
        extra.write_text("synthetic")
        with self.assertRaises(export.ExportError):
            export.verify_export(self.destination, self.cipher)
        extra.unlink()
        payload = next(p for p in (self.destination / ".metadata/export").glob("*.age") if p.name != "inventory.age")
        original = payload.read_bytes()
        payload.write_bytes(original + b"corrupt")
        with self.assertRaises(export.ExportError):
            export.import_files(self.destination, self.restored, self.cipher)
        self.assertFalse(self.restored.exists())
        payload.unlink()
        payload.symlink_to(self.entries[0]["source"])
        with self.assertRaises(export.ExportError):
            export.verify_export(self.destination, self.cipher)

    def test_index_tampering_cannot_escape_or_downgrade_a_sensitive_file(self):
        self.create()
        original_index = (self.destination / ".metadata/export/inventory.age").read_bytes()
        original_manifest = (self.destination / ".metadata/export/manifest.json").read_bytes()
        for change in (lambda i: i["files"][0].update(path="../escaped"),
                       lambda i: i["files"][0]["stored"].update(path="persona/private.md"),
                       lambda i: i["files"][2].update(sensitivity="ordinary"),
                       lambda i: i["files"].append(i["files"][0])):
            self.replace_index(change)
            with self.assertRaises(export.ExportError):
                export.import_files(self.destination, self.restored, self.cipher)
            self.assertFalse(self.restored.exists())
            (self.destination / ".metadata/export/inventory.age").write_bytes(original_index)
            (self.destination / ".metadata/export/manifest.json").write_bytes(original_manifest)

    @unittest.skipUnless(os.environ.get("PERSONAL_CONTEXT_AGE_TEST_BINARY"), "set PERSONAL_CONTEXT_AGE_TEST_BINARY for real age")
    def test_real_age_sensitive_empty_and_nonempty_roundtrip(self):
        binary = Path(os.environ["PERSONAL_CONTEXT_AGE_TEST_BINARY"])
        keygen = binary.with_name("age-keygen")
        keys = self.base / "keys"
        keys.mkdir(mode=0o700)
        key = keys / "synthetic.agekey"
        subprocess.run([str(keygen), "-o", str(key)], check=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        key.chmod(0o600)
        recipient = subprocess.run([str(keygen), "-y", str(key)], check=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE).stdout.decode().strip()
        self.cipher = AgeCipher(binary=binary, recipient=recipient, identity=key)
        created = self.create()
        self.assertEqual(export.import_files(self.destination, self.restored, self.cipher), created)
        self.assertEqual((self.restored / "persona/private.md").read_bytes(), self.entries[2]["source"].read_bytes())
        self.assertEqual((self.restored / "persona/empty.md").read_bytes(), b"")
        for path in self.destination.rglob("*"):
            if path.is_file():
                self.assertNotIn(b"AGE-SECRET-KEY", path.read_bytes())
                self.assertNotIn(self.entries[2]["source"].read_bytes(), path.read_bytes())


if __name__ == "__main__":
    unittest.main()
