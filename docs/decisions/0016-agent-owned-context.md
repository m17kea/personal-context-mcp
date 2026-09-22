# The working agent maintains context where the work belongs

Date: 2026-09-20. Requirements: PC-011, PC-020–PC-021, PC-024–PC-027,
PC-029–PC-031, PC-034–PC-036. Supersedes PC-010 and PC-033 as the default
ongoing workflow.

## User direction

The owner proposes using the agent already working in the conversation to
distil intent, goals and design. Most conversations concern specific goals in
existing repositories. Their relevant OKF knowledge should live in that repository
and accompany every agent-generated commit, linked to the code in that commit.
Avoid a second model layer that ingests or summarises conversations afterwards.
Reducing repeated context processing is the motivation; no measured token savings
are claimed.

For work without a repository, provide explicit interactions:

- New project: record an early idea in personal-context.
- Store as new project: distil an already-running conversation into a new project
  when it has not become work in another repository.
- Create repo: scaffold a project's first or additional repository and transfer
  the relevant intent and design into it.

These interaction names describe desired capabilities, not installed slash
commands. The owner has not authorized creating a particular new repository,
committing, pushing, enabling hooks or migrating existing personal output in this
turn. The earlier archive-summary plan is superseded as the default; its capability
research remains valid. The nested raw-import candidate remains unapplied.

## Recommended implementation conventions

Keep implementation and its OKF change/intent record in the same Git commit.
Use relative file links and symbol references, with a commit-message reference
back to the OKF note. Git identifies the snapshot; never insert a commit's own
eventual hash into a file that contributes to that hash. A small change still
records its purpose and links an existing decision where appropriate, without
inventing a new architectural decision for every commit.

Personal-context remains the central Project hub and repository directory. A
project can span several repositories; the active repository owns its specific
design and implementation facts. Assign shared decisions one authoritative home.
The first repository receives the relevant early design; an additional repository
receives its scoped portion and links to shared context. Keep project-wide intent,
coordination and personal facts centrally when appropriate. Do not move the whole
project or duplicate every design note each time a repository is added.

Transfer is staged and verified: prepare selected destination notes, check links
and sensitivity, then update central references. Preserve source content and
report incomplete cross-repository steps. A public destination receives reviewed
project knowledge, not automatically all ordinary material from private storage.
This does not grant permission to rewrite history or discard raw archives.

A deterministic commit helper can validate the exact staged code and OKF notes.
Skills and repository instructions guide the active agent; they cannot guarantee
that every arbitrary commit by every client uses this path. Stronger enforcement
requires the supported helper/hooks or CI and an explicit coverage demonstration.
No separate model inference is needed for these structural checks.

Save a short working-state checkpoint before the current context is lost or when
work pauses. It supports the existing cross-machine goal without requiring an
archive event or a transcript export. Record missing context and unsaved work
honestly; never manufacture intent absent from the current context.

## Status

Design direction recorded; command names, record schema and enforcement are
proposed. Existing OKF memory routing already supports repository-local `.okf`
knowledge, but the coordinated project commands, staged commit gate and context
transfer workflow are not implemented. See [agent-owned context](../agent-context.md).
