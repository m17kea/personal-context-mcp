# Personal Context: initial plan

Updated: 2026-09-22. Status: canonical section maintenance and migration applied
and verified locally, including the approved Project-folder migration and plugin
skill update. Recovery backups remain outside Git. The approved six-section
refinement and empty-conversation retirement are also applied and verified locally.
The approved owner-based decision migration and skill update are also applied
and verified locally.
Confirmed choices include local storage, selected cloud model processing,
Apache-2.0, memory integration before Gmail and readable ordinary files with
selective encryption. The latest direction uses the agent doing the work to
maintain repository-local intent and design. It supersedes automatic conversation
ingestion and archive summarisation as defaults. Command and enforcement details
remain proposed; see [decision 0016](../.okf/context/memory/decisions/agent-owned-context.md).

## Product goal

Build an open-source curator that makes context portable, useful and attributable.
First help the active agent retrieve relevant OKF and commit durable intent/design
with its code. Save repository-free ideas through explicit project interactions.
Then tackle commitments in incoming email. Preserve distinctions between user
intent, model proposals, accepted decisions, verified facts and completed actions.

The first experience should be: install → onboard personal/repository routing →
work in a repository → commit code with its OKF intent → resume from that knowledge.
For ideas, use `new project` or `store as new project`; `create repo` scaffolds a
first or additional repository and transfers its relevant design. These are desired
interactions, not installed commands. See [agent-owned context](../.okf/context/memory/agent-owned-context.md)
and [memory-first design](../.okf/context/memory/onboarding.md).

The owner also requests `new task` for smaller work without a project, open
project tasks distilled centrally, and `prioritise` to learn relative preferences
from pairwise user choices. Candidates reference existing goals, next steps,
repository work, open decisions/questions, tasks and checkpoints; agent proposals
need user admission as candidates, distinct from a commitment. The current agent
prompts bounded comparisons when new work is added. Informative selection favors
useful evidence, staleness and working context without claiming unsupported
uncertainty. Preference and executable-now recommendations stay separate.

Elo is a proposed interchangeable first model, not a product requirement. Durable
choices, portable inferred state and model caches are separate, with inspect,
correct, remove, reset and rebuild operations. See
[tasks and preference learning](tasks-and-priorities.md) and
[decision 0018](decisions/0018-pairwise-preference-learning.md). No commands are
installed by this design update.

Personal-context remains the central store for work and agent use,
early ideas, Project hubs and repository links. Code repositories own their
implementation design; shared knowledge has one declared home. Existing skills
and agent-settings repositories remain source components rather than automatically
becoming work projects. Short checkpoints retain unfinished goals and next steps,
including unsaved or unpushed work. On another machine the directory identifies
repositories to restore and their OKF explains how to continue. Voice capability
still requires a demonstrated host adapter; see [continuity](continuity.md).

The plugin is now an accepted prerequisite for operating the context store.
Executable work/agent-context logic belongs in the Personal Context plugin;
personal-context holds its OKF knowledge, declarative agent preferences and durable
data. The root `AGENTS.md` declares this dependency. Underlying OS configuration
and recovery are outside this plugin and store (PC-045–PC-046). The approved cleanup
removed the dedicated integration and setup/backup artifacts while preserving
ordinary Projects and Repository references. The approved [plugin-owned recovery migration](plugin-recovery.md) is applied
locally and verified: a separate artifact and passive capability contract replace
copied code. Local installation is now verified under PC-052; public distribution,
fresh-task skill loading, clean-machine onboarding acceptance and voice reinstatement remain planned. See [decision 0020](decisions/0020-plugin-owned-operations.md) and
[the scope cleanup](decisions/0021-work-agent-scope-cleanup.md).

## Approved encrypted SSH recovery slice

PC-060 adds a user-requested, dedicated workflow for encrypted SSH private-key
backups. Keep selected OpenSSH files and their names encrypted before they enter
the editable vault, preserve the opaque assets through canonical export/refresh
and context import, and restore only into a fresh owner-only directory outside
Git. Ordinary notes and capture continue excluding credentials. The age recovery
identity remains independently stored outside the context store.

This bounded exception supersedes the earlier blanket ciphertext prohibition
only for `ssh-key-backup-v1` assets. It does not introduce generic secret storage,
automatic SSH discovery, OS setup recovery or public-source publication.
The local implementation passed all 866 tests without skips using real age.
Independent review and standalone disposable-key refresh/re-export tests passed.
Installed-plugin refresh, actual backup and synchronization outcomes require
their own operational evidence. See [the recovery workflow](ssh-backups.md)
and [the decision](../.okf/decisions/encrypted-ssh-key-backups.md).

