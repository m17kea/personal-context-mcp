"""Synthetic integration of enrollment, capture, storage and proposal review.

The cipher below is reversible test encoding, never cryptographic evidence.
Actual age encryption has a separate opt-in integration test.
"""

import argparse
import base64
from contextlib import contextmanager, redirect_stderr, redirect_stdout
import hashlib
import importlib.util
import io
import json
from pathlib import Path
import subprocess
import sys
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from personal_context_mcp import memory
from personal_context_mcp.capture import parse_hook
from personal_context_mcp.proposals import content_sha256


class TestOnlyCipher:
    """A stand-in for subprocess encryption at the adapter integration boundary."""

    def __init__(self, binary=None, recipient=None, identity=None):
        self.recipient = recipient or "synthetic-test-recipient"
        self.identity = Path(identity) if identity is not None else None

    def encrypt(self, value):
        return b"TEST-ONLY:" + base64.b64encode(value)

    def decrypt(self, value):
        if not value.startswith(b"TEST-ONLY:"):
            raise ValueError("Damaged test data")
        return base64.b64decode(value[10:], validate=True)


class MemoryIntegrationTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.base = Path(temporary.name)
        self.project = self.base / "public"
        (self.project / ".git").mkdir(parents=True)
        (self.project / ".git" / "HEAD").write_text("ref: refs/heads/main\n")
        (self.project / "docs").mkdir()
        self.spec = self.project / "docs" / "specification.md"
        self.spec.write_text("# Synthetic specification\n")
        self.private = self.base / "private"
        self.private.mkdir(mode=0o700)
        self.transcripts = self.base / "synthetic-host-history"
        self.transcripts.mkdir()
        self.identity = self.private / "identity.txt"
        self.identity.write_text("SYNTHETIC_TEST_IDENTITY\n")
        self.identity.chmod(0o600)
        self.config = self.private / "config.json"
        self.binary = str(Path(sys.executable).resolve())
        self.cfg = {
            "format": memory.FORMAT, "project_root": str(self.project),
            "store_root": str(self.private / "archive"), "identity_file": str(self.identity),
            "age_binary": self.binary, "recipient": "age1" + "q" * 58,
            "retention_days": None, "enabled": True,
            "transcript_roots": [str(self.transcripts)],
        }
        self.save_config()
        cipher = patch("personal_context_mcp.memory.AgeCipher", TestOnlyCipher)
        cipher.start()
        self.addCleanup(cipher.stop)
        self.secret = "SYNTHETIC_PRIVATE_SOURCE_4389"

    def save_config(self):
        self.config.write_text(json.dumps(self.cfg))
        self.config.chmod(0o600)

    def args(self, command, **updates):
        return SimpleNamespace(memory_command=command, config=str(self.config), **updates)

    def hook(self, **updates):
        value = {"cwd": str(self.project), "session_id": "synthetic-session",
                 "turn_id": "synthetic-turn", "hook_event_name": "UserPromptSubmit",
                 "prompt": self.secret, "transcript_path": None}
        value.update(updates)
        return value

    def transcript(self, *, cwd=None, session="synthetic-session"):
        path = self.transcripts / "synthetic.jsonl"
        records = [{"type": "session_meta", "payload": {"id": session, "cwd": str(cwd or self.project)}},
                   {"type": "response_item", "payload": {"id": "synthetic-message", "type": "message",
                    "role": "user", "content": [{"type": "input_text", "text": self.secret}]}}]
        path.write_text("\n".join(json.dumps(record) for record in records) + "\n")
        return path

    def candidate(self, source_id):
        return {"format": "requirement-proposal/v1", "id": "synthetic-001",
                "base_spec_sha256": hashlib.sha256(self.spec.read_bytes()).hexdigest(),
                "requirements": [{"id": "PC-011", "title": "Review requirements",
                    "requirement": "Require a reviewed proposal before publication.",
                    "acceptance": ["Changed public text invalidates prior review."],
                    "source_event_ids": [source_id]}]}

    def test_capture_replay_restart_persists_source_once_without_plaintext_reports(self):
        first = memory.capture_hook(self.cfg, self.hook())
        second = memory.capture_hook(memory.load_config(self.config), self.hook())
        self.assertEqual(first["created"], 1)
        self.assertEqual(second["created"], 0)
        self.assertEqual(second["duplicate"], 1)
        events = memory.store_for(self.cfg, decrypt=True).read_events()
        sources = [e for e in events if e.get("role") == "user"]
        self.assertEqual(len(sources), 1)
        self.assertEqual(sources[0]["text"], self.secret)
        report = memory.run(self.args("status"))
        self.assertEqual(report["capture_health"]["operations"], 2)
        self.assertEqual(report["capture_health"]["failed"], 0)
        self.assertEqual(report["capture_health"]["latest"]["state"], "finished")
        self.assertNotIn(self.secret, json.dumps([first, second, report]))
        for path in self.private.rglob("*"):
            if path.is_file():
                self.assertNotIn(self.secret.encode(), path.read_bytes(), str(path))

    def test_other_project_is_filtered_before_any_archive_write(self):
        with patch("personal_context_mcp.memory.store_for") as store:
            result = memory.capture_hook(self.cfg, self.hook(cwd=str(self.project.with_name("other"))))
        self.assertTrue(result["ignored"])
        store.assert_not_called()
        self.assertFalse(Path(self.cfg["store_root"]).exists())

    def test_unrelated_transcript_reads_only_header_and_never_writes_archive(self):
        source = self.transcript(cwd=self.project.with_name("other"))
        original_open = memory.open_regular

        class HeaderOnly:
            def __init__(self, stream):
                self.stream = stream

            def readline(self, size):
                return self.stream.readline(size)

            def read(self, *args):
                raise AssertionError("Unrelated project body was consumed")

        @contextmanager
        def header_only(path):
            with original_open(path) as stream:
                yield HeaderOnly(stream)

        with patch("personal_context_mcp.memory.open_regular", header_only), patch("personal_context_mcp.memory.store_for") as store:
            result = memory.replay(self.cfg, source)
        self.assertTrue(result["ignored"])
        store.assert_not_called()

    def test_replay_accepts_enrolled_session_and_deduplicates_restart(self):
        source = self.transcript()
        first = memory.replay(self.cfg, source, expected_session_id="synthetic-session")
        second = memory.replay(memory.load_config(self.config), source, expected_session_id="synthetic-session")
        self.assertEqual(first["created"], 1)
        self.assertEqual(second["duplicate"], 1)
        self.assertNotIn(self.secret, json.dumps([first, second]))
        self.assertEqual(len([e for e in memory.store_for(self.cfg, decrypt=True).read_events()
                              if e.get("kind") == "message"]), 1)

    def test_replay_wrong_session_and_unenrolled_path_leave_store_absent(self):
        source = self.transcript()
        self.assertTrue(memory.replay(self.cfg, source, expected_session_id="wrong-session")["ignored"])
        with self.assertRaises(ValueError):
            memory.replay(self.cfg, self.base / "not-enrolled.jsonl")
        self.assertFalse(Path(self.cfg["store_root"]).exists())

    def test_pause_persists_and_prevents_capture_and_replay(self):
        self.assertEqual(memory.run(self.args("pause")), {"enabled": False})
        paused = memory.load_config(self.config)
        self.assertFalse(paused["enabled"])
        with patch("personal_context_mcp.memory.store_for") as store:
            self.assertEqual(memory.capture_hook(paused, self.hook()), {"paused": True})
            self.assertEqual(memory.replay(paused, "/not/a/synthetic/transcript"), {"paused": True})
        store.assert_not_called()
        self.assertEqual(memory.run(self.args("resume")), {"enabled": True})
        self.assertTrue(memory.load_config(self.config)["enabled"])

    def test_proposal_rejects_missing_private_source_reference(self):
        with self.assertRaises(ValueError):
            memory.record_proposal(self.cfg, self.candidate("missing-synthetic-event"))
        self.assertFalse(any(e.get("kind") == "requirement_proposal"
                             for e in memory.store_for(self.cfg, decrypt=True).read_events()))

    def test_captured_source_can_support_private_proposal_and_public_preview(self):
        memory.capture_hook(self.cfg, self.hook())
        source_id = parse_hook(self.hook(), self.project)["events"][0]["event_id"]
        candidate = self.candidate(source_id)
        created = memory.record_proposal(self.cfg, candidate)
        duplicate = memory.record_proposal(self.cfg, candidate)
        self.assertEqual(created["outcome"], "created")
        self.assertEqual(duplicate["outcome"], "duplicate")
        self.assertEqual(memory.get_proposal(self.cfg, created["event_id"]), candidate)
        report = memory.run(self.args("proposal-preview", event_id=created["event_id"]))
        self.assertNotIn(self.secret, json.dumps(report))
        self.assertNotIn(source_id, json.dumps(report))
        self.assertEqual(report["content_sha256"], content_sha256(candidate))
        self.assertFalse((self.project / "docs" / "proposals").exists())

    def test_publish_cli_requires_explicit_review_even_with_correct_hashes(self):
        parser = argparse.ArgumentParser()
        memory.add_commands(parser.add_subparsers(dest="command", required=True))
        command = ["memory", "publish-proposal", "--config", str(self.config),
                   "--event-id", "synthetic-proposal", "--reviewed-content-sha256", "a" * 64,
                   "--base-spec-sha256", "b" * 64]
        with redirect_stderr(io.StringIO()), self.assertRaises(SystemExit) as result:
            parser.parse_args(command)
        self.assertEqual(result.exception.code, 2)
        accepted = parser.parse_args(command + ["--reviewed"])
        self.assertTrue(accepted.reviewed)

    def test_reviewed_publication_preserves_spec_and_private_source_links(self):
        memory.capture_hook(self.cfg, self.hook())
        source_id = parse_hook(self.hook(), self.project)["events"][0]["event_id"]
        candidate = self.candidate(source_id)
        proposal = memory.record_proposal(self.cfg, candidate)
        original = self.spec.read_bytes()
        report = memory.run(self.args("publish-proposal", event_id=proposal["event_id"], reviewed=True,
                                      reviewed_content_sha256=content_sha256(candidate),
                                      base_spec_sha256=candidate["base_spec_sha256"]))
        published = Path(report["proposal_file"]).read_text()
        self.assertIn("PC-011", published)
        self.assertNotIn(source_id, published)
        self.assertNotIn(self.secret, published)
        self.assertFalse(report["authoritative_spec_changed"])
        self.assertEqual(self.spec.read_bytes(), original)

    def test_enrollment_prevalidates_retention_before_key_generation(self):
        for retention in (True, -1, 3651):
            with self.subTest(retention=retention), patch("personal_context_mcp.memory.subprocess.run", side_effect=self.keygen_results()) as child:
                with self.assertRaises(ValueError):
                    self.enroll(retention_days=retention)
                child.assert_not_called()
        self.assertFalse((self.private / "new-identity.txt").exists())
        self.assertFalse((self.private / "new-config.json").exists())

    def test_enrollment_rejects_unsafe_transcript_root_before_creating_key(self):
        alias = self.base / "history-alias"
        alias.symlink_to(self.transcripts)
        with patch("personal_context_mcp.memory.subprocess.run", side_effect=self.keygen_results()) as child:
            with self.assertRaises(ValueError):
                self.enroll(transcript_roots=[str(alias)])
            child.assert_not_called()
        self.assertFalse((self.private / "new-identity.txt").exists())

    def test_enrollment_cipher_failure_rolls_back_new_identity_and_config(self):
        with patch("personal_context_mcp.memory.subprocess.run", side_effect=self.keygen_results()), \
             patch.object(TestOnlyCipher, "encrypt", side_effect=ValueError("Synthetic cipher failure")):
            with self.assertRaises(ValueError):
                self.enroll()
        self.assertFalse((self.private / "new-config.json").exists())
        self.assertFalse((self.private / "new-identity.txt").exists())
        self.assertEqual(self.identity.read_text(), "SYNTHETIC_TEST_IDENTITY\n")

    def test_successful_enrollment_roundtrips_probe_before_writing_enabled_config(self):
        with patch("personal_context_mcp.memory.subprocess.run", side_effect=self.keygen_results()):
            result = self.enroll()
        self.assertTrue(result["enrolled"])
        self.assertEqual(result["capture_coverage"], "awaiting_hooks")
        cfg = memory.load_config(self.private / "new-config.json")
        self.assertTrue(cfg["enabled"])
        self.assertEqual(cfg["retention_days"], 30)
        self.assertEqual((self.private / "new-identity.txt").stat().st_mode & 0o777, 0o600)

    def test_capture_failure_and_interruption_leave_content_free_durable_health(self):
        with patch.object(TestOnlyCipher, "encrypt", side_effect=ValueError(self.secret)):
            with self.assertRaises(ValueError):
                memory.capture_hook(self.cfg, self.hook())
        with self.assertRaises(SystemExit):
            with memory.operation(self.cfg, "replay"):
                raise SystemExit("Synthetic interrupted process")
        health = memory.run(self.args("status"))["capture_health"]
        self.assertEqual(health["failed"], 1)
        self.assertEqual(health["unfinished"], 1)
        self.assertNotIn(self.secret, json.dumps(health))
        markers = list((self.private / "archive.health").glob("*.json"))
        self.assertEqual(len(markers), 2)
        for path in markers:
            self.assertNotIn(self.secret.encode(), path.read_bytes())
            self.assertEqual(path.stat().st_mode & 0o777, 0o600)

    def test_health_preserves_older_observed_gaps_after_a_clean_operation(self):
        times = ["2026-01-01T00:00:00+00:00", "2026-01-01T00:00:01+00:00",
                 "2026-01-01T00:00:02+00:00", "2026-01-01T00:00:03+00:00"]
        with patch("personal_context_mcp.memory._now", side_effect=times):
            with memory.operation(self.cfg, "hook") as health:
                health["report"] = {"gaps": ["synthetic-earlier-gap", "synthetic-earlier-gap"]}
            with memory.operation(self.cfg, "replay") as health:
                health["report"] = {"gaps": []}
        report = memory.run(self.args("status"))["capture_health"]
        self.assertEqual(report["operations"], 2)
        self.assertEqual(report["latest"]["report"]["gaps"], [])
        self.assertEqual(report["observed_gaps"], ["synthetic-earlier-gap"])

    def test_enrollment_rejects_config_or_identity_at_health_path_before_keygen(self):
        health_path = self.private / "new-archive.health"
        for field in ("config_path", "identity_file"):
            with self.subTest(field=field), patch("personal_context_mcp.memory.subprocess.run") as child:
                with self.assertRaises(ValueError):
                    self.enroll(**{field: health_path})
                child.assert_not_called()
        self.assertFalse(health_path.exists())
        self.assertFalse((self.private / "new-config.json").exists())
        self.assertFalse((self.private / "new-identity.txt").exists())

    def test_competing_archive_survives_enrollment_failure_unchanged(self):
        archive = self.private / "new-archive"
        outputs = iter(self.keygen_results())
        snapshot = {}
        calls = 0

        def concurrent_keygen(*args, **kwargs):
            nonlocal calls
            calls += 1
            if calls == 2:
                competitor = memory.EventStore(archive, TestOnlyCipher(recipient="age1" + "z" * 58),
                                               30, project_root=self.project)
                competitor.append({"event_id": "synthetic-competing-event", "text": "Synthetic competing note"})
                snapshot.update({path.name: path.read_bytes() for path in archive.iterdir()})
            return next(outputs)

        with patch("personal_context_mcp.memory.subprocess.run", side_effect=concurrent_keygen):
            with self.assertRaises(ValueError):
                self.enroll()
        self.assertIn(".recipient", snapshot)
        self.assertIn(".lock", snapshot)
        self.assertTrue(any(name.endswith(".age") for name in snapshot))
        self.assertEqual({path.name: path.read_bytes() for path in archive.iterdir()}, snapshot)
        self.assertFalse((self.private / "new-config.json").exists())
        self.assertFalse((self.private / "new-identity.txt").exists())
        self.assertEqual(list(self.private.glob(".pending-key-*")), [])

    def test_existing_proposal_rejects_evidence_deleted_after_creation(self):
        memory.capture_hook(self.cfg, self.hook())
        source_id = parse_hook(self.hook(), self.project)["events"][0]["event_id"]
        candidate = self.candidate(source_id)
        proposal = memory.record_proposal(self.cfg, candidate)
        self.assertEqual(memory.get_proposal(self.cfg, proposal["event_id"]), candidate)
        memory.run(self.args("pause"))
        result = memory.run(self.args("delete-events", event_id=[source_id], confirm_delete=True))
        self.assertEqual(result["deleted"], 1)
        with self.assertRaisesRegex(ValueError, "evidence"):
            memory.get_proposal(self.cfg, proposal["event_id"])
        with self.assertRaises(ValueError):
            memory.run(self.args("publish-proposal", event_id=proposal["event_id"], reviewed=True,
                                 reviewed_content_sha256=content_sha256(candidate),
                                 base_spec_sha256=candidate["base_spec_sha256"]))
        self.assertFalse((self.project / "docs" / "proposals").exists())

    def test_backup_commands_recover_without_recreating_missing_live_archive(self):
        import shutil

        memory.capture_hook(self.cfg, self.hook())
        original = memory.store_for(self.cfg, decrypt=True).read_events()
        snapshot = self.base / "backups" / "synthetic-snapshot"
        report = memory.run(self.args("backup", destination=str(snapshot)))
        self.assertEqual(report["events"], len(original))
        self.assertFalse(report["authenticated"])
        self.assertNotIn(self.secret, json.dumps(report))
        shutil.rmtree(self.cfg["store_root"])
        shutil.rmtree(self.project)
        verified = memory.run(self.args("backup-verify", snapshot=str(snapshot), decrypt=True,
                                        expected_manifest_sha256=report["manifest_sha256"]))
        self.assertTrue(verified["authenticated"])
        destination = self.base / "restore-drills" / "synthetic-archive"
        restored = memory.run(self.args("backup-restore", snapshot=str(snapshot), destination=str(destination),
                                        expected_manifest_sha256=report["manifest_sha256"]))
        self.assertTrue(restored["authenticated"])
        self.assertFalse(Path(self.cfg["store_root"]).exists())
        recovered_cfg = {**self.cfg, "store_root": str(destination)}
        self.assertEqual(memory.store_for(recovered_cfg, decrypt=True).read_events(), original)
        self.assertEqual(memory.load_config(self.config, require_project=False), self.cfg)
        with self.assertRaises(ValueError):
            memory.run(self.args("status"))

    def test_backup_cli_refuses_missing_archive_and_sensitive_destination_overlap(self):
        destination = self.base / "backups" / "missing-source"
        with self.assertRaises(ValueError):
            memory.run(self.args("backup", destination=str(destination)))
        self.assertFalse(Path(self.cfg["store_root"]).exists())
        self.assertFalse(destination.exists())
        for path in (self.project / "backup", self.private / "backup", Path(self.cfg["store_root"]) / "backup",
                     self.base, self.private / "archive.health" / "backup"):
            with self.subTest(path=str(path)), self.assertRaises(ValueError):
                memory.run(self.args("backup", destination=str(path)))

    def test_checksum_verification_needs_no_key_and_never_creates_archive(self):
        import shutil

        memory.capture_hook(self.cfg, self.hook())
        snapshot = self.base / "backups" / "synthetic-checksums"
        report = memory.run(self.args("backup", destination=str(snapshot)))
        shutil.rmtree(self.cfg["store_root"])
        self.identity.unlink()
        with patch("personal_context_mcp.memory.AgeCipher", side_effect=AssertionError("Key accessed")):
            verified = memory.run(self.args("backup-verify", snapshot=str(snapshot), decrypt=False,
                                            expected_manifest_sha256=report["manifest_sha256"]))
        self.assertFalse(verified["authenticated"])
        self.assertFalse(Path(self.cfg["store_root"]).exists())

    def test_backup_cli_parses_digest_and_explicit_git_repository(self):
        parser = argparse.ArgumentParser()
        memory.add_commands(parser.add_subparsers(dest="command", required=True))
        args = parser.parse_args(["memory", "backup-export-git", "--config", str(self.config),
                                  "--repository", str(self.base / "private-git"),
                                  "--snapshot", str(self.base / "backups" / "synthetic"),
                                  "--expected-manifest-sha256", "a" * 64])
        self.assertEqual(args.expected_manifest_sha256, "a" * 64)
        self.assertEqual(args.repository, str(self.base / "private-git"))
        args = parser.parse_args(["memory", "backup-verify", "--config", str(self.config),
                                  "--snapshot", str(self.base / "backups" / "synthetic"), "--decrypt"])
        self.assertTrue(args.decrypt)

    def keygen_results(self):
        return [subprocess.CompletedProcess([], 0, stdout=b"SYNTHETIC_GENERATED_IDENTITY\n"),
                subprocess.CompletedProcess([], 0, stdout=(self.cfg["recipient"] + "\n").encode())]

    def enroll(self, **updates):
        arguments = {"config_path": self.private / "new-config.json", "project_root": self.project,
                     "store_root": self.private / "new-archive", "identity_file": self.private / "new-identity.txt",
                     "age_binary": self.binary, "keygen_binary": self.binary,
                     "retention_days": 30, "transcript_roots": [str(self.transcripts)]}
        arguments.update(updates)
        return memory.enroll(**arguments)


class HookRunnerTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        path = Path(__file__).resolve().parents[1] / "scripts" / "capture_hook.py"
        spec = importlib.util.spec_from_file_location("synthetic_capture_hook_runner", path)
        cls.runner = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(cls.runner)

    def run_hook(self, payload, *, capture_result=None, failure=None):
        stdin = io.TextIOWrapper(io.BytesIO(json.dumps(payload).encode()))
        self.addCleanup(stdin.close)
        stdout, stderr = io.StringIO(), io.StringIO()
        with patch.object(sys, "stdin", stdin), patch.object(sys, "argv", ["capture_hook.py", "--config", "/synthetic/config.json"]), \
             patch("personal_context_mcp.memory.load_config", return_value={}), \
             patch("personal_context_mcp.memory.capture_hook", return_value=capture_result, side_effect=failure), \
             redirect_stdout(stdout), redirect_stderr(stderr):
            code = self.runner.main()
        return code, stdout.getvalue(), stderr.getvalue()

    def test_hook_success_is_silent_on_stdout_and_gaps_are_content_free(self):
        code, stdout, stderr = self.run_hook({"prompt": "SYNTHETIC_PRIVATE_SOURCE", "hook_event_name": "UserPromptSubmit"},
                                              capture_result={"gaps": ["synthetic-gap"]})
        self.assertEqual(code, 0)
        self.assertEqual(stdout, "")
        self.assertIn("partial", stderr)
        self.assertNotIn("SYNTHETIC_PRIVATE_SOURCE", stderr)

    def test_hook_failure_has_empty_stdout_and_never_echoes_exception_or_input(self):
        code, stdout, stderr = self.run_hook({"prompt": "SYNTHETIC_PRIVATE_SOURCE"},
                                              failure=ValueError("SYNTHETIC_PRIVATE_EXCEPTION"))
        self.assertEqual(code, 1)
        self.assertEqual(stdout, "")
        self.assertIn("failed", stderr)
        self.assertNotIn("SYNTHETIC_PRIVATE_SOURCE", stderr)
        self.assertNotIn("SYNTHETIC_PRIVATE_EXCEPTION", stderr)


if __name__ == "__main__":
    unittest.main()
