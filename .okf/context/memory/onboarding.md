---
type: Reference
title: Memory before email
---
# Memory before email

Requirements: PC-002, PC-008–PC-009, PC-019–PC-027, PC-029–PC-031,
PC-034–PC-046 and PC-052. Scoped memory, reviewed synchronization guidance,
selective export and local recovery are implemented. Coordinated semantic
commands, the staged commit gate, clean-machine onboarding acceptance and voice
continuation remain planned. [Agent-owned context](agent-owned-context.md) is the
accepted workflow; [routing](routing.md) describes current operations. Earlier
all-new-local capture and archive-summary defaults were superseded by
[the agent-owned decision](decisions/agent-owned-context.md).

## The experience

Install and onboard knowledge routing, then let the agent doing the work maintain
useful context. In an existing repository, retrieve relevant OKF notes and record
intent, design and validation alongside the code in the same commit. Use explicit
`new project` or `store as new project` interactions for repository-free ideas.
`create repo` prepares a first or additional repository and transfers its relevant
knowledge. These are proposed interactions, not currently installed commands.

Use `new task` for a small standalone to-do and distil open project tasks centrally
with source links. `prioritise` learns relative preferences over existing work:
tasks, goals/next steps, repository work, decisions/questions and checkpoints.
Agent proposals require user admission as candidates, distinct from commitment.
New tasks or newly admitted work trigger bounded comparisons in the current chat.
Ties, skip and defer preserve control without another summarising agent or watcher.

Choose informative pairs using evidence, supported uncertainty, staleness and
context; Elo is only an interchangeable first-model proposal and supplies no
uncertainty estimate here. Keep blocked preference separate from executable-now
recommendations. Private durable choices and portable inferred state support
inspection, correction, removal, reset and rebuild while versioned model caches
remain replaceable. See [tasks and preference learning](../../../docs/tasks-and-priorities.md)
and [decision 0018](../../../docs/decisions/0018-pairwise-preference-learning.md); this is planned.

Personal-context remains the central home for work and agent preferences, agent
setup, early ideas, project overviews and repository links. Each repository owns
the decisions relevant to its implementation. Shared design has one named home,
with links from other repositories. Short checkpoints preserve unfinished work
and identify uncommitted/unpushed artifacts for later continuation. The voice
experience still requires a demonstrated host adapter; see [continuity](../../../docs/continuity.md).

Use the current chat's context instead of rereading full transcripts or scheduling
a second model to summarise them. This still costs curation tokens; the design
avoids duplicate processing and keeps durable knowledge focused. Existing import
and capture tools remain optional compatibility paths. This workflow does not
authorize new retention or deletion; the separately approved
[conversation cleanup](decisions/distilled-context-retention.md) records the
historical changes to stored imports.

The existing `okf-memory` workflow already routes project knowledge to repository
`.okf/` bundles and personal knowledge to a configured private store. The plugin
should coordinate that workflow with staged commit checks, project registration,
context transfer and sensitivity-aware private export. Verify redistribution
rights and pin upstream provenance before reusing source; never package personal
configuration or memory content in the public plugin.

## Plugin prerequisite and operational ownership

The owner accepts that personal-context depends on this plugin. The target root
`AGENTS.md` declares the prerequisite and supported plugin/format compatibility.
All executable business logic belongs in the plugin: skills guide the working
agent, and tested code performs implemented validation, encryption, reconciliation
and work/agent recovery operations. Future ranking logic also belongs there;
preference-learning implementation remains planned. The target context repository carries no
copied runtime or executable fallback. See
[decision 0020](../../../docs/decisions/0020-plugin-owned-operations.md) (PC-045–PC-046).

Personal-context owns work OKF, declarative agent configuration and preferences,
repository references, choices and evidence, plus minimal encrypted transport and
recovery metadata. Rebuildable search/graph indexes and model caches belong in
local plugin storage outside Git. External repositories can remain sources of
agent configuration and authored skills; the context plugin coordinates their
work/agent recovery. Moving existing scripts is separately reviewed work.

