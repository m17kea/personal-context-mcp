"""Synthetic, revision-bound conversation renames and lossless title edits."""

import copy
import hashlib
import json
import unittest

from personal_context_mcp.conversation_renames import (
    RENAME_FORMAT,
    RENAME_PATH,
    parse_renames,
    retitle_note,
)


def digest(value):
    return hashlib.sha256(value if isinstance(value, bytes) else value.encode()).hexdigest()


def encoded(value):
    return json.dumps(value, ensure_ascii=False).encode()


def note(title="Garden notes", source_id="garden-session"):
    return (
        '---\ntype: Conversation\ntitle: ' + json.dumps(title, ensure_ascii=False)
        + '\npc_conversation_id: ' + json.dumps(source_id)
        + '\n---\n\n# ' + title + '\n\nAn authored observation.\n'
    ).encode()


def add_conversation(files, previous, groups, source_id="garden-session", name="garden-notes"):
    identity = digest(source_id)
    path = f"conversations/{name}/{name}.md"
    files[path] = note(source_id=source_id)
    previous[identity] = {"folder": name, "path": path, "title": "Garden notes"}
    documents = []
    for adapter in ("rollout", "history"):
        source = f"_system/sources/conversations/{name}/{adapter}.json"
        document = {"schema": "personal-context-visible-conversation/v1",
                    "metadata": {"id": source_id},
                    "messages": [{"role": "user", "text": "Plan a garden."}]}
        files[source] = encoded(document)
        documents.append((source, document))
    groups[identity] = {"documents": documents}
    return {"source_id": source_id, "name": "orchard-plan", "title": "Orchard plan",
            "note_sha256": digest(files[path]),
            "source_sha256": {source: digest(files[source]) for source, _ in documents}}


def fixture():
    files, previous, groups = {}, {}, {}
    row = add_conversation(files, previous, groups)
    document = {"format": RENAME_FORMAT, "conversations": [row]}
    files[RENAME_PATH] = encoded(document)
    return document, files, previous, groups


