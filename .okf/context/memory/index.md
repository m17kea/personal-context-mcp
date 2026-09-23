# Memory

The working agent retrieves relevant knowledge and preserves durable outcomes
with the work. Automatic conversation ingestion is no longer the default.

## Contracts and guidance

- [Agent-owned context](agent-owned-context.md) — ownership, same-commit intent and proposed project/task interactions.
- [Onboarding](onboarding.md) — desired user experience, privacy boundaries and outstanding acceptance gates.
- [Routing and operation](routing.md) — implemented routing and the distinction between repository OKF and the private canonical store.
- [Packaged memory skill](../../../plugins/personal-context/skills/okf-memory/SKILL.md) — operational agent instructions, including retaining proposals with their implementation.

## Decisions

- [Memory before email](decisions/memory-before-email.md) — accepted delivery order and the clearly marked earlier capture design.
- [Agent-owned context](decisions/agent-owned-context.md) — why the working agent maintains knowledge beside its implementation.
- [Distilled context retention](decisions/distilled-context-retention.md) — the exact historical conversation-cleanup scope and evidence.
- [Plugin takeover](decisions/plugin-memory-takeover.md) — scoped-memory responsibilities and verified retirement of the earlier workflow.
- [Retain proposals with work](decisions/retain-proposals-with-work.md) — preserve reviewed proposals and include the implemented scope in the corresponding commit.

Requirements and acceptance remain in the [specification](../../../docs/specification.md).
Task preference learning and voice continuation are separate, planned capabilities;
see [prioritisation](../../../docs/tasks-and-priorities.md) and
[continuity](../../../docs/continuity.md).
