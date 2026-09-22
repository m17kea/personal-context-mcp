from copy import deepcopy
from pathlib import Path
import tempfile
import unittest

from personal_context_mcp.demo import DEMO, parse_fixture, read_fixture, write_demo


class DemoTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.output = self.root / "bundle"
        self.raw = deepcopy(DEMO)

    def snapshot(self):
        return {str(p.relative_to(self.output)): p.read_bytes()
                for p in self.output.rglob("*.md")}

    def test_provenance_and_opaque_identity(self):
        self.assertEqual(write_demo(self.raw, self.output), {"created": 2, "preserved": 0})
        _, [action] = parse_fixture(self.raw)
        concept = self.output / "tasks" / (action.identifier + ".md")
        document = concept.read_text()
        self.assertRegex(concept.name, r"^[a-f0-9]{64}\.md$")
        for value in ("type: Task", "status: draft", "pc_task_status: proposed",
                      "by: personal-context-mcp/0.0.1", 'at: "2026-09-10T12:00:00Z"',
                      'resource: "https://example.invalid/mail/message-001"'):
            self.assertIn(value, document)
        source_id = document.split("  - id: ", 1)[1].splitlines()[0]
        self.assertIn(f"[^{source_id}]", document)
        self.assertIn("okf_version: '0.2'", (self.output / "index.md").read_text())
        self.assertNotIn("verified:", document)

    def test_rerun_and_user_edits_are_preserved(self):
        write_demo(self.raw, self.output)
        before = self.snapshot()
        self.assertEqual(write_demo(self.raw, self.output), {"created": 0, "preserved": 2})
        self.assertEqual(before, self.snapshot())
        edited = next((self.output / "tasks").glob("*.md"))
        edited.write_text("My reviewed content\n")
        self.raw["generated_at"] = "2026-09-11T12:00:00Z"
        self.raw["actions"][0]["title"] = "Updated proposal"
        write_demo(self.raw, self.output)
        self.assertEqual(edited.read_text(), "My reviewed content\n")

    def test_accounts_and_providers_do_not_collide(self):
        second = deepcopy(self.raw["actions"][0])
        second["account"] = "synthetic-another-account"
        third = deepcopy(self.raw["actions"][0])
        third["provider"] = "other-mail"
        self.raw["actions"].extend([second, third])
        write_demo(self.raw, self.output)
        self.assertEqual(len(list((self.output / "tasks").glob("*.md"))), 3)

    def test_identifiers_are_never_used_as_paths(self):
        self.raw["actions"][0]["message_id"] = "../../outside"
        self.raw["actions"][0]["action_id"] = "/tmp/escape"
        write_demo(self.raw, self.output)
        _, [action] = parse_fixture(self.raw)
        self.assertTrue((self.output / "tasks" / (action.identifier + ".md")).is_file())
        self.assertEqual(list(self.root.iterdir()), [self.output])

    def test_malformed_fixture_never_creates_bundle(self):
        for field, value in (("pc_task_status", "done"), ("due_date", "2026-02-30"),
                             ("title", "two\nlines"), ("title", "bad\ud800unicode"),
                             ("account", "real-account"),
                             ("source_resource", "https://real.example/email")):
            with self.subTest(field=field):
                raw = deepcopy(self.raw)
                raw["actions"][0][field] = value
                with self.assertRaises(ValueError):
                    write_demo(raw, self.output)
                self.assertFalse(self.output.exists())
        self.raw["generated_at"] = "2026-09-10T12:00:00"
        with self.assertRaises(ValueError):
            write_demo(self.raw, self.output)

    def test_duplicate_identity_and_json_fields_are_rejected(self):
        self.raw["actions"] *= 2
        with self.assertRaises(ValueError):
            parse_fixture(self.raw)
        fixture = self.root / "duplicate.json"
        fixture.write_text('{"actions": [], "actions": []}')
        with self.assertRaises(ValueError):
            read_fixture(fixture)

    def test_paths_cannot_traverse_or_follow_symlinks(self):
        with self.assertRaises(ValueError):
            write_demo(self.raw, self.root / ".." / "escape")
        outside = self.root / "outside"
        outside.mkdir()
        self.output.symlink_to(outside, target_is_directory=True)
        with self.assertRaises(OSError):
            write_demo(self.raw, self.output)
        self.output.unlink()
        self.output.mkdir()
        (self.output / "tasks").symlink_to(outside, target_is_directory=True)
        with self.assertRaises(OSError):
            write_demo(self.raw, self.output)
        self.assertEqual(list(outside.iterdir()), [])

    def test_existing_file_symlink_is_rejected_without_touching_target(self):
        outside = self.root / "outside.md"
        outside.write_text("Keep me\n")
        self.output.mkdir()
        (self.output / "index.md").symlink_to(outside)
        with self.assertRaises(ValueError):
            write_demo(self.raw, self.output)
        self.assertEqual(outside.read_text(), "Keep me\n")

    def test_example_fixture(self):
        fixture = Path(__file__).parents[1] / "examples" / "email-candidates.json"
        self.assertEqual(write_demo(read_fixture(fixture), self.output)["created"], 3)


if __name__ == "__main__":
    unittest.main()