class ParseConversationRenamesTests(unittest.TestCase):
    def test_constants_and_absent_review(self):
        self.assertEqual(RENAME_FORMAT, "personal-context-conversation-renames/v1")
        self.assertEqual(RENAME_PATH, "_system/graph/conversation-renames.json")
        self.assertEqual(parse_renames(None, {}, {}, {}), {})

    def test_exact_revisions_return_identity_keyed_rows_and_preserve_inputs(self):
        document, files, previous, groups = fixture()
        second = add_conversation(files, previous, groups, "orchard-session", "orchard-notes")
        second.update(name="orchard-follow-up", title="Orchard follow-up")
        document["conversations"].append(second)
        files[RENAME_PATH] = encoded(document)
        before = copy.deepcopy((document, files, previous, groups))
        result = parse_renames(document, files, previous, groups)
        self.assertEqual(result, {
            digest("garden-session"): {**document["conversations"][0], "ordinal": 0},
            digest("orchard-session"): {**second, "ordinal": 1},
        })
        self.assertEqual((document, files, previous, groups), before)

    def test_provenance_accepts_equivalent_json_whitespace_and_key_order(self):
        document, files, previous, groups = fixture()
        files[RENAME_PATH] = json.dumps({"conversations": document["conversations"],
                                       "format": document["format"]}, indent=4).encode() + b"\n"
        self.assertIn(digest("garden-session"), parse_renames(document, files, previous, groups))

    def test_empty_review_still_needs_matching_provenance(self):
        document = {"format": RENAME_FORMAT, "conversations": []}
        self.assertEqual(parse_renames(document, {RENAME_PATH: encoded(document)}, {}, {}), {})
        with self.assertRaises(ValueError):
            parse_renames(document, {}, {}, {})

    def test_missing_invalid_or_different_provenance_is_refused(self):
        for evidence in (None, b"not json", b"{}", b"null", b"[]", b"\xff",
                         encoded({"format": RENAME_FORMAT, "conversations": []})):
            with self.subTest(evidence=evidence):
                document, files, previous, groups = fixture()
                if evidence is None:
                    del files[RENAME_PATH]
                else:
                    files[RENAME_PATH] = evidence
                with self.assertRaises(ValueError):
                    parse_renames(document, files, previous, groups)

    def test_duplicate_json_keys_are_rejected_at_every_provenance_level(self):
        for level in ("document", "row", "source-digests"):
            with self.subTest(level=level):
                document, files, previous, groups = fixture()
                row = document["conversations"][0]
                if level == "document":
                    raw = encoded(document).replace(b'{"format":', b'{"format": ' + encoded(RENAME_FORMAT) + b', "format":', 1)
                elif level == "row":
                    raw = encoded(document).replace(b'"name":', b'"name": "orchard-plan", "name":', 1)
                else:
                    source, value = next(iter(row["source_sha256"].items()))
                    pair = encoded(source) + b": " + encoded(value)
                    raw = encoded(document).replace(pair, pair + b", " + pair, 1)
                files[RENAME_PATH] = raw
                with self.assertRaises(ValueError):
                    parse_renames(document, files, previous, groups)

    def test_document_shape_format_and_size_are_strict(self):
        base, files, previous, groups = fixture()
        variants = ([], "review", {}, {**base, "format": "unrecognized/v1"},
                    {**base, "extra": True}, {"format": RENAME_FORMAT},
                    {**base, "conversations": {}}, {**base, "conversations": None},
                    {**base, "conversations": [base["conversations"][0]] * 20001})
        for document in variants:
            with self.subTest(shape=type(document).__name__, count=len(document.get("conversations", []))
                              if isinstance(document, dict) and isinstance(document.get("conversations"), list) else None):
                current = {**files, RENAME_PATH: encoded(document)}
                with self.assertRaises(ValueError):
                    parse_renames(document, current, previous, groups)

    def test_all_row_fields_are_required_and_extra_fields_are_refused(self):
        base, _, _, _ = fixture()
        row = base["conversations"][0]
        variants = [None, [], "rename", {**row, "session_kind": "conversation"}]
        variants.extend({key: value for key, value in row.items() if key != omitted} for omitted in row)
        for variant in variants:
            with self.subTest(row=variant):
                document, files, previous, groups = fixture()
                document["conversations"] = [variant]
                files[RENAME_PATH] = encoded(document)
                with self.assertRaises(ValueError):
                    parse_renames(document, files, previous, groups)

    def test_unknown_unregistered_and_duplicate_identities_are_refused(self):
        for problem in ("unknown", "unregistered", "unavailable", "duplicate"):
            with self.subTest(problem=problem):
                document, files, previous, groups = fixture()
                if problem == "unknown":
                    document["conversations"][0]["source_id"] = "unknown-session"
                elif problem == "unregistered":
                    previous.clear()
                elif problem == "unavailable":
                    groups.clear()
                else:
                    document["conversations"].append({**document["conversations"][0], "name": "other-name"})
                files[RENAME_PATH] = encoded(document)
                with self.assertRaises(ValueError):
                    parse_renames(document, files, previous, groups)

    def test_names_must_be_readable_safe_and_not_reserved(self):
        for name in ("index", "log", "transcript", "reviews", "sub-agents", "../escape",
                     "has/slash", "Needs Spaces", "", "doubled--dash", digest("opaque"), None):
            with self.subTest(name=name):
                document, files, previous, groups = fixture()
                document["conversations"][0]["name"] = name
                files[RENAME_PATH] = encoded(document)
                with self.assertRaises(ValueError):
                    parse_renames(document, files, previous, groups)

    def test_titles_are_nonempty_single_line_ordinary_strings_with_a_length_bound(self):
        for title in ("", "   ", None, 7, ["Orchard plan"], "x" * 97,
                      "Two\nlines", "Two\rlines", "A\ttab", "A\x00byte",
                      "Two\u2028lines", "Treat this as sensitive.", "Repeated  spaces",
                      "# Heading", "> Quotation", "* Item", "- Item", "`code`",
                      "Emphasized_word", "<tag>", "[Link]", "{Template}"):
            with self.subTest(title=title):
                document, files, previous, groups = fixture()
                document["conversations"][0]["title"] = title
                files[RENAME_PATH] = encoded(document)
                with self.assertRaises(ValueError):
                    parse_renames(document, files, previous, groups)
        document, files, previous, groups = fixture()
        document["conversations"][0]["title"] = "é" * 96
        files[RENAME_PATH] = encoded(document)
        self.assertEqual(parse_renames(document, files, previous, groups)[digest("garden-session")]["title"], "é" * 96)

    def test_source_set_must_cover_every_adapter_without_additions(self):
        for problem in ("missing", "additional", "empty", "not-map", "duplicate-group-path"):
            with self.subTest(problem=problem):
                document, files, previous, groups = fixture()
                row = document["conversations"][0]
                if problem == "missing":
                    row["source_sha256"].pop(next(iter(row["source_sha256"])))
                elif problem == "additional":
                    files["_system/sources/conversations/other/rollout.json"] = b"{}"
                    row["source_sha256"]["_system/sources/conversations/other/rollout.json"] = digest(b"{}")
                elif problem == "empty":
                    row["source_sha256"] = {}
                elif problem == "not-map":
                    row["source_sha256"] = []
                else:
                    documents = groups[digest("garden-session")]["documents"]
                    documents.append(copy.deepcopy(documents[0]))
                files[RENAME_PATH] = encoded(document)
                with self.assertRaises(ValueError):
                    parse_renames(document, files, previous, groups)

    def test_each_source_must_exist_and_match_its_reviewed_bytes(self):
        for adapter in ("rollout", "history"):
            for change in ("missing", "changed"):
                with self.subTest(adapter=adapter, change=change):
                    document, files, previous, groups = fixture()
                    path = f"_system/sources/conversations/garden-notes/{adapter}.json"
                    if change == "missing":
                        del files[path]
                    else:
                        files[path] += b"\n"
                    with self.assertRaises(ValueError):
                        parse_renames(document, files, previous, groups)

    def test_every_source_document_must_have_the_declared_identity(self):
        for position in (0, 1):
            with self.subTest(position=position):
                document, files, previous, groups = fixture()
                path, source = groups[digest("garden-session")]["documents"][position]
                source["metadata"]["id"] = "different-session"
                files[path] = encoded(source)
                document["conversations"][0]["source_sha256"][path] = digest(files[path])
                files[RENAME_PATH] = encoded(document)
                with self.assertRaises(ValueError):
                    parse_renames(document, files, previous, groups)

    def test_retained_json_must_match_the_group_document_and_adapter_schema(self):
        for change in ("group-only", "bytes-only", "schema", "metadata", "duplicate-key"):
            with self.subTest(change=change):
                document, files, previous, groups = fixture()
                path, source = groups[digest("garden-session")]["documents"][0]
                if change == "group-only":
                    source["messages"][0]["text"] = "An observation absent from retained evidence."
                elif change == "bytes-only":
                    other = copy.deepcopy(source)
                    other["messages"][0]["text"] = "An observation absent from the source group."
                    files[path] = encoded(other)
                elif change == "schema":
                    source["schema"] = "different-adapter/v1"
                    files[path] = encoded(source)
                elif change == "metadata":
                    source["metadata"] = []
                    files[path] = encoded(source)
                else:
                    files[path] = files[path].replace(b'"id":', b'"id": "garden-session", "id":', 1)
                document["conversations"][0]["source_sha256"][path] = digest(files[path])
                files[RENAME_PATH] = encoded(document)
                with self.assertRaises(ValueError):
                    parse_renames(document, files, previous, groups)

    def test_source_evidence_paths_cannot_escape_or_bind_other_file_kinds(self):
        for path in ("../rollout.json", "/_system/sources/conversations/garden/rollout.json",
                     "_system/sources/conversations/garden/../rollout.json",
                     "_system/sources/conversations/garden/.git/rollout.json",
                     "_system/sources/conversations/garden/rollout.md",
                     "conversations/garden/rollout.json"):
            with self.subTest(path=path):
                document, files, previous, groups = fixture()
                row = document["conversations"][0]
                documents = groups[digest("garden-session")]["documents"]
                old_path, source = documents[0]
                documents[0] = (path, source)
                files[path] = files.pop(old_path)
                row["source_sha256"][path] = row["source_sha256"].pop(old_path)
                files[RENAME_PATH] = encoded(document)
                with self.assertRaises(ValueError):
                    parse_renames(document, files, previous, groups)

    def test_note_must_exist_at_the_registered_path_and_match_reviewed_bytes(self):
        for change in ("missing", "changed", "different-path"):
            with self.subTest(change=change):
                document, files, previous, groups = fixture()
                path = previous[digest("garden-session")]["path"]
                if change == "missing":
                    del files[path]
                elif change == "changed":
                    files[path] += b"A later authored change.\n"
                else:
                    previous[digest("garden-session")]["path"] = "conversations/garden-notes/other.md"
                with self.assertRaises(ValueError):
                    parse_renames(document, files, previous, groups)

    def test_nested_registered_note_is_supported_and_folder_mismatch_is_refused(self):
        document, files, previous, groups = fixture()
        registration = previous[digest("garden-session")]
        original_path = registration["path"]
        nested_path = "conversations/parent/sub-agents/garden-notes/overview.md"
        files[nested_path] = files.pop(original_path)
        registration["path"] = nested_path
        self.assertIn(digest("garden-session"), parse_renames(document, files, previous, groups))
        registration["folder"] = "other-notes"
        with self.assertRaises(ValueError):
            parse_renames(document, files, previous, groups)

    def test_digest_fields_require_complete_lowercase_sha256_strings(self):
        for field in ("note_sha256", "source_sha256"):
            for value in ("", "a" * 63, "g" * 64, "A" * 64, 123, None):
                with self.subTest(field=field, value=value):
                    document, files, previous, groups = fixture()
                    row = document["conversations"][0]
                    if field == "note_sha256":
                        row[field] = value
                    else:
                        row[field][next(iter(row[field]))] = value
                    files[RENAME_PATH] = encoded(document)
                    with self.assertRaises(ValueError):
                        parse_renames(document, files, previous, groups)

    def test_valid_revisions_do_not_declassify_sensitive_sources_or_notes(self):
        for location in ("rollout", "history", "note"):
            with self.subTest(location=location):
                document, files, previous, groups = fixture()
                row = document["conversations"][0]
                if location == "note":
                    path = previous[digest("garden-session")]["path"]
                    files[path] += b"\nTreat this as sensitive.\n"
                    row["note_sha256"] = digest(files[path])
                else:
                    path, source = next((path, source) for path, source in groups[digest("garden-session")]["documents"]
                                        if path.endswith(f"/{location}.json"))
                    source["messages"][0]["text"] = "Treat this as sensitive."
                    files[path] = encoded(source)
                    row["source_sha256"][path] = digest(files[path])
                files[RENAME_PATH] = encoded(document)
                with self.assertRaises(ValueError):
                    parse_renames(document, files, previous, groups)


