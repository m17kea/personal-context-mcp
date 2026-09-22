from copy import deepcopy
import hashlib
from pathlib import Path
import tempfile
import unittest

from personal_context_mcp.proposals import (
    content_sha256, preview_proposal, publish_reviewed, render_public_proposal,
    validate_candidate,
)


class ProposalTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        self.public = self.root / "public"
        (self.public / "docs").mkdir(parents=True)
        self.spec = self.public / "docs" / "specification.md"
        self.spec.write_text("# Synthetic specification\n", encoding="utf-8")
        self.base_hash = hashlib.sha256(self.spec.read_bytes()).hexdigest()
        self.candidate = {
            "format": "requirement-proposal/v1", "id": "synthetic-001",
            "base_spec_sha256": self.base_hash,
            "requirements": [{
                "id": "PC-011", "title": "Review fictional requirements",
                "requirement": "Require explicit review before publishing a proposal.",
                "acceptance": ["A changed proposal invalidates its content approval."],
                "source_event_ids": ["synthetic-private-source-001"],
            }],
        }

    def publish(self, candidate=None, **kwargs):
        candidate = candidate or self.candidate
        return publish_reviewed(
            candidate, kwargs.get("public_root", self.public),
            kwargs.get("expected_base_sha256", self.base_hash),
            kwargs.get("approved_content_sha256", content_sha256(candidate)),
        )

    def test_public_render_and_diff_exclude_private_provenance(self):
        document = render_public_proposal(self.candidate)
        preview = preview_proposal(self.candidate)
        for value in (document, preview):
            self.assertNotIn("synthetic-private-source-001", value)
            self.assertNotIn("source_event_ids", value)
            self.assertIn("PC-011", value)
            self.assertIn(self.base_hash, value)
        self.assertIn("--- /dev/null\n", preview)
        self.assertIn("+++ b/docs/proposals/synthetic-001.md\n", preview)
        self.assertEqual(preview_proposal(self.candidate, document), "")
        self.assertFalse((self.public / "docs" / "proposals").exists())
        self.assertEqual(content_sha256(self.candidate),
                         hashlib.sha256(document.encode("utf-8")).hexdigest())

    def test_publish_creates_exact_reviewed_document_and_preserves_spec(self):
        before = self.spec.read_bytes()
        target = self.publish()
        self.assertEqual(target.read_text(), render_public_proposal(self.candidate))
        self.assertEqual(self.spec.read_bytes(), before)
        self.assertEqual(list(target.parent.iterdir()), [target])
        self.assertEqual(target.stat().st_mode & 0o777, 0o644)

    def test_publication_requires_exact_content_approval(self):
        for approved in (None, "", "bad hash", "0" * 64):
            with self.subTest(approved=approved):
                with self.assertRaises(ValueError):
                    self.publish(approved_content_sha256=approved)
                self.assertFalse((self.public / "docs" / "proposals").exists())
        approved = content_sha256(self.candidate)
        self.candidate["requirements"][0]["requirement"] += " Changed after review."
        with self.assertRaisesRegex(ValueError, "reviewed hash"):
            self.publish(approved_content_sha256=approved)

    def test_private_source_updates_do_not_change_public_content(self):
        approved = content_sha256(self.candidate)
        self.candidate["requirements"][0]["source_event_ids"] = ["other-synthetic-source"]
        self.assertEqual(content_sha256(self.candidate), approved)

    def test_stale_baseline_and_expected_hash_conflict_fail_before_writes(self):
        with self.assertRaisesRegex(ValueError, "expected specification hash"):
            self.publish(expected_base_sha256="0" * 64)
        self.spec.write_text("# New synthetic specification\n")
        with self.assertRaisesRegex(ValueError, "baseline is stale"):
            self.publish()
        self.assertFalse((self.public / "docs" / "proposals").exists())

    def test_existing_proposal_preserves_user_edits_and_cleans_temporary(self):
        target = self.publish()
        target.write_text("User reviewed and edited this synthetic proposal.\n")
        with self.assertRaises(FileExistsError):
            self.publish()
        self.assertEqual(target.read_text(), "User reviewed and edited this synthetic proposal.\n")
        self.assertEqual(list(target.parent.iterdir()), [target])

    def test_candidate_paths_and_unreviewed_metadata_are_rejected(self):
        for identifier in ("../escape", "/tmp/escape", "contains/slash", ".", "..", "Uppercase"):
            with self.subTest(identifier=identifier):
                candidate = deepcopy(self.candidate)
                candidate["id"] = identifier
                with self.assertRaises(ValueError):
                    self.publish(candidate)
        candidate = deepcopy(self.candidate)
        candidate["private_note"] = "synthetic secret"
        with self.assertRaises(ValueError):
            self.publish(candidate)
        self.assertFalse((self.public / "docs" / "proposals").exists())

    def test_root_and_parent_traversal_or_symlinks_fail(self):
        with self.assertRaises(ValueError):
            self.publish(public_root=self.public / ".." / "public")
        link = self.root / "linked-public"
        link.symlink_to(self.public, target_is_directory=True)
        with self.assertRaises(OSError):
            self.publish(public_root=link)
        with self.assertRaises(OSError):
            self.publish(public_root=link / "docs")
        self.assertFalse((self.public / "docs" / "proposals").exists())

    def test_docs_and_proposals_symlinks_fail(self):
        docs = self.public / "docs"
        outside = self.root / "outside"
        docs.rename(outside)
        docs.symlink_to(outside, target_is_directory=True)
        with self.assertRaises(OSError):
            self.publish()
        docs.unlink()
        outside.rename(docs)
        outside.mkdir()
        (docs / "proposals").symlink_to(outside, target_is_directory=True)
        with self.assertRaises(OSError):
            self.publish()
        self.assertEqual(list(outside.iterdir()), [])

    def test_spec_and_existing_proposal_symlinks_fail(self):
        outside = self.root / "outside.md"
        self.spec.rename(outside)
        self.spec.symlink_to(outside)
        with self.assertRaises(OSError):
            self.publish()
        self.spec.unlink()
        outside.rename(self.spec)
        outside.write_text("Keep synthetic file unchanged.\n")
        proposals = self.public / "docs" / "proposals"
        proposals.mkdir()
        target = proposals / "synthetic-001.md"
        target.symlink_to(outside)
        with self.assertRaises(FileExistsError):
            self.publish()
        self.assertEqual(outside.read_text(), "Keep synthetic file unchanged.\n")
        self.assertEqual(list(proposals.iterdir()), [target])

    def test_validation_requires_evidence_and_bounded_structured_text(self):
        for field, value in (("title", "two\nlines"), ("title", "bad\ud800unicode"),
                             ("acceptance", []), ("acceptance", [False]),
                             ("source_event_ids", []), ("source_event_ids", ["dup", "dup"]),
                             ("requirement", ""), ("id", "../../escape")):
            with self.subTest(field=field, value=value):
                candidate = deepcopy(self.candidate)
                candidate["requirements"][0][field] = value
                with self.assertRaises(ValueError):
                    validate_candidate(candidate)
        self.candidate["requirements"] *= 2
        with self.assertRaises(ValueError):
            validate_candidate(self.candidate)

    def test_validated_candidate_is_independent_and_markdown_is_escaped(self):
        candidate = validate_candidate(self.candidate)
        candidate["requirements"][0]["acceptance"].append("Synthetic additional criterion.")
        self.assertEqual(len(self.candidate["requirements"][0]["acceptance"]), 1)
        self.candidate["requirements"][0]["title"] = "<script> & [link](https://example.invalid)"
        rendered = render_public_proposal(self.candidate)
        self.assertNotIn("<script>", rendered)
        self.assertNotIn("[link](", rendered)


if __name__ == "__main__":
    unittest.main()
