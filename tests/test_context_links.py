"""Synthetic readable conversation naming and local Markdown link rewrites."""

import unittest

from personal_context_mcp.context_links import (
    MAX_FOLDER_BYTES, conversation_folders, readable_name, rewrite_links, validate_readable_name,
)


class ConversationFolderTests(unittest.TestCase):
    first = "a" * 64
    second = "b" * 64

    def test_readable_unicode_name_and_empty_title(self):
        result = conversation_folders({self.first: "Build Café / 東京 support!", self.second: " ... "})
        self.assertEqual(result[self.first], "build-café-東京-support")
        self.assertEqual(result[self.second], "untitled-conversation")

    def test_names_are_bounded_in_utf8_bytes_and_normalized(self):
        name = conversation_folders({self.first: "日本語 " * 100})[self.first]
        self.assertLessEqual(len(name.encode("utf-8")), MAX_FOLDER_BYTES)
        self.assertFalse(name.endswith("-"))
        self.assertEqual(validate_readable_name(name), name)
        self.assertEqual(conversation_folders({self.first: "Cafe\u0301"}),
                         conversation_folders({self.first: "Café"}))

    def test_collisions_need_review_instead_of_an_automatic_suffix(self):
        pairs = (("Same title", "Same title"), ("Same title", "SAME TITLE"),
                 ("Café", "Cafe\u0301"), ("Plan", "Ｐｌａｎ"),
                 ("a" * MAX_FOLDER_BYTES + " first", "a" * MAX_FOLDER_BYTES + " second"),
                 ("東京" * MAX_FOLDER_BYTES + " first", "東京" * MAX_FOLDER_BYTES + " second"))
        for first_title, second_title in pairs:
            for titles in ({self.first: first_title, self.second: second_title},
                           {self.second: second_title, self.first: first_title}):
                with self.subTest(titles=titles), self.assertRaisesRegex(ValueError, "review required"):
                    conversation_folders(titles)

    def test_reviewed_names_disambiguate_new_conversations(self):
        titles = {self.first: "Same title", self.second: "Same title"}
        reviewed = {self.first: "planning-the-prototype", self.second: "reviewing-the-prototype"}
        self.assertEqual(conversation_folders(titles, reviewed=reviewed), reviewed)
        self.assertEqual(conversation_folders(titles, reviewed={self.second: "second-discussion"}),
                         {self.first: "same-title", self.second: "second-discussion"})
        with self.assertRaisesRegex(ValueError, "review required"):
            conversation_folders(titles, reviewed={self.first: "chosen-name", self.second: "chosen-name"})

    def test_existing_names_survive_title_changes_and_reserve_other_ids(self):
        existing = {self.first: "original-title--" + "a" * 12,
                    self.second: "new-title"}
        third = "c" * 64
        titles = {self.first: "A completely different title", third: "Another title"}
        names = conversation_folders(titles, existing)
        self.assertEqual(names[self.first], existing[self.first])
        self.assertEqual(names[third], "another-title")
        self.assertNotIn(self.second, names)
        with self.assertRaisesRegex(ValueError, "review required"):
            conversation_folders({third: "New title"}, existing)
        with self.assertRaisesRegex(ValueError, "review required"):
            conversation_folders({third: "Different title"}, existing, reviewed={third: "new-title"})

    def test_repeat_import_and_title_changes_keep_reviewed_names(self):
        titles = {self.first: "First title", self.second: "Second title"}
        existing = conversation_folders(titles, reviewed={self.first: "reviewed-first-title"})
        self.assertEqual(conversation_folders(titles, existing), existing)
        self.assertEqual(conversation_folders({self.first: "Renamed by source", self.second: "Second title"},
                                              existing), existing)
        self.assertEqual(conversation_folders({self.first: "Renamed by source"}, existing,
                                              reviewed={self.first: "reviewed-first-title"}),
                         {self.first: "reviewed-first-title"})

    def test_review_cannot_rename_an_existing_conversation(self):
        for existing_name in ("original-title", "original-title--" + "a" * 12):
            with self.subTest(existing_name=existing_name), self.assertRaisesRegex(ValueError, "migration"):
                conversation_folders({self.first: "New title"}, {self.first: existing_name},
                                     reviewed={self.first: "new-title"})
        with self.assertRaisesRegex(ValueError, "migration"):
            conversation_folders({}, {self.first: "original-title"}, reviewed={self.first: "new-title"})

    def test_reviewed_names_are_validated_without_sanitizing(self):
        invalid = ("../escape", ".git", "_system", "con", "aux", "com1", "name/child",
                   "name\\child", "name.", "x\x00y", "", "name with spaces", "Capitalized",
                   "Cafe\u0301", "Ｐｌａｎ", "two--hyphens", "trailing-", "a" * (MAX_FOLDER_BYTES + 1),
                   "東" * (MAX_FOLDER_BYTES // 3 + 1), None, 123)
        for name in invalid:
            with self.subTest(name=name), self.assertRaises(ValueError):
                conversation_folders({self.first: "Title"}, reviewed={self.first: name})
        with self.assertRaisesRegex(ValueError, "supplied catalog"):
            conversation_folders({self.first: "Title"}, reviewed={self.second: "reviewed-title"})

    def test_existing_names_reserve_compatibility_equivalent_paths(self):
        for persisted in ("Ｐｌａｎ", "PLAN", "plan"):
            with self.subTest(persisted=persisted), self.assertRaisesRegex(ValueError, "review required"):
                conversation_folders({self.first: "Plan"}, {self.second: persisted})

    def test_unsafe_input_and_existing_collisions_rejected(self):
        for identity in ("../escape", "a" * 12, "A" * 64, 123):
            with self.subTest(identity=identity), self.assertRaises(ValueError):
                conversation_folders({identity: "Title"})
        for name in ("../escape", ".git", "_system", "CON", "name/child", "name\\child", "name.", "x\x00y"):
            with self.subTest(name=name), self.assertRaises(ValueError):
                conversation_folders({self.first: "Title"}, {self.first: name})
        with self.assertRaises(ValueError):
            conversation_folders({}, {self.first: "Same", self.second: "same"})
        with self.assertRaises(ValueError):
            conversation_folders({}, {self.first: "Plan", self.second: "Ｐｌａｎ"})
        with self.assertRaisesRegex(ValueError, "titles must be text"):
            conversation_folders({self.first: None}, {self.first: "existing-title"})
        for kwargs in ({"titles": []}, {"titles": {}, "existing": []}, {"titles": {}, "reviewed": []}):
            with self.subTest(kwargs=kwargs), self.assertRaises(ValueError):
                conversation_folders(**kwargs)

    def test_reserved_title_is_portable_and_no_traversal(self):
        self.assertEqual(conversation_folders({self.first: "CON"})[self.first], "conversation-con")
        self.assertEqual(conversation_folders({self.first: "../../A: B?"})[self.first], "a-b")
        self.assertEqual(readable_name("Build Café / 東京 support!"), "build-café-東京-support")
        self.assertEqual(validate_readable_name("reviewed-name"), "reviewed-name")


class MarkdownLinkTests(unittest.TestCase):
    old_folder = "conversations/" + "a" * 64
    new_folder = "conversations/design-a-plugin--" + "a" * 12

    def rewrite(self, text, old="projects/project.md", new=None, moves=None):
        result = rewrite_links(text.encode("utf-8"), old, new or old,
                               moves if moves is not None else {self.old_folder: self.new_folder})
        return result.decode("utf-8")

    def test_inline_image_reference_and_root_links_retain_titles_fragments(self):
        old = self.old_folder
        new = self.new_folder
        text = (f'[Task](../{old}/rollout.md#heading "Details")\n'
                f'![Attachment](/{old}/attachment.png)\n'
                f'[details]: ../{old}/rollout.md?raw=1#heading "Title"\n')
        self.assertEqual(self.rewrite(text), text.replace(old, new))

    def test_rebases_unmoved_target_when_document_moves(self):
        text = '[Project](../../projects/project.md)\n[Peer](peer.md)\n'
        result = self.rewrite(text, old="conversations/old/rollout.md", new="conversations/deeper/new/rollout.md", moves={})
        self.assertEqual(result, '[Project](../../../projects/project.md)\n[Peer](../../old/peer.md)\n')

    def test_directory_link_can_target_note_without_rewriting_descendants(self):
        text = f'[Task](../{self.old_folder}/)\n[Evidence](../{self.old_folder}/rollout.md)\n'
        canonical = self.new_folder + "/design-a-plugin.md"
        result = self.rewrite(text, moves={self.old_folder + "/": canonical,
                                          self.old_folder + "/rollout.md": self.new_folder + "/rollout.md"})
        self.assertEqual(result, f'[Task](../{canonical})\n[Evidence](../{self.new_folder}/rollout.md)\n')

    def test_longest_mapping_wins(self):
        text = "[Evidence](../conversations/old/evidence.md)"
        result = self.rewrite(text, moves={"conversations/old": "conversations/new",
                                          "conversations/old/evidence.md": "conversations/new/source.md"})
        self.assertEqual(result, "[Evidence](../conversations/new/source.md)")

    def test_external_fragment_and_code_examples_are_byte_identical(self):
        target = "../" + self.old_folder + "/rollout.md"
        text = (f'[Web](https://example.invalid/{target}) [Mail](mailto:test@example.invalid)\r\n'
                '[Section](#section) [Remote](//example.invalid/note.md)\r\n'
                f'`[Example]({target})`\r\n```markdown\r\n[Example]({target})\r\n```\r\n'
                f'~~~\r\n[Example]({target})\r\n~~~\r\n')
        self.assertEqual(self.rewrite(text), text)

    def test_links_after_code_are_still_rewritten(self):
        target = "../" + self.old_folder + "/rollout.md"
        text = f'``literal ` code [example]({target})`` [Actual]({target})\n'
        self.assertEqual(self.rewrite(text), text.rsplit(target, 1)[0] + "../" + self.new_folder + "/rollout.md)\n")

    def test_angle_links_spaces_unicode_and_balanced_parentheses(self):
        moves = {"notes/Old (design).md": "notes/Nouveau café (design).md"}
        text = '[A](<../notes/Old (design).md> "Title")\n[B](../notes/Old%20(design).md)\n'
        result = self.rewrite(text, moves=moves)
        self.assertEqual(result, '[A](<../notes/Nouveau%20café%20%28design%29.md> "Title")\n'
                                 '[B](../notes/Nouveau%20caf%C3%A9%20%28design%29.md)\n')

    def test_escaped_destination_punctuation(self):
        text = r'[A](../notes/old\(design\).md)'
        result = self.rewrite(text, moves={"notes/old(design).md": "notes/new.md"})
        self.assertEqual(result, "[A](../notes/new.md)")

    def test_link_closing_whitespace_is_preserved(self):
        text = '[A](../notes/old.md \n)'
        self.assertEqual(self.rewrite(text, moves={"notes/old.md": "notes/new.md"}),
                         '[A](../notes/new.md \n)')

    def test_yaml_resources_are_bundle_relative_or_explicit_document_relative(self):
        text = ('---\r\ntype: Reference\r\nsources:\r\n'
                f'  - resource: "{self.old_folder}/rollout.md" # provenance\r\n'
                f"  - resource: '../{self.old_folder}/rollout.md'\r\n"
                f'  - resource: {self.old_folder}/rollout.md\r\n---\r\n'
                f'resource: {self.old_folder}/rollout.md\r\n')
        result = self.rewrite(text)
        expected = text.replace(self.old_folder, self.new_folder, 3)
        self.assertEqual(result, expected)

    def test_no_changes_preserve_bom_and_original_bytes(self):
        text = '\ufeff---\r\ntype: Reference\r\n---\r\n[Unchanged](../notes/a.md)\r\n'
        self.assertEqual(self.rewrite(text), text)

    def test_unsafe_paths_fail_and_outside_bundle_links_are_untouched(self):
        text = '[Outside](../../outside.md)\n'
        self.assertEqual(self.rewrite(text, old="notes/note.md", new="moved/note.md"), text)
        for path in ("../outside.md", "/absolute.md", "notes/../note.md", "notes\\note.md"):
            with self.subTest(path=path), self.assertRaises(ValueError):
                rewrite_links(b"text", path, "notes/note.md", {})

    def test_escaped_bracket_and_non_link_text_are_untouched(self):
        target = "../" + self.old_folder + "/rollout.md"
        text = f'Unmatched]({target})\n\n\\[Escaped]({target})\n'
        self.assertEqual(self.rewrite(text), text)


if __name__ == "__main__":
    unittest.main()
