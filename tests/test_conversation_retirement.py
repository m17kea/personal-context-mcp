"""Removing an empty legacy section must not discard conversation evidence."""

import copy
import hashlib
import json
from pathlib import Path
import tempfile
import unittest

from personal_context_mcp import canonical_context as canonical
from personal_context_mcp import conversation_retirement as retirement
from personal_context_mcp import section_commands
from personal_context_mcp import selective_export as transport
from personal_context_mcp.canonical_migration import _load
from personal_context_mcp.plugin_runtime import requirement_document


SECTIONS = ("persona", "agents", "projects", "repositories", "tasks", "decisions", "conversations")
NAV = b"- [Conversations](conversations/index.md)\n"
EMPTY_INDEX = (
    "# Conversations\n\nCanonical records maintained through the Personal Context plugin.\n\n"
    "Sensitive records are available in the separate private Markdown vault.\n\n"
    "[Personal Context](../index.md)\n").encode()


def note(section="persona", kind="Preference", identity="preference:work-style", body="# Work style\n\nKeep authored prose.\n", **metadata):
    return canonical.render_note({"type": kind, "title": "Synthetic note", "pc_schema_version": 2,
                                  "pc_id": identity, "pc_section": section, "pc_sensitivity": "ordinary",
                                  "owner_extension": {"confidence": "unverified", "values": [None, 5, False]},
                                  **metadata}, body)


def fixture():
    root = b'---\nokf_version: "0.2"\nowner_note: Keep root metadata\n---\n# Synthetic context\n\nKeep this authored introduction.\n\n'
    root += b"- [Persona](persona/index.md)\n" + NAV + b"\nKeep this authored conclusion.\n"
    files = {"index.md": root,
             ".metadata/plugin-requirements.json": json.dumps(requirement_document(capabilities=["canonical-okf-v1", "selective-export-v2"])).encode(),
             "persona/work-style.md": note()}
    files.update({section + "/index.md": ("# " + section.capitalize() + "\n").encode() for section in SECTIONS})
    files["conversations/index.md"] = EMPTY_INDEX
    return files


def review(files):
    return {path: hashlib.sha256(files[path]).hexdigest() for path in ("index.md", "conversations/index.md")}


class FakeCipher:
    """Synthetic framing, not encryption or authentication."""
    recipient = "age1" + "q" * 58

    def encrypt(self, data):
        return b"SYNTHETIC:" + data[::-1]

    def decrypt(self, data):
        if not data.startswith(b"SYNTHETIC:"):
            raise ValueError("invalid synthetic frame")
        return data[10:][::-1]


