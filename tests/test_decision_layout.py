"""Owner-bound decision migration preserves meaning, identity and protection."""

import copy
import hashlib
import json
import os
from pathlib import Path
import subprocess
import tempfile
import unittest

from personal_context_mcp import canonical_context as canonical
from personal_context_mcp import decision_layout as layout
from personal_context_mcp import section_commands
from personal_context_mcp import selective_export as transport
from personal_context_mcp.canonical_migration import _load
from personal_context_mcp.memory_store import AgeCipher
from personal_context_mcp.plugin_runtime import requirement_document


REPO = "repo-" + "a" * 64
SECTIONS = ("persona", "agents", "projects", "repositories", "tasks", "decisions")
DESTINATIONS = {
    "decisions/agent-choice.md": "agents/agent-choice.md",
    "decisions/persona-choice.md": "persona/persona-choice.md",
    "decisions/project-choice.md": "projects/demo/context/project-choice.md",
    "decisions/task-choice.md": "tasks/task-choice.md",
}
DECISION_NAV = b"- [Decisions](decisions/index.md)\n"


def digest(data):
    return hashlib.sha256(data).hexdigest()


def note(section, kind, identity, body, **metadata):
    return canonical.render_note({"type": kind, "title": "Synthetic " + kind,
                                  "pc_schema_version": 2, "pc_id": identity,
                                  "pc_section": section, "pc_sensitivity": "ordinary",
                                  "owner_extension": {"confidence": "unverified", "values": [None, 7, False]},
                                  **metadata}, body)


def fixture():
    row = {"id": REPO, "kind": "project", "role": "project", "name": "demo",
           "origin": "https://example.invalid/demo.git", "branch": "main", "commit": "b" * 40,
           "project_id": "demo", "dirty_count": 2, "untracked_count": 3}
    files = {"index.md": b'---\nokf_version: "0.2"\nowner_note: Keep authored root metadata\n---\n# Context\n\n'
             b"Keep this introduction.\n\n- [Projects](projects/index.md)\n" + DECISION_NAV,
             ".metadata/plugin-requirements.json": json.dumps(requirement_document(capabilities=[
                 "canonical-okf-v1", "selective-export-v2", "project-folders-v1", "distilled-context-v1"])).encode()}
    files.update({section + "/index.md": ("# " + section.capitalize() + "\n").encode() for section in SECTIONS})
    files["projects/index.md"] += b"\n[Demo](demo/project.md)\n"
    files["projects/demo/index.md"] = b"# Demo navigation\n\n[Project](project.md)\n[Context](context/index.md)\n"
    files["projects/demo/context/index.md"] = b"# Project context\n\nKeep this context guidance.\n[Project](../project.md)\n"
    files["projects/demo/project.md"] = note("projects", "Project", "project:demo",
        "# Demo\n\nPreserve authored goals.\n\n[Context](context/index.md)\n",
        pc_project={"id": "demo", "repository_ids": [REPO]},
        pc_name_approval={"name": "Demo", "reviewed_sha256": "c" * 64})
    files["repositories/demo.md"] = note("repositories", "Repository", REPO,
        "# Repository\n\n[Project](../projects/demo/project.md)\n[Choice](../decisions/project-choice.md#rationale)\n",
        pc_repository_id=REPO, pc_repository=row,
        pc_relations=[{"target": "decisions/project-choice.md", "relation": "informed by", "evidence": "Owner choice"}],
        sources=[{"id": "choice", "resource": "decisions/project-choice.md", "observed_at": "2026-09-21"}])
    files["tasks/small-work.md"] = note("tasks", "Task", "task:small-work", "# Small work\n\nA standalone action.\n")
    for name in ("agent", "persona", "project", "task"):
        files["decisions/" + name + "-choice.md"] = note("decisions", "Decision", "decision:" + name,
            "# Choice\n\nKeep the original " + name + " decision.\n",
            pc_provenance={"migration": {"source_path": "decisions/" + name + "-choice.md"},
                           "source_sha256": "d" * 64, "observation": "historical evidence"})
    metadata, body = canonical.parse_note(files["decisions/agent-choice.md"])
    metadata["sources"] = [{"id": "repository", "resource": "../repositories/demo.md", "owner_comment": "Keep this citation"}]
    metadata["pc_relations"] = [{"target": "decisions/project-choice.md", "relation": "related to"}]
    metadata["pc_implementation_superseded_by"] = "decisions/project-choice.md"
    body += ("\n[Related](project-choice.md?view=full#rationale)\n[Repository][repository]\n\n"
             "[repository]: ../repositories/demo.md#source\n\n"
             "`[Historical syntax](project-choice.md)`\n\n"
             "```markdown\n[Example](project-choice.md)\n```\n")
    files["decisions/agent-choice.md"] = canonical.render_note(metadata, body)
    files["decisions/index.md"] = (
        "# Decisions\n\nCanonical records maintained through the Personal Context plugin.\n\n"
        "Sensitive records are available in the separate private Markdown vault.\n\n" +
        "".join("- [" + name + " choice](" + name + "-choice.md)\n" for name in ("agent", "persona", "project", "task")) +
        "\n[Personal Context](../index.md)\n").encode()
    return files


