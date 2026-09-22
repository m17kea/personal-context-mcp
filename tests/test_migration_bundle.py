"""Synthetic portable snapshots: selective encryption and fail-closed restore."""

import hashlib
import json
import os
from pathlib import Path
import stat
import subprocess
import tempfile
import unittest
from unittest.mock import patch

from personal_context_mcp import migration_bundle as migration
from personal_context_mcp.memory_store import AgeCipher


class FakeCipher:
    """Reversible test framing, deliberately NOT encryption or authentication."""

    recipient = "age1" + "q" * 58

    def encrypt(self, data):
        return b"SYNTHETIC:" + data[::-1]

    def decrypt(self, data):
        if not data.startswith(b"SYNTHETIC:"):
            raise ValueError("synthetic bad key or ciphertext")
        return data[10:][::-1]


class MigrationBundleTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.base = Path(self.temporary.name)
        self.sources = self.base / "sources"
        self.sources.mkdir(mode=0o700)
        self.bundle = self.base / "transport" / "snapshot"
        self.restored = self.base / "rehearsal" / "restored"
        self.cipher = FakeCipher()
        self.entries = [
            self.entry("ordinary.md", b"# Synthetic ordinary project\n", "ordinary", "vault/project.md"),
            self.entry("sensitive.md", b"# Synthetic private details\n", "sensitive", "vault/private.md"),
            self.entry("skill.sh", b"#!/bin/sh\nprintf synthetic\n", "ordinary", "home/.codex/skills/demo/run.sh", executable=True),
            self.entry("empty.md", b"", "sensitive", "vault/empty.md"),
        ]

    def entry(self, name, data, sensitivity, path, executable=False):
        source = self.sources / name
        source.write_bytes(data)
        source.chmod(0o755 if executable else 0o600)
        return {"source": source, "path": path, "sensitivity": sensitivity, "group": "synthetic"}

    def create(self, **kwargs):
        return migration.create_bundle(self.entries, self.bundle, self.cipher,
                                       metadata={"source_machine": "synthetic", "notes": ["fixture"]}, **kwargs)

    def index(self):
        return json.loads(self.cipher.decrypt((self.bundle / "index.age").read_bytes()))

    def replace_index(self, value):
        data = value if isinstance(value, bytes) else json.dumps(value).encode()
        encrypted = self.cipher.encrypt(data)
        (self.bundle / "index.age").write_bytes(encrypted)
        manifest = migration.inspect_manifest(self.bundle)
        manifest["index"] = {"bytes": len(encrypted), "sha256": hashlib.sha256(encrypted).hexdigest()}
        (self.bundle / "manifest.json").write_text(json.dumps(manifest))

    def assert_not_published(self):
        self.assertFalse(self.restored.exists())
        parent = self.restored.parent
        if parent.exists():
            self.assertEqual(list(parent.iterdir()), [])

    def test_selective_encryption_roundtrip_and_private_readable_restore(self):
        created = self.create()
        self.assertEqual(created["files"], 4)
        self.assertEqual(created["ordinary_files"], 2)
        self.assertEqual(created["sensitive_files"], 2)
        self.assertFalse(created["authenticated"])
        index = self.index()
        for record, source in zip(index["files"], self.entries):
            objects = [(self.bundle / "objects" / chunk["name"]).read_bytes() for chunk in record["chunks"]]
            if source["sensitivity"] == "ordinary":
                self.assertEqual(b"".join(objects), source["source"].read_bytes())
            elif objects:
                self.assertNotIn(source["source"].read_bytes(), b"".join(objects))
        verified = migration.verify_bundle(self.bundle, self.cipher)
        self.assertTrue(verified["authenticated"])
        restored = migration.restore_bundle(self.bundle, self.restored, self.cipher)
        self.assertEqual(verified, restored)
        for entry in self.entries:
            target = self.restored / entry["path"]
            self.assertEqual(target.read_bytes(), entry["source"].read_bytes())
            expected = 0o700 if entry["source"].stat().st_mode & 0o111 else 0o600
            self.assertEqual(stat.S_IMODE(target.stat().st_mode), expected)
        for directory in [self.restored, *(p for p in self.restored.rglob("*") if p.is_dir())]:
            self.assertEqual(stat.S_IMODE(directory.stat().st_mode), 0o700)

    def test_public_envelope_excludes_paths_groups_and_recovery_metadata(self):
        result = self.create()
        manifest = migration.inspect_manifest(self.bundle)
        self.assertEqual(set(manifest), {"format", "version", "recipient", "index"})
        self.assertEqual(manifest["recipient"], self.cipher.recipient)
        envelope = (self.bundle / "manifest.json").read_text()
        index_ciphertext = (self.bundle / "index.age").read_bytes()
        for forbidden in (str(self.base), "source_machine", "vault/private.md", "synthetic", "sensitivity"):
            self.assertNotIn(forbidden, envelope)
            self.assertNotIn(forbidden.encode(), index_ciphertext)
        self.assertNotIn("metadata", result)
        self.assertNotIn("path", result)
        self.assertEqual(set(p.name for p in self.bundle.iterdir()), {"manifest.json", "index.age", "objects"})

    def test_large_file_is_chunked_and_empty_file_has_no_cipher_objects(self):
        data = b"x" * (migration.CHUNK_BYTES + 17)
        self.entries = [self.entry("large.bin", data, "sensitive", "home/data.bin"), self.entries[-1]]
        self.create()
        index = self.index()
        self.assertEqual(len(index["files"][0]["chunks"]), 2)
        self.assertEqual(index["files"][1]["chunks"], [])
        migration.restore_bundle(self.bundle, self.restored, self.cipher)
        self.assertEqual((self.restored / "home/data.bin").read_bytes(), data)
        self.assertEqual((self.restored / "vault/empty.md").read_bytes(), b"")

    def test_existing_snapshot_and_restore_destinations_are_preserved(self):
        self.create()
        before = (self.bundle / "manifest.json").read_bytes()
        with self.assertRaises(migration.BundleError):
            self.create()
        self.assertEqual((self.bundle / "manifest.json").read_bytes(), before)
        self.restored.mkdir(parents=True)
        marker = self.restored / "preserve.md"
        marker.write_text("synthetic user edit")
        with self.assertRaises(migration.BundleError):
            migration.restore_bundle(self.bundle, self.restored, self.cipher)
        self.assertEqual(marker.read_text(), "synthetic user edit")

    def test_invalid_entry_schema_sensitivity_group_and_relative_source_fail(self):
        for change in ({"extra": True}, {"sensitivity": "unclassified"}, {"group": "private/path"},
                       {"source": "relative.txt"}, {"path": None}, {"sensitivity": []}):
            with self.subTest(change=change):
                entry = {**self.entries[0], **change}
                with self.assertRaises(migration.BundleError):
                    migration.create_bundle([entry], self.bundle, self.cipher)
                self.assertFalse(self.bundle.exists())
        with self.assertRaises(migration.BundleError):
            migration.create_bundle([], self.bundle, self.cipher)

    def test_traversal_control_git_metadata_and_noncanonical_paths_are_rejected(self):
        for path in ("../escape", "/absolute", "home/../escape", "home//file", "home/./file", "home/",
                     "home\\file", "home/line\nfile", "home/.git/config", "home/\x00file", "x" * 256):
            with self.subTest(path=path):
                with self.assertRaises(migration.BundleError):
                    migration.create_bundle([{**self.entries[0], "path": path}], self.bundle, self.cipher)
                self.assertFalse(self.bundle.exists())

    def test_duplicate_and_parent_child_file_paths_are_rejected_in_both_orders(self):
        for first, second in (("vault/a", "vault/a"), ("vault/a", "vault/a/b"), ("vault/a/b", "vault/a")):
            with self.subTest(paths=(first, second)):
                entries = [{**self.entries[0], "path": first}, {**self.entries[1], "path": second}]
                with self.assertRaisesRegex(migration.BundleError, "overlap"):
                    migration.create_bundle(entries, self.bundle, self.cipher)
                self.assertFalse(self.bundle.exists())

    def test_symlinks_hardlinks_special_sources_and_shared_writes_are_rejected(self):
        symlink = self.sources / "linked"
        symlink.symlink_to(self.entries[0]["source"])
        hardlink = self.sources / "hardlink"
        os.link(self.entries[1]["source"], hardlink)
        fifo = self.sources / "fifo"
        os.mkfifo(fifo)
        shared = self.sources / "shared"
        shared.write_text("synthetic")
        shared.chmod(0o666)
        for source in (symlink, hardlink, fifo, self.sources, shared):
            with self.subTest(source=source.name):
                with self.assertRaises(migration.BundleError):
                    migration.create_bundle([{**self.entries[0], "source": source}], self.bundle, self.cipher)
                self.assertFalse(self.bundle.exists())
        alias = self.base / "alias"
        alias.symlink_to(self.sources, target_is_directory=True)
        with self.assertRaises(migration.BundleError):
            migration.create_bundle([{**self.entries[0], "source": alias / "ordinary.md"}], self.bundle, self.cipher)

    def test_public_code_identity_and_restore_git_boundaries(self):
        public = self.base / "public"
        public.mkdir()
        with self.assertRaisesRegex(migration.BundleError, "public"):
            migration.create_bundle(self.entries, public / "bundle", self.cipher, public_root=public)
        self.cipher.identity = self.entries[0]["source"]
        with self.assertRaisesRegex(migration.BundleError, "identity"):
            self.create()
        self.cipher.identity = self.bundle / "key.age"
        with self.assertRaisesRegex(migration.BundleError, "identity"):
            self.create()
        del self.cipher.identity
        self.create()
        git_root = self.base / "git-destination"
        (git_root / ".git").mkdir(parents=True)
        (git_root / ".git/HEAD").write_text("ref: refs/heads/main\n")
        with self.assertRaisesRegex(migration.BundleError, "outside Git"):
            migration.restore_bundle(self.bundle, git_root / "restored", self.cipher)
        with self.assertRaisesRegex(migration.BundleError, "public"):
            migration.restore_bundle(self.bundle, public / "restored", self.cipher, public_root=public)
        with self.assertRaisesRegex(migration.BundleError, "separate"):
            migration.restore_bundle(self.bundle, self.bundle / "restored", self.cipher)

    def test_git_transport_permissions_and_private_git_destination_are_supported(self):
        self.bundle.parent.mkdir(parents=True, mode=0o755)
        (self.bundle.parent / ".git").mkdir()
        (self.bundle.parent / ".git/HEAD").write_text("ref: refs/heads/main\n")
        self.create()
        for path in [self.bundle, *self.bundle.rglob("*")]:
            path.chmod(0o755 if path.is_dir() else 0o644)
        self.assertTrue(migration.verify_bundle(self.bundle, self.cipher)["authenticated"])
        migration.restore_bundle(self.bundle, self.restored, self.cipher)
        self.assertEqual((self.restored / "vault/private.md").read_bytes(), self.entries[1]["source"].read_bytes())

    def test_wrong_recipient_wrong_key_and_cipher_error_are_content_free(self):
        self.create()
        wrong = FakeCipher()
        wrong.recipient = "age1" + "p" * 58
        with self.assertRaisesRegex(migration.BundleError, "recipient"):
            migration.restore_bundle(self.bundle, self.restored, wrong)
        with patch.object(self.cipher, "decrypt", side_effect=ValueError("synthetic secret payload")):
            with self.assertRaises(migration.BundleError) as error:
                migration.restore_bundle(self.bundle, self.restored, self.cipher)
        self.assertNotIn("secret", str(error.exception))
        self.assert_not_published()

    def test_corrupt_ordinary_and_sensitive_objects_prevent_any_restore_publication(self):
        self.create()
        for record in self.index()["files"][:2]:
            path = self.bundle / "objects" / record["chunks"][0]["name"]
            original = path.read_bytes()
            path.write_bytes(bytes([original[0] ^ 1]) + original[1:])
            with self.assertRaisesRegex(migration.BundleError, "checksum"):
                migration.restore_bundle(self.bundle, self.restored, self.cipher)
            self.assert_not_published()
            path.write_bytes(original)

    def test_full_file_hash_is_checked_after_chunk_checks_and_removes_staging(self):
        self.create()
        index = self.index()
        index["files"][1]["sha256"] = "f" * 64
        self.replace_index(index)
        with self.assertRaisesRegex(migration.BundleError, "file checksum"):
            migration.restore_bundle(self.bundle, self.restored, self.cipher)
        self.assert_not_published()

    def test_missing_extra_and_unsafe_objects_fail_closed(self):
        self.create()
        record = self.index()["files"][0]
        path = self.bundle / "objects" / record["chunks"][0]["name"]
        original = path.read_bytes()
        path.unlink()
        with self.assertRaisesRegex(migration.BundleError, "missing"):
            migration.verify_bundle(self.bundle, self.cipher)
        path.symlink_to(self.entries[0]["source"])
        with self.assertRaises(migration.BundleError):
            migration.verify_bundle(self.bundle, self.cipher)
        path.unlink()
        path.write_bytes(original)
        extra = self.bundle / "objects/unexpected"
        extra.write_bytes(b"synthetic")
        with self.assertRaisesRegex(migration.BundleError, "unexpected"):
            migration.verify_bundle(self.bundle, self.cipher)
        extra.unlink()
        linked = self.base / "object-hardlink"
        os.link(path, linked)
        with self.assertRaisesRegex(migration.BundleError, "hard links"):
            migration.verify_bundle(self.bundle, self.cipher)
        linked.unlink()
        path.chmod(0o666)
        with self.assertRaisesRegex(migration.BundleError, "permissions"):
            migration.verify_bundle(self.bundle, self.cipher)

    def test_index_schema_path_and_object_bounds_fail_before_restore(self):
        self.create()
        original = self.index()
        variants = []
        for field, value in (("version", True), ("created_at", "yesterday"), ("metadata", []), ("files", [])):
            item = json.loads(json.dumps(original))
            item[field] = value
            variants.append(item)
        for field, value in (("path", "../escape"), ("bytes", True), ("executable", 1),
                             ("sensitivity", "unclassified"), ("bytes", migration.MAX_TOTAL_BYTES + 1)):
            item = json.loads(json.dumps(original))
            item["files"][0][field] = value
            variants.append(item)
        duplicate = json.loads(json.dumps(original))
        duplicate["files"][1]["chunks"][0]["name"] = duplicate["files"][0]["chunks"][0]["name"]
        variants.append(duplicate)
        overlap = json.loads(json.dumps(original))
        overlap["files"][1]["path"] = overlap["files"][0]["path"] + "/nested"
        variants.append(overlap)
        for index in variants:
            with self.subTest(index=index):
                self.replace_index(index)
                with self.assertRaises(migration.BundleError):
                    migration.restore_bundle(self.bundle, self.restored, self.cipher)
                self.assert_not_published()
        self.replace_index(b'{"version":1,"version":1}')
        with self.assertRaisesRegex(migration.BundleError, "strict JSON"):
            migration.verify_bundle(self.bundle, self.cipher)

    def test_manifest_schema_and_encrypted_index_digest_are_checked(self):
        self.create()
        original = (self.bundle / "manifest.json").read_bytes()
        manifest = json.loads(original)
        manifest["unexpected"] = "synthetic"
        (self.bundle / "manifest.json").write_text(json.dumps(manifest))
        with self.assertRaises(migration.BundleError):
            migration.inspect_manifest(self.bundle)
        (self.bundle / "manifest.json").write_bytes(original)
        index = self.bundle / "index.age"
        index.write_bytes(index.read_bytes() + b"corrupt")
        with self.assertRaises(migration.BundleError):
            migration.verify_bundle(self.bundle, self.cipher)

    def test_source_change_or_replacement_during_capture_aborts_snapshot(self):
        sensitive = self.entries[1]["source"]
        original = self.cipher.encrypt
        def mutate(data):
            sensitive.write_bytes(b"synthetic changed source")
            return original(data)
        self.entries = [self.entries[1]]
        with patch.object(self.cipher, "encrypt", side_effect=mutate):
            with self.assertRaisesRegex(migration.BundleError, "changed"):
                self.create()
        self.assertFalse(self.bundle.exists())
        self.assertEqual(list(self.bundle.parent.iterdir()), [])
        def replace(data):
            alternate = sensitive.with_name("replacement")
            alternate.write_bytes(sensitive.read_bytes())
            os.replace(alternate, sensitive)
            return original(data)
        with patch.object(self.cipher, "encrypt", side_effect=replace):
            with self.assertRaisesRegex(migration.BundleError, "changed"):
                self.create()
        self.assertFalse(self.bundle.exists())

    def test_destination_created_during_restore_is_not_overwritten(self):
        self.create()
        original = migration._publish
        def racing_publish(parent_fd, temporary, name):
            os.mkdir(name, dir_fd=parent_fd)
            return original(parent_fd, temporary, name)
        with patch.object(migration, "_publish", side_effect=racing_publish):
            with self.assertRaises(migration.BundleError):
                migration.restore_bundle(self.bundle, self.restored, self.cipher)
        self.assertTrue(self.restored.is_dir())
        self.assertEqual(list(self.restored.iterdir()), [])
        self.assertEqual(list(self.restored.parent.iterdir()), [self.restored])

    def test_bounded_total_metadata_and_object_counts_abort_without_publication(self):
        for variable, maximum in (("MAX_TOTAL_BYTES", 1), ("MAX_OBJECTS", 1), ("MAX_INDEX_BYTES", 128),
                                  ("MAX_FILES", 1), ("MAX_METADATA_BYTES", 1)):
            with self.subTest(variable=variable):
                with patch.object(migration, variable, maximum):
                    with self.assertRaises(migration.BundleError):
                        self.create()
                self.assertFalse(self.bundle.exists())
        with self.assertRaises(migration.BundleError):
            migration.create_bundle(self.entries, self.bundle, self.cipher, metadata={"number": float("nan")})

    def test_symlink_destination_ancestor_and_unsafe_parent_are_rejected(self):
        self.bundle.parent.parent.joinpath("alias").symlink_to(self.sources, target_is_directory=True)
        with self.assertRaises(migration.BundleError):
            migration.create_bundle(self.entries, self.base / "alias/bundle", self.cipher)
        self.bundle.parent.mkdir(mode=0o777)
        self.bundle.parent.chmod(0o777)
        with self.assertRaises(migration.BundleError):
            self.create()
        self.assertFalse(self.bundle.exists())

    def test_writable_source_ancestor_is_rejected_even_when_leaf_is_private(self):
        outer = self.base / "unsafe-ancestor"
        inner = outer / "safe-leaf"
        inner.mkdir(parents=True, mode=0o700)
        outer.chmod(0o777)
        source = inner / "synthetic.md"
        source.write_text("synthetic ordinary context")
        source.chmod(0o600)
        with self.assertRaisesRegex(migration.BundleError, "ancestor"):
            migration.create_bundle([{**self.entries[0], "source": source}], self.bundle, self.cipher)
        self.assertFalse(self.bundle.exists())

    @unittest.skipUnless(os.environ.get("PERSONAL_CONTEXT_AGE_TEST_BINARY"), "set PERSONAL_CONTEXT_AGE_TEST_BINARY for real age migration")
    def test_real_age_mixed_bundle_restore_and_wrong_key(self):
        binary = Path(os.environ["PERSONAL_CONTEXT_AGE_TEST_BINARY"])
        keygen = binary.with_name("age-keygen")
        keys = self.base / "keys"
        keys.mkdir(mode=0o700)
        for name in ("correct.agekey", "wrong.agekey"):
            subprocess.run([str(keygen), "-o", str(keys / name)], check=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
            (keys / name).chmod(0o600)
        recipient = subprocess.run([str(keygen), "-y", str(keys / "correct.agekey")], check=True,
                                   stdout=subprocess.PIPE, stderr=subprocess.PIPE).stdout.decode().strip()
        self.cipher = AgeCipher(binary=binary, recipient=recipient, identity=keys / "correct.agekey")
        self.create()
        self.assertTrue(migration.verify_bundle(self.bundle, self.cipher)["authenticated"])
        wrong = AgeCipher(binary=binary, recipient=recipient, identity=keys / "wrong.agekey")
        with self.assertRaises(migration.BundleError):
            migration.restore_bundle(self.bundle, self.restored, wrong)
        self.assert_not_published()
        migration.restore_bundle(self.bundle, self.restored, self.cipher)
        self.assertEqual((self.restored / "vault/private.md").read_bytes(), self.entries[1]["source"].read_bytes())
        for path in self.bundle.rglob("*"):
            if path.is_file():
                self.assertNotIn(self.entries[1]["source"].read_bytes(), path.read_bytes())
                self.assertNotIn(b"AGE-SECRET-KEY", path.read_bytes())


if __name__ == "__main__":
    unittest.main()