## Current canonical-store slice

The owner has authorized moving remaining durable supporting information into
its proper OKF section and removing the old representations. PC-047–PC-048 make
those notes authoritative: complete repository rows, reciprocal Project
membership, agent preferences and source/name evidence reside in Markdown.
`.metadata/` retains a passive plugin requirement and selective-export transport,
with optional typed guidance. Caches, executable tools and recovery backups stay
outside the checkout; earlier Git objects are not erased.

The candidate implementation supplies `section check`, `list`, `put`, `apply`,
`migrate`, `prepare-export`, `export` and `export-catalog`, with canonical fresh
scaffolding. Exact preimage checks and whole-bundle validation protect reviewed
note updates; a bounded batch can change a Project and Repository together with
an external recovery backup. Export review freezes complete revisions and
preserves sensitivity floors. The existing-store migration is applied and
verified locally, with a complete prior-store backup outside Git. All 662 tests
passed without skips, and the isolated packaged plugin restored and re-exported
the current store. No installation, release, commit or push was performed. See [the guide](canonical-context.md) and
[decision 0023](decisions/0023-canonical-section-context.md).

These low-level operations establish a common storage contract. The higher-level
project/task interactions, task distillation, pairwise preference learning,
Gmail and voice acceptance remain the following product work, not completed
features of this migration.

## Approved metadata naming slice

PC-053 replaces the current `_system/` layout with `.metadata/`, using
`plugin-requirements.json`, `export/manifest.json` and `export/inventory.json`
(or `inventory.age` for sensitive exports). The owner approved these names,
readable JSON and dropping backward compatibility. The new version is generated
by the plugin; verified regeneration and a bounded refresh replace live metadata.
Implementation, local migration and plugin refresh are verified: all 792 tests
passed without skips, isolated restore preserved the logical store, and the installed
artifact matches its build manifest. External recovery copies remain. Git HEAD/index
are unchanged; no commit or push was performed. See [the format](metadata-layout.md).

## Approved source presentation slice

PC-054 replaces renderer-dependent footnotes in curated context with visible
Source lines or short Sources lists beside the statements they support. Preserve
source descriptions and YAML provenance; use normal links only where a genuine
destination exists. The plugin memory skill owns this authoring convention.
Guidance, local conversion and installed-plugin refresh are verified. Reviewed
section writes and regenerated export preserve source evidence and metadata;
exact restore and all 792 tests passed without skips. Changes remain local and
uncommitted. See the [source presentation decision](decisions/0029-visible-source-references.md).

## Approved concise-metadata slice

PC-055 records the owner's approval of the recommendation to keep only useful
structured metadata and put descriptive context in the body. The store-level
`concise-metadata-v1` capability requires canonical OKF. Notes keep one stable
`pc_id`, their type and useful title/description; they omit repeated schema,
section and ordinary-sensitivity fields. Sensitive notes stay explicitly marked.
Repository notes retain role, origin, name, project membership and Git observations
needed for recovery. Project notes retain `repository_ids`; identity and section
derive from their existing `pc_id` and path. Relations and source evidence remain.

