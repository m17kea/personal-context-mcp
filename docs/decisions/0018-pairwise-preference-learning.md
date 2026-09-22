# Pairwise preference learning over portable work knowledge

Date: 2026-09-20. Requirements: PC-024, PC-029–PC-031, PC-034–PC-044.

## User direction

The owner supplied a prioritisation summary and requested alignment with it.
The requirement is to learn a useful relative preference ordering from repeated
pairwise choices over portable work knowledge, without exhaustive comparisons.
Elo is a possible first model, not a product requirement. This refines the
algorithm-specific parts of [decision 0017](0017-tasks-and-priorities.md).

Candidate work includes project goals/next steps, repository implementation work,
open decisions/questions, recorded tasks, unfinished checkpoints and agent proposals
the user accepts as candidates. Preserve each origin rather than building a second
task universe. Candidate acceptance is distinct from accepting a commitment or
authorizing execution. The standalone `new task` interaction, central project
to-dos and prompt in the current chat after new work is added remain required.

Prefer informative comparisons using similar inferred preference, supported
uncertainty, sparse/new evidence, staleness and current context. Learned preference
is separate from execution readiness, deadlines, dependencies, resources and
effort. Blocked work can remain highly preferred while excluded from immediate
execution recommendations.

Preserve explicit choices and portable inferred state in personal-context, with
model-specific state separate where practical. Users must be able to inspect,
override/correct, remove, reset and rebuild, including changing the model while
retaining evidence. Raw conversation retention is not required for a choice.
The initial experience must demonstrate a few useful comparisons, incremental
candidate addition, correction, blocked-versus-ready behavior and fresh restore.

## Agent recommendations

Use one authoritative home for each source concept, stable candidate identities
and source revision links. Keep evidence, inferred OKF snapshots and operational
caches distinct. Retain readable paths and existing selective protection,
including sensitive derived values and transitive influence.

Use bounded same-chat rounds with tie, skip and later, deduplicated on creation
or admission. Three comparisons remains a proposed default, not a user-selected
limit. A transparent initial selection heuristic can use pair coverage, recency,
score proximity and context; do not call these Elo uncertainty estimates.

Keep optional Elo defaults (1000 initial, scale 400, K = 32) behind a versioned
model contract. Record explicit comparison/correction events, replay deterministically
and expose incomplete or conflicting evidence. Removing a candidate from selection
and deleting its retained evidence are different operations; reset of derived
state should not silently erase choices. Exact schemas and interaction syntax
remain to be implemented and evaluated.

## Status

Design only. No candidate commands, ranking model, informative selector, private
migration, deletion or hook installation is implemented by this documentation
change. The first code-and-intent commit slice remains first; preference learning
is a pre-Gmail follow-on. See [the current design](../tasks-and-priorities.md).
