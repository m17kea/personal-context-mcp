"""Synthetic reviewed names and authored concept adoption; no private data."""

import hashlib
import json
import unittest

from personal_context_mcp.knowledge_graph import START, build_graph
from personal_context_mcp.graph_review import check_note_identity


REVIEW_PATH = "_system/graph/reviewed-concepts.json"
CATALOG_PATH = "_system/catalog/catalog.json"


def digest(value):
    return hashlib.sha256(value if isinstance(value, bytes) else value.encode()).hexdigest()


def encoded(value):
    return json.dumps(value, ensure_ascii=False).encode()


def conversation(files, session="garden-session", title="Plan the garden"):
    identity = digest(session)
    files[f"_system/sources/conversations/{identity}/rollout.json"] = encoded({
        "schema": "personal-context-visible-conversation/v1",
        "metadata": {"id": session},
        "messages": [{"role": "user", "text": title}],
    })
    files[f"conversations/{identity}/rollout.md"] = (
        b"---\ntype: Reference\ntitle: Captured conversation\n---\n\n" + title.encode() + b"\n"
    )
    return identity


def repository(seed="garden", name="Garden tools", project="garden"):
    return {"id": "repo-" + digest(seed), "name": name, "role": "project",
            "kind": "project", "project_id": project}


def catalog(files, rows):
    files[CATALOG_PATH] = encoded({"format": "personal-context-repository-catalog/v1", "repositories": rows})


def review(files, entries):
    value = {"format": "personal-context-graph-review/v1", "concepts": entries}
    files[REVIEW_PATH] = encoded(value)
    return value


def authored(kind, source_id=None, identity_field=None):
    fields = {"Conversation": "pc_conversation_id", "Project": "pc_project_id", "Repository": "pc_repository_id"}
    identity = ((identity_field or fields[kind]) + ": " + json.dumps(source_id) + "\n") if source_id else ""
    return ("---\ntype: " + kind + "\ntitle: Authored garden context\n" + identity
            + "owner_annotation: Keep this unknown metadata\nstatus: reviewed\n---\n\n"
            + "# My garden notes\n\nKeep my choices, punctuation — and this paragraph.\n").encode()