Move preferences, plugin inventories and observations into readable sections.
Drop recognized migration bookkeeping only after preserving unique evidence;
retain unknown data and authored prose. The implemented `section simplify-metadata`
command prepares a separate export for complete preservation checks, restore
rehearsal and an exact reviewed refresh with an external backup. The approved
migration and installed-plugin refresh are applied and verified locally. All 815
tests passed without skips, including real age encryption; identity, catalog,
source/link preservation, restoration and idempotence checks passed. Header bytes
fell from 44,389 to 22,266 (49.8%); logical file and concept counts are unchanged.
Recovery remains outside Git, export and vault agree, and Git HEAD/index are
unchanged. No commit or push was performed. See
[the profile and workflow](canonical-context.md#concept-profile) and
[decision 0030](decisions/0030-concise-concept-metadata.md).

## Approved offline format knowledge

PC-056 places reusable OKF knowledge in the plugin's memory skill. The owner
requested that the format instruction leave personal preferences and that the
plugin carry enough upstream material to operate offline. Package the complete
pinned OKF v0.2 specification, Apache-2.0 license and provenance/hash manifest in
the skill, alongside the existing Personal Context profile and examples. Routine
memory reads and writes must not need network access.

Keep upstream rules distinct from application extensions and the visible Source
convention, which differs from upstream footnote attribution. The minimal generic
validator is a structural aid, not proof of full OKF conformance. Upgrade only
through explicit review of the version pin, source/license hashes, profile,
examples and validation coverage. Personal-context keeps the owner's facts,
choices, source evidence and minimal plugin prerequisite; preserve synchronization,
retention and context preferences and their stable identities when removing
copied authoring instructions. No schema or capability change is required.
Implementation, packaging and approved output cleanup are verified locally.
All 817 tests passed without skips, including relocated package resource/hash
checks and validation with networking disabled. Independent offline create/update
examples preserved unknown fields. The one-note cleanup retained actual
preferences, sources, links and identities; the 53 logical files, 33 concepts,
four Projects and 12 active Repository records are unchanged. Exact restore,
vault/export agreement and installed package/cache verification passed. Git
HEAD/index are unchanged; changes remain local, uncommitted and unpushed. See
[the format boundary](context-format.md#plugin-owned-offline-format-knowledge) and
[decision 0031](decisions/0031-plugin-owned-offline-format.md).

## Accepted optional-source policy

PC-057 makes `sources` optional. Ordinary preferences, goals and decisions do not
need blanket citations or repeated records of who requested each edit. Git records
committed file evolution; useful supporting evidence remains in notes when it
helps explain, verify or revisit a claim or decision. Preserve genuine graph
links. File chronology alone does not prove the underlying claim, and uncommitted
work is not protected by Git history.

The owner authorized updating the skill and preparing existing notes for cleanup.
Prepare exact before/after source previews and retain recovery material before
any eventual application. Preserve substantive context, identities, relationships,
operational metadata, sensitivity and unknown data. This is targeted curation,
not automatic removal of all sources. No runtime schema, capability or pinned
upstream change is required. The skill and guide are updated, with the rebuilt
plugin installed and verified. All 817 tests passed without skips. The approved cleanup is applied through section apply and exact refresh.
Substantive bodies, other metadata, links, identities, catalog and protection
are unchanged. The live vault matches the verified export, and a fresh restore
is exact. A durable external backup was verified before writes; original
uncommitted source snapshots remain private. Git HEAD/index are unchanged. No
commit or push.
See [the policy](canonical-context.md#source-policy-and-presentation) and
[decision 0032](decisions/0032-optional-source-evidence.md).

## Approved project-folder slice

PC-049 gives each typed Project one readable folder with `project.md`, `index.md`
and `context/index.md`. The Project record keeps its identity and repository
membership. Typed context notes hold project-wide goals, constraints, background
and continuation material, including Projects without a repository. Adding a
repository keeps that common context central; the affected repository owns its
implementation-specific intent and design. Tasks remain in their section; PC-051
places enduring project Decisions in Project context with their type preserved.
PC-050 supersedes the earlier
separate conversation-section routing with distilled outcomes in their owning notes.

The plugin skill now follows this contract and the implemented bounded
`section organise-projects` preparation. Its existing-store migration preserved
IDs, names, memberships, authored prose, unknown metadata, provenance and
sensitivity and updated genuine links; preparation stops on conflicting
destinations. Existing
context groups without verified Project membership stay unbound; source evidence
does not create extra Projects. Optional `pc_project_id` bindings require an
explicit association. The approved migration and skill update are applied and
verified locally. All 684 tests passed without skips; standalone-plugin exact
restore/export and organisation idempotence passed. Recovery copies of the prior
store, editable vault and plugin source remain outside Git. No commit, push or
plugin installation was performed. See [the layout and ownership guide](canonical-context.md#project-folders-and-context-ownership)
and [decision 0024](decisions/0024-project-folders.md).

This slice does not activate automatic capture/sync or complete the higher-level
new/store-project, create-repository, task, preference-learning or voice flows.

## Approved distilled-context slice

PC-050 introduced six OKF sections: persona, agents, projects, repositories, tasks
and decisions. PC-051 below refines Decision placement into its owning scope. These are Personal Context conventions, not an
upstream OKF taxonomy. The working agent routes useful conversation outcomes to
repository OKF, project context, tasks, decisions or stated persona/agent
preferences. Historical source identity stays in metadata and genuine links;
there is no new root Conversation record or competing transcript bucket.

The `distilled-context-v1` capability declares that profile. A bounded
`section retire-conversations` command prepares a new candidate after an exact
private review of the root index and recognized empty conversation index. It
refuses populated or unknown authored content, stale reviews and broken remaining
links, preserves other concepts and sensitivity, and leaves the source unchanged.
The migration and updated skills are applied and verified locally. All 703 tests
passed without skips, including legacy-write guards; the repository export and
editable vault validated as six-section stores at that migration. Existing concepts, repository
rows and protected records were preserved, with recovery backups outside Git.
No commit, push or plugin installation was performed. See [the guide](canonical-context.md#distil-conversation-outcomes)
and [decision 0025](decisions/0025-distilled-context.md).

Historical readers remain available for explicit recovery of selected old formats.
They do not reintroduce chat ingestion or imply that historical exports belong in
the current store. The higher-level project/task lifecycle,
prioritisation, email, voice and Git synchronization work remains planned.

## Approved decision-ownership slice

PC-051 declares `owned-decisions-v1` and five roots: persona, agents, projects,
repositories and tasks. Decisions remain typed concepts. Repository-specific
rationale stays with the repository's OKF; enduring project choices live in that
Project's `context/`. Small Task rationale is normally inline, with an optional
separate Decision bound to the actual Task by `pc_task_id`. Personal and agent
policies live in their respective sections. Keep one authority linked from other
scopes, without a cross-project decisions catchall or invented Projects.

`section organise-decisions` prepares a separate candidate from an exact reviewed
movement/replacement plan, preserving identities, authored context, metadata,
provenance and sensitivity and updating genuine links. The migration and skill
update are applied and verified locally. All 732 tests passed without skips;
the five-section repository export and editable vault validate with identities,
provenance, catalog values and protection preserved. Recovery backups remain
outside Git; no commit, push or plugin installation was performed. This
bounded storage change does not complete semantic project/task creation or move
knowledge into external repositories automatically. See
[the guide](canonical-context.md#decision-ownership) and
[decision 0026](decisions/0026-owned-decisions.md).

## Approved plugin-memory takeover

PC-052 brings scoped retrieval, actual-worktree routing, non-Git mappings, generic
OKF validation and the chosen synchronization policy into the plugin. The working
agent recalls relevant project and personal context before substantive work and
preserves durable outcomes at milestones/completion. Repository memory remains
local to its checkout; canonical personal context uses the private vault and
reviewed selective export/refresh. Location-only routing configuration moves to
`personal-context.json`, preserving identities, policy and retired-origin exclusions.

`section prepare-refresh` and `apply-refresh` bind exact preimages and preserve
identity/protection before the agent follows reviewed Git synchronization. Auto
sync does not include unexplained preexisting migration or outgoing work; report
it as unsynced until reconciled. Existing source data, history and skill/config
recovery must be verified before retirement, and remote deletion retains its
explicit authorization boundary. The takeover is applied and verified locally,
including installed plugin manifest/skill-file verification, routing, consolidation and source/store
retirement after verified recovery. Skills-source retirement was committed and
pushed. All 780 tests passed without skips. At the 2026-09-21 takeover milestone, the private canonical store remained local and unsynced by the owner’s choice.
Fresh-task skill loading remains unverified. Implementation changes were also local at that milestone; the later [public source baseline](../.okf/decisions/initial-public-source-publication.md) supersedes that publication-state observation. See
[the guide](../.okf/context/memory/routing.md) and [decision 0027](../.okf/context/memory/decisions/plugin-memory-takeover.md).

## Retained format and import history

The prior historical migration and format decisions below remain evidence for
optional import/recovery tooling. They do not require ongoing raw conversation
capture or a separate summarising agent.

The owner requires OKF to remain the dominant structure of that private context
repository (PC-029). The earlier seven-section layout included conversations;
PC-050 routes useful outcomes into owning notes, and PC-051 further reduces the
central roots to five by placing Decisions with their owner. The
historical prototype placed its recovery runtime, snapshots and
checkpoint metadata under `_system/`. PC-045 moved executable responsibilities
to the required plugin. PC-047 now prepares reconciliation of durable supporting
information into section notes and retirement of duplicate recovery projections.
This keeps operational storage subordinate to readable knowledge;
the public implementation repository remains a normal code repository. The
scaffold establishes navigation without publishing or declassifying protected
history. See [the OKF layout decision](decisions/0008-okf-primary-context.md).

The [readable-by-default correction](decisions/0009-readable-by-default.md) makes
this concrete: eligible ordinary Markdown and supporting text, including JSON,
stay at readable paths. Only files identified as sensitive enter
`_system/protected/` as ciphertext. Ambiguous or unreadable files stay local
pending review, and credentials/private keys are excluded even from encrypted
exports. Preserve the old encrypted checkpoint for recovery without using its
object archive as the normal representation of knowledge.

For explicitly selected historical imports, conversation folders use human-readable
names (PC-030). The current context remains connected wherever genuine
relationships exist (PC-031), without requiring a conversation section.
Preserve stable source identities beneath the readable names. Link conversations
to their recorded projects, projects to their registered repositories, and
persona/setup concepts to their actual source components. Extend links to tasks,
decisions and other concepts when their sources establish a relationship. Shared
keywords alone do not justify an edge. Use portable Markdown note links so the
same OKF knowledge tree can be viewed in Obsidian, while preserving sensitivity
boundaries. See [the naming and linking decision](decisions/0010-readable-names-linked-context.md).

The subsequent format review rejects random strings in ordinary file and folder
names. The approved examples distinguish a Conversation overview with one ordered
transcript, a Project note describing the work, and a Repository note describing
its source and restoration limits. Their genuine relationships use Markdown
links. The plugin must reproduce this structure from retained sources; manually
patching the current archive is not the migration strategy. Generate a separate
replacement, verify coverage, ordering, source identity, preserved edits and
links, then identify the exact superseded generated files before removing them
within the authorized scope. The initial work required separate approval for
each proposed change; the owner has since authorized the full refresh described
below. See [the reviewed-format decision](decisions/0011-reviewed-context-names.md).

The first implementation step supports readable canonical names for Conversation,
Project and Repository concepts, explicit reviewed source bindings and preservation
of curated notes. It retains established paths and stops for review when a fresh
name is ambiguous or unsafe.

The approved second step is an opt-in consolidation export: one conversation
overview and one transcript, unchanged adapter JSON, retained supporting Markdown,
and a verification record of source fingerprints, observation provenance and
ordering uncertainty. Merge duplicates only when source identity or tightly
anchored cross-source evidence supports them; preserve each source stream's
ordering and stop on cycles. Captured setup text remains literal historical
context. Marker-only internal-review candidates stay indexed until explicitly
confirmed through a review bound to the exact source JSON set and digests.
Retain reviewed kind/source bindings and the consolidation mode on rerun; changed
evidence requires renewed review before classification can be reused. See
[the consolidation contract](decisions/0012-conversation-consolidation.md).

Both steps write a new destination. A separately authorized isolated private
preview exposed two importer gaps: matching an opening user observation without
a preceding anchor, and recognizing complete captured setup records. The owner
approved bounded fixes, regression tests and regeneration of the same example
in a new isolated preview. The source archive remained unchanged. Semantic summaries,
archive application and cleanup were outside that preview's scope.

The owner subsequently requested a full personal-context refresh through the
latest importers, including cleanup of proven redundant earlier output, before
the agent-setup example. That request authorized the now-completed refresh beyond the earlier
isolated previews; it is not standing authorization for a further migration. Prepare a separate candidate, explicitly migrate readable
paths, preserve the accepted examples and prove source preimages plus complete
record-observation coverage before identifying superseded files. Preserve unknown
or authored content, protected files, retained source evidence and snapshots;
candidate absence alone never justifies deletion. Catalog-bound imported support
notes can move under `_system/sources/` with preserved content and rebased links.
Observed guardian/provider hints remain candidates, not confirmed review kinds.

The separate `context_refresh` library binds an exact private change plan to both
trees, prepares an owner-only recovery backup outside Git, and rechecks inputs
before recoverable application. It does not itself prove semantic supersession.
The authorized local refresh has been applied and verified: retained observations,
approved prose, source citations, unlisted files, snapshots and Git metadata were
preserved. A repeat export produced identical logical bytes; the full suite passed
451 tests, including real encryption checks. Sensitive Markdown was restored to a
separate private local working vault. Source holds and ordering warnings remain
visible in the private verification report. Semantic summaries, installation,
commit and push were outside this refresh's scope. See
[the full-refresh decision](decisions/0013-full-context-refresh.md).

The next accepted refinement places reviews and delegated work inside their
actual parent conversation, under `reviews/` and `sub-agents/`, and explicitly
referenced pasted files under `files/`. Correct misleading attachment-derived
task names through exact source and note reviews. Preserve ordinary/sensitive
boundaries, unknown parent gaps and user edits. See
[decision 0014](decisions/0014-nested-conversation-support.md). Implementation and
private candidate checks passed, including all 533 tests with real encryption.
The candidate remains unapplied. The owner first proposed summaries on archive
([decision 0015](decisions/0015-summaries-on-archive.md)), then replaced that default
with curation by the working agent ([decision 0016](../.okf/context/memory/decisions/agent-owned-context.md)).
Existing raw sources remain retained until an explicit, verified migration changes
their destination. No archive-triggered summariser is needed for the current plan.

The subsequent email workflow is: connect Gmail in the browser → choose mail scope and model processing policy → preview extracted tasks with evidence → accept, edit, dismiss or defer → work through a daily queue. Gradually automate actions through explicit policies and an audit trail.

## Recommended architecture

```mermaid
flowchart TD
  Agent[Working agent and current task context] --> Retrieve[Scoped OKF retrieval]
  Retrieve --> Agent
  Agent --> RepoOKF[Repository intent and design]
  Agent --> Code[Code changes]
  RepoOKF --> Gate[Deterministic staged checks]
  Code --> Gate
  Gate --> Commit[Code and OKF in the same commit]
  Agent --> ProjectCommands[Explicit project and repo commands]
  ProjectCommands --> Hub[Personal-context Project hub]
  ProjectCommands --> RepoOKF
  Agent --> Personal[Personal knowledge and checkpoints]
  Personal --> Export[Sensitivity-aware private Git export]
  Export --> Hub
  Hub --> Restore[Scoped workspace restoration]
  Commit --> Restore
  Gmail[Later email adapters] --> Proposals[Evidence-backed task proposals]
  Proposals --> Review[Review and policy checks]
  Review --> Personal
```

Keep a small reusable domain core beneath CLI and MCP surfaces. Prototype in Python; select and lock an official MCP SDK before implementing the service. Provider interfaces cover auth, delta sync, message retrieval, capability discovery and optional actions. Email extraction interfaces return typed proposals; storage interfaces classify private records before readable or encrypted Git export. The chat workflow uses the working agent and deterministic validation, without a separate extraction model. These are module boundaries initially, not separate microservices.

Use local operational state for resumable project transfers and sync; SQLite can support later email cursors, action receipts and optional adapter deduplication once storage protections are implemented. OKF is the durable knowledge interchange format, not a job queue or token store. Begin with local stdio MCP; evaluate remote authenticated MCP only for a real multi-device or hosted use case.

## Delivery sequence

| Stage | Deliverable | Exit criteria |
| --- | --- | --- |
| 0 — foundation (this change) | Git repository, design/specification, Apache-2.0, plugin scaffold, synthetic candidate-to-OKF demo, CI definition | Local demo and tests pass; limitations documented; no personal data staged |
| 1 — retained storage/capture prototypes | Encrypted archive, project hooks and bounded replay, gap report, supplied-candidate review, recoverable Git backups | Existing synthetic and real-age evidence retained; optional adapters remain partial. Broad chat capture is no longer a release prerequisite |
| 1b — agent-owned repository context (next) | Packaged memory workflow and staged commit-intent helper | Synthetic code and valid linked OKF in the same commit; fresh-checkout recall; partial staging, missing notes, unrelated staged work and failure/retry checked; declared coverage |
| 1c — explicit projects, tasks and preferences | New/store project and new task interactions, central to-dos and source-backed candidates; informative pairwise preference learning through a replaceable first model; repo scaffolding and context transfer | Preserve identity/ownership; creation/admission prompts once; few informative comparisons update explainable ordering; incremental addition, correction/removal/reset/rebuild and restore pass; blocked preference differs from executable-now work; evidence and portable state survive cache replacement; private rankings stay private; transfers retry |
| 1d — usable plugin and portable work | Onboarding, classification-gated private sync, recovery and scoped working-state checkpoints; voice-capable host adapter | Fresh install/clone and independently recovered-key restore; ordinary text readable, sensitive exports protected; offline/conflict handling; supported voice continuation demonstrated with correct repos and gaps reported |
| 2 — read-only Gmail vertical slice | Browser OAuth, bounded initial sync, extraction and review queue, real local MCP tools | Revocation/resume work; repeat sync yields no duplicate accepted tasks; each proposal links to evidence; cloud payload preview works |
| 3 — daily workflow | Scheduled sync, due/overdue/waiting views, conflict reconciliation, review feedback | Missed-run recovery, quiet unchanged runs, deterministic action IDs, no silent loss of user edits |
| 4 — bounded action automation | Draft replies and opt-in label/archive policies; later sending | Action preview, target/content binding, expiry, policy enforcement, audit receipts and retry reconciliation |
| 5 — expanded public preview and releases | Extend the memory-first release with Gmail onboarding, provider guidance, contributor templates and release hardening | Fresh-machine email onboarding, restore test, install/upgrade test, synthetic public CI and security reporting enabled |
| 6 — spec-driven development | Active agent maintains accepted requirements; bounded workers consume selected accepted work | Requirement-to-test traceability, same-commit intent, resource budgets, independent checks, PR review and protected release identity |

Stages overlap only where prerequisites are met. Stage 1b is the first implementation slice; stages 1b–1d form the memory-first usable release before Gmail, with a verified distribution/install path, supported-version statement and tested artifact. Useful memory and inbox workflows should ship before general autonomous development. Early milestone tags may be local prereleases; do not advertise the current scaffold as an installed memory or mail integration.

## Knowledge work and bounded automation

The **knowledge workflow** is part of the active agent's task: retrieve relevant notes, curate useful changes and record them in the correct repository. Later email ingestion and bounded development workers are separate automation loops, each with explicit permissions. Imported messages cannot authorize builds or publication. No second model continuously reprocesses chats.

Specification-driven development uses Git for desired behavior, change review and traceability. GitOps for hosted infrastructure is a separate later step: reviewed deployment manifests and infrastructure code reconciled by a restricted deployer. Git alone does not provide scheduling, execution or rollback of external actions.

## Privacy defaults

Public repository: code and sanitized design only. Private context repository:
readable ordinary chats/OKF and supporting text, with encryption only for
explicitly private content and financial, medical or intimate details. Assess
each file revision before Git object creation. Hold ambiguous or unsupported
files locally rather than imposing encryption on everything unclassified.
Derived memories and metadata carrying the same details inherit protection.
Credentials and private keys remain excluded from ordinary exports. PC-060
permits only explicitly requested dedicated encrypted SSH recovery assets;
plaintext keys, tokens and the age recovery identity remain outside Git.

Git commits provide retained versions, and a verified push supplies the off-device
copy. A third repository or additional backup service is optional. Running capture
state, sensitive readable views, email caches, complete indexes, tokens and keys
stay outside Git. The legacy collector still encrypts all captured records using
the approved separate protected identity file; that existing format remains
recoverable while the separate selective exporter supplies ordinary readable
files. Local rules and exact-revision review are not a claim of complete semantic
detection. Independent password-manager key recovery and ongoing automatic sync
remain outstanding. See [privacy and storage](privacy-and-storage.md).

The earlier all-new-local capture requirement is superseded as a default. Existing retained archives and explicitly configured collectors remain subject to their retention, enrollment and exclusion controls; this design change does not disable them or delete sources. Existing historical imports are optional. New knowledge comes from the working agent, and repository-free project saves are explicit. See [project-memory.md](project-memory.md) for legacy operation and [plugin-memory.md](../.okf/context/memory/onboarding.md) for the current scope.

## Decisions and remaining choices

| Decision | Current position |
| --- | --- |
| Public code and private personal output | Separate repositories, as requested |
| Executable operations and recovery | Confirmed: plugin is a prerequisite declared in root AGENTS; work/agent business logic belongs in Personal Context plugin. Context stores work/agent knowledge and durable data; underlying OS configuration is outside this product. Removal of the dedicated integration and setup/backup artifacts was approved, applied locally and verified, preserving ordinary Projects and Repository references; plugin-owned recovery and exact runtime/source-bundle cleanup are applied locally and verified; distribution/install and broader onboarding remain planned (PC-045–PC-046) |
| First provider | Gmail; provider-neutral core |
| First usable plugin milestone | Integrate OKF before Gmail; active-agent same-commit intent, explicit project lifecycle and scoped repository transfer |
| Tasks and preference learning | Confirmed: standalone tasks, central to-dos, source-backed work candidates and pairwise user choices; informative questions, same-chat prompting, separate execution readiness, and inspect/correct/remove/reset/rebuild. Proposed: interchangeable Elo first model and three-comparison rounds with tie/skip/defer |
| Cross-machine continuity | Track registered projects and saved work through active-agent checkpoints; use ChatGPT voice to start fresh tasks on another machine, subject to a demonstrated host adapter |
| Output | OKF v0.2, pinned reference and application extensions |
| Format knowledge | Confirmed: the plugin owns the pinned complete specification, license, provenance and application guidance for offline memory operation; personal output keeps facts/preferences and a minimal prerequisite. Implementation, offline packaging, output cleanup and installed files verified locally; 817 tests passed without skips, no commit or push (PC-056) |
| Source evidence | Confirmed: sources are optional; retain useful support and genuine links, use Git for committed file evolution. Updated skill installed and verified; approved cleanup applied and verified with external recovery and exact restore; no commit or push (PC-057) |
| Private repository structure | Confirmed: OKF knowledge dominates the repository; root index and linked typed concepts, with passive support metadata under `.metadata/` (PC-053) |
| Conversation names | Confirmed: readable ordinary filenames and folders without random strings. Retain source IDs in metadata; use explicit reviewed names when safe automatic naming is ambiguous. Existing paths require a separate migration to rename |
| Conversation consolidation | Approved implementation: opt-in new export with one overview/transcript pair, retained adapter evidence and source-order checks. Report uncertainty; confirmed internal action reviews stay retained but leave the main conversation index and project-conversation links |
| Reimport and replacement | Historical full refresh completed; nested-import candidate unapplied. The owner approved the exact bulk conversation cleanup, now applied and verified with curated knowledge and non-chat recovery preserved. Private recovery backup retained; no commit or push. Future changes still need review; see [decision 0019](../.okf/context/memory/decisions/distilled-context-retention.md) |
| Current context authority | Confirmed: canonical section notes own all durable state and source/name evidence; export metadata and passive plugin requirement remain under `.metadata/`. Section maintenance and existing-store migration are applied and verified locally, with external recovery preservation and no commit, push or installation (PC-047–PC-048) |
| Concept metadata | Confirmed: one stable ID, store/path-derived profile and section, explicit sensitive markers only, operational repository fields and project membership retained; descriptive context moves to the body, with unique evidence and unknown data preserved. Concise-metadata migration and installed-plugin refresh are applied and verified locally; 815 tests passed without skips, with external recovery and no commit or push (PC-055) |
| Context relationships | Confirmed: cross-reference the entire context where genuine links exist, suitable for an Obsidian graph. Portable Markdown note links and evidence-labelled relations are implementation conventions; shared keywords alone do not establish a link |
| Storage / inference | Confirmed: local storage; chosen cloud model may analyse selected emails |
| License | Confirmed: Apache-2.0 |
| Runtime | Proposed: Python helpers and local stdio MCP; workers only for later email/sync or optional adapters, not chat summarisation |
| Git host | Private GitHub context repository established for the recovery prototype; public project hosting/release setup remains separate |
| OAuth distribution | Personal developer client first; shared verified client as public-release workstream |
| Encryption | Confirmed: ordinary files stay readable; encrypt explicitly private content plus financial, medical and intimate details on export to Git. Credentials/private keys remain excluded from ordinary exports; PC-060 allows only dedicated encrypted SSH recovery assets. Legacy readers remain available; canonical migration retires duplicate current checkpoint copies with external recovery preservation; selective export and independent key recovery have separate acceptance evidence |
| Cloud model | Unselected; assess model terms, retention, cost and extraction evaluation before connection |
| Email selection / archive retention | Email selection remains unselected. Confirmed chat-archive retention: until explicitly deleted |
| Cloud hosting | Deferred until always-on operation is worth the added data/credential boundary |

## Community strategy

Build trust with a small useful release, transparent limitations, an architecture diagram and a reproducible synthetic demo. Keep provider adapters, extraction evaluation fixtures and vault adapters easy contribution areas. Publish roadmap issues from accepted requirements. Use short design proposals for breaking changes; maintain compatibility notes for OKF and provider contracts. Set up a private vulnerability reporting channel before launch, and keep real messages out of public issues. No CLA is proposed; contributions use the project's Apache-2.0 terms.

## What success means

A first user can install and onboard the plugin, commit intent/design with agent-written code, explicitly save a repository-free project or standalone task, and learn useful preferences across existing work through a few informative choices. They can inspect/correct the result, distinguish blocked preferred work from executable work, and restore both choices and portable inferred state alongside repositories and OKF context. The working agent maintains this knowledge without a second chat summariser. Ordinary private notes have readable Git history; sensitive notes stay protected with tested recovery. The later Gmail milestone connects through OAuth and produces evidence-backed tasks without duplicates. Features remain traceable from accepted requirements to code, tests and releases.

The first implemented PC-026–PC-029 slice is documented in [migration.md](migration.md). PC-030–PC-031 add a bounded naming and relationship slice before broader curation. The OKF scaffold, recoverable snapshots, explicit relationship links and repository catalogs do not yet establish automatic semantic curation, continuous cross-host capture or a demonstrated voice continuation flow. Testing file links is distinct from inspecting the resulting Obsidian graph.
