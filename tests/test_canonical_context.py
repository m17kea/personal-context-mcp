"""Synthetic canonical-note ownership, consistency and untrusted-input checks."""

import json
import unittest

from personal_context_mcp import canonical_context as canonical
from personal_context_mcp.plugin_runtime import requirement_document


REPO = "repo-" + "a" * 64


def note(section="persona", identity="persona:example", kind="Preference", body="# Example\n", **extra):
    return canonical.render_note({"type": kind, "title": "Synthetic example", "pc_schema_version": 2,
                                  "pc_id": identity, "pc_section": section,
                                  "pc_sensitivity": "ordinary", **extra}, body)


def empty_store():
    files = {"index.md": b'---\nokf_version: "0.2"\n---\n# Synthetic context\n',
             "AGENTS.md": b"---\ntype: Agent Instructions\n---\nUse the plugin.\n",
             ".gitignore": b".local/\n",
             ".metadata/plugin-requirements.json": json.dumps(requirement_document(canonical=True)).encode()}
    files.update({section + "/index.md": ("# " + section + "\n").encode()
                  for section in canonical.SECTIONS})
    return files


def row():
    return {"id": REPO, "kind": "project", "role": "project",
            "origin": "https://example.invalid/synthetic/demo.git", "name": "demo",
            "commit": "b" * 40, "branch": "main", "project_id": "demo",
            "dirty_count": 0, "untracked_count": 0}


def project_store():
    files = empty_store()
    files["projects/demo.md"] = note("projects", "project:demo", "Project",
        "# Demo\n\n[Repository](../repositories/demo.md)\n",
        pc_project={"id": "demo", "repository_ids": [REPO]})
    files["repositories/demo.md"] = note("repositories", REPO, "Repository",
        "# Original human description\n", pc_repository=row(), pc_repository_id=REPO)
    return files


def folder_store():
    files = empty_store()
    files[".metadata/plugin-requirements.json"] = json.dumps(requirement_document(
        ["canonical-okf-v1", "project-folders-v1", "selective-export-v2"])).encode()
    files["projects/early-idea/project.md"] = note("projects", "project:early", "Project",
        "# Early idea\n\n[Context](context/index.md)\n",
        pc_project={"id": "early", "repository_ids": []})
    files["projects/early-idea/index.md"] = b"# Early idea\n\n[Project](project.md)\n"
    files["projects/early-idea/context/index.md"] = b"# Context\n"
    return files


def owner_store():
    files = folder_store()
    for section in ("conversations", "decisions"):
        del files[section + "/index.md"]
    files[".metadata/plugin-requirements.json"] = json.dumps(requirement_document(
        ["canonical-okf-v1", "project-folders-v1", "distilled-context-v1", "owned-decisions-v1"])).encode()
    return files


def replace_metadata(files, path, **fields):
    metadata, body = canonical.parse_note(files[path])
    metadata.update(fields)
    files[path] = canonical.render_note(metadata, body)


