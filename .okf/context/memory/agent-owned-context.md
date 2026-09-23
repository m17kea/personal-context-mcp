---
type: Reference
title: Context maintained by the working agent
---
# Context maintained by the working agent

Requirements PC-034–PC-036 refine PC-011, PC-020–PC-021 and PC-024–PC-031.
The working-agent direction is accepted. Scoped memory routing and canonical
ownership are implemented; the staged commit helper and coordinated project/task
interactions described below remain planned. This supersedes automatic ingestion
and archive-triggered summarisation as the default workflow. Explicit legacy
capture and migration tools remain available.

See [the ownership decision](decisions/agent-owned-context.md) for rationale and
[routing](routing.md) for the implemented memory contract.

## Where knowledge belongs

| Knowledge | Authoritative home |
| --- | --- |
| Intent, constraints, design and validation for a code change | The affected repository's `.okf/` bundle, versioned with its implementation |
| Early project idea without a repository | A readable Project concept and related notes in personal-context |
| Small standalone task and its rationale | A Task concept in personal-context, usually with inline rationale; a separate Decision is optional and binds to the actual Task with `pc_task_id` |
| Open project work and personal preference | Source-owned task, goal, decision or checkpoint in its project/repository; central to-dos and preference candidates link to it, with private comparison evidence and inferred state |
| Project identity, overall goal, repository membership and continuation pointers | The Project hub in personal-context |
| Enduring project-wide choice spanning repositories | A typed Decision in `projects/<slug>/context/`, linked by the affected repositories |
| Personal work policy or agent-use policy | A typed note in `persona/` or `agents/`, respectively |
| Work-related preferences, relevant private background and agent preferences | The appropriate personal-context concepts, with existing sensitivity controls |

