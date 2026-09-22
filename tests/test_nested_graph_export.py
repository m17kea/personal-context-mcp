"""Synthetic end-to-end preservation checks for nested conversation exports."""

import hashlib
import json
from pathlib import Path
import posixpath
import re
import stat
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch
from urllib.parse import unquote, urlsplit

from personal_context_mcp import graph_export as graph
from personal_context_mcp import selective_export as transport


class FakeCipher:
    """Reversible test framing, not encryption suitable for real context."""

    recipient = "age1" + "q" * 58

    def encrypt(self, data):
        return b"SYNTHETIC:" + data[::-1]

    def decrypt(self, data):
        if not data.startswith(b"SYNTHETIC:"):
            raise ValueError("Invalid synthetic payload")
        return data[10:][::-1]


def encoded(value):
    return (json.dumps(value, ensure_ascii=False, sort_keys=True) + "\n").encode()


def digest(value):
    return hashlib.sha256(value.encode()).hexdigest()


def snapshot(root):
    return {path.relative_to(root).as_posix():
            (path.read_bytes(), stat.S_IMODE(path.stat().st_mode))
            for path in root.rglob("*") if path.is_file()}


def local_links(path, data):
    """Resolve the simple inline links used by these synthetic Markdown notes."""
    result = []
    for destination in re.findall(r"\[[^\]\n]*\]\(([^)\n]+)\)", data.decode()):
        parsed = urlsplit(destination)
        if parsed.scheme or parsed.netloc or not parsed.path:
            continue
        target = unquote(parsed.path)
        result.append(posixpath.normpath(target.lstrip("/") if target.startswith("/")
                      else posixpath.join(posixpath.dirname(path), target)))
    return result


class NestedGraphExportTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.base = Path(temporary.name)
        self.sources = self.base / "sources"
        self.sources.mkdir(mode=0o700)
        self.public = self.base / "public-implementation"
        self.public.mkdir(mode=0o700)
        self.repository = self.base / "imported-export"
        self.flat = self.base / "flat-consolidated"
        self.nested = self.base / "nested-export"
        self.cipher = FakeCipher()
        self.entries = []
        self.sessions = {
            "root": ("synthetic-root", "Plan garden beds", {}),
            "agent": ("synthetic-agent", "Measure garden beds", {
                "parent_thread_id": "synthetic-root", "agent_path": "/root/measure"}),
            "review": ("synthetic-guardian", "Review the measurement action", {
                "parent_thread_id": "synthetic-agent", "provider_role_hints": [
                    {"field": "source.subagent.other", "value": "guardian"}]}),
            "leaf": ("synthetic-leaf", "Check the measuring ruler", {
                "parent_thread_id": "synthetic-guardian", "agent_path": "/root/measure/check"}),
        }
        self.identities = {key: digest(row[0]) for key, row in self.sessions.items()}
        self.source_json = {}
        self.add("index.md", b'---\nokf_version: "0.2"\n---\n# Synthetic context\n')
        self.add("conversations/index.md", b"# Conversations\n")
        for key, (session, title, metadata) in self.sessions.items():
            identity = self.identities[key]
            path = f"_system/sources/conversations/{identity}/rollout.json"
            data = encoded({"schema": "personal-context-visible-conversation/v1",
                "metadata": {"id": session, "source_format": "codex-rollout-jsonl", **metadata},
                "messages": [
                    {"id": session + "-question", "role": "user", "text": title,
                     "ordinal": 1, "timestamp": "2026-01-01T12:00:00Z"},
                    {"id": session + "-answer", "role": "assistant",
                     "text": "Synthetic retained response for " + key + ".", "ordinal": 2,
                     "timestamp": "2026-01-01T12:00:01Z"}]})
            self.source_json[key] = (path, data)
            self.add(path, data)
            self.add(f"conversations/{identity}/rollout.md",
                     ("---\ntype: Conversation\n---\n# Retained adapter\n\n" + title + ".\n").encode())
        self.authored_path = f"conversations/{self.identities['agent']}/owner-notes.md"
        self.authored_prose = b"The owner wants a wide path between the beds."
        self.add(self.authored_path, b"# Owner notes\n\n" + self.authored_prose + b"\n")
        self.protected_path = "persona/synthetic-protected-note.md"
        self.protected_prose = b"This synthetic owner note stays protected."
        self.add(self.protected_path, (b"---\ntype: Reference\npc_sensitivity: sensitive\n---\n\n"
            + self.protected_prose + b"\n\n"
            + (f"[Agent context](../conversations/{self.identities['agent']}/)\n"
               f"[Review context](../conversations/{self.identities['review']}/)\n").encode()), "sensitive")
        transport.export_files(self.entries, self.repository, self.cipher, self.public)

    def add(self, path, data, sensitivity="ordinary"):
        source = self.sources / str(len(self.entries))
        source.write_bytes(data)
        source.chmod(0o600)
        self.entries.append({"source": source, "path": path,
                             "sensitivity": sensitivity, "group": "synthetic"})

    @staticmethod
    def registry(root):
        return json.loads((root / "_system/graph/registry.json").read_bytes())

    def flatten(self):
        return graph.graph_export(self.repository, self.flat, self.cipher, self.public,
                                  consolidate_conversations=True)

    def nest(self):
        self.flatten()
        return graph.graph_export(self.flat, self.nested, self.cipher, self.public,
                                  nest_conversations=True)

    def restore(self, source, name):
        destination = self.base / name
        transport.import_files(source, destination, self.cipher, self.public)
        return destination

    def assert_nested_paths(self, registry):
        rows = {key: registry["conversations"][identity]
                for key, identity in self.identities.items()}
        for child, parent, collection in (("agent", "root", "sub-agents"),
                                           ("review", "agent", "reviews"),
                                           ("leaf", "review", "sub-agents")):
            expected = (posixpath.dirname(rows[parent]["path"]) + "/" + collection
                        + "/" + rows[child]["folder"] + "/" + rows[child]["folder"] + ".md")
            self.assertEqual(rows[child]["path"], expected, child)
        return rows

    def test_children_nest_recursively_with_valid_parent_links_without_confirming_review(self):
        self.nest()
        registry = self.registry(self.nested)
        rows = self.assert_nested_paths(registry)
        index_links = local_links("conversations/index.md",
                                  (self.nested / "conversations/index.md").read_bytes())
        self.assertIn(rows["root"]["path"], index_links)
        for child in ("agent", "review", "leaf"):
            self.assertNotIn(rows[child]["path"], index_links)
        for parent, child in (("root", "agent"), ("agent", "review"), ("review", "leaf")):
            parent_path, child_path = rows[parent]["path"], rows[child]["path"]
            self.assertIn(child_path, local_links(parent_path, (self.nested / parent_path).read_bytes()))
            self.assertIn(parent_path, local_links(child_path, (self.nested / child_path).read_bytes()))
        for path in (self.nested / "conversations").rglob("*.md"):
            relative = path.relative_to(self.nested).as_posix()
            for target in local_links(relative, path.read_bytes()):
                self.assertTrue((self.nested / target).is_file(), (relative, target))
        classification = registry["session_classifications"][self.identities["review"]]
        self.assertEqual(classification["kind"], "internal_review_candidate")
        self.assertTrue(classification["requires_review"])
        self.assertNotIn("reviewed_kind", classification)
        for child in ("agent", "leaf"):
            self.assertEqual(registry["session_classifications"][self.identities[child]]["kind"],
                             "conversation")

    def test_export_preserves_inputs_source_bytes_and_protected_notes_with_rebased_links(self):
        original = snapshot(self.repository)
        self.flatten()
        flat_before = snapshot(self.flat)
        report = graph.graph_export(self.flat, self.nested, self.cipher, self.public,
                                    nest_conversations=True)
        self.assertFalse(report["source_modified"])
        self.assertFalse(report["published"])
        self.assertEqual(snapshot(self.repository), original)
        self.assertEqual(snapshot(self.flat), flat_before)
        registry = self.registry(self.nested)
        rows = self.assert_nested_paths(registry)
        for key, (original_path, data) in self.source_json.items():
            final_path = registry["path_migrations"][original_path]
            self.assertEqual((self.flat / final_path).read_bytes(), data, key)
            self.assertEqual((self.nested / final_path).read_bytes(), data, key)
        authored = posixpath.dirname(rows["agent"]["path"]) + "/owner-notes.md"
        self.assertIn(self.authored_prose, (self.nested / authored).read_bytes())
        self.assertFalse((self.nested / self.protected_path).exists())
        ordinary_bytes = b"\n".join(data for path, (data, _) in snapshot(self.nested).items()
                                     if not path.startswith(".metadata/export/"))
        self.assertNotIn(self.protected_prose, ordinary_bytes)
        self.assertNotIn(self.protected_path.encode(), ordinary_bytes)
        self.assertTrue(transport.inspect_manifest(self.nested)["inventory"]["encrypted"])
        self.assertEqual(transport.verify_export(self.nested, self.cipher)["sensitive_files"], 1)
        restored = self.restore(self.nested, "restored-nested")
        protected = (restored / self.protected_path).read_bytes()
        self.assertIn(self.protected_prose, protected)
        self.assertEqual(local_links(self.protected_path, protected),
                         [rows["agent"]["path"], rows["review"]["path"]])
        for target in local_links(self.protected_path, protected):
            self.assertTrue((restored / target).is_file())

    def test_repeat_without_nesting_flag_keeps_identical_logical_bytes_and_modes(self):
        self.nest()
        before = snapshot(self.nested)
        repeated = self.base / "repeated-nested"
        report = graph.graph_export(self.nested, repeated, self.cipher, self.public)
        self.assertEqual(report["renamed_paths"], 0)
        self.assertEqual(snapshot(self.nested), before)
        self.assertEqual(self.registry(self.nested), self.registry(repeated))
        self.assert_nested_paths(self.registry(repeated))
        first_restored = self.restore(self.nested, "first-logical-tree")
        repeated_restored = self.restore(repeated, "repeated-logical-tree")
        self.assertEqual(snapshot(first_restored), snapshot(repeated_restored))

    def test_old_aliases_resolve_directly_to_final_nested_paths(self):
        self.flatten()
        flat_registry = self.registry(self.flat)
        graph.graph_export(self.flat, self.nested, self.cipher, self.public, nest_conversations=True)
        registry = self.registry(self.nested)
        rows = self.assert_nested_paths(registry)
        aliases = registry["path_migrations"]
        for key, identity in self.identities.items():
            with self.subTest(conversation=key):
                canonical = rows[key]["path"]
                self.assertEqual(aliases[f"conversations/{identity}/"], canonical)
                original_json, data = self.source_json[key]
                self.assertEqual((self.nested / aliases[original_json]).read_bytes(), data)
                old_canonical = flat_registry["conversations"][identity]["path"]
                if old_canonical != canonical:
                    old_directory = posixpath.dirname(old_canonical)
                    self.assertEqual(aliases[old_canonical], canonical)
                    self.assertEqual(aliases[old_directory], posixpath.dirname(canonical))
                    self.assertEqual(aliases[old_directory + "/"], canonical)
                    self.assertEqual(aliases[old_directory + "/transcript.md"],
                                     posixpath.dirname(canonical) + "/transcript.md")
        self.assertEqual(aliases[self.authored_path],
                         posixpath.dirname(rows["agent"]["path"]) + "/owner-notes.md")

    def test_tampered_retained_source_stops_before_builder_or_destination_creation(self):
        self.flatten()
        registry = self.registry(self.flat)
        original_path, _ = self.source_json["agent"]
        source = self.flat / registry["path_migrations"][original_path]
        source.write_bytes(source.read_bytes() + b"\n")
        tampered = snapshot(self.flat)
        with patch("personal_context_mcp.knowledge_graph.build_graph") as builder:
            with self.assertRaises(ValueError):
                graph.graph_export(self.flat, self.nested, self.cipher, self.public,
                                   nest_conversations=True)
            builder.assert_not_called()
        self.assertFalse(self.nested.exists())
        self.assertEqual(snapshot(self.flat), tampered)

    def test_cli_nesting_and_implicit_repeat_preserve_ordinary_export_bytes(self):
        ordinary = self.base / "ordinary-input"
        transport.export_files([row for row in self.entries if row["sensitivity"] == "ordinary"],
                               ordinary, public_root=self.public)
        original = snapshot(ordinary)
        repeated = self.base / "cli-repeated"
        command = [sys.executable, "-m", "personal_context_mcp", "context", "graph-export",
                   "--public-root", str(self.public)]
        for source, destination, options in ((ordinary, self.flat, ["--consolidate-conversations"]),
                                             (self.flat, self.nested, ["--nest-conversations"]),
                                             (self.nested, repeated, [])):
            result = subprocess.run(command + ["--repository", str(source), "--destination", str(destination)]
                                    + options, capture_output=True, text=True)
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertFalse(json.loads(result.stdout)["source_modified"])
        self.assert_nested_paths(self.registry(self.nested))
        self.assertEqual(snapshot(ordinary), original)
        self.assertEqual(snapshot(self.nested), snapshot(repeated))
        transport.verify_export(repeated)
