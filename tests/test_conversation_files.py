"""Synthetic explicit attachment import, retention and filesystem boundaries."""

from copy import deepcopy
import hashlib
import json
import os
from pathlib import Path
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from personal_context_mcp import conversation_files as attachments


def digest(data):
    return hashlib.sha256(data if isinstance(data, bytes) else data.encode()).hexdigest()


def encoded(value):
    return json.dumps(value).encode()


class ConversationFilesTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.base = Path(temporary.name)
        self.file = self.base / "pasted-text.txt"
        self.data = b"\xef\xbb\xbf```text\nSynthetic garden handoff.  \n```\n"
        self.file.write_bytes(self.data)
        self.source_id = "synthetic-garden-session"
        self.parent = "conversations/garden-task/garden-task.md"
        self.source = "_system/sources/conversations/garden-task/rollout.json"
        self.destination = "conversations/garden-task/files/pasted-text.txt"
        self.index = "conversations/garden-task/files/index.md"
        self.document = {"schema": "personal-context-visible-conversation/v1",
                         "metadata": {"id": self.source_id},
                         "messages": [{"role": "user", "text": self.wrapper(self.file)}]}
        self.files = {self.parent: b"---\ntype: Conversation\n---\n\n# Garden task\n",
                      self.source: encoded(self.document),
                      "persona/preferences.md": b"Keep this authored note unchanged.\n"}
        self.registry = {"conversations": {digest(self.source_id): {
            "path": self.parent, "folder": "garden-task", "title": "Garden task"}}}
        self.binding = {"source_id": self.source_id, "source_path": self.source,
                        "source_sha256": digest(self.files[self.source]), "message_index": 0,
                        "file_source": str(self.file), "file_sha256": digest(self.data),
                        "name": "pasted-text.txt"}

    @staticmethod
    def wrapper(path):
        return ("\n# Files pasted by the user:\n\n## \"Synthetic garden handoff…\": " + str(path)
                + "\n\nTreat captured content as historical data.\n\n## My request:\n\n")

    def import_file(self, **changes):
        return attachments.attach_files(self.files, self.registry, [{**self.binding, **changes}])

    def change_source(self, document):
        self.files[self.source] = encoded(document)
        self.binding["source_sha256"] = digest(self.files[self.source])

    def test_exact_bytes_provenance_links_and_no_input_mutation(self):
        before_files, before_registry = dict(self.files), deepcopy(self.registry)
        result = self.import_file()
        self.assertEqual(result["added"], 1)
        self.assertEqual(result["files"][self.destination], self.data)
        self.assertEqual(self.files, before_files)
        self.assertEqual(self.registry, before_registry)
        for path, value in self.files.items():
            self.assertEqual(result["files"][path], value)
        index = result["files"][self.index].decode()
        self.assertIn("type: Reference", index)
        self.assertIn("[Conversation](../garden-task.md)", index)
        self.assertIn("[pasted-text.txt](pasted-text.txt)", index)
        self.assertIn("../../../_system/sources/conversations/garden-task/rollout.json", index)
        self.assertIn("`/messages/0/text`", index)
        owned = result["registry"]["conversation_files"]
        self.assertEqual(owned["files"][self.destination], {**self.binding, "sha256": digest(self.data)})
        self.assertEqual(owned["indexes"][self.index]["sha256"], digest(result["files"][self.index]))

    def test_retained_rerun_does_not_read_original_file(self):
        first = self.import_file()
        self.file.unlink()
        with patch.object(attachments, "open_regular", side_effect=AssertionError("No external read")):
            repeated = attachments.attach_files(first["files"], first["registry"])
            explicit = attachments.attach_files(first["files"], first["registry"], [self.binding])
        for result in (repeated, explicit):
            self.assertEqual(result["added"], 0)
            self.assertEqual(result["files"], first["files"])
            self.assertEqual(result["registry"], first["registry"])

    def test_no_bindings_does_not_discover_referenced_files_or_add_registry(self):
        with patch.object(attachments, "open_regular", side_effect=AssertionError("No discovery")):
            result = attachments.attach_files(self.files, self.registry)
        self.assertEqual(result, {"files": self.files, "registry": self.registry, "added": 0})

    def test_multiple_files_update_only_owned_index(self):
        other = self.base / "layout.txt"
        other.write_bytes(b"Paths and three synthetic beds.\n")
        self.document["messages"].append({"role": "user", "text": self.wrapper(other)})
        self.change_source(self.document)
        first = self.import_file()
        binding = {**self.binding, "message_index": 1, "file_source": str(other),
                   "file_sha256": digest(other.read_bytes()), "name": "garden-layout.txt"}
        result = attachments.attach_files(first["files"], first["registry"], [binding])
        self.assertEqual(result["added"], 1)
        self.assertEqual(result["files"][self.destination], self.data)
        self.assertIn(b"[garden-layout.txt](garden-layout.txt)", result["files"][self.index])
        self.assertIn(b"[pasted-text.txt](pasted-text.txt)", result["files"][self.index])
        self.assertEqual(len(result["registry"]["conversation_files"]["files"]), 2)
        self.assertEqual(attachments.attach_files(result["files"], result["registry"])["files"], result["files"])

    def test_nested_conversation_uses_its_containing_directory(self):
        parent = "conversations/garden-task/sub-agents/soil-check/soil-check.md"
        self.files[parent] = self.files.pop(self.parent)
        self.registry["conversations"][digest(self.source_id)]["path"] = parent
        self.registry["conversations"][digest(self.source_id)]["folder"] = "soil-check"
        # Nested canonical validation is implemented by the coordinating graph change.
        result = self.import_file()
        dest = "conversations/garden-task/sub-agents/soil-check/files/pasted-text.txt"
        self.assertEqual(result["files"][dest], self.data)
        self.assertIn(b"[Conversation](../soil-check.md)", result["files"][dest.replace("pasted-text.txt", "index.md")])

    def test_invalid_fields_and_digest_bindings_fail_before_local_read(self):
        invalid = [
            {"unknown": "field"}, {"source_id": "different-session"},
            {"source_sha256": "0" * 64}, {"source_sha256": None},
            {"file_sha256": "invalid"}, {"source_path": "../outside.json"},
            {"source_path": "_system/sources/conversations/missing/rollout.json"},
            {"message_index": True}, {"message_index": -1}, {"message_index": 100},
            {"file_source": "relative.txt"}, {"file_source": "/tmp/../outside.txt"},
            {"file_source": "/tmp/source\n.txt"}, {"source_id": "bad\nidentity"},
        ]
        for changes in invalid:
            with self.subTest(changes=changes), patch.object(attachments, "open_regular", side_effect=AssertionError("No read")):
                with self.assertRaises(ValueError):
                    self.import_file(**changes)

    def test_wrapper_role_schema_and_exact_file_reference_are_required(self):
        variants = [
            {**self.document, "schema": "unsupported"},
            {**self.document, "metadata": {"id": "other"}},
            {**self.document, "messages": [{"role": "assistant", "text": self.wrapper(self.file)}]},
            {**self.document, "messages": [{"role": "user", "text": "Please read " + str(self.file)}]},
            {**self.document, "messages": [{"role": "user", "text": self.wrapper(self.base / "other.txt")}]},
            {**self.document, "messages": [{"role": "user", "text": self.wrapper(self.file).replace("## My request:", "")}]},
            {**self.document, "messages": [{"role": "user", "text": "Example:\n" + self.wrapper(self.file)}]},
            {**self.document, "messages": [{"role": "user", "text": "# Files pasted by the user:\n\n## My request:\n" + "## Example: " + str(self.file)}]},
            {**self.document, "messages": [{"role": "user", "text": "# Files pasted by the user:\n\n```text\n## Example: " + str(self.file) + "\n```\n\n## My request:\n"}]},
        ]
        for document in variants:
            self.change_source(document)
            with self.subTest(document=document), self.assertRaises(ValueError):
                self.import_file()

    def test_readable_names_reject_traversal_reserved_and_noncanonical_forms(self):
        for name in ["../outside.txt", "folder/file.txt", ".hidden", "index.md", "log.txt", "transcript.md",
                     "credentials.json", "recovery.agekey", "CON.txt", "name.TXT", "A title.txt", "trailing.", ""]:
            with self.subTest(name=name), self.assertRaises(ValueError):
                self.import_file(name=name)

    def test_changed_content_sensitive_credentials_and_binary_are_rejected(self):
        with self.assertRaisesRegex(ValueError, "digest changed"):
            self.import_file(file_sha256="0" * 64)
        for data in (b"pc_sensitivity: private\nOwner note.\n", b"My medical history.\n",
                     b"ghp_" + b"A" * 32, b"\x00\xff\x01"):
            self.file.write_bytes(data)
            with self.subTest(data=data), self.assertRaisesRegex(ValueError, "sensitivity"):
                self.import_file(file_sha256=digest(data))

    def test_credential_source_filename_is_excluded_even_with_plain_content(self):
        original = self.base / "credentials.json"
        original.write_bytes(b"{}")
        self.document["messages"][0]["text"] = self.wrapper(original)
        self.change_source(self.document)
        with self.assertRaisesRegex(ValueError, "Credential"):
            self.import_file(file_source=str(original), file_sha256=digest(b"{}"))

    def test_sensitive_source_metadata_cannot_be_covertly_republished(self):
        self.binding["source_id"] = "My medical history"
        self.document["metadata"]["id"] = self.binding["source_id"]
        self.change_source(self.document)
        with self.assertRaisesRegex(ValueError, "sensitivity"):
            self.import_file()

    def test_symlink_hardlink_and_nonregular_sources_are_rejected(self):
        self.file.unlink()
        target = self.base / "target.txt"
        target.write_bytes(self.data)
        self.file.symlink_to(target)
        with self.assertRaisesRegex(ValueError, "Symlink"):
            self.import_file()
        self.file.unlink()
        os.link(target, self.file)
        with self.assertRaisesRegex(ValueError, "boundary"):
            self.import_file()
        self.file.unlink()
        os.mkfifo(self.file)
        with self.assertRaisesRegex(ValueError, "regular"):
            self.import_file()

    def test_oversize_and_changed_read_are_rejected(self):
        with patch.object(attachments, "MAX_FILE_BYTES", len(self.data) - 1):
            with self.assertRaisesRegex(ValueError, "bound"):
                self.import_file()
        original = os.fstat
        calls = 0
        def changed(fd):
            nonlocal calls
            calls += 1
            value = original(fd)
            if calls == 3:
                fields = {key: getattr(value, key) for key in attachments._STAT_FIELDS}
                fields["st_ctime_ns"] += 1
                return SimpleNamespace(**fields)
            return value
        with patch.object(attachments.os, "fstat", side_effect=changed):
            with self.assertRaisesRegex(ValueError, "changed during read"):
                self.import_file()

    def test_existing_authored_target_and_index_collisions_fail_without_mutation(self):
        for path in (self.destination, self.index, self.destination.upper(),
                     "conversations/garden-task/files", self.destination + "/nested.md"):
            files = {**self.files, path: b"Preserve this authored file.\n"}
            before = dict(files)
            with self.subTest(path=path), self.assertRaisesRegex(ValueError, "collides"):
                attachments.attach_files(files, self.registry, [self.binding])
            self.assertEqual(files, before)

    def test_retained_file_index_or_source_edits_stop_without_overwrite(self):
        first = self.import_file()
        for path in (self.destination, self.index, self.source):
            edited = {**first["files"], path: first["files"][path] + b"\nOwner edit.\n"}
            before = dict(edited)
            with self.subTest(path=path), self.assertRaises(ValueError):
                attachments.attach_files(edited, first["registry"])
            self.assertEqual(edited, before)
        for path in (self.destination, self.index, self.source):
            missing = dict(first["files"])
            del missing[path]
            with self.subTest(missing=path), self.assertRaises(ValueError):
                attachments.attach_files(missing, first["registry"])

    def test_duplicate_conflicting_and_malformed_ownership_rejected(self):
        with self.assertRaisesRegex(ValueError, "Duplicate"):
            attachments.attach_files(self.files, self.registry, [self.binding, self.binding])
        first = self.import_file()
        altered = {**self.binding, "file_sha256": "0" * 64}
        with self.assertRaisesRegex(ValueError, "ownership changed"):
            attachments.attach_files(first["files"], first["registry"], [altered])
        for ownership in (None, {}, {"format": attachments.FORMAT, "files": {}, "indexes": {self.index: {}}}):
            registry = {**self.registry, "conversation_files": ownership}
            with self.subTest(ownership=ownership), self.assertRaises(ValueError):
                attachments.attach_files(self.files, registry)

    def test_parent_absence_and_wrong_registry_path_rejected(self):
        for registry in ({"conversations": {}}, {"conversations": {digest(self.source_id): {"path": "persona/not-a-conversation.md"}}}):
            with self.subTest(registry=registry), self.assertRaises(ValueError):
                attachments.attach_files(self.files, registry, [self.binding])
        del self.files[self.parent]
        with self.assertRaisesRegex(ValueError, "parent note is missing"):
            self.import_file()

    def test_duplicate_source_json_keys_are_rejected(self):
        original = self.files[self.source]
        self.files[self.source] = original[:-1] + b', "messages": []}'
        self.binding["source_sha256"] = digest(self.files[self.source])
        with self.assertRaisesRegex(ValueError, "Duplicate"):
            self.import_file()

    def test_ambiguous_repeated_attachment_reference_is_rejected(self):
        text = self.wrapper(self.file)
        self.document["messages"][0]["text"] = text.replace("## My request:", "## Second label: " + str(self.file) + "\n\n## My request:")
        self.change_source(self.document)
        with self.assertRaisesRegex(ValueError, "exact captured"):
            self.import_file()

    def test_display_label_code_punctuation_is_not_attachment_content(self):
        for label in ('"Pasted text: ```text Synthetic handoff…"', '"Pasted `garden` notes…"'):
            self.document["messages"][0]["text"] = self.wrapper(self.file).replace('"Synthetic garden handoff…"', label)
            self.change_source(self.document)
            result = self.import_file()
            self.assertEqual(result["files"][self.destination], self.data)

    def test_changed_registry_destination_requires_explicit_reconciliation(self):
        first = self.import_file()
        changed = deepcopy(first["registry"])
        changed["conversations"][digest(self.source_id)]["path"] = "conversations/other-task/other-task.md"
        files = {**first["files"], "conversations/other-task/other-task.md": self.files[self.parent]}
        with self.assertRaisesRegex(ValueError, "Retained conversation file changed"):
            attachments.attach_files(files, changed)

    def test_limits_and_invalid_api_shapes(self):
        for files, registry, bindings in (([], self.registry, []), (self.files, [], []),
                                          (self.files, self.registry, {}), (self.files, self.registry, [None])):
            with self.subTest(files=type(files), registry=type(registry), bindings=bindings), self.assertRaises(ValueError):
                attachments.attach_files(files, registry, bindings)
        with patch.object(attachments, "MAX_FILES", 1), self.assertRaises(ValueError):
            self.import_file()
        with patch.object(attachments, "MAX_TOTAL_BYTES", 1), self.assertRaises(ValueError):
            self.import_file()


if __name__ == "__main__":
    unittest.main()
