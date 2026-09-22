"""Exercise the installed-style CLI across a concise profile migration."""

import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from personal_context_mcp import canonical_context as canonical
from personal_context_mcp import project_layout, selective_export
from test_project_layout import fixture


class ConciseMetadataWorkflowTests(unittest.TestCase):
    def test_packaged_migration_edit_export_and_refresh_preserve_catalog(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            public = root / "implementation"
            public.mkdir()
            plugin = root / "plugin"
            source = Path(__file__).resolve().parents[1]
            built = subprocess.run([sys.executable, "-I", str(source / "scripts/build_plugin.py"),
                                    "--output", str(plugin)], capture_output=True, text=True)
            self.assertEqual(built.returncode, 0, built.stderr)

            def cli(*args):
                completed = subprocess.run([sys.executable, "-I", "-S", str(plugin / "scripts/cli.py"),
                                            *map(str, args)], cwd=root, capture_output=True, text=True)
                self.assertEqual(completed.returncode, 0, completed.stderr)
                return json.loads(completed.stdout)

            original = project_layout.organise_files(fixture())["files"]
            catalog = canonical.catalog_document(original)
            entries = []
            for number, (path, data) in enumerate(original.items()):
                input_path = root / ("input-" + str(number))
                input_path.write_bytes(data)
                input_path.chmod(0o600)
                entries.append({"source": input_path, "path": path, "group": "synthetic",
                                "sensitivity": "ordinary"})
            store, candidate, vault = (root / name for name in ("store", "candidate", "vault"))
            selective_export.export_files(entries, store)
            before = {p.relative_to(store): p.read_bytes() for p in store.rglob("*") if p.is_file()}
            prepared = cli("section", "simplify-metadata", "--repository", store,
                           "--destination", candidate, "--public-root", public)
            self.assertFalse(prepared["source_modified"])
            self.assertEqual(before, {p.relative_to(store): p.read_bytes()
                                      for p in store.rglob("*") if p.is_file()})
            self.assertTrue(cli("section", "check", "--repository", candidate)["valid"])
            notes = cli("section", "list", "--repository", candidate, "--section", "projects")["notes"]
            self.assertEqual([item["id"] for item in notes], ["project:demo"])
            adapter = root / "adapter"
            cli("section", "export-catalog", "--repository", candidate, "--destination", adapter)
            self.assertEqual(json.loads((adapter / "registry/catalog.json").read_bytes()), catalog)
            cli("context", "import-export", "--export", candidate, "--destination", vault,
                "--public-root", public)
            path = "projects/demo/project.md"
            data = (vault / path).read_bytes()
            metadata, body = canonical.parse_note(data)
            self.assertNotIn("pc_section", metadata)
            self.assertNotIn("pc_schema_version", metadata)
            self.assertNotIn("id", metadata["pc_project"])
            reviewed = root / "reviewed.md"
            new_body = body + "\nA reviewed continuation step.\n"
            reviewed.write_bytes(canonical.render_note(metadata, new_body))
            reviewed.chmod(0o600)
            cli("section", "put", "--vault", vault, "--section", "projects", "--path", path,
                "--note", reviewed, "--expected-sha256", hashlib.sha256(data).hexdigest())
            export_review, export = root / "export-review", root / "export"
            cli("section", "prepare-export", "--vault", vault, "--output", export_review)
            cli("section", "export", "--plan", export_review / "plan.json", "--destination", export,
                "--public-root", public)
            refresh_review = root / "refresh-review"
            cli("section", "prepare-refresh", "--repository", store, "--export", export,
                "--output", refresh_review, "--public-root", public)
            result = cli("section", "apply-refresh", "--plan", refresh_review / "plan.json",
                         "--backup", root / "backup")
            self.assertTrue(result["applied"])
            self.assertFalse(result["published"])
            self.assertEqual((store / path).read_bytes(), reviewed.read_bytes())
            self.assertTrue(cli("section", "check", "--repository", store)["valid"])
            self.assertFalse(list(plugin.rglob("__pycache__")))


if __name__ == "__main__":
    unittest.main()
