#!/usr/bin/env python3
"""Exercise real temporary bundles without network access."""

from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

import importlib.util

VALIDATOR = (Path(__file__).resolve().parents[1] / "plugins/personal-context/skills/okf-memory/scripts/validate_bundle.py")
_spec = importlib.util.spec_from_file_location("plugin_okf_validator", VALIDATOR)
_module = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_module)
validate_bundle = _module.validate_bundle


class BundleTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.root = Path(self.temporary.name) / "bundle"
        self.root.mkdir()

    def write(self, name, content):
        path = self.root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content, encoding="utf-8")
        return path

    def test_minimal_unknown_type_and_empty_bundle(self):
        self.assertEqual(validate_bundle(self.root)["errors"], [])
        self.assertTrue(validate_bundle(self.root / "missing")["errors"])
        self.write("decision.md", "---\ntype: future-custom-type\nunknown_field: 42\n---\nMemory\n")
        result = validate_bundle(self.root)
        self.assertEqual(result, {"files_checked": 1, "errors": [], "warnings": []})

    def test_single_and_list_verification_with_timezone(self):
        self.write("single.md", "---\ntype: procedure\nverified: {by: agent, at: '2026-09-13T10:00:00+01:00'}\n---\n")
        self.write("list.md", "---\ntype: fact\nverified:\n  - by: user\n    at: 2026-09-13T09:00:00Z\n---\n")
        result = validate_bundle(self.root)
        self.assertEqual(result["errors"], [])
        self.assertEqual(result["warnings"], [])

    def test_bad_yaml_missing_type_invalid_type_and_utf8(self):
        self.write("yaml.md", "---\ntype: [broken\n---\n")
        self.write("missing.md", "---\ndescription: no type\n---\n")
        self.write("type.md", "---\ntype: true\n---\n")
        self.write("plain.md", "no frontmatter\n")
        (self.root / "bytes.md").write_bytes(b"\xff")
        self.assertEqual(len(validate_bundle(self.root)["errors"]), 5)

    def test_reserved_index_metadata(self):
        self.write("index.md", "---\nokf_version: '0.2'\n---\n# Index\n")
        self.write("nested/index.md", "# Local index\n")
        self.assertEqual(validate_bundle(self.root)["errors"], [])
        self.write("nested/index.md", "---\nokf_version: '0.2'\n---\n")
        self.assertEqual(len(validate_bundle(self.root)["errors"]), 1)
        self.write("index.md", "---\nokf_version: '0.2'\ntype: index\n---\n")
        self.assertEqual(len(validate_bundle(self.root)["errors"]), 2)

    def test_log_date_groups_and_fenced_examples(self):
        self.write("log.md", "# Directory Update Log\n## 2026-09-13\n* **Update**: example\n```md\n## example heading\n```\n")
        self.assertEqual(validate_bundle(self.root)["errors"], [])
        self.write("log.md", "## 2026-02-30\n* impossible date\n## yesterday\n")
        self.assertEqual(len(validate_bundle(self.root)["errors"]), 2)

    def test_optional_dates_and_staleness_only_warn(self):
        self.write("stale.md", "---\ntype: fact\nstale_after: '2000-01-01T00:00:00Z'\nverified: {at: yesterday}\n---\n")
        self.write("optional.md", "---\ntype: fact\ndescription: 7\ngenerated: {at: '2026-09-13T09:00:00'}\nstale_after: invalid\n---\n")
        result = validate_bundle(self.root)
        self.assertEqual(result["errors"], [])
        self.assertEqual(len(result["warnings"]), 5)
        self.assertTrue(any("recheck" in warning for warning in result["warnings"]))

    def test_optional_metadata_shapes_only_warn(self):
        self.write("shape.md", "---\ntype: fact\nverified: 1\nsources: invalid\ngenerated: []\nusage_window: []\n---\n")
        result = validate_bundle(self.root)
        self.assertEqual(result["errors"], [])
        self.assertEqual(len(result["warnings"]), 4)

    def test_escaping_symlinks_are_not_read(self):
        outside = Path(self.temporary.name) / "outside"
        outside.mkdir()
        (outside / "unsafe.md").write_text("not OKF", encoding="utf-8")
        (self.root / "escape.md").symlink_to(outside / "unsafe.md")
        (self.root / "escape-dir").symlink_to(outside, target_is_directory=True)
        result = validate_bundle(self.root)
        self.assertEqual(result["files_checked"], 0)
        self.assertEqual(len(result["errors"]), 2)
        self.assertTrue(all("not followed" in error for error in result["errors"]))

    def test_yaml_object_tags_are_never_executed(self):
        marker = self.root / "executed"
        self.write("unsafe.md", f"---\ntype: fact\nx: !!python/object/apply:os.system ['touch {marker}']\n---\n")
        self.assertTrue(validate_bundle(self.root)["errors"])
        self.assertFalse(marker.exists())

    def test_cyclic_bundle_symlink_reports_error(self):
        cycle = Path(self.temporary.name) / "cycle"
        cycle.symlink_to(cycle)
        self.assertTrue(validate_bundle(cycle)["errors"])

    def test_cli_exit_status(self):
        script = VALIDATOR
        self.write("warning.md", "---\ntype: fact\nstale_after: invalid\n---\n")
        valid = subprocess.run([sys.executable, str(script), str(self.root)], capture_output=True, text=True)
        self.assertEqual(valid.returncode, 0)
        self.assertIn("not full conformance", valid.stdout)
        self.write("error.md", "missing frontmatter")
        invalid = subprocess.run([sys.executable, str(script), str(self.root)], capture_output=True, text=True)
        self.assertEqual(invalid.returncode, 1)
        self.assertIn("1 errors", invalid.stdout)


if __name__ == "__main__":
    unittest.main()