def review(files):
    moves = {old: {"destination": target, "sha256": digest(files[old])} for old, target in DESTINATIONS.items()}
    moves["decisions/project-choice.md"]["project_id"] = "demo"
    moves["decisions/task-choice.md"]["task_id"] = "task:small-work"
    return {"format": layout.REVIEW_FORMAT, "moves": moves,
            "replacements": {"index.md": {"sha256": digest(files["index.md"]),
                                             "text": files["index.md"].replace(DECISION_NAV, b"").decode()}},
            "retire": {"decisions/index.md": digest(files["decisions/index.md"])}}


class FakeCipher:
    """Synthetic framing for filesystem tests; this is not encryption."""
    recipient = "age1" + "q" * 58

    def encrypt(self, data):
        return b"SYNTHETIC:" + data[::-1]

    def decrypt(self, data):
        if not data.startswith(b"SYNTHETIC:"):
            raise ValueError("invalid synthetic frame")
        return data[10:][::-1]


class DecisionLayoutTests(unittest.TestCase):
    def migrate(self, files=None, *, protected=(), document=None):
        files = fixture() if files is None else files
        return layout.organise_files(files, protected_paths=protected, review=review(files) if document is None else document)

    def assert_refused(self, files, document):
        before = copy.deepcopy(files)
        with self.assertRaises(ValueError):
            layout.organise_files(files, review=document)
        self.assertEqual(before, files)

    def test_owner_moves_preserve_catalog_identity_authored_body_and_unknown_metadata(self):
        files = fixture()
        original = copy.deepcopy(files)
        result = self.migrate(files)
        self.assertEqual(original, files)
        self.assertEqual(DESTINATIONS, result["moves"])
        self.assertEqual(["decisions/index.md"], result["removed"])
        self.assertFalse(any(path.startswith("decisions/") for path in result["files"]))
        self.assertTrue(result["validation"]["valid"])
        self.assertEqual(canonical.catalog_document(files), canonical.catalog_document(result["files"]))
        self.assertEqual(5, len(result["validation"]["sections"]))
        for source, destination in DESTINATIONS.items():
            before, old_body = canonical.parse_note(files[source])
            after, new_body = canonical.parse_note(result["files"][destination])
            for key in ("pc_id", "type", "title", "owner_extension", "pc_provenance", "pc_sensitivity"):
                self.assertEqual(before[key], after[key], key)
            self.assertEqual(destination.split("/")[0], after["pc_section"])
            self.assertIn("Keep the original", new_body)
            if source != "decisions/agent-choice.md":
                self.assertEqual(old_body, new_body)
        for unchanged in ("projects/demo/project.md", "projects/demo/index.md", "projects/demo/context/index.md", "tasks/small-work.md"):
            self.assertEqual(original[unchanged], result["files"][unchanged])
        self.assertEqual("demo", canonical.parse_note(result["files"][DESTINATIONS["decisions/project-choice.md"]])[0]["pc_project_id"])
        self.assertEqual("task:small-work", canonical.parse_note(result["files"][DESTINATIONS["decisions/task-choice.md"]])[0]["pc_task_id"])

    def test_reverse_links_references_source_citations_and_declared_metadata_rebase(self):
        result = self.migrate()
        metadata, body = canonical.parse_note(result["files"]["agents/agent-choice.md"])
        self.assertIn("[Related](../projects/demo/context/project-choice.md?view=full#rationale)", body)
        self.assertIn("[repository]: ../repositories/demo.md#source", body)
        self.assertIn("`[Historical syntax](project-choice.md)`", body)
        self.assertIn("```markdown\n[Example](project-choice.md)\n```", body)
        self.assertEqual("../repositories/demo.md", metadata["sources"][0]["resource"])
        self.assertEqual("projects/demo/context/project-choice.md", metadata["pc_relations"][0]["target"])
        self.assertEqual("projects/demo/context/project-choice.md", metadata["pc_implementation_superseded_by"])
        metadata, body = canonical.parse_note(result["files"]["repositories/demo.md"])
        self.assertIn("[Choice](../projects/demo/context/project-choice.md#rationale)", body)
        self.assertEqual("projects/demo/context/project-choice.md", metadata["sources"][0]["resource"])
        self.assertEqual("projects/demo/context/project-choice.md", metadata["pc_relations"][0]["target"])

    def test_historical_and_opaque_resource_metadata_are_not_active_link_fields(self):
        files = fixture()
        metadata, body = canonical.parse_note(files["decisions/agent-choice.md"])
        metadata["pc_provenance"]["resource"] = "decisions/project-choice.md"
        metadata["owner_extension"]["resource"] = "decisions/project-choice.md"
        files["decisions/agent-choice.md"] = canonical.render_note(metadata, body)
        result = self.migrate(files)
        after, _ = canonical.parse_note(result["files"]["agents/agent-choice.md"])
        self.assertEqual(metadata["pc_provenance"], after["pc_provenance"])
        self.assertEqual(metadata["owner_extension"], after["owner_extension"])

    def test_reviewed_body_replacement_is_rebased_from_old_coordinates_and_keeps_metadata(self):
        files = fixture()
        document = review(files)
        path = "decisions/project-choice.md"
        document["replacements"][path] = {"sha256": digest(files[path]),
            "body": "# Updated owner choice\n\nReviewed replacement.\n[Agent](agent-choice.md)\n[Repository](../repositories/demo.md)\n"}
        result = self.migrate(files, document=document)
        metadata, body = canonical.parse_note(result["files"][DESTINATIONS[path]])
        self.assertEqual("decision:project", metadata["pc_id"])
        self.assertEqual(canonical.parse_note(files[path])[0]["pc_provenance"], metadata["pc_provenance"])
        self.assertNotIn("Keep the original project", body)
        self.assertIn("[Agent](../../../agents/agent-choice.md)", body)
        self.assertIn("[Repository](../../../repositories/demo.md)", body)

    def test_reviewed_navigation_replacement_keeps_authored_text_and_fenced_examples(self):
        files = fixture()
        example = b"\n## Historical example\n\n```markdown\n" + DECISION_NAV + b"```\n"
        files["index.md"] += example
        document = review(files)
        document["replacements"]["index.md"]["text"] = files["index.md"].replace(DECISION_NAV, b"", 1).decode()
        document["replacements"]["projects/demo/context/index.md"] = {
            "sha256": digest(files["projects/demo/context/index.md"]),
            "text": files["projects/demo/context/index.md"].decode() + "\n[Project choice](../../../decisions/project-choice.md)\n"}
        result = self.migrate(files, document=document)
        self.assertIn(example, result["files"]["index.md"])
        self.assertIn(b"Keep this context guidance.", result["files"]["projects/demo/context/index.md"])
        self.assertIn(b"[Project choice](project-choice.md)", result["files"]["projects/demo/context/index.md"])

    def test_repeat_is_exact_and_rejects_obsolete_review(self):
        files = fixture()
        first = self.migrate(files)
        second = layout.organise_files(first["files"], protected_paths=first["protected_paths"])
        self.assertEqual(first["files"], second["files"])
        self.assertEqual(first["protected_paths"], second["protected_paths"])
        self.assertEqual({}, second["moves"])
        self.assertEqual([], second["removed"])
        with self.assertRaises(ValueError):
            layout.organise_files(first["files"], review=review(files))

    def test_missing_stale_partial_and_extra_reviews_fail_without_input_changes(self):
        files = fixture()
        bad_documents = [None, {}, {**review(files), "extra": True}]
        for field, path in (("moves", "decisions/agent-choice.md"), ("replacements", "index.md"), ("retire", "decisions/index.md")):
            document = review(files)
            if field == "retire":
                document[field][path] = "0" * 64
            else:
                document[field][path]["sha256"] = "0" * 64
            bad_documents.append(document)
        incomplete = review(files)
        del incomplete["moves"]["decisions/task-choice.md"]
        bad_documents.append(incomplete)
        no_navigation = review(files)
        no_navigation["replacements"] = {}
        bad_documents.append(no_navigation)
        extra_retirement = review(files)
        extra_retirement["retire"]["agents/index.md"] = digest(files["agents/index.md"])
        bad_documents.append(extra_retirement)
        extra_move_field = review(files)
        extra_move_field["moves"]["decisions/agent-choice.md"]["sensitivity"] = "ordinary"
        bad_documents.append(extra_move_field)
        for document in bad_documents:
            with self.subTest(document=document):
                self.assert_refused(files, document)

    def test_unsafe_destinations_unknown_owner_and_wrong_owner_location_are_rejected(self):
        files = fixture()
        for destination in ("../agent-choice.md", "/agents/agent-choice.md", "agents/../agent-choice.md",
                            "agents//agent-choice.md", "agents/agent\\choice.md", "agents/choice\x00.md",
                            "agents/.git/choice.md", "agents/index.md", "agents/log.md", "agents/random-abc123def123.md",
                            "repositories/agent-choice.md", "decisions/agent-choice.md", "agents/agent-choice.txt", None):
            with self.subTest(destination=destination):
                document = review(files)
                document["moves"]["decisions/agent-choice.md"]["destination"] = destination
                self.assert_refused(files, document)
        for source, field, value in (("decisions/project-choice.md", "project_id", "missing-project"),
                                     ("decisions/task-choice.md", "task_id", "task:missing"),
                                     ("decisions/task-choice.md", "task_id", "project:demo"),
                                     ("decisions/project-choice.md", "destination", "projects/unknown/context/project-choice.md"),
                                     ("decisions/project-choice.md", "destination", "projects/demo/project-choice.md")):
            with self.subTest(source=source, field=field, value=value):
                document = review(files)
                document["moves"][source][field] = value
                self.assert_refused(files, document)

    def test_existing_conflicting_owner_or_missing_required_binding_cannot_be_overwritten(self):
        for metadata_change in ({"pc_project_id": "another-project"}, {"pc_task_id": "task:small-work"}):
            files = fixture()
            metadata, body = canonical.parse_note(files["decisions/project-choice.md"])
            files["decisions/project-choice.md"] = canonical.render_note({**metadata, **metadata_change}, body)
            self.assert_refused(files, review(files))
        files = fixture()
        for source, field in (("decisions/project-choice.md", "project_id"), ("decisions/task-choice.md", "task_id")):
            document = review(files)
            del document["moves"][source][field]
            self.assert_refused(files, document)

    def test_duplicate_existing_and_file_directory_destination_collisions_fail(self):
        files = fixture()
        duplicate = review(files)
        duplicate["moves"]["decisions/persona-choice.md"]["destination"] = DESTINATIONS["decisions/agent-choice.md"]
        self.assert_refused(files, duplicate)
        files["agents/agent-choice.md"] = note("agents", "Preference", "preference:existing", "Keep the existing owner file.\n")
        self.assert_refused(files, review(files))
        files = fixture()
        files["agents/agent-choice.md/evidence.md"] = note("agents", "Reference", "reference:nested", "Preserve existing nested evidence.\n")
        self.assert_refused(files, review(files))

    def test_authored_old_index_and_nondecision_or_unmapped_content_cannot_be_retired(self):
        for extra in (b"\nOwner-authored index knowledge.\n", b"\n```markdown\n- [Example](agent-choice.md)\n```\n"):
            files = fixture()
            files["decisions/index.md"] += extra
            self.assert_refused(files, review(files))
        files = fixture()
        files["decisions/index.md"] = b"---\nowner_note: Keep this annotation\n---\n" + files["decisions/index.md"]
        self.assert_refused(files, review(files))
        for extra_path, extra in (("decisions/log.md", b"# History\n\nKeep authored history.\n"),
                                  ("decisions/evidence.md", note("decisions", "Reference", "reference:history", "Keep evidence.\n")),
                                  ("decisions/extra-choice.md", note("decisions", "Decision", "decision:extra", "Keep extra decision.\n"))):
            files = fixture()
            files[extra_path] = extra
            self.assert_refused(files, review(files))
        files = fixture()
        metadata, body = canonical.parse_note(files["decisions/agent-choice.md"])
        files["decisions/agent-choice.md"] = canonical.render_note({**metadata, "type": "Reference"}, body)
        self.assert_refused(files, review(files))

    def test_remaining_markdown_and_source_links_to_retired_index_fail_closed(self):
        for extra in (note("persona", "Reference", "reference:old-index", "[Retained evidence](../decisions/index.md)\n"),
                      note("persona", "Reference", "reference:old-index", "Keep source evidence.\n",
                           sources=[{"id": "old-index", "resource": "decisions/index.md"}])):
            files = fixture()
            files["persona/old-index.md"] = extra
            self.assert_refused(files, review(files))

    def test_replacement_cannot_mutate_unmoved_notes_metadata_or_create_dangling_links(self):
        files = fixture()
        for source, row in (("tasks/small-work.md", {"body": "Changed without a decision move.\n"}),
                            ("decisions/agent-choice.md", {"body": "Changed.\n", "pc_id": "decision:replacement"}),
                            ("decisions/agent-choice.md", {"body": "[Missing](missing.md)\n"}),
                            ("decisions/index.md", {"text": "# Empty now\n"})):
            document = review(files)
            document["replacements"][source] = {"sha256": digest(files[source]), **row}
            self.assert_refused(files, document)

    def test_protection_floor_survives_body_replacement_and_spreads_to_reverse_links(self):
        files = fixture()
        document = review(files)
        private = "decisions/project-choice.md"
        document["replacements"][private] = {"sha256": digest(files[private]), "body": "A now innocuous revised choice.\n"}
        result = self.migrate(files, protected={private}, document=document)
        self.assertIn(DESTINATIONS[private], result["protected_paths"])
        self.assertIn("repositories/demo.md", result["protected_paths"])
        self.assertIn("agents/agent-choice.md", result["protected_paths"])
        self.assertNotIn(private, result["files"])

    def test_declared_sensitive_replacement_and_metadata_only_relationship_are_protected(self):
        files = fixture()
        private = "decisions/persona-choice.md"
        metadata, body = canonical.parse_note(files[private])
        files[private] = canonical.render_note({**metadata, "pc_sensitivity": "sensitive"}, body)
        files["agents/relation-note.md"] = note("agents", "Reference", "reference:relation", "Only a metadata relation.\n",
            pc_relations=[{"target": private, "relation": "informed by"}])
        result = self.migrate(files)
        self.assertIn(DESTINATIONS[private], result["protected_paths"])
        self.assertIn("agents/relation-note.md", result["protected_paths"])

    def test_credentials_in_reviewed_body_are_rejected(self):
        files = fixture()
        document = review(files)
        source = "decisions/agent-choice.md"
        document["replacements"][source] = {"sha256": digest(files[source]),
            "body": "-----BEGIN OPENSSH PRIVATE KEY-----\nsynthetic-not-a-real-key\n-----END OPENSSH PRIVATE KEY-----\n"}
        self.assert_refused(files, document)

    def _source(self, base, files, protected=(), cipher=None):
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
        transport.export_files(entries, repository, cipher)
        review_path = base / "review.json"
        review_path.write_text(json.dumps(review(files)))
        review_path.chmod(0o600)
        return repository, review_path

    def _roundtrip(self, base, cipher):
        files = fixture()
        private = "decisions/project-choice.md"
        expected = self.migrate(files, protected={private})
        source, review_path = self._source(base, files, {private}, cipher)
        before = {p.relative_to(source).as_posix(): p.read_bytes() for p in source.rglob("*") if p.is_file()}
        destination = base / "candidate"
        result = layout.prepare_layout(source, destination, cipher, review=review_path)
        self.assertFalse(result["source_modified"])
        self.assertFalse(result["published"])
        self.assertEqual(4, result["moved_records"])
        self.assertTrue(section_commands.check(destination, cipher)["valid"])
        actual, protected = _load(destination, cipher)
        self.assertEqual(expected["files"], actual)
        self.assertEqual(expected["protected_paths"], protected)
        self.assertFalse((destination / "decisions").exists())
        self.assertFalse((destination / DESTINATIONS[private]).exists())
        restored = base / "restored"
        transport.import_files(destination, restored, cipher)
        self.assertEqual(actual, {p.relative_to(restored).as_posix(): p.read_bytes() for p in restored.rglob("*") if p.is_file()})
        self.assertEqual(before, {p.relative_to(source).as_posix(): p.read_bytes() for p in source.rglob("*") if p.is_file()})
        self.assertEqual(files, _load(source, cipher)[0])
        return destination

    def test_selective_roundtrip_keeps_source_unchanged_and_protected_notes_unpublished(self):
        with tempfile.TemporaryDirectory() as temporary:
            self._roundtrip(Path(temporary), FakeCipher())

    @unittest.skipUnless(os.environ.get("PERSONAL_CONTEXT_AGE_TEST_BINARY"), "set PERSONAL_CONTEXT_AGE_TEST_BINARY for real age")
    def test_actual_age_roundtrip_restores_all_logical_bytes_without_plaintext_secret(self):
        with tempfile.TemporaryDirectory() as temporary:
            base = Path(temporary)
            binary = Path(os.environ["PERSONAL_CONTEXT_AGE_TEST_BINARY"])
            keygen = binary.with_name("age-keygen")
            key = base / "synthetic.agekey"
            subprocess.run([str(keygen), "-o", str(key)], check=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
            key.chmod(0o600)
            recipient = subprocess.run([str(keygen), "-y", str(key)], check=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE).stdout.decode().strip()
            destination = self._roundtrip(base, AgeCipher(binary, recipient, key))
            for path in destination.rglob("*"):
                if path.is_file():
                    self.assertNotIn(b"Keep the original project decision.", path.read_bytes())
                    self.assertNotIn(b"AGE-SECRET-KEY-", path.read_bytes())

    def test_prepare_rejects_duplicate_json_case_collisions_and_stale_reviews_without_output(self):
        for variant in ("duplicate-key", "case-collision", "stale"):
            with self.subTest(variant=variant), tempfile.TemporaryDirectory() as temporary:
                base = Path(temporary)
                files = fixture()
                source, review_path = self._source(base, files)
                document = review(files)
                if variant == "duplicate-key":
                    review_path.write_text(json.dumps(document)[:-1] + ', "moves": {}}')
                elif variant == "case-collision":
                    document["moves"]["decisions/persona-choice.md"]["destination"] = "agents/Agent-Choice.md"
                    review_path.write_text(json.dumps(document))
                else:
                    document["moves"]["decisions/agent-choice.md"]["sha256"] = "0" * 64
                    review_path.write_text(json.dumps(document))
                destination = base / "candidate"
                with self.assertRaises(ValueError):
                    layout.prepare_layout(source, destination, review=review_path)
                self.assertFalse(destination.exists())
                self.assertEqual(files, _load(source, None)[0])

    def test_prepare_refuses_existing_destination_and_review_inside_git(self):
        for variant in ("existing", "git-review"):
            with self.subTest(variant=variant), tempfile.TemporaryDirectory() as temporary:
                base = Path(temporary)
                files = fixture()
                source, review_path = self._source(base, files)
                destination = base / "candidate"
                if variant == "existing":
                    destination.mkdir(mode=0o700)
                    (destination / "owner.txt").write_text("Owner-created content")
                else:
                    git_directory = base / "review-repository"
                    git_directory.mkdir(mode=0o700)
                    subprocess.run(["git", "init", "-q", str(git_directory)], check=True,
                                   stdout=subprocess.PIPE, stderr=subprocess.PIPE)
                    review_path.rename(git_directory / "review.json")
                    review_path = git_directory / "review.json"
                with self.assertRaises(ValueError):
                    layout.prepare_layout(source, destination, review=review_path)
                if variant == "existing":
                    self.assertEqual("Owner-created content", (destination / "owner.txt").read_text())
                else:
                    self.assertFalse(destination.exists())
                self.assertEqual(files, _load(source, None)[0])


if __name__ == "__main__":
    unittest.main()