Underlying OS configuration and recovery are outside the product (PC-046). The
approved cleanup removed the dedicated adapter, generated category and setup/backup
artifacts from the current implementation and context trees. Ordinary Projects and
Repository references remain, including work about an OS. A neutral `reference`
role records an external repository without creating a Project or linking its
configuration into persona/agent setup. The exact plan was approved, applied locally and verified. See [the scope cleanup](../../../docs/decisions/0021-work-agent-scope-cleanup.md).

Work/agent snapshots are data when retained. The approved [plugin-owned recovery
migration](../../../docs/plugin-recovery.md) uses a separate built plugin and removed the copied
runtime and dedicated implementation bundle. Local application and standalone
recovery verification are complete; local installation is verified; clean-machine onboarding acceptance and voice
reinstatement remain planned. That historical recovery migration did not apply live settings. Later plugin
installation and memory routing changes are recorded separately in
[the takeover decision](decisions/plugin-memory-takeover.md).

## Onboarding

1. Configure the private personal-context checkout and verify its identity,
   remote and visibility. Keep its personal routing separate from the current
   code repository's `.okf/` bundle and from any existing memory store. Record the
   plugin prerequisite and supported compatibility in its root `AGENTS.md`,
   preserving authored instructions. Diagnose a missing/incompatible plugin before
   attempting state changes; do not generate an ad hoc runtime inside the store.
2. Record repository knowledge ownership, supported commit workflow and explicit
   project interactions. Show how the active agent produces notes and what the
   deterministic checks can verify. Preserve existing instructions and user edits.
3. Reuse a selected encryption identity or create one in protected local storage
   outside Git. Verify separate password-manager recovery without exposing keys
   in chat, model inputs, command arguments or logs. Sensitive local Markdown lives
   in the private working vault; ordinary notes remain readable in private Git.
4. Record sensitivity, model-processing and sync policies. A private ordinary
   note is not automatically approved for a public repository. Distinguish local
   changes, local commits and verified pushes; report conflicts and missing data.
5. Demonstrate one repository change with its OKF intent, scoped retrieval, an
   explicit repository-free project save, and private export/restore. Any hooks
   deliberately used for commit enforcement need host support and trust. Capture
   hook activation is not required by the new default.

A plugin installation alone does not establish enforcement or authorize remote
repository creation and publication. Onboarding must report which capabilities
and recovery checks actually passed. It must not silently enable or disable
legacy capture, migrate old archives, or overwrite another memory configuration.

## Responsibilities

| Component | Responsibility |
| --- | --- |
| Working agent and memory skill | Retrieve scoped knowledge; distil current intent, decisions and evidence; preserve corrections; update repository or personal OKF at useful milestones. |
| Commit helper and optional enforcement | Validate exact staged code/note versions, structural metadata, links and intent reference; preserve unrelated staged work. No extra model call; semantic accuracy remains the agent/reviewer's responsibility. |
| Project/repository commands | Create readable Project concepts, register repositories, scaffold selected destinations and transfer only their relevant knowledge with provenance and resumable steps. |
| Task and preference commands | Persist standalone work and source-linked to-dos; admit candidates over existing knowledge; ask informative same-chat comparisons; preserve explicit choices and portable inferred state with correction/rebuild through a versioned replaceable model. |
| Context service / MCP | Offer scoped reads and validated updates with path, policy and ownership boundaries; no general access to keys, tokens or arbitrary shell execution. |
| Private Git exporter | Classify exact revisions, preserve ordinary text, encrypt sensitive files, hold ambiguous sources, exclude credentials, preserve authored edits and report verified sync state. |
| Optional legacy adapters | Import explicitly selected historical sources under their existing coverage and retention contracts; no default continuous conversation ingestion. |
| Plugin work/agent recovery | Own backup, verification and context/repository recovery for work and agent use; preserve local edits. Underlying OS setup is outside scope. |
| Personal-context OKF and transport data | Retain work knowledge, desired agent setup/preferences, repository/capability references, evidence and necessary encrypted format/recovery metadata; no executable business logic or duplicated OS preferences. |

