"""Synthetic migration inventory and visible-history fixtures only."""

import json
import os
from pathlib import Path
import sqlite3
import tempfile
import unittest
from unittest.mock import patch

from personal_context_mcp.migration_discovery import discover, prepare_plan
from personal_context_mcp.conversation_classification import classify_conversation


class MigrationDiscoveryTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.home = self.root / "home"
        self.codex = self.home / ".codex"
        self.codex.mkdir(parents=True)

    def file(self, relative, content="synthetic"):
        path = self.codex / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content)
        return path

    @staticmethod
    def line(kind, payload):
        return json.dumps({"type": kind, "payload": payload,
                           "timestamp": "2026-01-01T00:00:00Z"}) + "\n"

    def message(self, text, role="user", **extras):
        return self.line("response_item", {"type": "message", "role": role,
                         "content": [{"type": "input_text", "text": text}], **extras})

    def rollout(self, path="sessions/a.jsonl", session="session-a", **metadata):
        return self.file(path, self.line("session_meta", {"id": session, "cwd": "/original/work", **metadata}))

    def prepare(self, plan=None):
        return prepare_plan(plan or discover(self.home), self.root / "staged")

    def generated(self, prepared, endswith):
        entry = next(e for e in prepared["entries"] if e["path"].endswith(endswith))
        return Path(entry["source"])

    @staticmethod
    def gaps(plan):
        return {g["code"] for g in plan["gaps"]}

    def test_discovery_is_metadata_only_and_excludes_unsafe_skill_files(self):
        skill = self.file("skills/custom/SKILL.md", "SYNTHETIC_PRIVATE_BODY")
        self.file("skills/.system/bundled/SKILL.md")
        self.file("skills/custom/.env", "SYNTHETIC_CREDENTIAL")
        self.file("skills/custom/private.agekey", "SYNTHETIC_CREDENTIAL")
        self.file("skills/custom/node_modules/module/file")
        self.file("auth.json", "SYNTHETIC_CREDENTIAL")
        alias = self.codex / "skills/custom/alias.md"
        alias.symlink_to(skill)
        hardlink = self.codex / "skills/custom/hard.md"
        os.link(skill, hardlink)
        plan = discover(self.home)
        self.assertNotIn("SYNTHETIC_PRIVATE_BODY", json.dumps(plan))
        self.assertNotIn("SYNTHETIC_CREDENTIAL", json.dumps(plan))
        self.assertFalse(plan["entries"])
        self.assertIn("symlink-excluded", self.gaps(plan))
        self.assertIn("hardlink-excluded", self.gaps(plan))
        self.assertIn("credential-or-state-file-excluded", self.gaps(plan))

    def test_repo_managed_skills_are_not_duplicated(self):
        self.file("skills/custom/SKILL.md")
        plan = discover(self.home, repo_sources={"skills": self.home / "skills-source"})
        self.assertEqual(plan["entries"], [])
        self.assertEqual(plan["repository_sources"][0]["role"], "skills")

    def test_context_and_skills_keep_relative_paths_and_sensitive_default(self):
        self.file("skills/custom/SKILL.md")
        context = self.home / "context"
        context.mkdir()
        (context / "index.md").write_text("Synthetic memory")
        plan = discover(self.home, context_roots=[context])
        self.assertEqual({e["path"] for e in plan["entries"]}, {"home/.codex/skills/custom/SKILL.md", "vault/context/0/index.md"})
        self.assertTrue(all(e["sensitivity"] == "sensitive" for e in plan["entries"]))

    def test_transcript_complete_visible_text_beyond_250_and_no_hidden_text(self):
        path = self.rollout(history_mode="paginated")
        with path.open("a") as stream:
            for i in range(310):
                stream.write(self.message(f"Visible message {i}", id=f"message-{i}"))
            stream.write(self.message("SYNTHETIC_HIDDEN", "system"))
            stream.write(self.message("SYNTHETIC_HIDDEN", "developer"))
            stream.write(self.message("SYNTHETIC_HIDDEN", "assistant", channel="analysis"))
            stream.write(self.message("SYNTHETIC_HIDDEN", "assistant", recipient="tool"))
            stream.write(self.line("response_item", {"type": "reasoning", "summary": "SYNTHETIC_HIDDEN"}))
            stream.write(self.line("response_item", {"type": "function_call_output", "output": "SYNTHETIC_HIDDEN"}))
            stream.write(self.message("Visible answer", "assistant", phase="final_answer"))
        prepared = self.prepare()
        document_path = next(Path(e["source"]) for e in prepared["entries"] if "rollout-" in e["path"] and e["path"].endswith(".json"))
        document = json.loads(document_path.read_text())
        self.assertEqual(len(document["messages"]), 311)
        self.assertEqual(document["metadata"]["id"], "session-a")
        self.assertNotIn("SYNTHETIC_HIDDEN", document_path.read_text())
        self.assertNotIn("Visible message", json.dumps(prepared))
        self.assertEqual(document_path.stat().st_mode & 0o777, 0o600)
        self.assertEqual((self.root / "staged").stat().st_mode & 0o777, 0o700)

    def test_archived_forks_provenance_and_duplicate_sessions_preserved(self):
        self.rollout()
        self.rollout("archived_sessions/fork.jsonl", parent_thread_id="parent")
        prepared = self.prepare()
        docs = [json.loads(Path(e["source"]).read_text()) for e in prepared["entries"] if "rollout-" in e["path"] and e["path"].endswith(".json")]
        self.assertEqual(len(docs), 2)
        archived = next(d for d in docs if d["metadata"]["archived"])
        self.assertEqual(archived["metadata"]["parent_thread_id"], "parent")
        self.assertIn("fork-or-subagent-history-preserved-with-provenance", self.gaps(prepared))

    def test_repeated_visible_observations_keep_original_line_provenance(self):
        path = self.rollout()
        with path.open("a") as stream:
            stream.write(self.message("Repeated observation", id="same-message"))
            stream.write(self.message("Repeated observation", id="same-message"))
        prepared = self.prepare()
        document_path = next(Path(e["source"]) for e in prepared["entries"]
                             if "rollout-" in e["path"] and e["path"].endswith(".json"))
        document = json.loads(document_path.read_text())
        self.assertEqual([item["id"] for item in document["messages"]], ["same-message", "same-message"])
        self.assertEqual([item["ordinal"] for item in document["messages"]], [1, 2])
        self.assertEqual(prepared["counts"]["visible_message_records"], 2)

    def test_rollout_retains_allowlisted_role_hints_without_arbitrary_source_metadata(self):
        self.rollout(session_kind="internal_action_review", source={"subagent": {
            "other": "review", "instructions": "SYNTHETIC_PRIVATE_METADATA",
            "credentials": "SYNTHETIC_PRIVATE_METADATA"}})
        prepared = self.prepare()
        document_path = next(Path(e["source"]) for e in prepared["entries"]
                             if "rollout-" in e["path"] and e["path"].endswith(".json"))
        document = json.loads(document_path.read_text())
        self.assertEqual(document["metadata"]["provider_role_hints"], [
            {"field": "session_kind", "value": "internal_action_review"},
            {"field": "source.subagent.other", "value": "review"}])
        self.assertNotIn("SYNTHETIC_PRIVATE_METADATA", document_path.read_text())
        self.assertNotIn("source", document["metadata"])

    def test_rollout_generic_subagent_does_not_acquire_review_role_hint(self):
        self.rollout(source={"subagent": {"thread_spawn": {
            "parent_thread_id": "synthetic-parent", "agent_role": "explore"}}})
        prepared = self.prepare()
        document_path = next(Path(e["source"]) for e in prepared["entries"]
                             if "rollout-" in e["path"] and e["path"].endswith(".json"))
        metadata = json.loads(document_path.read_text())["metadata"]
        self.assertNotIn("provider_role_hints", metadata)
        self.assertTrue(metadata["inherited_history_possible"])

    def test_rollout_guardian_retains_only_a_review_candidate_hint(self):
        path = self.rollout(source={"subagent": {"other": "guardian",
                                               "instructions": "SYNTHETIC_PRIVATE_METADATA"}})
        with path.open("a") as stream:
            stream.write(self.message("Synthetic visible request without review markers."))
        prepared = self.prepare()
        document_path = next(Path(e["source"]) for e in prepared["entries"]
                             if "rollout-" in e["path"] and e["path"].endswith(".json"))
        document = json.loads(document_path.read_text())
        self.assertEqual(document["metadata"]["provider_role_hints"], [
            {"field": "source.subagent.other", "value": "guardian"}])
        self.assertNotIn("source", document["metadata"])
        self.assertNotIn("SYNTHETIC_PRIVATE_METADATA", document_path.read_text())
        self.assertEqual(len(document["messages"]), 1)
        result = classify_conversation({"rollout.json": document})
        self.assertEqual(result["kind"], "internal_review_candidate")
        self.assertTrue(result["requires_review"])

    def test_bad_record_and_attachment_are_reported(self):
        path = self.rollout()
        with path.open("a") as stream:
            stream.write("{broken\n")
            stream.write(self.line("response_item", {"type": "message", "role": "user", "content": [{"type": "input_image", "url": "SYNTHETIC_HIDDEN"}]}))
            stream.write(self.message("Surviving message"))
        prepared = self.prepare()
        self.assertIn("malformed-transcript-record", self.gaps(prepared))
        self.assertIn("attachment-or-unsupported-content-omitted", self.gaps(prepared))

    def test_visible_events_survive_without_response_messages(self):
        path = self.rollout()
        with path.open("a") as stream:
            stream.write(self.line("event_msg", {"type": "user_message", "message": "Visible old-format message"}))
            stream.write(self.line("event_msg", {"type": "agent_reasoning", "text": "SYNTHETIC_HIDDEN"}))
            stream.write(self.line("event_msg", {"type": "item_completed", "item": {"type": "agentMessage", "id": "answer", "phase": "final_answer", "text": "Visible projected answer"}}))
        prepared = self.prepare()
        document_path = next(Path(e["source"]) for e in prepared["entries"] if "rollout-" in e["path"] and e["path"].endswith(".json"))
        document = json.loads(document_path.read_text())
        self.assertEqual([m["text"] for m in document["messages"]], ["Visible old-format message", "Visible projected answer"])
        self.assertNotIn("SYNTHETIC_HIDDEN", document_path.read_text())
        self.assertIn("event-response-history-deduplication-unverified", self.gaps(prepared))

    def test_config_is_field_allowlisted_and_persona_not_project(self):
        self.file("config.toml", 'model = "synthetic-model"\nmodel_reasoning_effort = "high"\napi_key = "SYNTHETIC_SECRET"\n[projects."/private"]\ntrust_level = "trusted"\n[mcp_servers.foo]\ncommand = "SYNTHETIC_SECRET"\n[plugins.example]\nenabled = true\n')
        prepared = self.prepare()
        preference = self.generated(prepared, "config-preferences.json").read_text()
        self.assertIn("synthetic-model", preference)
        self.assertNotIn("SYNTHETIC_SECRET", preference)
        self.assertNotIn("trust_level", preference)
        self.assertIn("synthetic-model", self.generated(prepared, "agent-setup.md").read_text())
        self.assertFalse(any(e["path"].endswith("machine-setup.md") for e in prepared["entries"]))
        self.assertFalse(any(e["path"].startswith("vault/projects/") for e in prepared["entries"]))

    def history_db(self):
        db = sqlite3.connect(self.codex / "thread_history_1.sqlite")
        db.execute("CREATE TABLE thread_items(thread_id TEXT,item_id TEXT,item_type TEXT,item_json TEXT,rollout_ordinal INTEGER,created_at_ms INTEGER)")
        db.execute("CREATE TABLE thread_realtime_items(thread_id TEXT,item_id TEXT,item_type TEXT,item_json TEXT,rollout_ordinal INTEGER,created_at_ms INTEGER)")
        return db

    def test_sqlite_projection_reads_visible_messages_only_including_wal(self):
        db = self.history_db()
        db.execute("PRAGMA journal_mode=WAL")
        rows = [("userMessage", {"type": "userMessage", "id": "user-1", "content": [{"type": "text", "text": "Visible SQLite user"}]}),
                ("agentMessage", {"type": "agentMessage", "id": "agent-1", "phase": "final_answer", "text": "Visible SQLite answer"}),
                ("agentMessage", {"type": "agentMessage", "id": "agent-2", "phase": "analysis", "text": "SYNTHETIC_HIDDEN"}),
                ("reasoning", {"type": "reasoning", "summary": "SYNTHETIC_HIDDEN"}),
                ("commandExecution", {"type": "commandExecution", "aggregatedOutput": "SYNTHETIC_HIDDEN"})]
        for i, (kind, value) in enumerate(rows):
            db.execute("INSERT INTO thread_items VALUES(?,?,?,?,?,?)", ("sql-session", str(i), kind, json.dumps(value), i, 1234))
        db.commit()
        self.addCleanup(db.close)
        prepared = self.prepare()
        content = self.generated(prepared, "history-projection.json").read_text()
        document = json.loads(content)
        self.assertEqual([m["text"] for m in document["messages"]], ["Visible SQLite user", "Visible SQLite answer"])
        self.assertNotIn("SYNTHETIC_HIDDEN", content)
        self.assertFalse(any(e["path"].endswith(".sqlite") for e in prepared["entries"]))
        self.assertIn("cross-adapter-history-deduplication-unverified", self.gaps(prepared))

    def test_project_registry_excludes_persona_repo_and_preserves_work(self):
        db = sqlite3.connect(self.codex / "state_5.sqlite")
        db.executescript("CREATE TABLE threads(id TEXT,title TEXT,cwd TEXT,archived INTEGER,project_id TEXT); CREATE TABLE projects(id TEXT,name TEXT,position INTEGER); CREATE TABLE project_roots(project_id TEXT,position INTEGER,path TEXT);")
        for project, path in (("work", "/work/repository"), ("skills", str(self.home / "skills"))):
            db.execute("INSERT INTO projects VALUES(?,?,0)", (project, project))
            db.execute("INSERT INTO project_roots VALUES(?,0,?)", (project, path))
            db.execute("INSERT INTO threads VALUES(?,?,?,?,?)", (project + "-session", "Synthetic title", path, 0, project))
        db.commit()
        db.close()
        prepared = self.prepare(discover(self.home, repo_sources={"skills": self.home / "skills"}))
        projects = [e for e in prepared["entries"] if e["group"] == "projects"]
        self.assertEqual(len(projects), 1)
        self.assertIn("work-session", Path(projects[0]["source"]).read_text())
        index = json.loads(self.generated(prepared, "codex-index.json").read_text())
        self.assertEqual(len(index["project_roots"]), 2)

    def test_staging_never_overwrites_or_follows_source_symlink(self):
        source = self.rollout()
        plan = discover(self.home)
        source.unlink()
        source.symlink_to(self.file("elsewhere.jsonl", "SYNTHETIC_SECRET"))
        prepared = self.prepare(plan)
        self.assertIn("source-adapter-failed", self.gaps(prepared))
        with self.assertRaises(FileExistsError):
            self.prepare(plan)

    def test_limits_and_sqlite_schema_gaps_are_explicit(self):
        self.file("thread_history_1.sqlite", "not-a-database")
        path = self.rollout()
        with path.open("a") as stream:
            stream.write(self.message("x" * 500))
        with patch("personal_context_mcp.migration_discovery.MAX_RECORD_BYTES", 300):
            prepared = self.prepare()
        self.assertIn("transcript-size-limit-exceeded", self.gaps(prepared))
        self.assertIn("source-adapter-failed", self.gaps(prepared))

    def test_malformed_private_plan_fails_before_staging_without_echo(self):
        self.rollout()
        original = discover(self.home)
        for mutate in (lambda p: p["transforms"][0].pop("kind"),
                       lambda p: p["gaps"][0].update(code="SYNTHETIC_SECRET"),
                       lambda p: p["gaps"][0].update(group="SYNTHETIC_SECRET")):
            plan = json.loads(json.dumps(original))
            mutate(plan)
            with self.assertRaises(ValueError) as caught:
                self.prepare(plan)
            self.assertNotIn("SYNTHETIC_SECRET", str(caught.exception))
            self.assertFalse((self.root / "staged").exists())
        original["counts"] = {"SYNTHETIC_SECRET": "SYNTHETIC_SECRET"}
        prepared = self.prepare(original)
        self.assertNotIn("SYNTHETIC_SECRET", json.dumps(prepared["counts"]))

    def test_inventory_does_not_capture_os_configuration_or_generate_machine_setup(self):
        os_settings = self.home / ".config/window-manager/settings.conf"
        os_settings.parent.mkdir(parents=True)
        os_settings.write_text("SYNTHETIC_OS_CONFIGURATION")
        self.file("AGENTS.md", "Synthetic agent preferences")
        prepared = self.prepare()
        self.assertIn("home/.codex/AGENTS.md", {e["path"] for e in prepared["entries"]})
        self.assertFalse(any("machine-setup" in e["path"] or e["path"].startswith("packages/window-manager/")
                             for e in prepared["entries"]))
        self.assertFalse(any("SYNTHETIC_OS_CONFIGURATION" in Path(e["source"]).read_text()
                             for e in prepared["entries"]))
        self.assertEqual(os_settings.read_text(), "SYNTHETIC_OS_CONFIGURATION")

    def test_unsupported_repository_roles_fail_before_staging(self):
        with self.assertRaisesRegex(ValueError, "Unsupported repository role"):
            discover(self.home, repo_sources={"legacy-platform": self.home})
        plan = discover(self.home)
        plan["repository_sources"] = [{"role": "legacy-platform", "path": str(self.home)}]
        with self.assertRaisesRegex(ValueError, "unsupported discovery repository source"):
            self.prepare(plan)
        self.assertFalse((self.root / "staged").exists())


if __name__ == "__main__":
    unittest.main()
