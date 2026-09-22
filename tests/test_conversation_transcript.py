"""Synthetic transcript reconciliation fixtures; no personal source discovery."""

import copy
import json
import random
import unittest

from personal_context_mcp.conversation_transcript import consolidate_conversation, render_transcript


def message(identity, text, ordinal, *, role="user", time=None, table=None):
    result = {"id": identity, "role": role, "text": text, "ordinal": ordinal}
    if time is not None:
        result["timestamp_ms"] = time
    if table is not None:
        result["source_table"] = table
    return result


def source(messages, session="synthetic-session"):
    return {"schema": "personal-context-visible-conversation/v1", "metadata": {"id": session}, "messages": messages}


def anchored(identity="request-a", time=1000, text="Please measure the garden."):
    return [message("before", "I can help.", 1, role="assistant", time=900),
            message(identity, text, 2, time=time),
            message("after", "Here are the measurements.", 3, role="assistant", time=1100)]


def opening_pair(*, context=True):
    rollout = [message("rollout-request", "Plan a garden.", 2, time=1000),
               message("shared-response", "Here is a plan.", 3, role="assistant", time=1100)]
    if context:
        rollout.insert(0, message("ordinal:1", "<environment_context>Example setup.</environment_context>", 1, time=900))
    projection = [message("projected-request", "Plan a garden.", 0, time=1002),
                  message("shared-response", "Here is a plan.", 1, role="assistant", time=1110)]
    return {"rollout.json": source(rollout), "projection.json": source(projection)}


