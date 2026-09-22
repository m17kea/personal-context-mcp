---
type: Decision
title: The working agent maintains context with its implementation
description: Curate repository knowledge in the same agent commit as code, with explicit project creation and context transfer from personal-context.
status: draft
tags: [architecture, memory, projects, continuity]
generated:
  by: codex/okf-memory-v1
  at: 2026-09-21T10:45:24Z
sources:
  - id: agent-owned-decision
    resource: docs/decisions/0016-agent-owned-context.md
    title: Owner direction and proposed implementation boundaries
  - id: agent-owned-design
    resource: docs/agent-context.md
    title: Context routing, project interactions and staged commit design
  - id: project-folders
    resource: docs/decisions/0024-project-folders.md
    title: Approved readable Project folders and context ownership
  - id: distilled-context
    resource: docs/decisions/0025-distilled-context.md
    title: Approved six-section authority and empty-conversation retirement
  - id: owned-decisions
    resource: docs/decisions/0026-owned-decisions.md
    title: Approved owner-based Decision placement
---
# Context maintained by the working agent

The owner subsequently agreed with this direction and added standalone tasks,
central project to-dos and same-chat prioritisation, subsequently refined into
pairwise preference learning with interchangeable models. See
[tasks and priorities](tasks-and-priorities.md) for PC-037–PC-044. This extends the
project workflow without making every small task a project or creating a new chat.

The owner's current direction is for the agent already doing the work to distil
intent, goals, constraints, decisions and verified findings from its current
context. This supersedes automatic conversation ingestion and archive-triggered
summarisation as the default workflow (PC-010, PC-033). Repository knowledge
belongs in the affected checkout's `.okf/` and accompanies every agent-generated
commit, linked to that commit's code (PC-034). A small change still records its
purpose; it need not invent a new architectural decision. No measured token
savings or universal agent coverage are claimed.[^agent-owned-decision]

For work without a repository, the requested interactions are: `new project`
records an early idea in personal-context; `store as new project` distils the
current unsaved conversation into a project; `create repo` prepares its first or
additional repository and transfers relevant intent and design (PC-035–PC-036).
These are desired capabilities, not installed commands or an instruction to
create a repository merely while discussing the design.[^agent-owned-decision]

Personal-context remains the Project hub, repository directory and home for
work-related preferences, relevant private background and agent setup. Each repository
owns its implementation-specific knowledge; shared design has one explicit
authoritative home. Transfer selected context, validate its destination, then
update central links while preserving identity, authored content and provenance.
An additional repository receives only its relevant portion. Public destinations
need reviewed project knowledge; readability in private Git is not publication
approval. Preserve existing archives and history.[^agent-owned-design]

The owner subsequently approved one readable folder per Project (PC-049):
`projects/<slug>/project.md`, `index.md` and `context/index.md`. The Project retains
its identity and may have no repositories. Project-wide or repository-free
knowledge belongs in its central context notes and stays there when repositories
are added; repository-specific code intent/design stays with the affected code.
Tasks retain their central section. PC-051 below places Decisions with their
owning scope; PC-050 supersedes the earlier conversation-section routing. Optional
explicit ownership bindings must not invent Projects for legacy
context groups or source evidence. The folder migration and plugin skill update
are applied and verified locally. All 684 tests passed without skips, including
standalone exact restore/export and organisation idempotence; identities,
catalog values and sensitivity were preserved. Recovery copies remain outside
Git. No commit, push or plugin installation was performed.[^project-folders]

The owner subsequently approved retiring the empty root conversation section
(PC-050). That profile had six authoritative sections: persona, agents, projects,
repositories, tasks and decisions. Working-agent outcomes go to repository OKF,
known Project context, tasks, decisions or stated persona/agent preferences.
Historical source IDs and genuine links remain in the owning notes; no new
Conversation concept or transcript bucket is required. The migration and skill
update are applied and verified locally. All 703 tests passed without skips,
including legacy-write guards; the repository export and editable vault were
validated as six-section stores at that migration. Existing concepts, repository rows and protected records
were preserved, with recovery backups outside Git. No commit, push or plugin
installation was performed. Populated or
unknown authored conversation content requires separate reconciliation; the
retirement command only handles an exactly reviewed empty index.[^distilled-context]

The owner then approved PC-051: five central roots (persona, agents, projects,
repositories and tasks), with typed Decisions owned by their scope. Repository
intent/rationale stays in repository OKF; enduring Project choices live in its
`context/`; small Task rationale stays inline unless a separate Decision bound to
the actual Task by `pc_task_id` is useful. Personal and agent policies stay in
their respective sections. Keep one authority linked elsewhere without a
cross-project catchall or invented Projects. The migration and skill update are
applied and verified locally. All 732 tests passed without skips; the
five-section repository export and editable vault validate with identities,
provenance, catalog values and protection preserved. Recovery backups remain
outside Git. No commit, push or plugin installation was performed.[^owned-decisions]

The proposed commit helper validates the exact staged code and OKF changes,
preserving unrelated staged work. Relative code links, symbols and an optional
commit trailer bind the intent note to its implementation. Never put the commit's
own future hash inside its tracked files. These conventions and enforcement are
proposed; skills alone are best-effort and cross-repository commits are not
atomic. Report incomplete steps rather than assuming synchronization.[^agent-owned-design]

Maintain concise working-state checkpoints with the goal, accepted design,
current state, unresolved choices, next actions, repository/branch references,
last observed commit and unsaved-work limitations. They support continuing in a
fresh task without requiring transcript storage or an archive event. This does
not restore native conversation state. Existing `.okf` routing is available;
the coordinated project interactions, commit gate and context transfer workflow
remain unimplemented. The nested import candidate remains unapplied.[^agent-owned-decision]

[^agent-owned-decision]: [Decision 0016](../../docs/decisions/0016-agent-owned-context.md), 2026-09-20.
[^agent-owned-design]: [Agent-owned context design](../../docs/agent-context.md), 2026-09-20.
[^project-folders]: [Project folders and context ownership](../../docs/decisions/0024-project-folders.md), 2026-09-21.
[^distilled-context]: [Six-section distilled context](../../docs/decisions/0025-distilled-context.md), 2026-09-21.
[^owned-decisions]: [Owner-based Decisions](../../docs/decisions/0026-owned-decisions.md), 2026-09-21.