class CanonicalContextTests(unittest.TestCase):
    def assert_invalid(self, files, code):
        result = canonical.validate_files(files)
        self.assertFalse(result["valid"], result)
        self.assertIn(code, {error["code"] for error in result["errors"]}, result)
        return result

    def test_round_trip_preserves_body_unknown_metadata_and_string_dates(self):
        original = b'---\ntype: Preference\nobserved: 2026-09-21\nunknown:\n  nested: [null, true, 7, 1.5, "yes"]\npc_provenance:\n  prior_sha256: "synthetic-digest"\n---\n\n# Authored body\n\nKeep **exact** prose.\n'
        metadata, body = canonical.parse_note(original)
        self.assertEqual(metadata["observed"], "2026-09-21")
        self.assertEqual(canonical.parse_note(canonical.render_note(metadata, body)), (metadata, body))
        self.assertTrue(canonical.render_note(metadata, body).endswith(body.encode()))

    def test_duplicate_keys_are_rejected_at_every_depth(self):
        for source in (b"type: A\ntype: B\n", b"type: Reference\ncustom:\n  key: one\n  key: two\n"):
            with self.subTest(source=source), self.assertRaisesRegex(canonical.CanonicalContextError, "duplicate"):
                canonical.parse_note(b"---\n" + source + b"---\nBody\n")

    def test_untrusted_yaml_aliases_tags_complex_keys_and_nonfinite_values_fail(self):
        headers = [
            "type: Reference\na: &value [one]\nb: *value\n",
            "type: !!python/object/apply:os.system ['echo forbidden']\n",
            "type: Reference\n? [one, two]\n: value\n",
            "type: Reference\ncustom: !!set {one: null}\n",
            "type: Reference\ncustom: .nan\n",
            "type: Reference\ncustom: .inf\n",
            "type: Reference\ncustom: !!binary YWJj\n",
        ]
        for header in headers:
            with self.subTest(header=header), self.assertRaises(canonical.CanonicalContextError):
                canonical.parse_note(("---\n" + header + "---\n").encode())

    def test_deep_yaml_and_invalid_input_fail_without_private_parser_messages(self):
        inputs = [b"---\ncustom: [\n---\n", b"---\ntype: Reference\n", b"no header",
                  b"\xff", ("---\ncustom: " + "[" * 50 + "x" + "]" * 50 + "\n---\n").encode()]
        for data in inputs:
            with self.subTest(data=data[:25]), self.assertRaises(canonical.CanonicalContextError) as error:
                canonical.parse_note(data)
            self.assertNotIn("custom:", str(error.exception))

    def test_current_layout_rejects_old_mixed_and_transport_logical_records(self):
        files = empty_store()
        marker = files.pop(".metadata/plugin-requirements.json")
        files["_system/plugin.json"] = marker
        self.assert_invalid(files, "missing-canonical-profile")
        files[".metadata/plugin-requirements.json"] = marker
        self.assert_invalid(files, "unsupported-store-path")
        for path in (".metadata/export/manifest.json", ".metadata/export/inventory.json",
                     ".metadata/export/inventory.age", ".metadata/export/" + "a" * 32 + ".age"):
            with self.subTest(path=path):
                self.assert_invalid({**empty_store(), path: b"{}"}, "unsupported-store-path")

    def test_minimal_profile_requires_every_section_and_root_okf_index(self):
        files = empty_store()
        self.assertTrue(canonical.is_canonical(files))
        self.assertTrue(canonical.validate_files(files)["valid"])
        del files["tasks/index.md"]
        self.assert_invalid(files, "missing-section-index")
        files["index.md"] = b"# Untyped root\n"
        self.assert_invalid(files, "unsupported-okf-version")

    def test_distilled_profile_uses_six_sections_only_when_explicitly_declared(self):
        files = empty_store()
        self.assertEqual(canonical.active_sections(files), canonical.SECTIONS)
        del files["conversations/index.md"]
        self.assert_invalid(files, "missing-section-index")
        files[".metadata/plugin-requirements.json"] = json.dumps(requirement_document(
            ["canonical-okf-v1", "distilled-context-v1"])).encode()
        result = canonical.validate_files(files)
        self.assertTrue(result["valid"], result)
        self.assertEqual(tuple(result["sections"]), canonical.DISTILLED_SECTIONS)
        self.assertEqual(canonical.active_sections(files), canonical.DISTILLED_SECTIONS)
        self.assertEqual(len(result["sections"]), 6)
        self.assertEqual(canonical.catalog_document(files)["repositories"], [])

    def test_distilled_profile_rejects_conversation_navigation_and_concepts(self):
        files = empty_store()
        files[".metadata/plugin-requirements.json"] = json.dumps(requirement_document(
            ["canonical-okf-v1", "distilled-context-v1"])).encode()
        self.assert_invalid(files, "retired-section-not-allowed")
        del files["conversations/index.md"]
        path = "conversations/private-topic.md"
        files[path] = note("conversations", "conversation:example", "Conversation")
        result = canonical.validate_files(files, protected_paths={path})
        self.assertEqual(result["errors"], [{"path": ".metadata/export/[redacted]",
                                           "code": "retired-section-not-allowed"}])

    def test_distilled_profile_still_requires_every_other_section(self):
        files = empty_store()
        del files["conversations/index.md"]
        files[".metadata/plugin-requirements.json"] = json.dumps(requirement_document(
            ["canonical-okf-v1", "distilled-context-v1"])).encode()
        for section in canonical.DISTILLED_SECTIONS:
            with self.subTest(section=section):
                self.assert_invalid({path: data for path, data in files.items()
                                     if path != section + "/index.md"}, "missing-section-index")

    def test_owned_decisions_live_in_five_owner_sections_with_stable_bindings(self):
        files = owner_store()
        files["persona/privacy.md"] = note("persona", "decision:privacy", "Decision")
        files["agents/review.md"] = note("agents", "decision:review", "Decision")
        files["projects/early-idea/context/scope.md"] = note("projects", "decision:scope", "Decision", pc_project_id="early")
        files["tasks/small-task.md"] = note("tasks", "task:small", "Task")
        files["tasks/small-task/rationale.md"] = note("tasks", "decision:task", "Decision", pc_task_id="task:small")
        result = canonical.validate_files(files)
        self.assertTrue(result["valid"], result)
        self.assertEqual(tuple(result["sections"]), canonical.OWNER_SECTIONS)
        self.assertEqual(len(result["sections"]), 5)
        self.assertEqual(canonical.catalog_document(files)["repositories"], [])

    def test_owner_profile_requires_all_capability_prerequisites(self):
        for missing in ("canonical-okf-v1", "distilled-context-v1", "project-folders-v1"):
            files = owner_store()
            marker = json.loads(files[".metadata/plugin-requirements.json"])
            marker["required_capabilities"].remove(missing)
            files[".metadata/plugin-requirements.json"] = json.dumps(marker).encode()
            with self.subTest(missing=missing):
                self.assertFalse(canonical.validate_files(files)["valid"])

    def test_owner_profile_rejects_global_decisions_but_legacy_profiles_keep_them(self):
        for path in ("decisions/index.md", "decisions/privacy.md"):
            files = owner_store()
            files[path] = b"# Decisions\n" if path.endswith("index.md") else note("decisions", "decision:privacy", "Decision")
            with self.subTest(path=path):
                self.assert_invalid(files, "retired-section-not-allowed")
        for distilled in (False, True):
            files = empty_store()
            if distilled:
                del files["conversations/index.md"]
                files[".metadata/plugin-requirements.json"] = json.dumps(requirement_document(
                    ["canonical-okf-v1", "distilled-context-v1"])).encode()
            files["decisions/privacy.md"] = note("decisions", "decision:privacy", "Decision")
            self.assertTrue(canonical.validate_files(files)["valid"])
            files["persona/privacy.md"] = files.pop("decisions/privacy.md")
            replace_metadata(files, "persona/privacy.md", pc_section="persona")
            self.assert_invalid(files, "incorrect-type-section")

    def test_owned_project_decision_requires_verified_context_location_and_binding(self):
        cases = [("projects/scope.md", "early"), ("projects/early-idea/scope.md", "early"),
                 ("projects/unknown/context/scope.md", "early"),
                 ("projects/early-idea/context/scope.md", None),
                 ("projects/early-idea/context/scope.md", "other")]
        for path, owner in cases:
            files = owner_store()
            extra = {} if owner is None else {"pc_project_id": owner}
            files[path] = note("projects", "decision:scope", "Decision", **extra)
            with self.subTest(path=path, owner=owner):
                result = canonical.validate_files(files, protected_paths={path})
                self.assertFalse(result["valid"])
                self.assertIn("decision-requires-project-owner", {error["code"] for error in result["errors"]})
                self.assertTrue(all(error["path"] == ".metadata/export/[redacted]" for error in result["errors"]))

    def test_owned_task_decision_requires_an_existing_task_identity(self):
        for owner in (None, "task:missing", "project:early", [], True):
            files = owner_store()
            files["tasks/rationale.md"] = note("tasks", "decision:task", "Decision", pc_task_id=owner)
            with self.subTest(owner=owner):
                self.assert_invalid(files, "decision-requires-task-owner")
        files = owner_store()
        files["repositories/rationale.md"] = note("repositories", "decision:repo", "Decision")
        self.assert_invalid(files, "incorrect-decision-owner-section")
        files = owner_store()
        files["persona/task.md"] = note("persona", "task:wrong", "Task")
        self.assert_invalid(files, "incorrect-type-section")

    def test_retired_repository_is_retained_as_knowledge_but_removed_from_catalog(self):
        files = project_store()
        marker = json.loads(files[".metadata/plugin-requirements.json"])
        marker["required_capabilities"].append("memory-routing-v1")
        files[".metadata/plugin-requirements.json"] = json.dumps(marker).encode()
        replace_metadata(files, "repositories/demo.md", pc_retired=True)
        self.assert_invalid(files, "retired-repository-in-project-membership")
        replace_metadata(files, "projects/demo.md", pc_project={"id": "demo", "repository_ids": []})
        report = canonical.validate_files(files)
        self.assertTrue(report["valid"], report)
        self.assertEqual(report["repositories"], 1)
        self.assertEqual(canonical.catalog_document(files)["repositories"], [])
        self.assertIn("repositories/demo.md", files)

    def test_retirement_requires_capability_and_only_boolean_repository_metadata(self):
        files = project_store()
        replace_metadata(files, "repositories/demo.md", pc_retired=True)
        self.assert_invalid(files, "repository-retirement-needs-memory-routing-capability")
        for retired in ("true", 1, None, []):
            files = project_store()
            replace_metadata(files, "repositories/demo.md", pc_retired=retired)
            with self.subTest(retired=retired):
                self.assert_invalid(files, "invalid-repository-retirement")
        files = project_store()
        replace_metadata(files, "projects/demo.md", pc_retired=False)
        self.assert_invalid(files, "invalid-repository-retirement")
        files = project_store()
        replace_metadata(files, "repositories/demo.md", pc_retired=False)
        self.assertEqual(canonical.catalog_document(files)["repositories"], [row()])

    def test_folder_profile_accepts_repo_free_project_and_evidenced_context(self):
        files = folder_store()
        files["projects/early-idea/context/design.md"] = note("projects", "reference:design", "Reference",
            pc_project_id="early")
        files["projects/unassigned.md"] = note("projects", "reference:unassigned", "Reference")
        result = canonical.validate_files(files)
        self.assertTrue(result["valid"], result)
        self.assertEqual(result["projects"], 1)
        self.assertEqual(result["repositories"], 0)

    def test_folder_layout_is_an_explicit_capability_not_inferred_from_version(self):
        files = project_store()
        self.assertTrue(canonical.validate_files(files)["valid"])
        files[".metadata/plugin-requirements.json"] = json.dumps(requirement_document(
            ["canonical-okf-v1", "project-folders-v1"])).encode()
        self.assert_invalid(files, "project-requires-folder-hub")

    def test_folder_profile_requires_single_hub_location_and_both_navigation_files(self):
        for path in ("projects/project.md", "projects/early-idea/overview.md",
                     "projects/early-idea/nested/project.md"):
            files = folder_store()
            files[path] = files.pop("projects/early-idea/project.md")
            with self.subTest(path=path):
                self.assert_invalid(files, "project-requires-folder-hub")
        for path in ("projects/early-idea/index.md", "projects/early-idea/context/index.md"):
            files = folder_store()
            del files[path]
            with self.subTest(path=path):
                self.assert_invalid(files, "missing-project-navigation")

    def test_folder_context_binding_must_match_its_owner_without_inventing_unassigned_binding(self):
        files = folder_store()
        path = "projects/early-idea/context/design.md"
        files[path] = note("projects", "reference:design", "Reference")
        self.assertTrue(canonical.validate_files(files)["valid"])
        replace_metadata(files, path, pc_project_id="other")
        result = canonical.validate_files(files, protected_paths={path})
        self.assertEqual(result["errors"], [{"path": ".metadata/export/[redacted]",
                                           "code": "project-context-membership-mismatch"}])
        files["projects/ownerless/context/design.md"] = files.pop(path)
        self.assert_invalid(files, "project-context-membership-mismatch")

    def test_folder_profile_keeps_project_identity_unique_across_hubs(self):
        files = folder_store()
        files["projects/second/project.md"] = files["projects/early-idea/project.md"]
        files["projects/second/index.md"] = b"# Second\n"
        files["projects/second/context/index.md"] = b"# Context\n"
        self.assert_invalid(files, "duplicate-project-identity")

    def test_canonical_marker_is_required_and_duplicate_json_is_not_accepted(self):
        files = empty_store()
        files[".metadata/plugin-requirements.json"] = json.dumps(requirement_document()).encode()
        self.assertFalse(canonical.is_canonical(files))
        self.assert_invalid(files, "missing-canonical-profile")
        files[".metadata/plugin-requirements.json"] = b'{"plugin":"personal-context","plugin":"other"}'
        self.assert_invalid(files, "missing-canonical-profile")
        files[".metadata/plugin-requirements.json"] = json.dumps({**requirement_document(canonical=True), "runtime_contract": True}).encode()
        self.assert_invalid(files, "unsupported-plugin-requirement")

    def test_profile_fields_required_but_descriptive_types_and_unknown_fields_remain_valid(self):
        files = empty_store()
        files["agents/review-preferences.md"] = note("agents", "agents:review", "Review Preference",
            custom_knowledge={"retain": [1, "two"]}, pc_provenance={"kind": "reviewed-migration"})
        self.assertTrue(canonical.validate_files(files)["valid"])
        replace_metadata(files, "agents/review-preferences.md", pc_schema_version=True)
        self.assert_invalid(files, "unsupported-concept-schema")
        replace_metadata(files, "agents/review-preferences.md", pc_schema_version=2, pc_section="persona")
        self.assert_invalid(files, "incorrect-concept-section")
        replace_metadata(files, "agents/review-preferences.md", pc_section="agents", pc_id="contains spaces")
        self.assert_invalid(files, "invalid-concept-identity")

    def test_duplicate_identity_is_detected_across_sections(self):
        files = empty_store()
        files["persona/example.md"] = note(identity="shared:example")
        files["agents/example.md"] = note("agents", "shared:example")
        result = self.assert_invalid(files, "duplicate-concept-identity")
        self.assertEqual(sum(error["code"] == "duplicate-concept-identity" for error in result["errors"]), 2)

    def test_known_types_must_live_in_their_own_sections(self):
        for kind in ("Repository", "Project", "Task", "Conversation", "Decision"):
            files = empty_store()
            files["persona/example.md"] = note(kind=kind)
            with self.subTest(kind=kind):
                self.assert_invalid(files, "incorrect-type-section")
        files = empty_store()
        files["projects/evidence.md"] = note("projects", "source:host", "Reference", pc_project_id="legacy-id")
        result = canonical.validate_files(files)
        self.assertTrue(result["valid"], result)
        self.assertEqual(result["projects"], 0)

    def test_legacy_directories_executable_files_and_random_names_are_rejected(self):
        for path in ("_system/catalog/catalog.json", "_system/graph/registry.json", "_system/recovery/runtime.py",
                     "tasks/task.py", "persona/thing-012345abcdef.md", "projects/01234567-89ab-cdef-0123-456789abcdef.md"):
            files = empty_store()
            files[path] = note()
            with self.subTest(path=path):
                self.assertFalse(canonical.validate_files(files)["valid"])
        files = empty_store()
        files["decisions/2026-09-21-format.md"] = note("decisions", "decision:format", "Decision")
        self.assertTrue(canonical.validate_files(files)["valid"])

    def test_paths_cannot_escape_or_use_wrong_file_content_types(self):
        for path in ("../outside.md", "/outside.md", "persona/../outside.md", "persona\\outside.md", "persona//outside.md"):
            files = empty_store()
            files[path] = note()
            with self.subTest(path=path):
                self.assert_invalid(files, "invalid-path")
        files = empty_store()
        files["persona/example.md"] = "must be bytes"
        self.assert_invalid(files, "invalid-file-content-type")

    def test_markdown_and_source_links_resolve_but_examples_and_urls_are_not_followed(self):
        files = empty_store()
        files["persona/example.md"] = note(body="""# Links
[Agent](../agents/index.md)
[Section](/projects/index.md#heading)
[Web](https://example.invalid/not-local)
[Mail](mailto:person@example.invalid)
[Reference][overview]
[overview]: ../tasks/index.md "Task index"

```markdown
[Example only](missing-example.md)
```
~~~markdown
[Other example](also-missing.md)
~~~
`[Inline example](missing.md)`
""", sources=[{"id": "knowledge", "resource": "decisions/index.md"}])
        result = canonical.validate_files(files)
        self.assertTrue(result["valid"], result)
        replace_metadata(files, "persona/example.md", sources=[{"resource": "decisions/missing.md"}])
        self.assert_invalid(files, "unresolved-or-unsafe-link")

    def test_source_observations_can_describe_retired_evidence_without_live_links(self):
        descriptions = [
            "Owner request during the design discussion",
            "Historical conversation evidence removed from this checkout; previous locator: ../conversations/foo.md#turn",
            "Historical local observation; previous locator: /home/example/private/state.json",
            "owner-request",
        ]
        files = empty_store()
        files["persona/example.md"] = note(sources=[{"resource": resource} for resource in descriptions])
        self.assertTrue(canonical.validate_files(files)["valid"])
        for locator in ("../projects/missing.md", "projects/missing.md", "README.md", "file:///private/source.md", "javascript:alert(1)", "data:text/plain,unsafe"):
            replace_metadata(files, "persona/example.md", sources=[{"resource": locator}])
            with self.subTest(locator=locator):
                self.assert_invalid(files, "unresolved-or-unsafe-link")
        files["README.md"] = b"---\ntype: Reference\n---\n# Store\n"
        replace_metadata(files, "persona/example.md", sources=[{"resource": "README.md"}])
        self.assertTrue(canonical.validate_files(files)["valid"])

    def test_broken_escaped_and_unsafe_links_fail(self):
        for target in ("missing.md", "../../outside.md", "%2e%2e/%2e%2e/outside.md", "file:///private/file", "javascript:alert(1)"):
            files = empty_store()
            files["persona/example.md"] = note(body=f"[Broken]({target})\n")
            with self.subTest(target=target):
                self.assert_invalid(files, "unresolved-or-unsafe-link")

    def test_protected_targets_resolve_without_exposing_private_identity_in_errors(self):
        files = empty_store()
        private_path = "persona/private-subject.md"
        files["agents/example.md"] = note("agents", "agents:example", body=f"[Protected](../{private_path})\n")
        self.assertTrue(canonical.validate_files(files, protected_paths={private_path})["valid"])
        files[private_path] = note(identity="persona:private", pc_schema_version=1, title="PRIVATE SUBJECT")
        result = canonical.validate_files(files, protected_paths={private_path})
        self.assertFalse(result["valid"])
        self.assertNotIn(private_path, json.dumps(result))
        self.assertNotIn("PRIVATE SUBJECT", json.dumps(result))
        self.assertEqual(result["errors"][0]["path"], ".metadata/export/[redacted]")

    def test_repository_catalog_comes_from_complete_canonical_rows_not_body_or_old_index(self):
        files = project_store()
        expected = row()
        self.assertEqual(canonical.catalog_document(files)["repositories"], [expected])
        expected["name"] = "reviewed-name"
        expected["branch"] = "reviewed-branch"
        replace_metadata(files, "repositories/demo.md", pc_repository=expected, custom_field="preserved")
        result = canonical.catalog_document(files)
        self.assertEqual(result["repositories"], [expected])
        self.assertEqual(canonical.parse_note(files["repositories/demo.md"])[1], "# Original human description\n")
        result["repositories"][0]["name"] = "changed result"
        self.assertEqual(canonical.catalog_document(files)["repositories"][0]["name"], "reviewed-name")
        files["_system/catalog/catalog.json"] = json.dumps({"repositories": [row()]}).encode()
        with self.assertRaises(canonical.CanonicalContextError):
            canonical.catalog_document(files)

    def test_repository_shape_credentials_and_identity_mismatches_are_rejected(self):
        variations = [{"dirty_count": True}, {"origin": "https://password@example.invalid/repo.git"},
                      {"kind": "persona"}, {"project_id": "bad id"}, {"commit": "unknown"},
                      {"extra_catalog_field": "not-in-v1"}]
        for changes in variations:
            files = project_store()
            replace_metadata(files, "repositories/demo.md", pc_repository={**row(), **changes})
            with self.subTest(changes=changes):
                self.assert_invalid(files, "invalid-repository-record")
        files = project_store()
        replace_metadata(files, "repositories/demo.md", pc_repository_id="other")
        self.assert_invalid(files, "repository-identity-mismatch")

    def test_project_membership_is_reciprocal_and_references_do_not_invent_projects(self):
        files = project_store()
        result = canonical.validate_files(files)
        self.assertTrue(result["valid"], result)
        self.assertEqual((result["projects"], result["repositories"]), (1, 1))
        replace_metadata(files, "projects/demo.md", pc_project={"id": "demo", "repository_ids": []})
        self.assert_invalid(files, "repository-project-membership-mismatch")
        files = project_store()
        del files["repositories/demo.md"]
        self.assert_invalid(files, "project-repository-membership-mismatch")
        files = project_store()
        replace_metadata(files, "projects/demo.md", pc_project={"id": "demo", "repository_ids": [REPO, REPO]})
        self.assert_invalid(files, "invalid-project-record")

    def test_index_exemptions_do_not_bypass_content_safety_or_size_limits(self):
        for content in (b"# Index\x00", b"x" * (canonical.MAX_NOTE_BYTES + 1)):
            files = empty_store()
            files["persona/index.md"] = content
            with self.subTest(size=len(content)):
                self.assert_invalid(files, "invalid-note-size-or-type")

    def test_typed_relations_target_canonical_concepts_and_preserve_evidence(self):
        files = project_store()
        relations = [{"target": "repositories/demo.md", "relation": "uses repository",
                      "evidence": {"kind": "reviewed catalog membership"}}]
        replace_metadata(files, "projects/demo.md", pc_relations=relations)
        self.assertTrue(canonical.validate_files(files)["valid"])
        self.assertEqual(canonical.parse_note(files["projects/demo.md"])[0]["pc_relations"], relations)
        for target in ("repositories/missing.md", "repositories/index.md", ".metadata/plugin-requirements.json"):
            replace_metadata(files, "projects/demo.md", pc_relations=[{"target": target, "relation": "uses repository"}])
            with self.subTest(target=target):
                self.assert_invalid(files, "unresolved-concept-relation")
        for relation in ({"target": "repositories/demo.md", "relation": []}, {"target": "../escape.md", "relation": "invalid"}):
            replace_metadata(files, "projects/demo.md", pc_relations=[relation])
            self.assert_invalid(files, "invalid-concept-relations")

    def test_unhashable_wrong_types_produce_static_errors_instead_of_crashing(self):
        for field, value in (("type", []), ("pc_id", {}), ("pc_section", []), ("pc_schema_version", []), ("pc_sensitivity", {})):
            files = empty_store()
            metadata, body = canonical.parse_note(note())
            metadata[field] = value
            files["persona/example.md"] = canonical.render_note(metadata, body)
            with self.subTest(field=field):
                self.assertFalse(canonical.validate_files(files)["valid"])


if __name__ == "__main__":
    unittest.main()