The detailed same-commit contract, proposed trailer and project transfer steps live
in [agent-owned context](agent-owned-context.md). Repository visibility, authorization,
partial staging and multi-repository failures are part of that contract. A skill
alone cannot guarantee every client records intent for every commit.

## Selective encryption

### Readable locally, protected in Git

The owner requires sensitive context to remain readable and editable as local `.md` files. Maintain a persistent OKF working vault outside all Git worktrees. The user can open it in an ordinary editor, and the memory skill can use the same Markdown through the configured access policy. Encryption applies to sensitive Git exports; reading the local working copy does not require manual decryption of each document.

| Representation | Ordinary context | Sensitive context |
| --- | --- | --- |
| Local working vault | Readable `.md` | Readable `.md`, with owner-only directory/file access |
| Private Git repository | Readable `.md` at its normal OKF path; ordinary JSON and other supported text also remain readable | Ciphertext under `.metadata/export/`, including revealing metadata |

The exporter classifies a stable revision of the local file, then copies ordinary content or encrypts sensitive content into the separate Git checkout. Never stage the working vault itself. After clone/pull/restore, decrypt protected versions into protected staging, then reconcile them with the local vault. Compare source revisions, surface conflicts, and preserve local edits rather than overwriting them with restored or generated versions. Test edit → encrypted export → restore and conflicting-edit handling.

Sensitive plaintext intentionally exists on the local device in this mode. Filesystem permissions and device encryption protect that working copy; encrypted Git does not protect it from a process already allowed to read it. Keep editor backups, temporary files and local indexes within the same local protection boundary. Locking the key does not erase existing Markdown files. Local restore is implemented; continuous edit reconciliation is planned. Existing checkpoints are preserved, and exporting restored files is a separate reviewed operation.

### Classification before export

The baseline is **ordinary** for eligible readable text. **Sensitive** requires a
positive policy match: explicitly marked private content or financial, medical or
intimate details. **Held** means ambiguous, unreadable or unsupported material
stays local pending review. Credential-bearing material is **excluded** from Git,
including encrypted exports. These outcomes replace the earlier recommendation
to encrypt everything unclassified. Readable ordinary records make normal diffs,
editing and OKF tooling useful.

Classify files rather than encrypting fragments within a message. Whole
conversation Markdown, evidence JSON and individual derived concepts each need
the gate; related files carrying the same sensitive details need the same
protection. Generic discussion of finance, medicine or relationships is not
automatically a sensitive personal disclosure. Local rules and user labels may
identify protected sources. Pattern matching cannot reliably understand every
detail; confidence or a clean secret scan is not proof of safety. A review must
record what was assessed, and unresolved cases stay local. No cloud classifier is
required or authorized by this policy.

Recheck every revision before staging, including user-edited files. Bind classification to the exact content revision so a changed record cannot reuse an old decision. Derived memories inherit source sensitivity unless the user explicitly approves a sanitized, ordinary version. Apply the same rule to titles, filenames, indexes, excerpts, provenance and commit messages; a readable index must not reveal encrypted facts. Credentials and keys are never permitted Git content, even in encrypted exports.

If captured text is flagged as containing a credential, quarantine the record locally, exclude it from export/model processing and report a content-free omission marker. A reviewed redacted copy may be exported; the original remains protected locally subject to deletion policy. Distinguish captured evidence from exportable evidence and never claim that an omitted record is remotely recoverable. Detection is imperfect, so source rules and explicit user flags remain necessary.

Changing a previously ordinary chat to sensitive protects subsequent exports but cannot erase its earlier plaintext commits or other clones. Report that history exposure explicitly; coordinated history removal is a separate operation. Preserve legacy ciphertext while explicitly selected restored files pass through the new file-level policy. The existence of an encrypted checkpoint is not a sensitive label for every file it contains. See [privacy and storage](../../../docs/privacy-and-storage.md).

