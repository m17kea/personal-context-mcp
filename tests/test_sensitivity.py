"""Synthetic privacy triage examples; no personal source material."""

import json
import os
from pathlib import Path
import tempfile
import unittest

from personal_context_mcp.sensitivity import MAX_TEXT_BYTES, classify_bytes, classify_file


class SensitivityTests(unittest.TestCase):
    def classify(self, text):
        return classify_bytes(text.encode("utf-8"))

    def test_ordinary_readable_project_and_persona_documents(self):
        for text in [
            "# Project\nUse Python and test the migration before release.",
            "I prefer a dark theme and British spelling.",
            "The token budget is 8000. The project health check is green.",
            "Build a medical records application with encrypted patient storage.",
            "Estimate the AWS budget at £40 per month and compare model prices.",
            "The business requires a financial reporting module.",
            "Research sexual health data schemas with synthetic fixtures.",
            "api_key = os.environ['API_KEY']\npassword = None",
            "password = supplied_password\napi_key = arguments\naccess_token = get_token()",
            'api_key: "<your-key>"\npassword: "REDACTED"',
            'password = ""\napi_key = "your_api_key_here"',
            "Authorization: Bearer <token>",
            "Define a sensitivity field with the values ordinary and sensitive.",
            "Diagnosis: network timeout. Review the project's health checks.",
            "Write a symptom tracker that records fever and nausea using synthetic entries.",
            "I have a health check script for the database.",
            "My back button hurts usability; improve the navigation.",
            "Keep this repository private while we develop it.",
        ]:
            with self.subTest(text=text):
                self.assertEqual(self.classify(text)["sensitivity"], "ordinary")

    def test_explicit_markers_and_frontmatter(self):
        for text in [
            '---\ntype: Decision\npc_sensitivity: sensitive\n---\nA private note.',
            '---\nsensitivity: "private"\n---\nDetails.',
            "[PRIVATE]\nDetails.",
            "<!-- confidential -->\nDetails.",
            "Please keep this private. Details.",
            "Please keep this chat private.",
            "Keep the following information confidential.",
            "Keep this between us.",
            "Please do not share this conversation.",
            "Don't share this note with anyone.",
            "This should remain private.",
            "Treat this as sensitive.",
            "These details are for my eyes only.",
            '{"pc_sensitivity": "private", "body": "Details."}',
            json.dumps({"messages": [{"text": "---\npc_sensitivity: private\n---\nDetails."}]}),
        ]:
            with self.subTest(text=text):
                result = self.classify(text)
                self.assertEqual(result["sensitivity"], "sensitive")
                self.assertIn("explicit-private-marker", result["reasons"])

    def test_financial_details(self):
        for text in [
            "My salary is £52,000 per year.",
            "I owe £1200 on the card.",
            "Mortgage balance: 185000", "Bank account: 12345678",
            "Our savings are in a joint account.",
            "Invoice total: £600", "My tax return needs correcting.",
            "Statement date: 2026-09-01\nClosing balance: £14,208.35\nInterest paid: £32.10",
            "Please use GB82 WEST 1234 5698 7654 32 for the transfer.",
        ]:
            with self.subTest(text=text):
                self.assertEqual(self.classify(text), {"sensitivity": "sensitive", "reasons": ["financial-details"]})

    def test_medical_details(self):
        for text in [
            "I was diagnosed with asthma last week.",
            "My doctor prescribed medication yesterday.",
            "I have depression and receive treatment.",
            "Patient: Synthetic Person\nDiagnosis: asthma",
            "Blood pressure: 128/82", "Prescription: syntheticmed 20 mg",
            "I'm pregnant.", "I take syntheticmed 50mg daily.",
            "I take 50 mg of syntheticmed every morning.",
            "Dear Synthetic Person,\nDiagnosis: hypertension\nContinue syntheticmed 5mg daily.",
            "Pathology result\nTSH: 9.6 mU/L\nSerum glucose: 8.1 mmol/L",
            "My daughter has epilepsy.",
            "My knee hurts when I walk.",
            "My lower back has been hurting for a week.",
            "I have a fever.",
            "I've developed a severe rash.",
            "I’ve got a bad cough.",
            "I feel dizzy when I stand up.",
            "My daughter has a high fever.",
            "I injured my right ankle.",
            "I'm vomiting this morning.",
            "I cannot breathe properly.",
        ]:
            with self.subTest(text=text):
                self.assertEqual(self.classify(text), {"sensitivity": "sensitive", "reasons": ["medical-details"]})

    def test_intimate_details(self):
        for text in [
            "My sexual orientation is bisexual.",
            "My partner cheated on me.",
            "My marriage is falling apart.",
            "I identify as gay.",
            "We had sex yesterday.",
        ]:
            with self.subTest(text=text):
                self.assertEqual(self.classify(text), {"sensitivity": "sensitive", "reasons": ["intimate-details"]})

    def test_secret_exclusion_precedes_sensitive_or_ordinary_marker(self):
        for secret in [
            "-----BEGIN OPENSSH PRIVATE KEY-----\nSYNTHETIC\n-----END OPENSSH PRIVATE KEY-----",
            "AGE-SECRET-KEY-" + "A" * 59,
            "ghp_" + "a" * 36,
            "github_pat_" + "b" * 40,
            "sk-proj-" + "c" * 48,
            "AKIA" + "B" * 16,
            'api_key = "abc123-SYNTHETIC-456789"',
            'password = "synthetic password with spaces"',
            'password = "get_password()"',
            '{"api_key": "abc.def.ghi"}',
            "Authorization: Bearer abc123synthetictoken456",
        ]:
            with self.subTest(secret_kind=secret.split(" ", 1)[0]):
                for marker in ("ordinary", "sensitive"):
                    result = self.classify(f"---\npc_sensitivity: {marker}\n---\n{secret}")
                    self.assertEqual(result["sensitivity"], "exclude")
                    self.assertNotIn(secret, json.dumps(result))

    def test_escaped_json_secret_key_and_value_are_checked(self):
        data = b'{"api\\u005fkey": "abc123SYNTHETIC789"}'
        self.assertEqual(classify_bytes(data)["sensitivity"], "exclude")
        data = b'{"message": "-----BEGIN\\u0020PRIVATE KEY-----\\nSYNTHETIC"}'
        self.assertEqual(classify_bytes(data)["sensitivity"], "exclude")

    def test_related_text_representations_get_same_indicators(self):
        text = "My salary is £52,000. My diagnosis is asthma."
        self.assertEqual(self.classify(text), self.classify(json.dumps({"messages": [{"text": text}]})))

    def test_unknown_binary_control_and_size_limits_are_excluded(self):
        for data in (b"\xff\xfe\x00x", b"visible\x00hidden", b"\x1b[31mtext"):
            self.assertEqual(classify_bytes(data), {"sensitivity": "exclude", "reasons": ["binary-review-required"]})
        self.assertEqual(classify_bytes(b"x" * (MAX_TEXT_BYTES + 1))["reasons"], ["text-size-limit"])
        with self.assertRaises(TypeError):
            classify_bytes("not bytes")

    def test_file_boundary_refuses_symlinks_hardlinks_and_credentials(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            normal = root / "ordinary.md"
            normal.write_text("# Ordinary\nUse dark mode.")
            self.assertEqual(classify_file(normal)["sensitivity"], "ordinary")
            link = root / "link.md"
            link.symlink_to(normal)
            self.assertEqual(classify_file(link)["reasons"], ["file-boundary-refused"])
            hardlink = root / "hardlink.md"
            os.link(normal, hardlink)
            self.assertEqual(classify_file(hardlink)["reasons"], ["hardlink-refused"])
            self.assertEqual(classify_file(root / "missing.md")["reasons"], ["file-boundary-refused"])
            self.assertEqual(classify_file(root)["reasons"], ["file-boundary-refused"])
            credential = root / ".env"
            credential.write_text("ordinary looking content")
            self.assertEqual(classify_file(credential)["reasons"], ["credential-file"])
            parent_alias = root / "alias"
            parent_alias.symlink_to(root, target_is_directory=True)
            self.assertEqual(classify_file(parent_alias / "ordinary.md")["reasons"], ["file-boundary-refused"])
            fifo = root / "pipe.md"
            os.mkfifo(fifo)
            self.assertEqual(classify_file(fifo)["reasons"], ["file-boundary-refused"])


if __name__ == "__main__":
    unittest.main()