class ConversationRetirementTests(unittest.TestCase):
    def retire(self, files, protected=()):
        return retirement.retire_files(files, protected_paths=protected, reviewed_replacements=review(files))

    def test_retirement_changes_only_section_index_root_nav_and_capability(self):
        files = fixture()
        original = copy.deepcopy(files)
        result = self.retire(files)
        self.assertEqual(original, files)
        self.assertEqual(["conversations/index.md"], result["removed"])
        self.assertNotIn("conversations/index.md", result["files"])
        self.assertEqual(original["index.md"].replace(NAV, b""), result["files"]["index.md"])
        for path, data in original.items():
            if path not in ("conversations/index.md", "index.md", ".metadata/plugin-requirements.json"):
                self.assertEqual(data, result["files"][path], path)
        old_requirement = json.loads(files[".metadata/plugin-requirements.json"])
        new_requirement = json.loads(result["files"][".metadata/plugin-requirements.json"])
        old_requirement["required_capabilities"].append("distilled-context-v1")
        self.assertEqual(old_requirement, new_requirement)
        self.assertTrue(result["validation"]["valid"])

    def test_already_retired_store_is_byte_stable_without_reusing_old_review(self):
        first = self.retire(fixture())
        second = retirement.retire_files(first["files"], protected_paths=first["protected_paths"])
        self.assertEqual(first["files"], second["files"])
        self.assertEqual(first["protected_paths"], second["protected_paths"])
        self.assertEqual([], second["removed"])

    def test_unreviewed_partial_and_stale_approval_all_fail_closed(self):
        files = fixture()
        complete = review(files)
        for approvals in (None, {}, {"index.md": complete["index.md"]},
                          {"conversations/index.md": complete["conversations/index.md"]},
                          {**complete, "index.md": "0" * 64},
                          {**complete, "conversations/index.md": "0" * 64}):
            with self.subTest(approvals=approvals):
                before = copy.deepcopy(files)
                with self.assertRaises(ValueError):
                    retirement.retire_files(files, reviewed_replacements=approvals)
                self.assertEqual(before, files)

    def test_full_conversation_record_cannot_be_removed_even_with_exact_review(self):
        files = fixture()
        files["conversations/garden-task.md"] = note("conversations", "Conversation", "conversation:garden",
                                                     "# Garden task\n\nActual conversation evidence.\n")
        approvals = review(files)
        approvals["conversations/garden-task.md"] = hashlib.sha256(files["conversations/garden-task.md"]).hexdigest()
        before = copy.deepcopy(files)
        with self.assertRaises(ValueError):
            retirement.retire_files(files, reviewed_replacements=approvals)
        self.assertEqual(before, files)

    def test_unindexed_nested_conversation_evidence_is_not_treated_as_empty(self):
        files = fixture()
        files["conversations/task/context.md"] = note("conversations", "Reference", "conversations:task:context", "Keep source evidence.\n")
        with self.assertRaises(ValueError):
            self.retire(files)

    def test_authored_index_paragraph_suffix_and_frontmatter_are_not_boilerplate(self):
        for data in (EMPTY_INDEX + b"\nOwner-authored history must survive.\n",
                     EMPTY_INDEX.replace(b"through the Personal Context plugin.", b"through the Personal Context plugin. Owner-specific note."),
                     b"---\nowner_annotation: Retain this important context\n---\n" + EMPTY_INDEX):
            with self.subTest(data=data):
                files = fixture()
                files["conversations/index.md"] = data
                with self.assertRaises(ValueError):
                    self.retire(files)

    def test_other_markdown_or_source_links_to_retired_index_fail_without_stripping(self):
        for extra in (note(body="# Work style\n\n[Historical reference](../conversations/index.md)\n"),
                      note(sources=[{"id": "history", "resource": "conversations/index.md"}])):
            with self.subTest(extra=extra):
                files = fixture()
                files["persona/work-style.md"] = extra
                before = copy.deepcopy(files)
                with self.assertRaises(ValueError):
                    self.retire(files)
                self.assertEqual(before, files)

    def test_nonstandard_authored_root_navigation_cannot_be_silently_rewritten(self):
        files = fixture()
        files["index.md"] = files["index.md"].replace(NAV, b"- [My important archive](conversations/index.md)\n")
        before = copy.deepcopy(files)
        with self.assertRaises(ValueError):
            self.retire(files)
        self.assertEqual(before, files)

    def test_root_navigation_example_inside_fence_is_authored_content_not_navigation(self):
        files = fixture()
        example = b"\n## Historical syntax example\n\n```markdown\n" + NAV + b"```\n"
        files["index.md"] += example
        result = self.retire(files)
        self.assertEqual(files["index.md"].replace(NAV, b"", 1), result["files"]["index.md"])
        self.assertIn(example, result["files"]["index.md"])

    def test_protected_nonconversation_note_stays_byte_identical_and_protected(self):
        files = fixture()
        files["persona/quiet-preference.md"] = note(identity="preference:quiet", pc_sensitivity="sensitive", body="# Quiet preference\n\nExact private body.\n")
        protected = {"persona/quiet-preference.md"}
        result = self.retire(files, protected)
        self.assertEqual(protected, result["protected_paths"])
        self.assertEqual(files["persona/quiet-preference.md"], result["files"]["persona/quiet-preference.md"])

    def _source(self, base, files, protected=()):
        inputs = base / "inputs"
        inputs.mkdir(mode=0o700)
        entries = []
        for ordinal, (path, data) in enumerate(files.items()):
            source = inputs / str(ordinal)
            source.write_bytes(data)
            source.chmod(0o600)
            entries.append({"source": source, "path": path, "group": "synthetic",
                            "sensitivity": "sensitive" if path in protected else "ordinary"})
        repository = base / "source"
        transport.export_files(entries, repository, FakeCipher())
        review_path = base / "review.json"
        review_path.write_text(json.dumps({"format": "personal-context-conversation-retirement-review/v1", "replacements": review(files)}))
        review_path.chmod(0o600)
        return repository, review_path

    def test_legacy_export_remains_readable_new_six_section_roundtrip_and_source_unchanged(self):
        files = fixture()
        private = "persona/quiet-preference.md"
        files[private] = note(identity="preference:quiet", pc_sensitivity="sensitive", body="Exact private body.\n")
        with tempfile.TemporaryDirectory() as temporary:
            base = Path(temporary)
            source, review_path = self._source(base, files, {private})
            before = {p.relative_to(source).as_posix(): p.read_bytes() for p in source.rglob("*") if p.is_file()}
            self.assertTrue(section_commands.check(source, FakeCipher())["valid"])
            destination = base / "candidate"
            result = retirement.prepare_retirement(source, destination, FakeCipher(), review=review_path)
            self.assertFalse(result["source_modified"])
            self.assertFalse(result["published"])
            self.assertTrue(section_commands.check(destination, FakeCipher())["valid"])
            actual, protected = _load(destination, FakeCipher())
            self.assertEqual({private}, protected)
            self.assertEqual(files[private], actual[private])
            self.assertEqual(6, sum(section + "/index.md" in actual for section in SECTIONS))
            self.assertFalse((destination / "conversations").exists())
            restored = base / "restored"
            transport.import_files(destination, restored, FakeCipher())
            self.assertEqual(actual, {p.relative_to(restored).as_posix(): p.read_bytes() for p in restored.rglob("*") if p.is_file()})
            self.assertEqual(before, {p.relative_to(source).as_posix(): p.read_bytes() for p in source.rglob("*") if p.is_file()})
            self.assertTrue(section_commands.check(source, FakeCipher())["valid"])

    def test_prepare_rejects_stale_review_before_destination_publication(self):
        files = fixture()
        with tempfile.TemporaryDirectory() as temporary:
            base = Path(temporary)
            source, review_path = self._source(base, files)
            review_data = json.loads(review_path.read_text())
            review_data["replacements"]["index.md"] = "0" * 64
            review_path.write_text(json.dumps(review_data))
            destination = base / "candidate"
            with self.assertRaises(ValueError):
                retirement.prepare_retirement(source, destination, FakeCipher(), review=review_path)
            self.assertFalse(destination.exists())
            self.assertEqual(files, _load(source, FakeCipher())[0])


if __name__ == "__main__":
    unittest.main()