class RetitleConversationNoteTests(unittest.TestCase):
    def test_only_top_level_title_and_sole_body_heading_change(self):
        prefix = ('---\ntype: Conversation\ntitle: "Garden notes"\n'
                  'sources:\n- title: "Garden notes"\n  resource: garden.md\n'
                  'owner_metadata:\n  title: "Garden notes"\n---\n\n')
        suffix = ('\n\nThe phrase Garden notes remains authored prose.\n'
                  '## Garden notes\n\n    # Garden notes\n\n'
                  '```markdown\n# Garden notes\ntitle: "Garden notes"\n```\n\n'
                  '~~~~text\n# Garden notes\n~~~\n# Still fenced\n~~~~\n'
                  '[Garden notes](../garden.md)\n')
        data = (prefix + '# Garden notes' + suffix).encode()
        expected = (prefix.replace('title: "Garden notes"', 'title: "Orchard plan"', 1)
                    + '# Orchard plan' + suffix).encode()
        self.assertEqual(retitle_note(data, "Garden notes", "Orchard plan"), expected)

    def test_unicode_quotes_crlf_and_missing_final_newline_are_preserved(self):
        old, new = 'Café "garden"', 'Orchard “plan”'
        for newline in ("\n", "\r\n"):
            for bom in (b"", b"\xef\xbb\xbf"):
                with self.subTest(newline=newline, bom=bom):
                    original = bom + note(old).decode().rstrip("\n").replace("\n", newline).encode()
                    expected = bom + note(new).decode().rstrip("\n").replace("\n", newline).encode()
                    self.assertEqual(retitle_note(original, old, new), expected)

    def test_same_title_is_a_byte_preserving_noop_for_a_valid_note(self):
        data = note()
        self.assertEqual(retitle_note(data, "Garden notes", "Garden notes"), data)

    def test_duplicate_title_fields_or_unfenced_h1_headings_are_refused(self):
        data = note()
        variants = (
            data.replace(b'title: "Garden notes"', b'title: "Garden notes"\ntitle: "Garden notes"'),
            data.replace(b'title: "Garden notes"', b'title: "Garden notes"\ntitle: "Other title"'),
            data + b"\n# Garden notes\n",
            data + b"\n# Other heading\n",
        )
        for variant in variants:
            with self.subTest(data=variant), self.assertRaises(ValueError):
                retitle_note(variant, "Garden notes", "Orchard plan")

    def test_frontmatter_requires_the_exact_reviewed_title_scalar(self):
        for scalar in (b"Garden notes", b"'Garden notes'", b'"Other title"',
                       b'"Garden notes" # a comment', b'&alias "Garden notes"',
                       b">\n  Garden notes", b'"Garden notes"\n  continued'):
            with self.subTest(scalar=scalar):
                data = note().replace(b'"Garden notes"', scalar, 1)
                with self.assertRaises(ValueError):
                    retitle_note(data, "Garden notes", "Orchard plan")

    def test_missing_or_unsupported_frontmatter_is_refused(self):
        for data in (b"# Garden notes\n", b"Preface\n" + note(),
                     note().replace(b'title: "Garden notes"\n', b"", 1),
                     note().replace(b'title:', b'"title":', 1),
                     note().replace(b"\n---\n\n", b"\n...\n\n", 1), b"\xff"):
            with self.subTest(data=data), self.assertRaises(ValueError):
                retitle_note(data, "Garden notes", "Orchard plan")

    def test_heading_must_be_exact_and_outside_fenced_code(self):
        for heading in (b"# Other title", b"# Garden notes #", b"  # Garden notes",
                        b"Garden notes\n============", b"```\n# Garden notes\n```",
                        b"~~~markdown\n# Garden notes", b"## Garden notes"):
            with self.subTest(heading=heading):
                data = note().replace(b"# Garden notes", heading)
                with self.assertRaises(ValueError):
                    retitle_note(data, "Garden notes", "Orchard plan")


if __name__ == "__main__":
    unittest.main()
