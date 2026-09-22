---
type: Decision
title: Standalone tasks and pairwise preference learning
description: Keep small tasks and project to-dos centrally accessible, using user comparisons in the working chat to prioritise them.
status: draft
tags: [tasks, prioritisation, memory, projects]
generated:
  by: codex/okf-memory-v1
  at: 2026-09-20T17:37:00Z
sources:
  - id: task-direction
    resource: docs/decisions/0017-tasks-and-priorities.md
    title: User task requirements and separate implementation recommendations
  - id: task-design
    resource: docs/tasks-and-priorities.md
    title: Task ownership, same-chat prompting and interchangeable preference models
  - id: preference-refinement
    resource: docs/decisions/0018-pairwise-preference-learning.md
    title: Supplied summary refines Elo into portable pairwise preference learning
---
# Tasks and priorities

Current direction: the user supplied a summary requiring pairwise preference
learning over existing portable work knowledge. Elo is only a possible first
model, not a product requirement. Candidate work can be a goal, next step,
repository change, open decision/question, task, checkpoint or user-admitted
proposal. Admission does not create a commitment or authorize execution. Keep
provenance and authoritative source ownership (PC-038–PC-044).[^preference-refinement]

Choose informative comparisons using context, similarity, sparse or stale
evidence and model-supported uncertainty; Elo heuristics are not confidence
estimates. Blocked work may remain highly preferred and participate in comparisons
while excluded from executable-now recommendations. Preserve explicit choices,
portable inferred state and rebuildable model caches separately. Support inspect,
override/correct, remove, reset and rebuild without requiring raw chat retention.
None of this preference workflow is implemented yet.[^preference-refinement]

The original task request below remains applicable except where refined above.

The owner accepted the working-agent direction and requested a `new task`
interaction for small work without a project, open project tasks distilled into
one central to-do list, an Elo prioritisation command, and a prompt in the current
chat to compare a newly added task against existing work. These are PC-037–PC-040;
they do not reintroduce automatic chat ingestion or a second summarising agent.
No particular personal task or host chat was requested here.[^task-direction]

The proposed design keeps task content/state authoritative in one place. Standalone
tasks live in personal-context; repository tasks publish concise linked central
entries with observed source revision and status. Personal priorities and comparison
history remain private. Stable metadata identity survives renames, source moves
and reopening, while ordinary names stay readable. Inferred actions remain proposals
until accepted; unavailable source updates are pending, not completed.[^task-design]

Proposed defaults: `prioritise`/`prioritize` asks which of two tasks should come
first, with at most three comparisons per round and tie, skip or defer options.
Successful new accepted task creation/registration triggers the bounded flow once
in its working chat. Batch creation, retries, empty pools and interruption must
not cause repeated prompts or fabricated votes. A non-interactive client records
pending prioritisation.[^task-design]

An optional first model can use versioned Elo updates, with initial 1000, scale
400 and K = 32 as agent-recommended prototype parameters. Preserve comparison events and causal
order for deterministic replay rather than merging scores. Ratings are personal
preferences, with sparse evidence shown as unranked/provisional; deadlines and
dependencies remain separate. Sensitive inputs also protect derived ratings and
views. None of these commands, reconciliation or Elo interactions is implemented
yet; existing Task rendering is a synthetic prototype.[^task-design]

[^task-direction]: [Decision 0017](../../docs/decisions/0017-tasks-and-priorities.md), 2026-09-20.
[^task-design]: [Tasks and priorities](../../docs/tasks-and-priorities.md), 2026-09-20.
[^preference-refinement]: [Decision 0018](../../docs/decisions/0018-pairwise-preference-learning.md), 2026-09-20.