class GraphReviewTests(unittest.TestCase):
    def structured_adoption(self, kind, fields):
        files = {}
        repo = repository()
        catalog(files, [repo])
        source_id = "garden" if kind == "Project" else repo["id"]
        domain = "projects" if kind == "Project" else "repositories"
        path = f"{domain}/garden-context.md"
        original = ("---\n" + fields + "\n---\n\n# Garden context\n\n"
                    "Preserve these authored details, exactly — including punctuation.\n").encode()
        files[path] = original
        approved = review(files, [{"type": kind, "source_id": source_id,
                                  "name": "garden-context", "adopt_sha256": digest(original)}])
        return files, approved, path, original

    def test_indentless_sources_and_unknown_lists_preserve_project_and_repository_notes(self):
        for kind, identity_field, source_id in (
                ("Project", "pc_project_id", "garden"),
                ("Repository", "pc_repository_id", repository()["id"])):
            fields = (
                "sources:\n"
                "- id: catalog-entry\n"
                "  resource: ../_system/catalog/catalog.json\n"
                "  type: Reference\n"
                "  pc_project_id: nested-project\n"
                "  pc_repository_id: nested-repository\n"
                "  pc_conversation_id: nested-conversation\n"
                "- type: Task\n"
                "  details:\n"
                "    type: NestedDetail\n"
                "    pc_project_id: deeper-project\n"
                f"type: {kind}\n"
                "owner_topics: # Preserve this comment and the list below.\n"
                "# Comments and blank lines do not detach this sequence.\n\n"
                "- label: watering\n"
                "  pc_conversation_id: another-nested-conversation\n"
                "- label: planting\n"
                f"{identity_field}: {json.dumps(source_id)}\n"
                "status: reviewed"
            )
            files, approved, path, original = self.structured_adoption(kind, fields)
            with self.subTest(kind=kind):
                first = build_graph(files, reviewed=approved)
                self.assertTrue(first["files"][path].startswith(original))
                self.assertEqual(files[path], original)
                self.assertEqual(first["files"][path].count(b"owner_topics:"), 1)
                self.assertEqual(first["files"][path].count(b"nested-project"), 1)
                second = build_graph(first["files"], existing=first["registry"])
                self.assertEqual(first["files"], second["files"])
                self.assertEqual(first["registry"], second["registry"])

    def test_indentless_list_items_accept_explicit_separators_and_empty_items(self):
        for item in ("- plain item", "-\tplain item", "-\n  label: nested item"):
            fields = f'owner_topics:\n{item}\ntype: Project\npc_project_id: "garden"'
            files, approved, path, original = self.structured_adoption("Project", fields)
            with self.subTest(item=item):
                result = build_graph(files, reviewed=approved)
                self.assertTrue(result["files"][path].startswith(original))

    def test_indentless_list_never_hides_later_root_identity_or_type(self):
        prefix = ('sources:\n- type: Project\n  pc_project_id: garden\n'
                  '  pc_repository_id: nested-repository\n')
        variants = (
            prefix + 'type: Repository\npc_project_id: "garden"',
            prefix + 'type: Project\npc_project_id: "another-project"',
            prefix + 'type: Project\npc_project_id: "garden"\npc_repository_id: "foreign-root"',
            prefix + 'type: Project\nowner_topics:\n- type: Reference\npc_project_id: "another-project"',
        )
        for fields in variants:
            files, approved, path, original = self.structured_adoption("Project", fields)
            with self.subTest(fields=fields), self.assertRaises(ValueError):
                build_graph(files, reviewed=approved)
            self.assertEqual(files[path], original)

    def test_indentless_lists_require_an_attached_empty_nonidentity_field(self):
        required = 'type: Project\npc_project_id: "garden"\n'
        variants = (
            '- unattached\n' + required,
            'type: Project\n- attached to a type scalar\npc_project_id: "garden"',
            required + 'sources: explicit scalar\n- not a scalar continuation',
            required + 'sources: []\n- not an inline-list continuation',
            required + "sources: ''\n- not an empty-string continuation",
            required + 'sources:\n- id: first\nstatus: reviewed\n- detached after another root key',
            'sources:\n- id: first\n' + required + '- detached after root identity',
            'type:\n- Project\npc_project_id: "garden"',
            'type: Project\npc_project_id:\n- garden',
            'type: Project\npc_project_id: # comment only\n- garden',
            required + 'pc_conversation_id:\n- foreign-root',
            required + 'sources:\n-type: Reference',
            required + 'sources:\n-- invalid list marker',
        )
        for fields in variants:
            files, approved, path, original = self.structured_adoption("Project", fields)
            with self.subTest(fields=fields), self.assertRaises(ValueError):
                build_graph(files, reviewed=approved)
            self.assertEqual(files[path], original)

    def test_indentless_lists_do_not_relax_duplicate_alias_or_merge_rejection(self):
        prefix = 'type: Project\nsources:\n- id: fixture\n  type: Reference\n'
        variants = (
            prefix + 'type: Project\npc_project_id: "garden"',
            prefix + 'type: Repository\npc_project_id: "garden"',
            prefix + 'pc_project_id: "garden"\nowner_topics:\n- planting\npc_project_id: "garden"',
            prefix + 'pc_project_id: "garden"\nowner_topics:\n- planting\npc_project_id: "other-project"',
            prefix + 'pc_project_id: *source_identity',
            prefix + 'pc_project_id: &source_identity "garden"',
            'sources:\n- id: fixture\ntype: *source_type\npc_project_id: "garden"',
            prefix + '<<: {pc_project_id: "garden"}',
            prefix + '<<: *source_defaults\npc_project_id: "garden"',
        )
        for fields in variants:
            files, approved, path, original = self.structured_adoption("Project", fields)
            with self.subTest(fields=fields), self.assertRaises(ValueError):
                build_graph(files, reviewed=approved)
            self.assertEqual(files[path], original)

    def test_required_identity_scalars_reject_indented_continuations_but_allow_comments(self):
        for kind, identity_field, source_id in (
                ("Conversation", "pc_conversation_id", "garden-session"),
                ("Project", "pc_project_id", "garden"),
                ("Repository", "pc_repository_id", repository()["id"])):
            for field in ("type", identity_field):
                expected = kind if field == "type" else source_id
                for value in (expected, json.dumps(expected), "'" + expected + "'"):
                    for gap in ("", "  # Indented comment.\n\n\t# Another comment.\n"):
                        other = (f'{identity_field}: {json.dumps(source_id)}\n' if field == "type"
                                 else f'type: {kind}\n')
                        note = ("---\n" + other + f"{field}: {value}\n" + gap
                                + "  another-word\n---\n\nAuthored context.\n").encode()
                        with self.subTest(kind=kind, field=field, value=value, gap=gap), self.assertRaises(ValueError):
                            check_note_identity(note, kind, source_id)
            original = (
                f'---\ntype: "{kind}"\n'
                "  # An indented type comment is not a continuation.\n\n"
                f'{identity_field}: {json.dumps(source_id)}\n'
                "\t# An identity comment remains acceptable.\n\n"
                "owner_details:\n"
                "  type: NestedReference\n"
                "  pc_conversation_id: nested-conversation\n"
                "  pc_project_id: nested-project\n"
                "  pc_repository_id: nested-repository\n"
                "sources:\n"
                "- type: Reference\n"
                "  pc_project_id: another-nested-project\n"
                "---\n\nKeep this complete authored note.\n"
            ).encode()
            with self.subTest(kind=kind, valid_comments_and_metadata=True):
                self.assertIsNone(check_note_identity(original, kind, source_id))

    def test_non_string_yaml_identity_scalars_require_quotes(self):
        for source_id in ("123", "true", "null", "2026-09-19", "0x10"):
            for quoted in (False, True):
                files = {}
                conversation(files, session=source_id)
                path = "conversations/garden-context/garden-context.md"
                value = json.dumps(source_id) if quoted else source_id
                body = (f'---\ntype: Conversation\npc_conversation_id: {value}\n---\n# Garden\n').encode()
                files[path] = body
                approved = review(files, [{"type": "Conversation", "source_id": source_id,
                                          "name": "garden-context", "adopt_sha256": digest(body)}])
                with self.subTest(source_id=source_id, quoted=quoted):
                    if quoted:
                        self.assertTrue(build_graph(files, reviewed=approved)["files"][path].startswith(body))
                    else:
                        with self.assertRaisesRegex(ValueError, "must be quoted"):
                            build_graph(files, reviewed=approved)

    def test_duplicate_json_review_keys_are_not_silently_interpreted(self):
        files = {}
        conversation(files)
        approved = review(files, [{"type": "Conversation", "source_id": "garden-session", "name": "garden"}])
        files[REVIEW_PATH] = files[REVIEW_PATH].replace(b'"name": "garden"', b'"name": "another", "name": "garden"')
        with self.assertRaises(ValueError):
            build_graph(files, reviewed=approved)

    def test_reviewed_names_and_original_conversation_identity(self):
        files = {}
        cid = conversation(files)
        repo = repository()
        catalog(files, [repo])
        approved = review(files, [
            {"type": "Conversation", "source_id": "garden-session", "name": "garden-planning", "title": "Garden planning"},
            {"type": "Project", "source_id": "garden", "name": "garden-work", "title": "Garden work"},
            {"type": "Repository", "source_id": repo["id"], "name": "garden-source", "title": "Garden source"},
        ])
        result = build_graph(files, reviewed=approved)
        path = result["registry"]["conversations"][cid]["path"]
        self.assertEqual(path, "conversations/garden-planning/garden-planning.md")
        self.assertEqual(result["registry"]["nodes"]["project:garden"]["path"], "projects/garden-work.md")
        self.assertEqual(result["registry"]["nodes"][repo["id"]]["path"], "repositories/garden-source.md")
        self.assertIn(b'pc_conversation_id: "garden-session"', result["files"][path])
        self.assertNotIn(cid.encode(), result["files"][path].split(b"---", 2)[1])
        self.assertEqual(result["files"][REVIEW_PATH], files[REVIEW_PATH])

    def test_review_requires_matching_ordinary_evidence(self):
        files = {}
        conversation(files)
        approved = review(files, [{"type": "Conversation", "source_id": "garden-session", "name": "garden-planning"}])
        for evidence in (None, encoded({**approved, "concepts": []}), b"not json"):
            candidate = dict(files)
            if evidence is None:
                candidate.pop(REVIEW_PATH)
            else:
                candidate[REVIEW_PATH] = evidence
            with self.subTest(evidence=evidence), self.assertRaises(ValueError):
                build_graph(candidate, reviewed=approved)
        with self.assertRaises(ValueError):
            build_graph(files, reviewed=approved, protected_paths={REVIEW_PATH})

    def test_review_rejects_invalid_names_unknown_sources_and_duplicate_entries(self):
        base = {}
        conversation(base)
        entry = {"type": "Conversation", "source_id": "garden-session", "name": "garden-planning"}
        variants = ([{**entry, "name": "../escape"}], [{**entry, "name": "Needs Spaces"}],
                    [{**entry, "source_id": "unknown-session"}], [{**entry, "type": "Unknown"}],
                    [entry, entry])
        for entries in variants:
            files = dict(base)
            approved = review(files, entries)
            with self.subTest(entries=entries), self.assertRaises(ValueError):
                build_graph(files, reviewed=approved)

    def test_authored_concepts_are_adopted_by_exact_revision_and_preserved(self):
        for kind in ("Conversation", "Project", "Repository"):
            files = {}
            cid = conversation(files)
            repo = repository()
            catalog(files, [repo])
            identity, source_id, path = {
                "Conversation": ("conversation:" + cid, "garden-session", "conversations/garden-context/garden-context.md"),
                "Project": ("project:garden", "garden", "projects/garden-context.md"),
                "Repository": (repo["id"], repo["id"], "repositories/garden-context.md"),
            }[kind]
            original = authored(kind, source_id)
            files[path] = original
            approved = review(files, [{"type": kind, "source_id": source_id, "name": "garden-context",
                                       "adopt_sha256": digest(original)}])
            with self.subTest(kind=kind):
                result = build_graph(files, reviewed=approved)
                self.assertEqual(result["registry"]["nodes"][identity]["path"], path)
                self.assertTrue(result["files"][path].startswith(original))
                self.assertIn(START.encode(), result["files"][path])
                self.assertEqual(result["files"][path].count(b"owner_annotation:"), 1)

    def test_adoption_does_not_require_an_existing_identity_field(self):
        files = {}
        conversation(files)
        path = "conversations/garden-context/garden-context.md"
        original = authored("Conversation")
        files[path] = original
        approved = review(files, [{"type": "Conversation", "source_id": "garden-session", "name": "garden-context",
                                  "adopt_sha256": digest(original)}])
        result = build_graph(files, reviewed=approved)
        self.assertTrue(result["files"][path].startswith(original))

    def test_adoption_refuses_changed_bytes_wrong_type_and_wrong_identity(self):
        path = "conversations/garden-context/garden-context.md"
        expected = authored("Conversation", "garden-session")
        variants = ((expected + b"Changed after review.\n", digest(expected)),
                    (authored("Project", "garden"), None),
                    (authored("Conversation", "other-session"), None),
                    (authored("Conversation", "other-project", identity_field="pc_project_id"), None))
        for body, approved_hash in variants:
            files = {}
            conversation(files)
            files[path] = body
            approved = review(files, [{"type": "Conversation", "source_id": "garden-session", "name": "garden-context",
                                      "adopt_sha256": approved_hash or digest(body)}])
            with self.subTest(body=body), self.assertRaises(ValueError):
                build_graph(files, reviewed=approved)

    def test_authored_notes_are_not_implicitly_adopted_by_name_or_title(self):
        files = {}
        conversation(files)
        path = "conversations/garden-context/garden-context.md"
        files[path] = authored("Conversation", "garden-session")
        approved = review(files, [{"type": "Conversation", "source_id": "garden-session", "name": "garden-context",
                                  "title": "Authored garden context"}])
        with self.assertRaises(ValueError):
            build_graph(files, reviewed=approved)

    def test_name_reservation_does_not_authorize_adopting_existing_note_bytes(self):
        files = {}
        cid = conversation(files)
        path = "conversations/garden-context/garden-context.md"
        previous = {"format": "personal-context-knowledge-graph/v1", "reserved_nodes": {
            "conversation:" + cid: {"type": "Conversation", "title": "Garden context", "path": path}}}
        for content in (authored("Conversation", "garden-session"), authored("Project", "unrelated-project")):
            files[path] = content
            with self.subTest(content=content), self.assertRaises(ValueError):
                build_graph(files, existing=previous)

    def test_owned_note_type_and_identity_cannot_be_changed_on_rerun(self):
        files = {}
        cid = conversation(files)
        first = build_graph(files)
        path = first["registry"]["conversations"][cid]["path"]
        original = first["files"][path]
        changed = (original.replace(b'pc_conversation_id: "garden-session"', b'pc_conversation_id: "unrelated-session"'),
                   original.replace(b"type: Conversation", b"type: Project"))
        for content in changed:
            rerun_files = dict(first["files"], **{path: content})
            with self.subTest(content=content), self.assertRaises(ValueError):
                build_graph(rerun_files, existing=first["registry"])

    def test_adoption_digest_covers_original_bytes_before_local_links_are_rebased(self):
        files = {}
        cid = conversation(files)
        path = "conversations/garden-context/garden-context.md"
        original = authored("Conversation", "garden-session") + f"\n[Captured evidence](../{cid}/rollout.md)\n".encode()
        files[path] = original
        approved = review(files, [{"type": "Conversation", "source_id": "garden-session", "name": "garden-context",
                                  "adopt_sha256": digest(original)}])
        result = build_graph(files, reviewed=approved)
        expected_prefix = original.replace(f"../{cid}/rollout.md".encode(), b"rollout.md")
        self.assertTrue(result["files"][path].startswith(expected_prefix))
        self.assertIn("conversations/garden-context/rollout.md", result["files"])
        self.assertIn(START.encode(), result["files"][path])
        self.assertEqual(files[path], original)

    def test_adoption_rejects_ambiguous_identity_metadata(self):
        path = "conversations/garden-context/garden-context.md"
        metadata = (b'type: Conversation\npc_conversation_id: "garden-session"\npc_conversation_id: "other-session"',
                    b'type: Conversation\ntype: Project',
                    b'type: Conversation\npc_conversation_id: &source "garden-session"',
                    b'type: Conversation\n<<: {pc_conversation_id: "other-session"}')
        for fields in metadata:
            files = {}
            conversation(files)
            original = b"---\n" + fields + b"\n---\n\nAuthored context.\n"
            files[path] = original
            approved = review(files, [{"type": "Conversation", "source_id": "garden-session", "name": "garden-context",
                                      "adopt_sha256": digest(original)}])
            with self.subTest(fields=fields), self.assertRaises(ValueError):
                build_graph(files, reviewed=approved)

    def test_canonical_files_cannot_collide_with_ordinary_or_protected_directories(self):
        for conflict in ("projects", "projects/garden-tools.md/child.txt", "repositories/GARDEN-TOOLS.MD/child.txt"):
            for protected in (False, True):
                files = {}
                catalog(files, [repository()])
                if not protected:
                    files[conflict] = b"Supporting context.\n"
                with self.subTest(conflict=conflict, protected=protected), self.assertRaises(ValueError):
                    build_graph(files, protected_paths={conflict} if protected else set())

    def test_review_cannot_select_a_protected_canonical_path(self):
        files = {}
        conversation(files)
        approved = review(files, [{"type": "Conversation", "source_id": "garden-session", "name": "garden-context"}])
        with self.assertRaises(ValueError):
            build_graph(files, reviewed=approved,
                        protected_paths={"conversations/garden-context/garden-context.md"})

    def test_reruns_preserve_adoption_and_authored_edits_with_or_without_review(self):
        files = {}
        conversation(files)
        path = "conversations/garden-context/garden-context.md"
        original = authored("Conversation", "garden-session")
        files[path] = original
        approved = review(files, [{"type": "Conversation", "source_id": "garden-session", "name": "garden-context",
                                  "title": "Garden context", "adopt_sha256": digest(original)}])
        first = build_graph(files, reviewed=approved)
        first["files"][path] += b"\nA later authored observation.\n"
        for current_review in (approved, None):
            with self.subTest(reviewed=current_review is not None):
                second = build_graph(first["files"], existing=first["registry"], reviewed=current_review)
                self.assertEqual(first["files"], second["files"])
                self.assertEqual(first["registry"], second["registry"])
                self.assertEqual(second["moves"], {})

    def test_review_cannot_rename_an_existing_concept(self):
        for kind in ("Conversation", "Project", "Repository"):
            files = {}
            conversation(files)
            repo = repository()
            catalog(files, [repo])
            first = build_graph(files)
            source_id = {"Conversation": "garden-session", "Project": "garden", "Repository": repo["id"]}[kind]
            approved = review(first["files"], [{"type": kind, "source_id": source_id, "name": "renamed-concept"}])
            with self.subTest(kind=kind), self.assertRaises(ValueError):
                build_graph(first["files"], existing=first["registry"], reviewed=approved)

    def test_legacy_conversation_mapping_is_not_renamed(self):
        files = {}
        cid = conversation(files)
        folder = "legacy-garden--" + cid[:12]
        path = f"conversations/{folder}/legacy-garden.md"
        previous = {"format": "personal-context-knowledge-graph/v1", "conversations": {
            cid: {"folder": folder, "path": path, "title": "Legacy garden", "title_source": None}},
            "nodes": {}, "managed": {}, "generated": []}
        result = build_graph(files, existing=previous)
        self.assertEqual(result["registry"]["conversations"][cid]["path"], path)
        self.assertEqual(result["registry"]["conversations"][cid]["folder"], folder)

    def test_duplicate_conversation_names_require_explicit_disambiguation(self):
        files = {}
        first = conversation(files, "first-session", "Plan the garden")
        second = conversation(files, "second-session", "PLAN THE GARDEN")
        with self.assertRaises(ValueError):
            build_graph(files)
        approved = review(files, [{"type": "Conversation", "source_id": "second-session", "name": "garden-follow-up"}])
        result = build_graph(files, reviewed=approved)
        self.assertEqual(result["registry"]["conversations"][first]["folder"], "plan-the-garden")
        self.assertEqual(result["registry"]["conversations"][second]["folder"], "garden-follow-up")

    def test_duplicate_repository_names_are_checked_across_the_entire_catalog(self):
        files = {}
        first = repository("first", project="shared-garden")
        second = repository("second", project="shared-garden")
        catalog(files, [first, second])
        with self.assertRaises(ValueError):
            build_graph(files)
        approved = review(files, [{"type": "Repository", "source_id": second["id"], "name": "garden-companion-source"}])
        result = build_graph(files, reviewed=approved)
        paths = [result["registry"]["nodes"][row["id"]]["path"] for row in (first, second)]
        self.assertEqual(paths, ["repositories/garden-tools.md", "repositories/garden-companion-source.md"])
        self.assertEqual(result["summary"]["projects"], 1)

    def test_duplicate_project_names_need_review_even_with_distinct_repository_names(self):
        files = {}
        first = repository("first", project="first-garden")
        second = repository("second", project="second-garden")
        catalog(files, [first, second])
        entries = [{"type": "Repository", "source_id": first["id"], "name": "primary-garden-source"},
                   {"type": "Repository", "source_id": second["id"], "name": "companion-garden-source"}]
        approved = review(files, entries)
        with self.assertRaises(ValueError):
            build_graph(files, reviewed=approved)
        approved = review(files, entries + [{"type": "Project", "source_id": "second-garden", "name": "second-garden"}])
        result = build_graph(files, reviewed=approved)
        self.assertEqual(result["registry"]["nodes"]["project:first-garden"]["path"], "projects/garden-tools.md")
        self.assertEqual(result["registry"]["nodes"]["project:second-garden"]["path"], "projects/second-garden.md")

    def test_missing_previously_managed_note_is_not_silently_recreated(self):
        files = {}
        cid = conversation(files)
        first = build_graph(files)
        path = first["registry"]["conversations"][cid]["path"]
        first["files"].pop(path)
        with self.assertRaises(ValueError):
            build_graph(first["files"], existing=first["registry"])

    def test_reserved_conversation_path_survives_empty_inventory_and_reappearance(self):
        original = {}
        cid = conversation(original)
        first = build_graph(original)
        # A reservation-only registry claims names, not ownership of absent
        # note bytes. No prior managed content may be silently discarded.
        previous = {"format": first["registry"]["format"], "reserved_nodes": {
            "conversation:" + cid: first["registry"]["nodes"]["conversation:" + cid]}}
        missing = build_graph({}, existing=previous)
        self.assertIn("conversation:" + cid, missing["registry"]["reserved_nodes"])
        replacement = {}
        conversation(replacement, "unrelated-session", "Plan the garden")
        with self.assertRaises(ValueError):
            build_graph(replacement, existing=missing["registry"])
        restored = build_graph(original, existing=missing["registry"])
        self.assertEqual(restored["registry"]["conversations"][cid]["path"],
                         first["registry"]["conversations"][cid]["path"])

    def test_reserved_repository_and_project_paths_survive_empty_inventory(self):
        original = {}
        first_repo = repository("first", project="first-garden")
        catalog(original, [first_repo])
        first = build_graph(original)
        previous = {"format": first["registry"]["format"], "reserved_nodes": {
            identity: first["registry"]["nodes"][identity]
            for identity in (first_repo["id"], "project:first-garden")}}
        missing = build_graph({}, existing=previous)
        self.assertIn(first_repo["id"], missing["registry"]["reserved_nodes"])
        self.assertIn("project:first-garden", missing["registry"]["reserved_nodes"])
        replacement = {}
        next_repo = repository("next", project="next-garden")
        catalog(replacement, [next_repo])
        with self.assertRaises(ValueError):
            build_graph(replacement, existing=missing["registry"])
        approved = review(replacement, [{"type": "Repository", "source_id": next_repo["id"], "name": "next-garden-source"}])
        with self.assertRaises(ValueError):
            build_graph(replacement, existing=missing["registry"], reviewed=approved)
        restored = build_graph(original, existing=missing["registry"])
        for identity in (first_repo["id"], "project:first-garden"):
            self.assertEqual(restored["registry"]["nodes"][identity]["path"], first["registry"]["nodes"][identity]["path"])


if __name__ == "__main__":
    unittest.main()