class ConversationTranscriptTests(unittest.TestCase):
    def test_same_stable_id_exact_role_text_merge_with_complete_provenance(self):
        sources = {"evidence/rollout.json": source(anchored()),
                   "evidence/projection.json": source(anchored(time=9000))}
        original = copy.deepcopy(sources)
        document = consolidate_conversation(sources)
        self.assertEqual(sources, original)
        self.assertEqual(3, len(document["records"]))
        self.assertEqual(6, document["verification"]["observation_count"])
        self.assertEqual(3, document["verification"]["merged_observations"])
        self.assertTrue(document["verification"]["verified_order"])
        self.assertEqual(["record-1", "record-2", "record-3"], [row["record_id"] for row in document["records"]])
        request = document["records"][1]
        self.assertEqual("stable-id-role-exact-text", request["merge_basis"])
        self.assertEqual({1000, 9000}, {row["timestamp_ms"] for row in request["observations"]})
        self.assertEqual({("evidence/projection.json", 1, "/messages/1"), ("evidence/rollout.json", 1, "/messages/1")},
                         {(row["source_path"], row["message_index"], row["pointer"]) for row in request["observations"]})

    def test_differing_ids_need_exact_text_unique_time_and_both_anchors(self):
        document = consolidate_conversation({"rollout.json": source(anchored("ordinal:2", 1000)),
                                             "projection.json": source(anchored("other-request", 1003))})
        self.assertEqual(3, len(document["records"]))
        self.assertEqual("exact-text-time-shared-anchors", document["records"][1]["merge_basis"])
        self.assertEqual({"ordinal:2", "other-request"}, {row["id"] for row in document["records"][1]["observations"]})

    def test_same_weak_ordinal_id_is_not_identity_but_can_have_other_evidence(self):
        left, right = anchored("ordinal:2", 1000), anchored("ordinal:2", 1002)
        document = consolidate_conversation({"a.json": source(left), "b.json": source(right)})
        self.assertEqual(3, len(document["records"]))
        self.assertEqual("exact-text-time-shared-anchors", document["records"][1]["merge_basis"])

    def test_close_time_without_following_anchor_does_not_merge(self):
        for keep in (slice(None, 2), slice(1, 2)):
            with self.subTest(keep=keep):
                left, right = anchored("left", 1000)[keep], anchored("right", 1001)[keep]
                document = consolidate_conversation({"a.json": source(left), "b.json": source(right)})
                self.assertEqual(2, len([row for row in document["records"] if row["role"] == "user"]))
                self.assertFalse(document["verification"]["unique_order"])

    def test_observed_start_combines_only_opening_duplicate_and_retains_boundary_evidence(self):
        sources = opening_pair()
        before = copy.deepcopy(sources)
        document = consolidate_conversation(sources)
        self.assertEqual(sources, before)
        self.assertEqual(5, document["verification"]["observation_count"])
        self.assertEqual(3, document["verification"]["record_count"])
        self.assertEqual(2, document["verification"]["merged_observations"])
        self.assertTrue(document["verification"]["verified_order"])
        self.assertEqual(0, document["verification"]["ambiguous_order_steps"])
        request = document["records"][1]
        self.assertEqual("Plan a garden.", request["text"])
        self.assertEqual("exact-text-time-observed-start", request["merge_basis"])
        self.assertEqual(2, len(request["observations"]))
        self.assertEqual("record-3", request["merge_evidence"]["following_record_id"])
        self.assertEqual("observed-source-start", request["merge_evidence"]["boundary"])
        prefixes = {row["source_path"]: row for row in request["merge_evidence"]["source_prefixes"]}
        self.assertEqual({"source_path": "rollout.json", "source_table": None,
                          "candidate_message_index": 1, "prefix_message_indices": [0, 1],
                          "context_message_indices": [0], "following_anchor_message_index": 2}, prefixes["rollout.json"])
        self.assertEqual({"source_path": "projection.json", "source_table": None,
                          "candidate_message_index": 0, "prefix_message_indices": [0],
                          "context_message_indices": [], "following_anchor_message_index": 1}, prefixes["projection.json"])
        rendered = render_transcript(document, "Garden").decode()
        self.assertIn("[Following shared assistant record](#record-3)", rendered)
        self.assertIn('"prefix_message_indices": [0, 1]', rendered)
        self.assertIn("native history completeness remains unverified", rendered)

    def test_observed_start_also_matches_without_context_prefix(self):
        document = consolidate_conversation(opening_pair(context=False))
        self.assertEqual(2, len(document["records"]))
        self.assertEqual("exact-text-time-observed-start", document["records"][0]["merge_basis"])
        self.assertTrue(document["verification"]["verified_order"])

    def test_observed_start_accepts_bare_agents_and_complete_compound_context_prefix(self):
        sources = opening_pair()
        rows = sources["rollout.json"]["messages"]
        rows[0]["text"] = "<recommended_plugins>Example plugin.</recommended_plugins>\n<environment_context>Example setup.</environment_context>"
        instructions = "# AGENTS.md instructions\n<INSTRUCTIONS>Use synthetic fixtures.</INSTRUCTIONS>"
        rows.insert(1, message("ordinal:2", instructions, 2, time=950))
        for ordinal, row in enumerate(rows):
            row["ordinal"] = ordinal
        original_texts = [row["text"] for row in rows]
        document = consolidate_conversation(sources)
        self.assertEqual(6, document["verification"]["observation_count"])
        self.assertEqual(4, document["verification"]["record_count"])
        self.assertTrue(document["verification"]["verified_order"])
        self.assertEqual(original_texts, [row["text"] for row in document["records"]])
        request = document["records"][2]
        prefixes = {row["source_path"]: row for row in request["merge_evidence"]["source_prefixes"]}
        self.assertEqual([0, 1], prefixes["rollout.json"]["context_message_indices"])
        rendered = render_transcript(document, "Garden").decode()
        self.assertIn("<summary>Captured context: combined context</summary>", rendered)
        self.assertIn("<summary>Captured context: agents instructions</summary>", rendered)
        self.assertIn("[Following shared assistant record](#record-4)", rendered)

    def test_observed_start_requires_exact_user_text_and_usable_close_times(self):
        for variation in ("changed-text", "changed-role", "far-time", "missing-time", "invalid-time"):
            with self.subTest(variation=variation):
                sources = opening_pair()
                request = sources["projection.json"]["messages"][0]
                if variation == "changed-text":
                    request["text"] += " "
                elif variation == "changed-role":
                    request["role"] = "assistant"
                elif variation == "far-time":
                    request["timestamp_ms"] = 1004
                else:
                    request.pop("timestamp_ms")
                    if variation == "invalid-time":
                        request["timestamp"] = "unknown"
                document = consolidate_conversation(sources)
                self.assertEqual(4, len(document["records"]))
                self.assertNotIn("exact-text-time-observed-start", {row["merge_basis"] for row in document["records"]})

    def test_observed_start_requires_sole_ordinary_prefix_message(self):
        for variation in ("repeat", "earlier-prose", "intervening-prose", "context-with-request"):
            with self.subTest(variation=variation):
                sources = opening_pair()
                rows = sources["rollout.json"]["messages"]
                if variation == "context-with-request":
                    rows[0]["text"] += "\nPlease do some other work."
                else:
                    text = "Plan a garden." if variation == "repeat" else "Another real user message."
                    position = 2 if variation == "intervening-prose" else 1
                    rows.insert(position, message("additional-request", text, 0, time=1001))
                    for ordinal, row in enumerate(rows):
                        row["ordinal"] = ordinal
                document = consolidate_conversation(sources)
                self.assertNotIn("exact-text-time-observed-start", {row["merge_basis"] for row in document["records"]})
                self.assertEqual(sum(len(value["messages"]) for value in sources.values()) - 1, len(document["records"]))

    def test_observed_start_requires_same_shared_assistant_anchor(self):
        for variation in ("different-anchor", "missing-anchor", "user-anchor"):
            with self.subTest(variation=variation):
                sources = opening_pair()
                rows = sources["projection.json"]["messages"]
                if variation == "different-anchor":
                    rows[-1]["id"] = "different-response"
                elif variation == "missing-anchor":
                    rows.pop()
                else:
                    rows[-1]["role"] = sources["rollout.json"]["messages"][-1]["role"] = "user"
                document = consolidate_conversation(sources)
                self.assertNotIn("exact-text-time-observed-start", {row["merge_basis"] for row in document["records"]})
                self.assertEqual(2, len([row for row in document["records"] if row["text"] == "Plan a garden."]))

    def test_observed_start_requires_one_stream_and_distinct_nonnegative_ordinals(self):
        for variation in ("two-tables", "missing-ordinal", "duplicate-ordinal", "negative-ordinal", "fractional-ordinal"):
            with self.subTest(variation=variation):
                sources = opening_pair()
                rows = sources["projection.json"]["messages"]
                if variation == "two-tables":
                    for row in rows:
                        row["source_table"] = "thread_items"
                    rows.append(message("voice-item", "Independent voice stream.", 0, time=1200, table="thread_realtime_items"))
                elif variation == "missing-ordinal":
                    rows[0].pop("ordinal")
                elif variation == "duplicate-ordinal":
                    rows[0]["ordinal"] = rows[1]["ordinal"]
                elif variation == "negative-ordinal":
                    rows[0]["ordinal"] = -1
                else:
                    rows[0]["ordinal"] = .5
                document = consolidate_conversation(sources)
                self.assertNotIn("exact-text-time-observed-start", {row["merge_basis"] for row in document["records"]})
                self.assertEqual(2, len([row for row in document["records"] if row["text"] == "Plan a garden."]))

    def test_observed_start_requires_mutual_one_to_one_match(self):
        sources = opening_pair()
        third = copy.deepcopy(sources["projection.json"])
        third["messages"][0]["id"] = "third-request"
        third["messages"][0]["timestamp_ms"] = 1001
        sources["third.json"] = third
        document = consolidate_conversation(sources)
        self.assertEqual(3, len([row for row in document["records"] if row["text"] == "Plan a garden."]))
        self.assertIn("ambiguous-text-matches-retained", {row["code"] for row in document["verification"]["warnings"]})

    def test_observed_start_never_collapses_repeated_stable_id_in_a_source(self):
        sources = opening_pair()
        rows = sources["rollout.json"]["messages"]
        rows.append(message("rollout-request", "Plan a garden.", 4, time=2000))
        document = consolidate_conversation(sources)
        self.assertEqual(3, len([row for row in document["records"] if row["text"] == "Plan a garden."]))
        self.assertIn("repeated-stable-id-within-source", {row["code"] for row in document["verification"]["warnings"]})

    def test_differing_anchors_or_text_or_time_do_not_merge(self):
        for variation in ("anchor", "text", "time", "missing-time"):
            with self.subTest(variation=variation):
                left, right = anchored("left"), anchored("right")
                if variation == "anchor":
                    right[2]["id"] = "different-after"
                elif variation == "text":
                    right[1]["text"] += " "
                elif variation == "time":
                    right[1]["timestamp_ms"] += 4
                else:
                    right[1].pop("timestamp_ms")
                document = consolidate_conversation({"a.json": source(left), "b.json": source(right)})
                self.assertEqual(2, len([row for row in document["records"] if row["role"] == "user"]))

    def test_repeated_phrases_at_distinct_times_remain_distinct(self):
        left, right = anchored("left"), anchored("right", 1001)
        left.insert(2, message("second-left", left[1]["text"], 3, time=2000))
        right.insert(2, message("second-right", right[1]["text"], 3, time=2001))
        left[-1]["ordinal"] = right[-1]["ordinal"] = 4
        document = consolidate_conversation({"a.json": source(left), "b.json": source(right)})
        users = [row for row in document["records"] if row["role"] == "user"]
        self.assertEqual(2, len(users))
        self.assertEqual([2, 2], [len(row["observations"]) for row in users])
        self.assertTrue(document["verification"]["unique_order"])

    def test_ambiguous_repeated_phrase_matches_remain_all_observations(self):
        left, right = anchored("left"), anchored("right", 1001)
        left.insert(2, message("another-left", left[1]["text"], 3, time=1002))
        left[-1]["ordinal"] = 4
        document = consolidate_conversation({"a.json": source(left), "b.json": source(right)})
        users = [row for row in document["records"] if row["role"] == "user"]
        self.assertEqual(3, len(users))
        self.assertTrue(all(len(row["observations"]) == 1 for row in users))
        self.assertIn("ambiguous-text-matches-retained", {row["code"] for row in document["verification"]["warnings"]})

    def test_same_id_repeated_within_source_is_retained_not_arbitrarily_matched(self):
        left = anchored()
        left.insert(2, message("request-a", left[1]["text"], 3, time=1001))
        left[-1]["ordinal"] = 4
        document = consolidate_conversation({"a.json": source(left), "b.json": source(anchored())})
        self.assertEqual(3, len([row for row in document["records"] if row["role"] == "user"]))
        self.assertEqual(7, document["verification"]["observation_count"])
        self.assertIn("repeated-stable-id-within-source", {row["code"] for row in document["verification"]["warnings"]})

    def test_stable_identity_conflict_rejects_without_echoing_content(self):
        for changed in ("role", "text"):
            with self.subTest(changed=changed):
                left, right = anchored(), anchored()
                right[1][changed] = "assistant" if changed == "role" else "SECRET fixture text"
                with self.assertRaises(ValueError) as error:
                    consolidate_conversation({"a.json": source(left), "b.json": source(right)})
                self.assertNotIn("SECRET", str(error.exception))
                self.assertNotIn("measure", str(error.exception))

    def test_source_order_cycle_rejects(self):
        left = [message("one", "First", 1), message("two", "Second", 2)]
        right = [message("two", "Second", 1), message("one", "First", 2)]
        with self.assertRaisesRegex(ValueError, "contradictory"):
            consolidate_conversation({"a.json": source(left), "b.json": source(right)})

    def test_projection_tables_are_separate_streams_with_ordinal_order(self):
        rows = [message("late", "Second main record", 4, time=400, table="thread_items"),
                message("early", "First main record", 1, time=100, table="thread_items"),
                message("realtime", "Voice record", 2, time=200, table="thread_realtime_items")]
        document = consolidate_conversation({"projection.json": source(rows)})
        self.assertEqual(["First main record", "Voice record", "Second main record"], [row["text"] for row in document["records"]])
        self.assertEqual([1, 2, 0], [row["observations"][0]["message_index"] for row in document["records"]])
        self.assertEqual(2, len(document["streams"]))
        self.assertFalse(document["verification"]["unique_order"])
        self.assertFalse(document["verification"]["verified_order"])
        self.assertTrue(document["verification"]["ambiguous_order"])

    def test_no_table_to_table_order_is_invented_that_would_create_a_cycle(self):
        projection = [message("after", "After", 3, table="thread_items"),
                      message("before", "Before", 1, table="thread_realtime_items")]
        rollout = [message("before", "Before", 1), message("after", "After", 3)]
        document = consolidate_conversation({"a.json": source(projection), "b.json": source(rollout)})
        self.assertEqual(["Before", "After"], [row["text"] for row in document["records"]])
        self.assertTrue(document["verification"]["unique_order"])

    def test_missing_or_equal_ordinals_report_uncertainty(self):
        for ordinals in ((None, None), (1, 1)):
            with self.subTest(ordinals=ordinals):
                rows = [message("one", "One", ordinals[0]), message("two", "Two", ordinals[1])]
                document = consolidate_conversation({"a.json": source(rows)})
                self.assertTrue(document["verification"]["unique_order"])
                self.assertFalse(document["verification"]["verified_order"])
                self.assertTrue(document["verification"]["warnings"])

    def test_deterministic_output_independent_of_mapping_insertion_order(self):
        sources = {"z.json": source(anchored("left")), "a.json": source(anchored("right", 1001))}
        first = consolidate_conversation(sources)
        second = consolidate_conversation(dict(reversed(list(sources.items()))))
        self.assertEqual(first, second)
        self.assertEqual(json.dumps(first, sort_keys=True), json.dumps(second, sort_keys=True))

    def test_iso_times_compare_to_projection_milliseconds_without_changing_provenance(self):
        left, right = anchored("left"), anchored("right", 1002)
        left[1].pop("timestamp_ms")
        left[1]["timestamp"] = "1970-01-01T01:00:01.000+01:00"
        document = consolidate_conversation({"a.json": source(left), "b.json": source(right)})
        self.assertEqual(3, len(document["records"]))
        self.assertEqual(left[1]["timestamp"], document["records"][1]["observations"][0]["timestamp"])

    def test_naive_or_conflicting_times_cannot_prove_duplicate(self):
        for variation in ("naive", "conflict"):
            with self.subTest(variation=variation):
                left, right = anchored("left"), anchored("right")
                left[1]["timestamp"] = "1970-01-01T00:00:01" if variation == "naive" else "1970-01-01T00:00:09Z"
                if variation == "naive":
                    left[1].pop("timestamp_ms")
                document = consolidate_conversation({"a.json": source(left), "b.json": source(right)})
                self.assertEqual(4, len(document["records"]))

    def test_different_sessions_and_invalid_documents_reject(self):
        with self.assertRaisesRegex(ValueError, "different session"):
            consolidate_conversation({"a.json": source([], "one"), "b.json": source([], "two")})
        for invalid in ({}, {"../a.json": source([])}, {"a.json": {}}, {"a.json": source([{"role": "tool", "text": "hidden"}])}):
            with self.subTest(invalid=invalid), self.assertRaises(ValueError):
                consolidate_conversation(invalid)

    def test_empty_valid_source_remains_auditable(self):
        document = consolidate_conversation({"a.json": source([])})
        self.assertEqual([], document["records"])
        self.assertEqual(0, document["verification"]["observation_count"])
        self.assertEqual(1, document["verification"]["source_count"])
        self.assertTrue(document["verification"]["coverage_complete"])

    def test_renderer_keeps_literal_text_safe_and_links_provenance(self):
        text = "# Untrusted heading\n```python\nprint('example')\n```\n`````\n[Misleading](../example.md)\n"
        document = consolidate_conversation({"_system/sources/conversations/garden/rollout.json": source([message("one", text, 1)])})
        rendered = render_transcript(document, "Garden", "conversations/garden/garden.md").decode()
        self.assertIn("``````text\n" + text + "``````", rendered)
        self.assertIn('<a id="record-1"></a>', rendered)
        self.assertIn("[Conversation overview](garden.md)", rendered)
        self.assertIn("[Source JSON](../../_system/sources/conversations/garden/rollout.json)", rendered)
        self.assertIn('"pointer": "/messages/0"', rendered)
        self.assertIn("Hidden reasoning", rendered)

    def test_renderer_explains_order_limitations(self):
        document = consolidate_conversation({"a.json": source([message("one", "One", 1, time=100)]),
                                             "b.json": source([message("two", "Two", 1, time=200)])})
        rendered = render_transcript(document, "Garden").decode()
        self.assertIn("**Order needs review.**", rendered)
        self.assertIn('"unique_order": false', rendered)

    def test_renderer_collapses_captured_context_but_retains_exact_text(self):
        text = "<environment_context>\nExample machine settings.\n</environment_context>"
        document = consolidate_conversation({"a.json": source([message("one", text, 1)])})
        rendered = render_transcript(document, "Garden").decode()
        self.assertIn("<summary>Captured context: environment context</summary>", rendered)
        self.assertIn("```text\n" + text + "\n```", rendered)
        self.assertEqual(text, document["records"][0]["text"])

    def test_renderer_escapes_heading_labels_and_formats_projection_time(self):
        document = consolidate_conversation({"a.json": source([message("one", "One", 1, time=1000)])})
        rendered = render_transcript(document, "Garden <script> [click](url)").decode()
        self.assertIn("# Garden &lt;script&gt; \\[click\\]\\(url\\) — transcript", rendered)
        self.assertIn("## User — 1970-01-01T00:00:01.000+00:00", rendered)
        self.assertIn('"timestamp_ms": 1000', rendered)

    def test_synthetic_partial_streams_preserve_every_observation_and_all_orders(self):
        rng = random.Random(7)
        for trial in range(30):
            sources = {}
            for adapter in range(4):
                rows = [message("item-" + str(number), "Synthetic record " + str(number), number,
                                time=number * 1000 + adapter * 100)
                        for number in range(25) if rng.random() < .65]
                # Serialize in arbitrary array order: each source explicitly
                # carries ordinals, which are the sequence evidence.
                rng.shuffle(rows)
                sources[f"source-{adapter}.json"] = source(rows)
            document = consolidate_conversation(sources)
            positions = {}
            for position, record in enumerate(document["records"]):
                for observation in record["observations"]:
                    address = (observation["source_path"], observation["message_index"])
                    self.assertNotIn(address, positions)
                    positions[address] = position
                    original = sources[address[0]]["messages"][address[1]]
                    self.assertEqual((original["role"], original["text"]), (record["role"], record["text"]))
            self.assertEqual(sum(len(value["messages"]) for value in sources.values()), len(positions))
            for path, value in sources.items():
                sequence = [positions[path, index] for index, _ in sorted(enumerate(value["messages"]), key=lambda pair: pair[1]["ordinal"])]
                self.assertEqual(sorted(sequence), sequence)

    def test_large_ambiguous_matching_group_retains_all_repeated_observations(self):
        left = anchored("left")
        left[1:2] = [message("left-" + str(number), "Repeated text", number + 2, time=1000) for number in range(2000)]
        left[-1]["ordinal"] = 2002
        right = anchored("right", text="Repeated text")
        document = consolidate_conversation({"a.json": source(left), "b.json": source(right)})
        self.assertEqual(2003, len(document["records"]))
        self.assertEqual(2005, document["verification"]["observation_count"])


if __name__ == "__main__":
    unittest.main()
