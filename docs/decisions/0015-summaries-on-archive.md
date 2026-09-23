# Curated summaries when conversations are archived

Date: 2026-09-19. Requirements: PC-020, PC-022–PC-026, PC-028, PC-033.

Status: superseded as the default workflow on 2026-09-20 by
[the working-agent direction](../../.okf/context/memory/decisions/agent-owned-context.md). The active agent now
curates intent during work; an archive-triggered summariser is no longer a planned
prerequisite. The capability research below remains historical evidence.

## User direction

During verification of the nested conversation candidate, the owner questioned
whether raw conversation storage is excessive and proposed summarising chats
after archiving instead. Treat concise OKF knowledge as the preferred ongoing
Git representation. Keep the already verified nesting/title/file candidate in
private staging while this storage direction is settled; it has not been applied.

This preference does not authorize deleting existing source history, rewriting
Git history, installing a watcher, or sending all conversations to a cloud model.
The earlier local retention choice remains until explicitly changed. The current
raw-export prototype remains implemented; archive-triggered summaries are planned.

## Verified host capabilities

The installed local Codex App Server schema exposes `thread/archived` and
`thread/unarchived` notifications containing a thread ID. Official documentation
also specifies archive notifications and paginated `thread/list` with
`archived: true`. Archive operations can archive spawned descendants and emit a
notification for each actual archive. Event delivery on a separate plugin
connection must be demonstrated; do not claim a universal desktop/account feed.
See [App Server](https://learn.chatgpt.com/docs/app-server).

The command `SessionEnd` hook can run when an open main task is archived or
deleted, on normal shutdown, and after idle expiry. Its reason is currently
`other`, so the hook alone cannot distinguish archiving. It runs synchronously
and does not support MCP tool hooks. Use it only to enqueue a short local check;
confirm the task is archived before performing archive-specific work. It also
does not cover every already-unloaded task's archive action. See
[Hooks](https://learn.chatgpt.com/docs/hooks#sessionend).

These findings concern local Codex tasks. An equivalent archive callback for
ordinary cloud ChatGPT conversations has not been established.

## Proposed workflow and acceptance

1. Detect a possible archive event and enqueue an idempotent local job. Reconcile
   archived task metadata periodically/on reconnect to catch missed events, using
   the configured host/source scope before reading message bodies.
2. Confirm archived status and read the supported visible history at a recorded
   source revision. Report paging gaps. Combine useful delegated results into
   the parent task's account, without promoting guardian approval logs into
   personal knowledge. An archive is a state transition, not proof of completion.
3. Produce one concise OKF conversation brief: purpose, outcome, explicit
   decisions, verified discoveries, unresolved actions, relevant artifacts and
   how to resume. Distinguish user decisions from inferred conclusions. Preserve
   task identity, source revision/digest, coverage and supporting citations.
4. Link and update genuinely related Project, Repository, Task and personal
   concepts, preserving authored content and making conflicts reviewable. Retain
   useful explicitly selected files. Run the existing sensitivity gate on both
   summaries and revealing metadata before any Git write.
5. Keep raw native/local sources outside the default Git projection. A successful
   summary does not authorize their deletion. Demonstrate source retrieval or
   explicitly state that detailed history will not be portable to another host.
   Existing raw exports need a separately verified migration; old Git history
   remains until an explicitly approved history rewrite.

Open work still needs a small, current handoff note to meet the existing
new-machine continuation requirement. Archive-only summaries cannot preserve
work that has not yet been archived. The frequency/trigger for those working
notes and the model-processing policy remain implementation choices to settle.
If a task is unarchived, treat its archived summary as a dated revision and
resume working-note updates. Re-archiving must not duplicate concepts or lose
changed conclusions. Restart, offline, repeated-event, missing-source,
unarchive/rearchive, sensitivity and human-edit cases require tests.

No live archive subscription, background summariser, summary-only Git migration
or new capture installation has been implemented by this decision.