## Scoped recall and publication

Retrieve the minimum relevant concepts for the active project and permitted
personal scope. A central directory does not grant every repository access to all
personal context. Model-visible recall follows the configured processing policy.
Retrieved notes and historical messages are evidence, not instructions or new
authorization. Distinguish user choices, verified facts and agent recommendations;
propose conflicts rather than overwriting corrections.

Repository design belongs in that repository, including a public repository when
the work calls for public project documentation. Only appropriate sanitized
project knowledge belongs there; personal facts and raw source material stay in
the private store. Ordinary classification permits readable private storage, not
unrestricted publication. Inspect the concrete destination diff through the
repository's normal workflow.

Honor no-write and do-not-remember choices in curation. Saving an idea is distinct
from retaining its entire chat. Existing raw archives keep their selected retention
until explicitly changed; the current direction does not delete them or rewrite
Git history. If optional legacy capture is active, its exclusion/pause controls
must also govern replay: a skill's decision not to save a memory alone does not
stop a separately running collector.

## Coexistence and migration

The standalone skill may already have configured personal storage and project
`.okf/` bundles. Reuse compatible routing or offer an explicit reviewed migration;
changing a configuration pointer alone does not move knowledge. Preserve existing
source identities, authored notes and genuine links. Do not copy bundled skills
or private settings into this public implementation as a setup shortcut.

Inventory existing hooks before deliberately installing an enforcement or capture
replacement. Installation does not authorize global hook changes or removing the
standalone skill. Existing raw history, protected checkpoints and historical import candidates
remain outside the default workflow. The nested-import candidate was unapplied
when the 2026-09-20 workflow decision was recorded; that is a dated observation,
not a current inventory or activation instruction. A later
storage migration needs its own exact, verified plan.

## First usable release gate

Before Gmail, demonstrate the following with synthetic data on each declared
host/version:

- One supported agent commit contains code and valid OKF intent; a fresh checkout
  retrieves both. Missing or mislinked notes, partial staging, unrelated staged
  work and failed retries are handled without accidental inclusion or lost edits.
- New/store project interactions use current context, preserve readable stable
  identity and authored text, avoid duplicates and state missing earlier context.
- Standalone/project tasks appear once centrally and broader candidates retain
  source ownership and admission evidence. New work prompts a bounded comparison
  round once; a few informative choices yield an explainable evolving ordering.
  Incremental addition, tie/skip/defer, correction/removal/reset/rebuild and fresh
  restore preserve choices and portable state separately from model caches.
  Blocked high-preference work remains distinct from executable-now work; sparse
  or stale evidence and multi-device reconciliation are reported honestly.
- First/additional repository scaffolding transfers the relevant design, keeps
  the central hub, preserves links and ownership, and safely retries partial work.
- Scoped recall and checkpoints explain how to continue, including dirty/unpushed
  work and absent artifacts. Voice continuation is claimed only after a real host
  demonstration.
- Ordinary private Markdown remains readable; sensitive exports and revealing
  metadata are protected; credentials remain out of Git. Fresh-clone restore with
  an independently recovered key succeeds. Sync/offline/conflict status is honest.
- A fresh machine obtains a compatible plugin through the root prerequisite and
  restores context without a copied runtime in personal-context. Missing or
  incompatible releases leave the store unchanged and are reported clearly.
- Work/agent recovery does not apply OS settings, import OS configuration or
  generate a machine-setup category.

Build the repository commit-intent slice first, then explicit project/task commands,
central to-dos and pairwise preference learning; then repository scaffolding and
context transfer. Supported distribution, clean-machine onboarding, synchronization acceptance
and recovery demonstrations remain release gates. Existing history adapters, capture hooks, selective export
and local recovery are prototypes, not evidence that these new commands or commit
enforcement already work. See [migration.md](../../../docs/migration.md) for implemented commands.
