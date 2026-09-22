# Standalone tasks, central to-dos and Elo prioritisation

Date: 2026-09-20. Requirements: PC-024, PC-029–PC-031, PC-034–PC-040.

Refined by [decision 0018](0018-pairwise-preference-learning.md): the product now
requires pairwise preference learning over existing work knowledge; Elo is only
a proposed interchangeable first model. Standalone tasks, central to-dos and
same-chat prompting remain required. The earlier execution-readiness restriction
on comparisons is superseded; blocked work can retain and express preference.

## User choices

The owner agrees with the working-agent curation direction and adds:

- A new task command for small pieces of work that do not naturally belong to
  a project, stored in personal-context.
- Open project tasks distilled centrally into one list of to-dos.
- An explicit command using Elo to help prioritise work.
- When a new task is added, the current chat should prompt prioritisation against
  existing tasks.

These extend decision 0016; they do not reinstate conversation ingestion or a
second summarising agent. This turn records product requirements, not an
instruction to create a particular personal to-do, launch a host task, install
hooks or enable scheduled monitoring.

## Agent recommendations

Keep each task's content/state authoritative in one home and publish concise
linked project-task projections centrally. Store personal ratings and comparison
history only in personal-context. Preserve identity through rename, migration,
completion and reopening, with pending status when a source update or publication
fails. Keep inferred actions as proposals until accepted.

The proposed interactions are `new task` and `prioritise`/`prioritize`. Start a
bounded same-chat comparison round after a successful new-task save/registration,
deduplicate retries, and allow tie, skip or later. At most three comparisons per
round is a proposed default. Support zero peers, batch creation and ineligible
tasks without forced or fabricated choices.

Use standard pairwise Elo; initial 1000, scale 400 and K = 32 are recommended
prototype parameters. Persist choices and a deterministic replay order, not only
mutable numeric scores. Show unranked/provisional state and separate preference
rank from deadlines and actionability. Protect derived comparison information
through the same sensitivity policy as the tasks it reveals.

## Status

Design only. Commands, task reconciliation, Elo engine and same-chat prompting
are not implemented. See [tasks and priorities](../tasks-and-priorities.md) for
ownership, interaction, algorithm and acceptance details. The earlier commit-intent
slice remains first; task support is a bounded pre-Gmail follow-on. Existing
private output, captures and unapplied import candidates remain unchanged.
