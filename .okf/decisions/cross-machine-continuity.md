---
type: Decision
title: Preserve open work for voice-driven continuation on a new machine
description: Track projects and conversations with portable resumption briefs, workspace dependencies and successor task links.
status: draft
tags: [architecture, continuity, projects, voice]
generated:
  by: codex/okf-memory-v1
  at: 2026-09-19T08:24:38Z
sources:
  - id: continuity-design
    resource: "docs/decisions/0006-cross-machine-continuity.md"
    title: Cross-machine continuity request and proposed design
  - id: agent-owned-continuity
    resource: "../context/memory/decisions/agent-owned-context.md"
    title: Explicit project registration and working-agent checkpoints
---
# Cross-machine continuity

Current direction, 2026-09-20: explicit project registration and checkpoints from
the working agent replace automatic chat discovery as the ongoing default.
Personal-context holds Project hubs and repository links; repositories own their
implementation design. Save repository-free ideas explicitly and retain concise
unfinished-work state. Voice continuation still needs a host demonstration; no
new capture, native task restoration or data migration is implied. The earlier
request below is retained as history.[^agent-owned-continuity]

The owner requested that private context track all open projects and
conversations, enabling ChatGPT voice to start fresh tasks on a new machine
and continue work. Proposed OKF Project, Conversation and Resume Brief concepts
carry goals, decisions, next steps, blockers, source coverage and workspace
references. They are application types, not an upstream project schema.[^continuity-design]

This extends onboarding to a bounded bootstrap of existing open work while
preserving scoped ongoing capture. Retain logical identity and source/successor
links across hosts; make batch continuation retries idempotent. Voice and task
creation need a demonstrated host adapter. Context sync cannot recover missing
or unpushed workspace files; report readiness separately.[^continuity-design]

PC-024 and PC-025 remain planned. See the [design](../../docs/continuity.md);
this change did not enumerate unrelated chats, launch tasks or activate capture.

[^continuity-design]: Cross-machine continuity request and proposed design, 2026-09-19.
[^agent-owned-continuity]: [Decision 0016](../context/memory/decisions/agent-owned-context.md), 2026-09-20.
