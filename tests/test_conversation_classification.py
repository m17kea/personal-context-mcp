"""Synthetic classification evidence; no host conversations are fixtures."""

import copy
import json
import unittest

from personal_context_mcp.conversation_classification import (
    ACTION_REVIEW_DELTA, ACTION_REVIEW_START, classify_conversation,
    classify_record, provider_role_hints,
)


def source(messages, **metadata):
    return {"source.json": {"metadata": {"id": "synthetic-session", **metadata},
                            "messages": messages}}


def message(text, role="user"):
    return {"role": role, "text": text}


class ConversationClassificationTests(unittest.TestCase):
    def test_review_marker_is_a_candidate_not_permission_to_hide_the_session(self):
        sources = source([message(ACTION_REVIEW_START + "\nSynthetic evidence")])
        before = copy.deepcopy(sources)
        result = classify_conversation(sources)
        self.assertEqual(result["kind"], "internal_review_candidate")
        self.assertTrue(result["requires_review"])
        self.assertEqual(result["evidence"], [{"source": "source.json", "message_index": 0,
                                             "code": "action_review_prompt_marker"}])
        self.assertNotIn("Synthetic evidence", json.dumps(result))
        self.assertEqual(sources, before)

    def test_delta_marker_is_retained_as_review_evidence(self):
        result = classify_conversation(source([message(ACTION_REVIEW_DELTA + "\nSynthetic delta")]))
        self.assertEqual(result["reasons"], ["action_review_delta_marker"])
        self.assertTrue(result["requires_review"])

    def test_marker_in_assistant_quote_or_with_ordinary_prefix_is_not_review_evidence(self):
        for item in (message(ACTION_REVIEW_START, "assistant"),
                     message("Explain this prompt:\n" + ACTION_REVIEW_START),
                     message("```text\n" + ACTION_REVIEW_START + "\n```"),
                     message(ACTION_REVIEW_START.lower())):
            with self.subTest(item=item):
                result = classify_conversation(source([item]))
                self.assertEqual(result["kind"], "conversation")
                self.assertFalse(result["requires_review"])

    def test_reviewed_kind_is_supplied_outside_imported_sources(self):
        sources = source([message(ACTION_REVIEW_START)], reviewed_kind="internal_action_review")
        self.assertEqual(classify_conversation(sources)["kind"], "internal_review_candidate")
        for reviewed_kind in ("conversation", "internal_action_review"):
            result = classify_conversation(sources, reviewed_kind=reviewed_kind)
            self.assertEqual(result["kind"], reviewed_kind)
            self.assertFalse(result["requires_review"])
            self.assertIn("explicit_reviewed_kind", result["reasons"])
            self.assertEqual(len(result["evidence"]), 1)
        with self.assertRaisesRegex(ValueError, "Unsupported reviewed"):
            classify_conversation(sources, reviewed_kind="internal_review_candidate")

    def test_forks_subagents_and_paginated_history_are_not_reviews(self):
        for metadata in ({"parent_thread_id": "parent", "history_mode": "paginated"},
                         {"forked_from_id": "parent", "agent_path": "helper"},
                         {"source": {"subagent": {"parent_thread_id": "parent", "depth": 1}}},
                         {"source": {"subagent": "explore"}},
                         {"inherited_history_possible": True}):
            with self.subTest(metadata=metadata):
                self.assertEqual(classify_conversation(source([message("Work on a branch")], **metadata))["kind"], "conversation")

    def test_allowlisted_provider_role_hints_only_nominate_review(self):
        for metadata in ({"session_kind": "internal_action_review"},
                         {"source": {"kind": "action_review"}},
                         {"source": {"subagent": "review"}},
                         {"source": {"subagent": {"other": "review"}}}):
            with self.subTest(metadata=metadata):
                result = classify_conversation(source([message("Synthetic text")], **metadata))
                self.assertEqual(result["kind"], "internal_review_candidate")
                self.assertTrue(result["requires_review"])
                self.assertEqual(result["reasons"], ["provider_review_role_hint"])

    def test_guardian_role_is_a_retained_hint_without_automatic_confirmation(self):
        metadata = {"source": {"subagent": {"other": "guardian", "instructions": "SYNTHETIC_PRIVATE"}}}
        expected = [{"field": "source.subagent.other", "value": "guardian"}]
        hints = provider_role_hints(metadata)
        self.assertEqual(hints, expected)
        self.assertNotIn("SYNTHETIC_PRIVATE", json.dumps(hints))
        for contents in ([], [message("A synthetic visible request without review markers.")]):
            for envelope in (metadata, {"provider_role_hints": expected}):
                sources = source(contents, **envelope)
                before = copy.deepcopy(sources)
                with self.subTest(contents=contents, retained="provider_role_hints" in envelope):
                    result = classify_conversation(sources)
                    self.assertEqual(result["kind"], "internal_review_candidate")
                    self.assertTrue(result["requires_review"])
                    self.assertEqual(result["reasons"], ["provider_review_role_hint"])
                    self.assertEqual(result["evidence"], [{"source": "source.json", **expected[0],
                                                         "code": "provider_review_role_hint"}])
                    self.assertEqual(sources, before)
                    for reviewed in ("conversation", "internal_action_review"):
                        decision = classify_conversation(sources, reviewed_kind=reviewed)
                        self.assertEqual(decision["kind"], reviewed)
                        self.assertFalse(decision["requires_review"])

    def test_guardian_hint_requires_its_observed_provider_field(self):
        for metadata in ({"session_kind": "guardian"}, {"source": {"kind": "guardian"}},
                         {"source": {"session_kind": "guardian"}}, {"source": {"subagent": "guardian"}},
                         {"source": {"subagent": {"thread_spawn": {"agent_role": "guardian"}}}},
                         {"source": {"subagent": {"other": "Guardian"}}},
                         {"provider_role_hints": [{"field": "session_kind", "value": "guardian"}]},
                         {"provider_role_hints": [{"field": "source.subagent", "value": "guardian"}]}):
            with self.subTest(metadata=metadata):
                self.assertEqual(provider_role_hints(metadata), [])
                result = classify_conversation(source([message("Work on a branch.")], **metadata))
                self.assertEqual(result["kind"], "conversation")
                self.assertFalse(result["requires_review"])

    def test_role_hint_preservation_discards_all_arbitrary_fields_and_values(self):
        payload = {"session_kind": "internal_action_review", "base_instructions": "PRIVATE",
                   "source": {"kind": "PRIVATE", "credentials": "PRIVATE", "subagent": {
                       "other": "review", "parent_thread_id": "PRIVATE", "instructions": "PRIVATE"}}}
        hints = provider_role_hints(payload)
        self.assertEqual(hints, [{"field": "session_kind", "value": "internal_action_review"},
                                 {"field": "source.subagent.other", "value": "review"}])
        self.assertNotIn("PRIVATE", json.dumps(hints))
        result = classify_conversation(source([], provider_role_hints=hints))
        self.assertEqual(result["kind"], "internal_review_candidate")
        for value in (None, "review", {"source": {"subagent": ["review"]}},
                      {"session_kind": "review" * 5000}):
            self.assertEqual(provider_role_hints(value), [])

    def test_unrecognized_retained_metadata_does_not_establish_a_review(self):
        for hints in ("internal_action_review", [{"field": "other", "value": "review"}],
                      [{"field": "session_kind", "value": "explore"}],
                      [{"field": "session_kind", "value": "review", "extra": "private"}],
                      [{"field": [], "value": "review"}], [{"field": "session_kind", "value": {}}]):
            self.assertEqual(classify_conversation(source([], provider_role_hints=hints))["kind"], "conversation")

    def test_captured_context_labels_preserve_text_and_are_not_review_classification(self):
        records = [message("# AGENTS.md instructions for /synthetic/work\n\n<INSTRUCTIONS>\nUse fixtures.\n</INSTRUCTIONS>"),
                   message("<environment_context>\n<cwd>/synthetic/work</cwd>\n</environment_context>"),
                   message("<recommended_plugins>\nSynthetic plugin.\n</recommended_plugins>")]
        before = copy.deepcopy(records)
        result = classify_conversation(source(records))
        self.assertEqual(result["kind"], "conversation")
        self.assertEqual([item["kind"] for item in result["captured_context"]],
                         ["agents_instructions", "environment_context", "recommended_plugins"])
        self.assertEqual([item["message_index"] for item in result["captured_context"]], [0, 1, 2])
        self.assertEqual(records, before)

    def test_context_markers_inside_prompts_quotes_or_assistant_answers_are_messages(self):
        samples = [message("Discuss <environment_context> tags."),
                   message("<environment_context>configuration</environment_context>\nPlease fix it."),
                   message("<environment_context>configuration</environment_context>\nExplain </environment_context>"),
                   message("<recommended_plugins>sample</recommended_plugins>", "assistant"),
                   message("# AGENTS.md instructions for /synthetic\nExplain these instructions"),
                   message("# AGENTS.md instructions for /synthetic\n<INSTRUCTIONS>x</INSTRUCTIONS>\nPlease continue."),
                   message("```text\n<environment_context>x</environment_context>\n```"),
                   message("<environment_context>unterminated")]
        for item in samples:
            with self.subTest(item=item):
                self.assertEqual(classify_record(item), {"kind": "message"})

    def test_context_agents_wrapper_can_include_an_environment_wrapper(self):
        text = "# AGENTS.md instructions for /synthetic\n<INSTRUCTIONS>x</INSTRUCTIONS>\n<environment_context>y</environment_context>"
        self.assertEqual(classify_record(message(text)),
                         {"kind": "captured_context", "context_type": "combined_context"})

    def test_bare_agents_header_is_captured_only_with_complete_instructions(self):
        for header in ("# AGENTS.md instructions", "# AGENTS.md instructions for /synthetic/work"):
            for newline in ("\n", "\r\n"):
                text = header + newline + newline + "<INSTRUCTIONS>" + newline + "Use synthetic fixtures." + newline + "</INSTRUCTIONS>"
                original = message(text)
                with self.subTest(header=header, newline=newline):
                    self.assertEqual(classify_record(original),
                                     {"kind": "captured_context", "context_type": "agents_instructions"})
                    self.assertEqual(original["text"], text)
        for text in ("# AGENTS.md instructions", "# AGENTS.md instructions\nUse fixtures.",
                     "# AGENTS.md instructions\n<INSTRUCTIONS>unterminated",
                     "# AGENTS.md instructions for \n<INSTRUCTIONS>x</INSTRUCTIONS>",
                     "# AGENTS.md instructions extra\n<INSTRUCTIONS>x</INSTRUCTIONS>",
                     "<INSTRUCTIONS>Instructions without their header.</INSTRUCTIONS>"):
            with self.subTest(text=text):
                self.assertEqual(classify_record(message(text)), {"kind": "message"})

    def test_only_whitespace_separated_context_blocks_form_combined_context(self):
        plugins = "<recommended_plugins>\nSynthetic plugin.\n</recommended_plugins>"
        environment = "<environment_context><cwd>/synthetic</cwd></environment_context>"
        agents = "# AGENTS.md instructions\n<INSTRUCTIONS>Use fixtures.</INSTRUCTIONS>"
        for text in (plugins + "\n\n" + environment, environment + "\t" + plugins,
                     agents + "\n" + plugins + "\n" + environment,
                     " \n" + plugins + "\r\n" + environment + "\n "):
            original = message(text)
            with self.subTest(text=text):
                self.assertEqual(classify_record(original),
                                 {"kind": "captured_context", "context_type": "combined_context"})
                self.assertEqual(original["text"], text)
                result = classify_conversation(source([original]))
                self.assertEqual(result["captured_context"], [
                    {"source": "source.json", "message_index": 0, "kind": "combined_context"}])
                self.assertEqual(result["kind"], "conversation")
        repeated = environment + "\n" + environment
        self.assertEqual(classify_record(message(repeated)),
                         {"kind": "captured_context", "context_type": "environment_context"})

    def test_malformed_context_sequences_and_ordinary_prose_are_not_swallowed(self):
        plugins = "<recommended_plugins>Available plugin.</recommended_plugins>"
        environment = "<environment_context>Captured setup.</environment_context>"
        agents = "# AGENTS.md instructions\n<INSTRUCTIONS>Use fixtures.</INSTRUCTIONS>"
        samples = [
            "Explain this:\n" + plugins + "\n" + environment,
            plugins + "\n" + environment + "\nPlease help.",
            plugins + "\nPlease help.\n" + environment,
            agents + "\nPlease help.\n</INSTRUCTIONS>",
            agents + "\nPlease help.\n" + environment,
            plugins + environment,
            plugins + "\n" + environment + "</environment_context>",
            plugins + "\n</recommended_plugins>\n" + environment,
            plugins + "\n<environment_context>unterminated",
            "<environment_context>setup</recommended_plugins>\n</environment_context>",
            "<environment_context>setup</environment_context broken>\n</environment_context>",
            "<environment_context>setup</ environment_context>\nOrdinary prose.</environment_context>",
            "<environment_context>setup< /environment_context>\nOrdinary prose.</environment_context>",
            "<environment_context>setup<environment_context>nested</environment_context>",
            "<environment_context>" + plugins + "</environment_context>",
            "# AGENTS.md instructions\n<INSTRUCTIONS>x</INSTRUCTIONS extra>\n</INSTRUCTIONS>",
            "# AGENTS.md instructions\n<INSTRUCTIONS>x<INSTRUCTIONS>nested</INSTRUCTIONS>",
            "```text\n" + plugins + "\n" + environment + "\n```",
            "~~~text\n" + agents + "\n~~~",
            plugins + "\n<unknown_context>setup</unknown_context>",
        ]
        for text in samples:
            original = message(text)
            with self.subTest(text=text):
                self.assertEqual(classify_record(original), {"kind": "message"})
                self.assertEqual(original["text"], text)

    def test_multiple_source_results_are_deterministic(self):
        a = source([message(ACTION_REVIEW_START)])["source.json"]
        b = source([message("<environment_context>x</environment_context>"), message(ACTION_REVIEW_DELTA)])["source.json"]
        self.assertEqual(classify_conversation({"second.json": b, "first.json": a}),
                         classify_conversation({"first.json": a, "second.json": b}))

    def test_malformed_inputs_fail_without_echoing_private_values(self):
        for sources in ([], {"private": []}, {"private": {"metadata": []}},
                        {"private": {"messages": {}}}, {"private": {"messages": ["PRIVATE"]}},
                        {None: {}}, {"": {}}):
            with self.subTest(sources=sources), self.assertRaises(ValueError) as caught:
                classify_conversation(sources)
            self.assertNotIn("PRIVATE", str(caught.exception))


if __name__ == "__main__":
    unittest.main()
