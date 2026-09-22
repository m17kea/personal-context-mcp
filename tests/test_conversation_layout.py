"""Synthetic metadata fixtures for the pure conversation layout planner."""

import copy
import hashlib
import unittest

from personal_context_mcp.conversation_classification import ACTION_REVIEW_START
from personal_context_mcp.conversation_layout import MAX_DEPTH, plan_layout


def digest(value):
    return hashlib.sha256(value.encode()).hexdigest()


def fixture(groups, conversations, source_id, *, name=None, adapter="rollout", **metadata):
    name = name or source_id
    identity = digest(source_id)
    source = f"_system/sources/conversations/{name}/{adapter}.json"
    document = {"schema": "personal-context-visible-conversation/v1",
                "metadata": {"id": source_id, **metadata}, "messages": []}
    groups.setdefault(identity, {"documents": []})["documents"].append((source, document))
    conversations.setdefault(identity, {"folder": name, "path": f"conversations/{name}/{name}.md",
                                        "title": name.replace("-", " ")})
    return identity, source, document


class ConversationLayoutTests(unittest.TestCase):
    def test_explicit_children_and_recursive_grandchild_preserve_leaf_and_basename(self):
        groups, conversations = {}, {}
        root, _, _ = fixture(groups, conversations, "garden")
        agent, agent_source, _ = fixture(groups, conversations, "watering", parent_thread_id="garden", agent_path="/root/helper")
        review, review_source, _ = fixture(groups, conversations, "watering-review", parent_thread_id="watering",
                                         provider_role_hints=[{"field": "source.subagent.other", "value": "guardian"}])
        conversations[review]["path"] = "conversations/watering-review/overview.md"
        plan = plan_layout(groups, conversations)
        self.assertEqual(plan["paths"], {
            root: "conversations/garden/garden.md",
            agent: "conversations/garden/sub-agents/watering/watering.md",
            review: "conversations/garden/sub-agents/watering/reviews/watering-review/overview.md"})
        self.assertEqual(plan["placements"][agent], {"category": "sub-agents", "parent": root,
                         "evidence": [{"path": agent_source, "pointer": "/metadata/agent_path"},
                                      {"path": agent_source, "pointer": "/metadata/parent_thread_id"}]})
        self.assertEqual(plan["placements"][review]["evidence"], [
            {"path": review_source, "pointer": "/metadata/parent_thread_id"},
            {"path": review_source, "pointer": "/metadata/provider_role_hints/0"}])
        self.assertEqual(plan["omissions"], {})

    def test_literal_guardian_takes_precedence_and_does_not_confirm_classification(self):
        groups, conversations = {}, {}
        fixture(groups, conversations, "garden")
        child, source, _ = fixture(groups, conversations, "review", parent_thread_id="garden", agent_path="helper",
                                   source={"subagent": {"other": "guardian"}})
        plan = plan_layout(groups, conversations)
        self.assertEqual(plan["placements"][child]["category"], "reviews")
        self.assertIn({"path": source, "pointer": "/metadata/source/subagent/other"},
                      plan["placements"][child]["evidence"])
        self.assertNotIn("session_kind", str(plan))
        self.assertFalse(any(item["pointer"] == "/metadata/agent_path"
                             for item in plan["placements"][child]["evidence"]))

    def test_other_allowlisted_review_fields_are_evidence(self):
        for metadata in ({"session_kind": "action_review"}, {"source": {"kind": "review"}},
                         {"provider_role_hints": [{"field": "source.session_kind", "value": "internal_action_review"}]}):
            with self.subTest(metadata=metadata):
                groups, conversations = {}, {}
                fixture(groups, conversations, "garden")
                child, _, _ = fixture(groups, conversations, "review", parent_thread_id="garden", **metadata)
                self.assertEqual(plan_layout(groups, conversations)["placements"][child]["category"], "reviews")

    def test_role_and_parent_can_come_from_different_consistent_adapters(self):
        groups, conversations = {}, {}
        fixture(groups, conversations, "garden")
        child, first, _ = fixture(groups, conversations, "helper", parent_thread_id="garden")
        _, second, _ = fixture(groups, conversations, "helper", adapter="history", agent_path="/root/helper")
        plan = plan_layout(groups, conversations)
        self.assertEqual(plan["placements"][child]["evidence"], [
            {"path": second, "pointer": "/metadata/agent_path"},
            {"path": first, "pointer": "/metadata/parent_thread_id"}])

    def test_missing_ambiguous_and_unavailable_parents_remain_roots(self):
        groups, conversations = {}, {}
        fixture(groups, conversations, "garden")
        fixture(groups, conversations, "orchard")
        missing, _, _ = fixture(groups, conversations, "missing", agent_path="/root/helper")
        ambiguous, _, _ = fixture(groups, conversations, "ambiguous", parent_thread_id="garden", agent_path="helper")
        fixture(groups, conversations, "ambiguous", adapter="history", parent_thread_id="orchard")
        protected, _, _ = fixture(groups, conversations, "protected", parent_thread_id="private-parent", agent_path="helper")
        plan = plan_layout(groups, conversations)
        self.assertEqual(plan["placements"], {})
        self.assertEqual(plan["omissions"], {"missing-parent": 1, "ambiguous-parent": 1, "missing-ordinary-parent": 1})
        for identity in (missing, ambiguous, protected):
            self.assertEqual(plan["paths"][identity], conversations[identity]["path"])
        self.assertNotIn(digest("private-parent"), str(plan))

    def test_parent_group_without_an_ordinary_conversation_is_unavailable(self):
        groups, conversations = {}, {}
        private, _, _ = fixture(groups, conversations, "unavailable")
        fixture(groups, conversations, "helper", parent_thread_id="unavailable", agent_path="helper")
        del conversations[private]
        plan = plan_layout(groups, conversations)
        self.assertEqual(plan["placements"], {})
        self.assertEqual(plan["omissions"], {"missing-ordinary-parent": 1})
        self.assertNotIn(private, str(plan))

    def test_body_markers_titles_forks_and_agent_path_ancestry_are_not_parent_evidence(self):
        groups, conversations = {}, {}
        fixture(groups, conversations, "garden")
        root, _, document = fixture(groups, conversations, "guardian-session", parent_thread_id="garden")
        document["messages"] = [{"role": "user", "text": ACTION_REVIEW_START + "\nReview this."}]
        conversations[root]["title"] = "guardian review for garden"
        fork, _, _ = fixture(groups, conversations, "helper", forked_from_id="garden", agent_path="/garden/helper")
        plan = plan_layout(groups, conversations)
        self.assertEqual(plan["placements"], {})
        self.assertEqual(plan["omissions"], {"missing-parent": 1})
        self.assertEqual(plan["paths"][root], conversations[root]["path"])
        self.assertEqual(plan["paths"][fork], conversations[fork]["path"])

    def test_nonallowlisted_provider_hints_do_not_nest(self):
        for metadata in ({"session_kind": "guardian"}, {"source": {"subagent": "guardian"}},
                         {"source": {"subagent": {"other": "thread_spawn"}}},
                         {"provider_role_hints": [{"field": "session_kind", "value": "guardian"}]},
                         {"provider_role_hints": [{"field": "source.subagent.other", "value": "guardian", "extra": True}]},
                         {"provider_role_hints": [{"field": "messages.text", "value": "review"}]},
                         {"provider_role_hints": [{"field": "source.subagent.other", "value": ["guardian"]}]}):
            with self.subTest(metadata=metadata):
                groups, conversations = {}, {}
                fixture(groups, conversations, "garden")
                fixture(groups, conversations, "review", parent_thread_id="garden", **metadata)
                self.assertEqual(plan_layout(groups, conversations)["placements"], {})

    def test_cycles_and_self_parent_are_refused(self):
        for same in (False, True):
            with self.subTest(self_parent=same):
                groups, conversations = {}, {}
                fixture(groups, conversations, "first", parent_thread_id="first" if same else "second", agent_path="helper")
                if not same:
                    fixture(groups, conversations, "second", parent_thread_id="first", agent_path="helper")
                with self.assertRaisesRegex(ValueError, "cycle"):
                    plan_layout(groups, conversations)

    def test_bounded_depth_accepts_boundary_and_rejects_one_more(self):
        groups, conversations = {}, {}
        fixture(groups, conversations, "root")
        parent = "root"
        for ordinal in range(MAX_DEPTH):
            source_id = f"helper-{ordinal}"
            fixture(groups, conversations, source_id, parent_thread_id=parent, agent_path="helper")
            parent = source_id
        self.assertEqual(len(plan_layout(groups, conversations)["placements"]), MAX_DEPTH)
        fixture(groups, conversations, "too-deep", parent_thread_id=parent, agent_path="helper")
        with self.assertRaisesRegex(ValueError, "depth bound"):
            plan_layout(groups, conversations)

    def test_changed_prior_parent_category_or_missing_evidence_requires_reconciliation(self):
        groups, conversations = {}, {}
        fixture(groups, conversations, "garden")
        fixture(groups, conversations, "orchard")
        child, _, _ = fixture(groups, conversations, "helper", parent_thread_id="garden", agent_path="helper")
        previous = plan_layout(groups, conversations)["placements"]
        for changed in ({"parent_thread_id": "orchard", "agent_path": "helper"},
                        {"parent_thread_id": "garden", "source": {"subagent": {"other": "guardian"}}},
                        {"parent_thread_id": "garden"}, {"agent_path": "helper"}):
            with self.subTest(changed=changed):
                current = copy.deepcopy(groups)
                current[child]["documents"][0][1]["metadata"] = {"id": "helper", **changed}
                with self.assertRaisesRegex(ValueError, "placement changed"):
                    plan_layout(current, conversations, previous)

    def test_repeat_is_stable_for_nested_paths_source_order_and_added_same_parent_evidence(self):
        groups, conversations = {}, {}
        fixture(groups, conversations, "garden")
        child, _, _ = fixture(groups, conversations, "helper", parent_thread_id="garden", agent_path="helper")
        fixture(groups, conversations, "helper", adapter="history", parent_thread_id="garden")
        before = copy.deepcopy((groups, conversations))
        first = plan_layout(groups, conversations)
        nested = copy.deepcopy(conversations)
        for identity, path in first["paths"].items():
            nested[identity]["path"] = path
        reverse = {key: {"documents": list(reversed(value["documents"]))}
                   for key, value in reversed(list(groups.items()))}
        second = plan_layout(reverse, dict(reversed(list(nested.items()))), first["placements"])
        self.assertEqual(first, second)
        self.assertEqual((groups, conversations), before)
        fixture(groups, nested, "helper", adapter="continuation", parent_thread_id="garden")
        third = plan_layout(groups, nested, first["placements"])
        self.assertEqual(third["paths"], first["paths"])
        self.assertEqual(len(third["placements"][child]["evidence"]), 4)

    def test_absent_previous_child_stays_callers_responsibility(self):
        groups, conversations = {}, {}
        fixture(groups, conversations, "garden")
        child, _, _ = fixture(groups, conversations, "helper", parent_thread_id="garden", agent_path="helper")
        previous = plan_layout(groups, conversations)["placements"]
        del conversations[child]
        del groups[child]
        self.assertEqual(plan_layout(groups, conversations, previous)["placements"], {})

    def test_unsafe_and_unreadable_names_and_paths_are_refused(self):
        for folder, path in (("../escape", "conversations/../escape/overview.md"),
                             ("helper", "conversations/helper/../../escape.md"),
                             ("helper", "conversations/helper/index.md"),
                             ("helper", "conversations/parent/random/helper/overview.md"),
                             ("helper", "conversations/different/overview.md"),
                             ("helper", "/conversations/helper/overview.md"),
                             ("helper", "conversations/helper/unknown.json"),
                             ("not-canonical--suffix", "conversations/not-canonical--suffix/overview.md"),
                             (digest("random"), f"conversations/{digest('random')}/overview.md"),
                             ("helper", "conversations/helper/aabbccddeeff00112233.md")):
            with self.subTest(folder=folder, path=path):
                groups, conversations = {}, {}
                identity, _, _ = fixture(groups, conversations, "helper")
                conversations[identity].update(folder=folder, path=path)
                with self.assertRaises(ValueError):
                    plan_layout(groups, conversations)

    def test_global_leaf_collision_rejected_even_under_different_parents(self):
        groups, conversations = {}, {}
        fixture(groups, conversations, "garden")
        fixture(groups, conversations, "orchard")
        fixture(groups, conversations, "one", name="helper", parent_thread_id="garden", agent_path="helper")
        fixture(groups, conversations, "two", name="helper", parent_thread_id="orchard", agent_path="helper")
        with self.assertRaisesRegex(ValueError, "globally unique"):
            plan_layout(groups, conversations)

    def test_source_identity_mismatch_duplicate_path_and_unsafe_evidence_fail(self):
        for error in ("identity", "duplicate", "path"):
            with self.subTest(error=error):
                groups, conversations = {}, {}
                child, source, document = fixture(groups, conversations, "helper", agent_path="helper")
                if error == "identity":
                    document["metadata"]["id"] = "other"
                elif error == "duplicate":
                    groups[child]["documents"].append((source, copy.deepcopy(document)))
                else:
                    groups[child]["documents"][0] = ("../outside.json", document)
                with self.assertRaises(ValueError):
                    plan_layout(groups, conversations)

    def test_invalid_previous_placement_fails_even_for_omitted_identity(self):
        previous = {digest("helper"): {"category": "files", "parent": digest("garden"),
                                       "evidence": [{"path": "evidence.json", "pointer": "/metadata/agent_path"}]}}
        with self.assertRaisesRegex(ValueError, "previous conversation placement"):
            plan_layout({}, {}, previous)

    def test_malformed_inventory_types_fail_without_unrelated_exceptions(self):
        for groups, conversations, previous in (({}, {"invalid": {}, 7: {}}, None),
                                                (None, {}, None), ({}, None, None),
                                                ({}, {}, {digest("helper"): {
                                                    "category": [], "parent": digest("garden"), "evidence": []}})):
            with self.subTest(groups=groups, conversations=conversations, previous=previous):
                with self.assertRaises(ValueError):
                    plan_layout(groups, conversations, previous)

    def test_evidence_path_cannot_represent_different_source_groups(self):
        groups, conversations = {}, {}
        _, source, _ = fixture(groups, conversations, "garden")
        child, _, document = fixture(groups, conversations, "helper", parent_thread_id="garden", agent_path="helper")
        groups[child]["documents"][0] = (source, document)
        with self.assertRaisesRegex(ValueError, "Duplicate.*source path"):
            plan_layout(groups, conversations)


if __name__ == "__main__":
    unittest.main()