The private store's `owned-decisions-v1` profile has five roots: persona, agents,
projects, repositories and tasks. Decisions retain their type in their owning
scope; there is no central cross-project decisions catchall. Repository-local
`.okf/decisions/` already has a repository owner and remains a valid convention.
One authority supplies the rationale; other scopes link to it. Do not create a
Project merely to file a choice. See [the ownership guide](../../../docs/canonical-context.md#decision-ownership).

The active checkout/worktree determines the repository destination. A conversation
can work on more than one repository, so bind each change to its actual checkout
and staged files rather than assuming the conversation has a single permanent
repository. A repository may also serve several projects.

Central references retain repository identity and the relevant OKF note path.
Resolve those to actual checkouts on each machine rather than treating an old
absolute path as portable. Keep genuine links between goals, decisions and code;
the repository directory should lead to the authoritative notes.
Cross-repository links also need a demonstrated Obsidian view of the selected
bundles. Portable references alone do not establish visible graph edges; that
integration remains planned under PC-031, without duplicating authoritative prose.

The agent retrieves a small relevant set of notes at the start of work and updates
them from its current context at useful milestones. It distinguishes user intent,
accepted decisions, proposals and verified observations. It does not reread every
conversation or invoke another summarising agent. Summarisation still uses tokens;
the expected saving comes from avoiding duplicate ingestion and retaining only
useful changes to the knowledge.

## Every agent commit carries its intent

Before a supported agent-generated commit, the working agent prepares a small
OKF change/intent record and updates any affected enduring design concepts. The
record identifies the goal, why this change is needed, relevant constraints,
what changed, decisions or existing rationale, verification and remaining gaps.
Link to changed files and stable symbols; use line numbers only as optional hints.
Separate proposed work from completed behavior and report unrun checks.

One possible layout for another repository is:

```text
.okf/
  index.md
  goals/provider-sync.md
  decisions/retry-policy.md
  changes/add-provider-retries.md
```

Each concept has valid OKF frontmatter and a meaningful readable name. These are
application conventions, not additional upstream OKF types or required folders.
Reuse a relevant concept across follow-up commits, updating its change record to
describe the staged change. A small fix may reference an existing decision; it
still records its purpose, without an invented new architectural decision.

Stage only the intended code and corresponding OKF edits. A deterministic
helper checks the exact staged versions: metadata, intent-note reference, changed
file/symbol references where supported, link targets and disclosure rules. It
preserves unrelated staged work and does not add all working-tree changes.
Structural checks cannot prove that prose faithfully describes the change; the
working agent and normal review remain responsible for that judgment.

The code and notes are committed together through the repository's normal
workflow. When a proposal was created, retain it as a typed OKF Reference and
include it with that implementation commit, recording the actual completed
scope, validation and remaining work. Preserve the reviewed intent; record
substantive changes explicitly. See [the proposal-retention decision](decisions/retain-proposals-with-work.md)
(PC-059). This is working-agent guidance; deterministic enforcement remains planned. A proposed commit trailer is:

```text
OKF-Intent: .okf/changes/add-provider-retries.md
```

That commit contains the precise versions of both the code and the rationale.
The note does not embed its own future commit hash. Git history provides the
linkage without a second commit just to write the hash back. References to older,
already-existing commits are permitted. Hooks or CI may enforce use of the helper
when deliberately configured; a skill alone is best-effort, not universal commit
coverage. Cross-repository updates necessarily involve separate commits and must
report incomplete steps.

## Explicit project interactions

The following names describe proposed user/voice interactions. They are not
currently registered commands and do not imply creating a new chat.

| Interaction | Result |
| --- | --- |
| `new project <name>` | Create a Project concept in personal-context with the idea, goal, constraints, open questions and next step; associate the current conversation when available. No code repository is required. |
| `store as new project <name>` | Distil the relevant current conversation into that same project structure. Reconcile an existing matching project instead of duplicating it. Record gaps if early conversation context is unavailable. |
| `create repo <project> <repo>` | Prepare a repository scaffold, its `.okf` bundle and selected project context; record repository role and location in the Project hub. A first or additional repository is supported. |
| `new task <description>` | Save a standalone task in personal-context and start a bounded prioritisation prompt in this chat when eligible peers exist. This creates a to-do, not a new host chat. |
| `prioritise` | Compare admitted work candidates pairwise and update their inferred personal preferences; support ties, skip and defer. Elo is a proposed interchangeable first model. |

The working agent also distils open project tasks centrally, keeping source
identity, observed status and links while personal preference evidence/state stays
private. Candidates can also reference project goals, next steps, repository work,
open decisions/questions and unfinished checkpoints. User admission of an agent
proposal as a candidate does not accept a commitment or authorize implementation.
New tasks and admitted candidates trigger bounded same-chat comparison; retries
do not cause repeated prompts. Preference remains separate from execution readiness,
so blocked work can retain high preference. See [tasks and priorities](../../../docs/tasks-and-priorities.md)
for source ownership, informative selection, correction/rebuild and proposed
interaction defaults (PC-037–PC-044).

Repository creation needs a concrete destination and visibility. Reuse an
existing repository when that is the user's intent. Remote creation, initial
commit and push follow the action's actual authorization and the repository's
normal workflow; a design conversation alone does not perform them.

For the first repository, transfer the implementation-relevant early intent and
design, and retain a concise central project record with links to the authoritative
repo notes. Adding another repository transfers only its relevant responsibilities
and decisions. Shared interfaces have one named home. Keep personal information
and confidential context out of a public destination, even when they were readable
in private Git.

Prepare and validate the destination before changing source references. Preserve
authored text, provenance and stable project identity. Keep a forwarding concept
or relocation record for established OKF paths and update genuine links. Record
pending/completed migration steps so interruption can be retried without duplicate
projects, lost notes or assumed cross-repository atomicity. Do not erase earlier
history as a side effect.

## Continuing work

Maintain a small working-state note at useful checkpoints: goal, accepted design,
current state, unresolved choices, next actions, repositories/branches and the
last observed commit or checkpoint. Mark uncommitted or unpushed work and which
artifacts must be recovered separately. On another machine, personal-context
identifies the repositories to restore, and their `.okf` bundles explain how to
continue. This restores useful context rather than claiming native chat state.

Repository-free conversations are distilled by explicit project, task or memory
commands. They are not all automatically turned into projects. Personal preference
updates can still use the existing scoped memory workflow.

## First implementation slice

Implement and demonstrate one repository's pre-commit intent workflow first:
the same agent writes a synthetic change and its OKF note; the supported commit
path verifies the staged pair; a fresh checkout can recover the intent and exact
code together. Exercise partial staging, missing/mislinked notes, authored edits,
failure and retry. Then implement explicit project/task persistence, central
project-task publication and bounded pairwise preference learning, followed by
first/additional-repository scaffolding and verified context transfer.
Release packaging, private sync and workspace reconstruction remain separate gates.
