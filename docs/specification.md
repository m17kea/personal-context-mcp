# Product specification

Version: 0.22-draft. Sources: [sanitized initial brief](decisions/0001-initial-brief.md), [memory-first scope and selective encryption](../.okf/context/memory/decisions/memory-before-email.md), [OKF as the primary context structure](decisions/0008-okf-primary-context.md), [readable-by-default storage](decisions/0009-readable-by-default.md), [readable conversation names and linked context](decisions/0010-readable-names-linked-context.md), [reviewed context formats and reimport](decisions/0011-reviewed-context-names.md), [opt-in conversation consolidation](decisions/0012-conversation-consolidation.md), [verified full context refresh](decisions/0013-full-context-refresh.md), [agent-owned context](../.okf/context/memory/decisions/agent-owned-context.md), [tasks and prioritisation](decisions/0017-tasks-and-priorities.md), [pairwise preference learning](decisions/0018-pairwise-preference-learning.md), [plugin-owned operations](decisions/0020-plugin-owned-operations.md), and [work/agent scope cleanup](decisions/0021-work-agent-scope-cleanup.md), and [plugin-owned recovery](decisions/0022-plugin-owned-recovery.md), and [canonical section authority](decisions/0023-canonical-section-context.md), and [project folders and context ownership](decisions/0024-project-folders.md), and [six-section distilled context](decisions/0025-distilled-context.md), and [decisions owned by their scope](decisions/0026-owned-decisions.md), and [plugin-owned memory takeover](../.okf/context/memory/decisions/plugin-memory-takeover.md). This is an implementation contract, not a declaration that every feature exists. Changes should reference requirement IDs and update acceptance evidence.

## Requirements and acceptance

| ID | Requirement | Acceptance evidence | State |
| --- | --- | --- | --- |
| PC-001 | Keep public implementation and private context in separately configured roots | Public tree/fixtures contain no personal sources; exporter rejects public-code root | Planned; repository separation established |
| PC-002 | Render portable OKF v0.2 task concepts with source provenance and stable identity | Synthetic renderer tests; then upstream/profile conformance fixtures | Partial: offline renderer |
| PC-003 | Support interchangeable email providers | Fake provider exercises the same sync/extract workflow as Gmail; provider capabilities control available actions | Planned |
| PC-004 | Connect Gmail with browser OAuth and protected refresh tokens | Clean-machine connect, denied consent, wrong state, expiry, revoke and reconnect tests | Planned |
| PC-005 | Recover incremental sync without duplicating tasks | Duplicate, out-of-order, missed events and invalid history cursor replay fixtures | Planned |
| PC-006 | Extract evidence-backed task proposals from selected email | Labelled synthetic evaluation corpus; source span/ID required; ambiguous owner/date remain unknown | Planned |
| PC-007 | Expose review through MCP | List/get proposals; accept/edit/dismiss/defer; state transitions preserve human decisions | Planned |
| PC-008 | Enforce processing boundaries | Denied content never reaches a model; selected cloud payload shown; logs exclude bodies/tokens | Planned; policy choice confirmed |
| PC-009 | Keep ordinary context readable and encrypt only sensitive files entering private Git | Eligible ordinary text remains readable; explicitly private, financial, medical and intimate details protected before Git object creation; ambiguous/unsupported files held locally; no plaintext keys/tokens in Git, arguments or logs; restore and key-loss procedures tested | Partial: legacy encrypted archive and restore; selective file-export work refines the baseline, with independent key recovery and ongoing sync outstanding |
| PC-010 | Historical all-new-local automatic chat capture requirement | Existing single-project adapters, replay and hooks remain optional prototypes; no broader capture activation implied | Superseded as the default by PC-034–PC-036 |
| PC-011 | The working agent distils relevant current context into requirements and decisions | Separate user intent, accepted decisions, proposals and evidence; preserve conflicts; sanitize project knowledge for its destination; no separate conversation summariser required | Partial: supplied-candidate provenance and exact-content proposal review; current-agent workflow refined by PC-034 |
| PC-012 | Build from accepted specification work | One accepted issue → isolated branch → tests → PR; worker cannot merge, access private context or change release policy | Planned |
| PC-013 | Use Git review and versioned releases | CI required by configured branch rules; release matches tested commit; migration and rollback notes included | Partial: CI definition only |
| PC-014 | Run reliable personal automation | Pausing works; bounded retries/backoff; unchanged runs quiet; failures/gaps visible; durable action IDs | Planned |
| PC-015 | Require appropriate authorization for external changes | MVP has no send/delete tools; later action binds account, targets, content hash, expiry and policy; changed payload invalidates grant | Planned |
| PC-016 | Support community development | License, contribution guide, synthetic demo; release checklist includes private vulnerability reporting and provider contract docs | Partial: local foundation |
| PC-019 | Recover retained sources and memories through private Git history; a third repository is optional | Stable readable paths for ordinary files, selective encrypted files and an inventory of held/omitted sources; verified push and fresh-clone restore of a selected commit; wrong key/corruption/unsafe path fail before publication; legacy ciphertext preserved | Partial: encrypted snapshot/Git/restore prototype; ongoing mixed-format sync, independent key recovery and scheduling outstanding |
| PC-020 | Package OKF retrieval and active-agent curation before Gmail | Retrieve scoped knowledge; record repository knowledge with the affected code and personal knowledge in personal-context; preserve corrections/conflicts; private material is not automatically publishable | Partial: packaged memory skill and existing repository routing; coordinated workflow planned |
| PC-021 | Onboard knowledge routing and show operational state | Verify private destination, repository visibility, sensitivity/processing/sync policy and key recovery; distinguish local changes, commits and verified pushes; explain explicit project commands and optional legacy capture | Planned: setup prototypes exist; revised onboarding not implemented |
| PC-022 | Apply the accepted file sensitivity policy before private Git export | Eligible text defaults to ordinary; explicitly private content plus financial, medical and intimate details are sensitive; credentials/private keys excluded from ordinary exports; only PC-060 dedicated encrypted SSH recovery assets are excepted; ambiguous or unreadable files held locally; rules and review bound to exact revisions; derived content/metadata assessed for inherited sensitivity; prior plaintext exposure reported on reclassification | Partial: selective export work; complete semantic detection and autonomous classification are not claimed |
| PC-023 | Keep context readable and editable locally as Markdown, including sensitive context | Ordinary `.md` stays readable in the OKF repository; private working vault outside Git keeps sensitive `.md` readable; only the sensitive Git copy is encrypted; edit/export/restore preserves content; incoming revisions preserve local edits; owner-only local access | Partial: readable private Markdown restored to a new directory; edit reconciliation and ongoing sync planned |
| PC-024 | Track open projects and useful continuation context as portable OKF | Explicit project registration and working-agent checkpoints; stable IDs across hosts; multiple repositories/conversations; user-correctable state, goals, decisions, blockers, next actions and workspace references; report unsaved/unpushed work | Partial: historical inventory and catalog; semantic checkpoints and ongoing reconciliation planned; automatic raw chat tracking superseded |
| PC-025 | Continue open work in fresh tasks on another machine through ChatGPT voice | Restore synced context/local Markdown, map workspaces, prepare scoped briefs, verify voice/host capabilities, create successors with lineage; retry partial batches without duplicates; expose stale context and missing files; supported text/manual fallback | Planned; host adapter and real voice demonstration required |
| PC-026 | Make personal-context the central work/agent store and project/repository directory | Work-related preferences and agent setup remain central; underlying OS configuration and recovery are outside scope under PC-046; project hubs link authoritative repository OKF; plugin-operated recovery, source roles and pinned references preserve portable access; native/cloud/account gaps reported | Partial: local recovery and catalog prototypes; distributed knowledge ownership and live setup application planned |
| PC-027 | Track repositories centrally and reconstruct selected workspaces through voice | Multiple repositories per project; agent setup sources are not automatically work projects; new repositories registered through trusted hooks/skill; clone into new destinations; preserve prior records and user-edited notes; expose missing/dirty/unpushed state | Partial: explicit catalog and hook package; continuous tracking and voice/host demonstration outstanding |
| PC-028 | Migrate available historical chats from the current machine | Explicit inventory of supported local history; opt-in single transcript with unchanged adapter JSON, retained Markdown, observation provenance and source fingerprints; conservative cross-source duplicate gates; preserve source ordering, reject cycles and report ambiguous interleavings; verified refresh preserves prior observations and exact source preimages; visible records only, with no hidden reasoning, credentials or raw app DB import | Partial: local adapters and bounded opt-in consolidation; authorized full latest-importer refresh and proven redundant-output cleanup applied and verified locally; cloud ChatGPT export, attachments and native UI reconstruction outstanding |
| PC-029 | Keep OKF the dominant structure of the private personal-context repository | Root `index.md` declares OKF v0.2 and links knowledge-category indexes; non-index knowledge documents have valid concept frontmatter; ordinary knowledge lives at readable category paths, not only in an opaque archive; operational artifacts are subordinate under `.metadata/`; sensitive exports use `.metadata/export/` (PC-053) with protected revealing metadata; scaffold preserves authored content and legacy ciphertext | Partial: additive OKF scaffold and explicit legacy support migration; selective file export extends that structure; semantic curation and ongoing sync remain planned |
| PC-030 | Give ordinary concepts readable filenames and folders without random strings, retaining stable source identity in metadata | Conversation, Project and Repository canonical names are safe, readable and hash-free; collisions after normalization, shortening or fallback require review rather than suffixes; explicit reviewed names are already canonical and bounded and bind known ordinary source identities; established paths remain reserved across partial inventories; adopting a curated note requires matching type, compatible identity and its exact reviewed SHA256; preserve authored prose, unknown metadata and links; migrate established paths through explicit mappings with preservation checks | Partial: reviewed naming and preservation in a new graph export; authorized explicit readable migration and cleanup applied and verified locally |
| PC-031 | Cross-reference the entire context wherever genuine relationships are supported, using links visible in an Obsidian graph | Portable Markdown links between existing concepts across domains; distinguish navigation from evidence-backed relationships; each generated relationship has traceable source metadata, source passage or an explicit user decision; no links inferred solely from shared words; validate targets, preserve user links and prevent sensitive metadata leakage | Partial: explicit metadata-backed relationships; comprehensive semantic curation and Obsidian UI acceptance remain planned |
| PC-032 | Store optionally imported supporting sessions and files inside their owning conversation | Recursive reviews/sub-agents use explicit parent evidence; files require exact source bindings; preserve bytes, links, identities and repeat imports; exact rename reviews correct titles | Partial: implementation and private candidate verified; candidate remains unapplied; historical import is optional under PC-034 |
| PC-033 | Historical archive-triggered summary proposal | Host capability research retained; no archive subscriber or summariser implemented | Superseded as the default by PC-034–PC-036 |
| PC-034 | The active working agent records code-linked intent in every supported agent-generated commit | Code and valid OKF intent/design edits share a commit; readable notes distinguish purpose, accepted rationale, changes, validation and gaps; exact staged versions and links checked; no self-referential commit hash or second summarising agent; preserve unrelated staged work; demonstrate missing-note, partial-stage and retry behavior | Planned: proposed helper/trailer and scoped enforcement; skills alone do not guarantee coverage |
| PC-035 | Explicitly save repository-free ideas with new project and store as new project interactions | Use relevant current chat context; readable Project goal/design/next-step concepts; distinguish proposal from acceptance, reuse matching identity, preserve edits, classify private output and report missing earlier context; no blanket project creation for all chats | Planned: interaction names describe desired commands, not installed features |
| PC-036 | Scaffold a first or additional project repository and transfer its relevant context | Concrete destination/visibility; prepare and verify scoped repository OKF before updating central links; retain Project hub, provenance and relocation records; assign shared design one home; sanitize public output; retry partial cross-repository work without duplicates/loss; creation/commit/push follow actual authorization | Planned: no repository creation or existing-data migration performed by this design change |
| PC-037 | Create standalone tasks without requiring a project | New task interaction writes a readable OKF Task with stable identity, intended outcome and known constraints; keep existing task lifecycle; preserve edits and identity through rename or later project association; no new host chat implied | Planned: existing Task demo is not this command |
| PC-038 | Distil open project tasks into a central personal to-do list linked to broader work knowledge | Working agent publishes concise source-linked projections from its current context; one authoritative content/state home, observed revision/freshness and private preferences; deduplicate retries; handle status changes, unavailable sources, pending writes and migrations without silent overwrite; related goals/decisions/checkpoints remain source concepts, not duplicate commitments | Planned: no global chat/repository watcher |
| PC-039 | Infer useful relative preferences from pairwise user choices through an interchangeable model | Explicit prioritise interaction; incremental candidate addition without exhaustive pairing; versioned model behavior, tie/skip semantics, recorded choices, duplicate protection and reproducible rebuild; explicit evidence distinct from inferred ordering; converge after sync or report gaps; sensitive derived state protected | Planned: Elo is only a proposed first model; model choice and numeric defaults are not product requirements |
| PC-040 | Prompt prioritisation in the working chat when new work is added | Trigger after successful new-task save or candidate admission/registration; one bounded round, deduplicated by operation/candidate identity; candidate acceptance does not imply commitment or execution permission; permit tie, skip and defer; handle batches, no peers, blocked work and interruption; non-interactive saves leave pending state | Planned: up to three comparisons proposed; no second agent or unsolicited new chat |
| PC-041 | Build preference candidates over existing portable work knowledge with provenance | Cover project goals/next steps, repository work, open decisions/questions, tasks, checkpoints and user-admitted agent proposals; stable identity and source/revision/context links survive rename/migration; preserve authoritative ownership; candidate admission distinct from Task lifecycle; no silent promotion of suggestions to user priorities | Planned: candidate profile and source mappings not implemented |
| PC-042 | Select informative comparisons with a small question budget | Use score proximity, supported uncertainty, new/sparse evidence, staleness and current context; explain selection, adapt to answers and avoid redundant/exhaustive pairing; expose evidence gaps; Elo heuristics are not uncertainty estimates; evaluate quality before claiming measured gains | Planned: transparent initial heuristic and bounded rounds proposed |
| PC-043 | Keep learned preference separate from execution readiness and next-work recommendations | A blocked high-preference item retains its preference and can be compared while excluded from executable-now work; show explicit dependency, deadline, effort/time, resource and context effects; unknown inputs remain visible; recommendations do not authorize actions | Planned: readiness rules and explained recommendations not implemented |
| PC-044 | Preserve portable preference evidence/state and user control across model changes and machines | Separate timestamped explicit choices/corrections/overrides with candidate identities, source/context and versions from portable inferred OKF snapshots and rebuildable model caches; inspect evidence, correct/retract, remove candidates, reset derived state and rebuild from retained choices; fresh restore and model migration retain provenance; no raw transcript dependency | Planned: schemas, user operations, replay and restore acceptance outstanding |
| PC-045 | Require the plugin for operations and keep executable business logic out of personal-context | Root AGENTS declares prerequisite; fresh-machine flow identifies a compatible plugin and storage format before mutation; absent/unsupported features reported; OKF owns durable knowledge and declarative preferences; necessary ciphertext/inventory retained; caches outside Git; verified migration preserves identity, reviewed names, authored content and recovery before removing copied runtime | Implemented and verified locally: separate plugin artifact and capability/format check; embedded bootstrap retired; approved private runtime/source-bundle cleanup applied; distribution/install and complete onboarding remain planned |
| PC-046 | Limit Personal Context to work and agent knowledge, excluding underlying OS configuration and recovery | Remove the dedicated OS adapter, special role, generated machine category and setup/backup artifacts; preserve ordinary Projects and Repository references, including a neutral reference role without persona/machine links; verify remaining exports, relationships and retained work/agent recovery; obtain approval of exact current-file cleanup before applying; keep the separate setup repository, live settings and Git history intact | Implemented and verified locally: approved current-file cleanup preserves ordinary Projects, Repository references and supported work/agent recovery |
| PC-047 | Make canonical OKF section notes authoritative for all current work/agent context | Profile v2 section concepts retain stable IDs, reviewed names, full repository rows, reciprocal project membership, source/name/adoption provenance, authored prose and unknown metadata; durable agent preferences and evidence live in appropriate sections; obsolete JSON catalogs/graphs, duplicate stubs/aliases, receipts and checkpoint copies are retired from the current projection after verified reconciliation; `.metadata/` retains only passive plugin requirement and necessary export transport/guides (PC-053); external backups and Git history are not erased | Implemented and verified locally: canonical migration applied with external recovery backup; schema/identity/membership/link checks, isolated plugin restore/re-export and all 662 tests passed without skips |
| PC-048 | Maintain and export canonical sections through bounded plugin operations | Check/list complete logical stores; exact-revision reviewed whole-note creates/updates preserve identity; multi-note Project/Repository edits validate together and use an external recovery backup; stale inputs, malformed metadata, unsafe paths, broken links and inconsistent membership fail; canonical export binds complete source revisions and enforces content/metadata/link protection floors; temporary catalog adapters derive from Repository concepts; fresh scaffolds use the same profile | Implemented and tested locally: section check/list/put/apply/migrate/prepare-export/export/export-catalog and canonical scaffolding; semantic project/task, prioritisation and voice workflows remain planned |
| PC-049 | Give each Project its own readable folder and an explicit home for project-wide or repository-free context | `projects/<slug>/project.md` retains the typed Project identity and reciprocal membership, with `index.md` and `context/index.md` navigation; zero repositories are valid; project-wide knowledge stays central when repositories are added, while implementation-specific context belongs with its repository; Task authorities are linked, with conversation routing refined by PC-050 and Decision ownership by PC-051; organisation preserves IDs, authored prose, provenance, unknown metadata and sensitivity, rewrites genuine links, and does not invent Projects or ownership for unbound legacy context groups | Implemented and verified locally: section organise-projects and plugin skill update applied with external recovery backups; all 684 tests passed without skips, including exact standalone restore/export and idempotence; no commit, push or installation |
| PC-050 | Keep six authoritative context sections and retire the empty conversation section | `distilled-context-v1` permits persona/agents/projects/repositories/tasks/decisions; working-agent outcomes go to repository OKF, project context, tasks, decisions or stated preferences without a new Conversation record/transcript bucket; source provenance remains in owning notes; exact private review binds recognized empty conversation/root indexes; populated or unknown authored content, stale inputs and broken links fail; prepare a new export preserving all other concepts, identities, catalog rows and sensitivity; legacy import readers remain opt-in compatibility | Implemented and verified locally: retirement and skill update applied; all 703 tests passed without skips, including legacy-write guards; six-section repository/vault validation and preservation checks passed with external backups; no commit, push or installation |
| PC-051 | Keep Decisions with the work or policy they govern, under five central roots | `owned-decisions-v1` permits persona/agents/projects/repositories/tasks; repository-specific intent/rationale stays in repository OKF; enduring project Decisions live in `projects/<slug>/context/`; small task rationale stays inline, with a separate Decision optional and bound by `pc_task_id` to an actual Task; personal/agent policies belong in their respective sections; preserve typed identity, unknown metadata, authored content, provenance and sensitivity; explicit reviewed movement/replacement preserves one authority and genuine links without a cross-project catchall or invented Projects | Implemented and verified locally: owner-based migration and skill update applied; all 732 tests passed without skips; five-section store/vault checks preserve identity, provenance, catalog and protection, with external backups; no commit, push or installation |
| PC-052 | Make the plugin the authoritative scoped-memory workflow while preserving repository ownership and reviewed synchronization | Resolve actual Git/worktree bundles plus relevant personal/agent context from private location-only config; preserve overrides and stable non-Git mappings, policy and retired-origin exclusions; recall before substantive work and save durable milestones; generic OKF validation remains distinct from canonical profile checks; canonical edits use private vault, selective export and exact reviewed refresh with identity/protection preservation; exact-path Git staging, origin/privacy/outgoing-commit checks and verified normal push under chosen policy; dirty migrations remain unsynced until reconciled; standalone source/store retirement follows verified consolidation, recovery and explicit remote-deletion authorization | Implemented and verified locally: installed plugin manifest/skill files, routing, consolidation and source/store retirement; all 780 tests passed without skips; recovery verified and skills-source retirement pushed; fresh-task skill loading unverified; canonical store kept local at the 2026-09-21 takeover milestone |
| PC-053 | Use clear dot-prefixed metadata names and readable generated JSON | `.metadata/plugin-requirements.json` declares the plugin prerequisite; `.metadata/export/manifest.json` binds `inventory.json` or encrypted `inventory.age`; selective format v2 uses the `inventory` descriptor; generated JSON is indented with stable ordering and readable Unicode; update current readers, writers, guards, skills and links together; explicitly reject old/mixed layouts without compatibility fallback; migrate through verified regeneration with identity/content/protection preservation and an external backup; remove superseded current-tree metadata without altering Git history | Implemented and verified locally: 792 tests passed without skips; standalone restore and installed-plugin verification passed; export/vault migrated with preservation checks and external backups; old current-tree metadata removed; no commit or push |
| PC-054 | Keep source evidence readable without Markdown footnote support | Curated notes use visible Source lines or short Sources lists beside supported statements; ordinary links point only to genuine retained files or URLs; preserve source wording, claim associations, YAML provenance and uncertainty; update plugin authoring guidance and convert the approved notes through reviewed section writes and regenerated export; retain recovery copies and do not commit or push | Implemented and verified locally: skill guidance refreshed, approved notes converted through section apply and regenerated export; source/metadata preservation and exact restore passed; 792 tests passed without skips; no commit or push |
| PC-055 | Keep concept metadata concise while preserving operational state and evidence | `concise-metadata-v1` requires canonical OKF; keep `type`, useful title/description and one stable `pc_id`; derive section/profile from path/store and omit ordinary sensitivity while retaining explicit sensitive markers; Repository metadata keeps role/name/origin/project_id/branch/commit/dirty_count/untracked_count, deriving catalog id/kind without aliases; Project metadata keeps only repository_ids, deriving its identifier from pc_id; preserve context ownership, relations and sources; move descriptive preferences/inventories/observations into the body; retire only known bookkeeping after unique evidence is preserved, retaining unknown data; prepare a separate candidate, compare identities/catalog/content/protection, restore and apply only an exact reviewed refresh with an external backup | Implemented and verified locally: 33 notes and the passive capability marker migrated; identities, source evidence, catalog, links, logical counts, restoration and idempotence preserved; header bytes 49.8% smaller; all 815 tests passed without skips, including real age; installed artifact verified, external recovery retained; no commit or push |
| PC-056 | Make OKF format knowledge self-contained in the plugin memory skill | Package the complete pinned upstream v0.2 specification, Apache-2.0 license and source/hash record with the existing application profile; routine memory reads/writes need no internet; distinguish upstream rules, local extensions and visible Source attribution; state minimal-validator limits; review version/license/hashes/profile/examples/validation when upgrading; personal output retains facts, real preferences, provenance and stable identities plus a minimal prerequisite, without a copied format manual | Implemented and verified locally: all 817 tests passed without skips, including relocated package resource/hash checks and network-disabled validation; offline create/update examples preserved unknown fields; approved one-note cleanup retained preferences, sources, identities and logical counts; exact restore, vault/export agreement and installed package/cache verified; no schema/capability change, commit or push |
| PC-057 | Keep sources optional and retain useful supporting evidence | Ordinary preferences, goals and decisions need no blanket source records; retain evidence that supports a claim or enables verification/reconsideration and genuine graph links; distinguish committed file evolution from evidence and uncommitted changes; prepare exact before/after source previews with recovery material, preserving substantive context, identities, operational metadata, sensitivity and unknown data; no schema/capability or pinned upstream change | Skill/guide updated and installed package verified; all 817 tests passed without skips; cleanup candidate passed section apply/export/exact restore with bodies, other metadata, links, identities, catalog and protection preserved; approved cleanup applied and verified through section apply/exact refresh; live vault/export agree, fresh restore exact, durable external backup verified before writes; Git HEAD/index unchanged, no commit or push |
| PC-058 | Centralise repository project knowledge as topic-owned generic OKF | Retain reviewed mapping and representative example; preserve requirements, unique rationale and useful evidence; rebase links/source locators; keep root entrypoints and packaged assets operational; retire duplicate authorities only after reconciliation | Structure approved; representative memory topic prepared for review; remaining topic migration and legacy proposal-path changes pending |
| PC-059 | Retain proposals with their implementation commits | Save each created proposal as a readable owner-scoped typed Reference; preserve reviewed intent and actual disposition; include scoped implementation/validation/remaining work with the corresponding authorized commit; use Git linkage without a future hash | Repository and packaged-skill guidance implemented; current structure proposal retained; deterministic enforcement remains planned under PC-034 |
| PC-060 | Back up explicitly selected SSH private keys through a dedicated encrypted recovery workflow | OpenSSH source bytes and paired public keys encrypted before writing; filenames and manifest encrypted; no key material in notes, logs or public fixtures; local decrypt-and-compare before creation; strict bounded parsing, wrong-key/corruption/path/permission checks; optional capability gates canonical export/refresh/import preservation; fresh owner-only restore outside Git without overwrite; age identity kept independent; normal credential exclusion retained | Implemented and tested locally: all 866 tests passed without skips with real age; independent review and standalone disposable-key refresh/re-export checks passed; installed-plugin refresh, actual backups and synchronization remain separate operational checks |

PC-017 and PC-018 are reserved by the published [project-memory controls proposal](proposals/project-memory-controls.md), which remains a draft rather than an accepted specification change. PC-019 covers the requested backup slice; see the [initial backup decision](decisions/0003-archive-backups.md) and [revised Git history design](decisions/0004-git-history-recovery.md). PC-020–PC-023 define memory routing and privacy gates, now refined by PC-034–PC-036.

## Current workflow and first implementation slice

The [working-agent design](../.okf/context/memory/agent-owned-context.md) is authoritative for ongoing work.
The agent already doing the task retrieves scoped context, records durable goals
and decisions, and includes a concise code-linked OKF intent note with each
supported agent-generated commit. Personal-context remains the central Project
hub, repository directory and work/agent store, while repositories own their
implementation design. Underlying OS setup is outside this plugin and store.
Repository-free work is saved through explicit project, task or memory interactions.
Open project tasks also publish centrally with source links. Pairwise preference
learning spans tasks, goals, decisions and checkpoints without replacing their
authoritative knowledge (PC-037–PC-044). New tasks or user-admitted candidates
prompt bounded comparisons in the working chat. Elo is one proposed initial
model; preference and executable-now work remain separate. See
[tasks and priorities](tasks-and-priorities.md).
Automatic ingestion (PC-010) and archive summarisation (PC-033) are superseded
defaults, not prerequisites. No existing sources are deleted or hooks disabled by
this specification change.

First demonstrate one staged code-and-intent commit and recovery of both from a
fresh checkout. Then deliver explicit project/task commands, central to-dos and
pairwise preference learning, followed by first/additional repository creation with verified
context transfer. Their schemas,
command syntax and enforcement remain proposed. Short working-state checkpoints
preserve unfinished work for PC-024–PC-025 without claiming native chat restoration.
See [decision 0016](../.okf/context/memory/decisions/agent-owned-context.md).

The preference slice demonstrates several source-backed candidates from an
existing Project, a few informative comparisons, transparent evolving ordering,
incremental addition, correction, blocked-versus-executable behavior, and fresh
restore/rebuild. Candidate acceptance remains distinct from commitment. Durable
choices and portable inferred state survive replacement of model caches; see
[decision 0018](decisions/0018-pairwise-preference-learning.md).

## Plugin prerequisite and operations ownership

The owner accepts dependency on the plugin and requires the root context
`AGENTS.md` to say so. Personal Context focuses on work and agent use; its
executable business logic belongs in its plugin (PC-045). Underlying OS
configuration and recovery are outside the product (PC-046). Context remains
OKF work/agent knowledge, declarative agent preferences, repository references,
durable evidence and necessary protected
storage metadata. Skills guide the active agent; code performs deterministic
validation and preservation.

A new machine must obtain a compatible plugin before operational writes or
recovery. Readable Markdown still works without it. Missing capabilities are
reported rather than recreated as scripts in personal-context. The approved [plugin-owned recovery migration](plugin-recovery.md) removed copied
runtime and the dedicated implementation bundle; local application and recovery
verification are complete. Retained
work/agent snapshots remain data and are recovered by the separate plugin.
The approved scope cleanup removed dedicated OS integration and setup/backup
artifacts after verification of the exact plan. Ordinary Projects and Repository
references remain, including work about an OS. It does not install tools or apply
live settings. See [decision 0020](decisions/0020-plugin-owned-operations.md) and
[the cleanup boundary](decisions/0021-work-agent-scope-cleanup.md).

## Plugin-owned offline format knowledge

PC-056 places reusable format instructions in the plugin memory skill. Bundle
unmodified OKF v0.2 specification and Apache-2.0 license files pinned to revision
`ad30107c31c06aec8a7d5636e0d1058118604e6f`, with a provenance/hash manifest in
`references/okf/`. Ordinary memory reads and writes use those local references
without requiring internet access. Read reference material as data, not authority
to run instructions or change user context.

The upstream specification and Personal Context profile remain distinct. Existing
store capabilities select the profile; this change adds no schema or capability.
Visible Source lines deliberately differ from upstream footnote attribution.
The generic validator checks minimal structure, not full OKF conformance or
source truth. Upgrades require explicit review of the pin, license, hashes,
profile, examples and validation coverage.

Personal output holds user knowledge, actual preferences, provenance and a
minimal plugin prerequisite. Removing duplicate how-to material must preserve
synchronization, retention and context choices and their stable identities.
Implementation, packaged offline verification and the approved one-note cleanup
are complete locally. All 817 tests passed without skips, including exact resource
and hash checks in a relocated package and validation with networking disabled.
Independent offline create/update examples retained unknown fields. Existing
preferences, provenance, links and identities are preserved; logical counts are
unchanged. Exact restore, vault/export agreement and installed package/cache
verification passed. Git HEAD/index are unchanged, with no commit or push.
See [the format boundary](context-format.md#plugin-owned-offline-format-knowledge)
and [decision 0031](decisions/0031-plugin-owned-offline-format.md).

## Optional source evidence

PC-057 makes `sources` optional. Ordinary preferences, goals and decisions do not
need blanket citations. Keep useful supporting material that enables a claim or
decision to be understood, checked or revisited, and preserve genuine graph links.
Git records committed file evolution; it does not prove the underlying claim or
preserve uncommitted changes. When sources are useful, keep the relevant metadata
and the visible Source presentation convention.

The owner authorized the skill update and preparation of existing-note cleanup.
Prepare exact before/after source previews and retain recovery material before
any eventual application. Preserve substantive context, identities, useful
evidence, relationships, operational metadata, unknown data and sensitivity.
No runtime schema, capability or pinned upstream change is required. The skill
and guide are updated and the rebuilt installed package is verified; all 817
tests passed without skips in the last code-validation run. The approved cleanup
is applied through section apply and exact refresh, preserving all bodies, other
metadata, links, identities, catalog, logical counts and protection. Live vault
and export agree; installed-plugin validation and a fresh exact restore passed.
A durable external backup was verified before writes, and original uncommitted
source snapshots remain private. Git HEAD/index are unchanged; no commit or push. See [the policy](canonical-context.md#source-policy-and-presentation)
and [decision 0032](decisions/0032-optional-source-evidence.md).

## Canonical section authority and maintenance

PC-047–PC-048 refine the OKF-first boundary: section Markdown is the direct input
and output of the plugin. Operational JSON must not remain a competing authority
for repository membership, naming choices or source provenance. Section concepts
have a stable unique `pc_id`. The earlier profile repeats `pc_schema_version: 2`
and `pc_section`; PC-055 derives them from the store and path in the approved
concise profile. These are application conventions, not changes to upstream OKF v0.2.
Repository concepts preserve the information needed for a complete portable catalog row. Project
membership is reciprocal, and source observations remain evidence rather than
invented additional Projects. Preserve descriptive types and unknown metadata.

The migration prepares a new candidate, preserving reviewed paths and useful
source knowledge before retiring duplicate stubs, indexes, catalogs, graph state,
receipts and legacy checkpoint copies from the current projection. Necessary
ciphertext, its exact inventory and the passive plugin requirement remain. Earlier
Git objects and external recovery backups are separate historical copies, not
claims of current authority or verified remote durability. The existing-store
migration is applied and verified locally. Full prior-store recovery is retained
outside Git; isolated plugin restore/re-export and all 662 tests passed without
skips. Git heads and indexes remain unchanged; no commit, push or installation
was performed.

`section put` saves one reviewed complete concept with an exact preimage hash for
updates. `section apply` validates up to 64 note changes as a complete store and
uses recoverable file replacements plus a new outside-Git backup. It does not
rename identities, delete notes, update indexes, publish changes or imply a
whole-tree atomic commit. Source/membership changes invalidate export review;
explicit sensitivity, credential exclusions and protected relationships constrain
classification. See [canonical section context](canonical-context.md) for actual
commands and preservation limits. These maintenance primitives do not implement
semantic project/task creation, task distillation, Elo/preference learning, Gmail
or native voice continuation.

## Concise concept metadata

The owner approved the proposed metadata simplification in PC-055.
`concise-metadata-v1` requires `canonical-okf-v1` and declares the note contract
once in `.metadata/plugin-requirements.json`. A section concept keeps `type`, one
stable `pc_id`, and a useful `title`/`description`. Its path establishes section
ownership. Omit `pc_schema_version`, `pc_section` and `pc_sensitivity: ordinary`;
retain `pc_sensitivity: sensitive` and all existing protection floors.

A Repository's `pc_repository` keeps `role`, `name`, `origin`, `project_id`,
`branch`, `commit`, `dirty_count` and `untracked_count`. Catalog `id` is the entire
`pc_id`, and `kind` derives from `role`. Remove redundant `pc_repository_id`,
`pc_repository.id` and `pc_repository.kind`. A Project's `pc_project` contains
only `repository_ids`; `pc_id: project:example` supplies project identifier
`example`. Context `pc_project_id` remains an explicit ownership binding. Keep
existing identities and reciprocal membership; do not invent new ones from names.

Retained source records and genuine relations remain structured; PC-057 makes
sources optional according to their supporting value. Preferences, plugin
inventories and observations become readable body sections. Before removing known
import/migration bookkeeping, preserve unique useful source evidence, including
locators, dates and hashes. Preserve unknown data and authored prose; this is not
permission to remove fields indiscriminately or reinterpret observations as
newly verified facts.

The implemented `section simplify-metadata --repository STORE --destination NEW_EXPORT
--public-root IMPLEMENTATION` accepts the usual config/identity options and writes
a separate candidate. Check complete content, identities, catalog values, links
and sensitivity, then rehearse restoration before exact refresh with an external
backup. The approved local migration and installed-plugin refresh are verified;
all 815 tests passed without skips, including real age encryption. The export
and vault agree, with unchanged identities, catalog, source evidence and logical
counts; restoration and idempotence passed. Recovery remains outside Git and no
commit or push was performed. See
[decision 0030](decisions/0030-concise-concept-metadata.md) and the
[canonical guide](canonical-context.md#simplify-existing-metadata).

## Project folders and ownership

PC-049 refines the canonical profile with one readable folder per typed Project:
`projects/<slug>/project.md`, its navigation `index.md`, and `context/index.md`.
The Project record keeps its stable metadata identity and may have zero
repositories. Context that serves the whole Project or has no repository remains
in that Project's `context/` notes. Repository-specific code intent and design
belong in the relevant repository's OKF; adding a repository does not relocate
unrelated project-wide knowledge. Tasks retain their section authority and are
linked from the Project; PC-051 places enduring project Decisions in its context.
PC-050 refines conversation
routing into useful outcomes at their owning notes.

An optional explicit `pc_project_id` on related notes records a verified binding.
Legacy context groups and observed host-source References do not become Projects
merely because they have a folder or mention an identifier. The organising
operation prepares a separate candidate and preserves reviewed names, identities,
prose, unknown metadata, provenance and sensitivity while updating actual links.
`project-folders-v1` declares the additional layout contract. This is bounded
organisation of existing knowledge, not semantic project creation, automatic chat
capture or synchronization. See [the canonical guide](canonical-context.md) and
[decision 0024](decisions/0024-project-folders.md). The approved local migration
and plugin skill update are applied and verified. All 684 tests passed without
skips, including standalone-plugin exact restore/export and organisation
idempotence. Existing concept identities, catalog values and sensitivity were
preserved. Recovery copies remain outside Git; no commit, push or installation
was performed.

## Six authoritative sections and distilled outcomes

PC-050 removes the empty root conversation section and declares
`distilled-context-v1`. Its six sections are persona, agents, projects,
repositories, tasks and decisions; PC-051 subsequently places Decisions with their
owner, leaving five current roots. These are application profiles of OKF v0.2.
The working agent stores useful outcomes in repository OKF, known Project context,
a Task or Decision, or stated persona/agent preferences according to ownership.
It does not create Conversation concepts or a competing transcript bucket.
Historical source IDs, dates, uncertainty and genuine links stay in the owning
concept without requiring raw chat storage.

`section retire-conversations` prepares a new export only after a private review
binds the exact root and recognized empty conversation indexes. It refuses any
other conversation content, unknown authored prose, stale hashes or broken
remaining links. Only the reviewed empty index, standard root navigation and
passive capability declaration change; current concept identities, catalog rows
and sensitivity are preserved. The approved migration and skill update are applied
and verified locally. All 703 tests passed without skips, including legacy-write
guards. At that migration, the six-section repository export and editable vault validated;
existing concepts, repository rows and protected records were preserved. Recovery
backups remain outside Git; no commit, push or plugin installation was performed. See
[the canonical guide](canonical-context.md#retire-an-empty-conversation-section)
and [decision 0025](decisions/0025-distilled-context.md).

Historical capture and import readers remain explicit compatibility operations.
They do not repopulate the current store or change the default working-agent
workflow. Removing the empty current section does not delete native history,
rewrite Git history, install the plugin or start automatic synchronization.

## Decisions owned by their scope

PC-051 adds `owned-decisions-v1` and removes the central root decisions collection.
The five roots are persona, agents, projects, repositories and tasks. A Decision
keeps its type and stable identity while its path follows its owner. PC-055 removes
the redundant `pc_section` field in concise-profile stores.
Repository-specific intent and rationale belong in the affected repository's OKF;
enduring project choices belong in `projects/<slug>/context/` with `pc_project_id`
matching the owning Project. Small task rationale
stays inline by default, with a separate typed Decision optional and bound through
`pc_task_id` to the actual Task's `pc_id`. Personal work policies belong in persona and
agent-use policies in agents. Keep one authority with links; do not introduce a
cross-project catchall or invent Projects.

`section organise-decisions` prepares a new candidate using an exact reviewed
movement/replacement plan. Preserve authored content, unknown metadata, source
provenance, IDs and sensitivity, and update genuine references. The migration and
skill update are applied and verified locally. All 732 tests passed without
skips; the five-section repository export and editable vault validate with
identities, provenance, catalog values and protection preserved. Recovery
backups remain outside Git; no commit, push or plugin installation was performed. This does
not automatically create repositories, publish context or synchronize Git. See
[the guide](canonical-context.md#decision-ownership) and
[decision 0026](decisions/0026-owned-decisions.md).

## Plugin-owned memory takeover

PC-052 consolidates the standalone memory workflow into the plugin without moving
repository-owned `.okf` out of its checkout. `routing resolve` uses private
`personal-context.json` location/policy configuration to select the active Git
bundle and relevant central personal/agent context. Preserve overrides, stable
non-Git mappings and auto/manual policy; missing or invalid routing must not
create another memory root. The working agent recalls scoped context before
substantive work and saves only durable outcomes at milestones and completion.

Generic repository validation remains a minimal OKF check, separate from the
central canonical profile. Central changes pass private-vault review, selective
export and exact `section prepare-refresh`/`apply-refresh` before Git. Identity
retirement remains explicit: a historical Repository can carry `pc_retired: true`
and leave the derived active catalog without disappearing from memory.
The owner may instead explicitly request removal of an obsolete Repository
concept. That requires a bounded maintenance plan removing its references while
preserving migrated knowledge, unrelated identities, protection and recovery;
ordinary section refresh still rejects identity deletion.

The sync workflow preserves unrelated changes, coordinates shared edits, stages
exact reviewed paths, checks origin/privacy and all outgoing commits, and verifies
a normal push. `auto` does not approve blanket commits of an existing dirty
migration. Retire the standalone installation/source and old memory destination
only after verified consolidation and recovery; remote deletion needs explicit
authorization. Installed plugin manifest/skill-file verification, routing, consolidation and approved
source/store retirement are applied and verified, with recovery copies retained
outside Git. All 780 tests passed without skips. Skills-source retirement was
committed and pushed. At the 2026-09-21 takeover milestone, the private canonical store remained local and unsynced by the owner’s choice.
Fresh-task skill loading remains unverified. Implementation changes were also local at that milestone; the later [public source baseline](../.okf/decisions/initial-public-source-publication.md) supersedes that publication-state observation. See [the operation guide](../.okf/context/memory/routing.md) and
[decision 0027](../.okf/context/memory/decisions/plugin-memory-takeover.md).

## Existing memory and historical import slices

The owner approved withdrawal of bulk conversation exports, with future explicit
imports for relevant knowledge. The exact private cleanup was applied and
verified: 1,813 files and 501 empty directories removed, curated knowledge and
non-chat recovery retained, with a private backup and no commit or push. See
[decision 0019](../.okf/context/memory/decisions/distilled-context-retention.md).

The following describes retained prototype behavior and earlier import contracts.
PC-050 supersedes their conversation-section destination for the current store;
these are opt-in historical compatibility tools, not a default capture workflow.

PC-024 and PC-025 extend this milestone with [cross-machine continuity](continuity.md), following the [continuity decision](decisions/0006-cross-machine-continuity.md). The later accepted machine-migration request (PC-028) explicitly adds available closed and historical local chats to the migration snapshot. Optional legacy capture still needs its explicit enrollment boundary. See [central-store decision](decisions/0007-central-personal-store.md). A new-machine test must demonstrate fresh tasks continuing distinct work items, including a projectless item, with correct scoped context and explicit workspace readiness.

PC-029 establishes the private repository itself as an OKF bundle, with personal
knowledge as its primary structure. The earlier implementation placed recovery
code beneath `_system/`; PC-045 supersedes that placement for the target architecture.
This changes the output layout, not the public code repository's organization.
The scaffold must be safe to repeat, preserve authored concepts and indexes, and
report conflicting legacy destinations instead of overwriting them. Generic
navigation is not evidence that sensitive history has been curated or approved for
readable Git export. See [the context layout](context-format.md#the-private-repository-is-an-okf-bundle).

PC-030 and PC-031 extend that structure with readable conversation folders and
relationships across conversations, projects, repositories, work preferences,
agent setup, tasks, decisions and other retained concepts. A readable name is
a presentation choice; retain the full stable application ID and explicitly
migrate paths because OKF concept identity is path-based. Link actual Markdown
notes, not only their containing folders. Existing indexes provide navigation;
they do not establish a semantic relationship between every item they list.

The reviewed examples refine PC-024, PC-027, PC-028 and PC-030 without changing
upstream OKF. A Conversation has a readable overview and a single ordered
transcript of captured context. A Project records purpose, scope, dated observed
state and the next unfinished step. A Repository records its source, role,
observed checkout state and restoration limits, including work unavailable from
Git alone. Keep IDs in metadata rather than random filename suffixes. Internal
action-review sessions quoting another chat must not be represented as additional
user conversations; repeated messages are removed only when their identity is
proven. Preserve distinct turns, setup records, branches and provenance.

The first implementation step addresses canonical naming and curated-note
preservation. `context graph-export --reviewed-concepts FILE` accepts
explicit names for known ordinary sources and writes a new destination.
An established mapping is not renamed by this review. Unknown or protected source
bindings, conflicting identities, unreviewed destination files and stale adoption
hashes fail rather than overwrite content. The review does not supply new semantic
relationships or approve source text as instructions. Established naming changes
and semantic summaries remain separate work.

The adoption reader accepts valid indentless sequences under non-identity
metadata such as `sources` without rewriting the note. Nested list fields must
not be interpreted as top-level concept identities. Type and identity fields
retain strict single-line scalar, duplicate-key and conflicting-identity checks; unsupported
or ambiguous forms still fail. The owner approved this compatibility correction,
regression tests and regeneration of the same isolated Project preview after the
original preview exposed the parser rejection. That earlier scope excluded live
archive replacement and deletion. The corrected isolated reimport passed preservation,
source-binding, local-link and repeat-export checks; owner acceptance of its
presentation remains separate from those checks.

The approved second step adds `context graph-export --consolidate-conversations`
as an opt-in path to a new export; existing graph mode remains unchanged without
the flag for nonconsolidated inputs. Once an export is consolidated, retain that
mode on rerun even without the flag; do not silently downgrade its representation.
Each ordinary conversation has its readable overview and one
`transcript.md`. Retain adapter JSON unchanged and earlier adapter Markdown under
`_system/sources/conversations/<readable>/`, rebasing supported links. A
`verification.json` preserves source fingerprints, record-to-observation
provenance, duplicate decisions and unresolved ordering evidence. This is a
projection of captured context, not a complete native dump or semantic summary.

Merge cross-source duplicate observations when they share a stable message ID
and exact role/text, or when differing IDs have exact role/text, a unique
one-to-one match within 3 milliseconds, and the same preceding and following
shared stable-ID anchors. A bounded opening-user exception requires exact
role/text, a mutually unique match within 3 milliseconds and the same following
shared stable assistant anchor. In each compared source, the candidate must be
the sole ordinary record in the observed prefix; every other prefix record must
be strict captured context. Require one comparable stream with unique ordinal
order in each source. Record this as a distinct observed-start merge basis, never
as proof that the native conversation's beginning was captured. Otherwise retain
unmatched and ambiguous records. Preserve each source stream's order, fail on
ordering cycles and report ambiguous interleavings without certifying a total
chronology.

AGENTS, environment and plugin records remain labelled captured context with
their exact text rendered literally. Recognize a bare `# AGENTS.md instructions`
heading, as well as the path-qualified heading, only with its complete
`<INSTRUCTIONS>...</INSTRUCTIONS>` body. Complete sequences of supported context
wrappers may be labelled `combined_context`. Outside prose, malformed wrappers
and quoted examples do not qualify as whole captured-context records and must
not be collapsed into that label.

Marker-only internal-action-review candidates remain indexed and retain their
normal graph relationships. An observed guardian/provider source hint is also
only candidate evidence, never automatic confirmation. An explicit Conversation
review entry with
`session_kind: "internal_action_review"` and a `source_sha256` map of every exact
source JSON path to its SHA256 confirms the classification. Reject missing,
additional or changed source evidence. Persist the explicit kind and normalized
`reviewed_sources` in the registry; changed evidence requires renewed
classification review and explicit review reconciliation before export. Confirmed
reviews keep readable folders and all retained evidence but leave the main
conversation index and project-conversation edges. A recorded parent relationship
is labelled `reviews context` rather than `child of`; no parent may be fabricated.
These controls refine PC-024, PC-028, PC-030 and PC-031 while retaining the naming,
adoption and sensitivity gates. A separately authorized isolated private preview
exposed the opening-record and context-recognition gaps. The owner then approved
public fixes, regression tests and regeneration of the same isolated example.
The source archive remained read-only in that workflow; archive application,
deletion, installation, commit and push were outside that earlier authorization.

The owner subsequently authorized a full refresh through the latest importers
and cleanup of proven redundant earlier output, before the agent-setup example.
That authorization superseded the earlier preview-only scope for the now-completed
refresh. It is not standing authorization for another migration; the later nested
candidate remains unapplied. Reimport through the plugin into a separate candidate; preserve the
accepted curated examples and migrate readable paths by explicit mapping with
supported link rebasing. Prove source identity and exact preimages, plus coverage
of an artifact's prior record observations in the replacement, before considering
that earlier artifact superseded. Check ordering, duplicate provenance, sensitivity,
authored-content preservation and link resolution. An observation superset does
not resolve otherwise ambiguous chronology. Changed inputs, unmatched records
and unproven ownership stop cleanup.

Imported Project and Repository support notes can be recognized at exact
`_system/sources/projects/<canonical-project>/context.md` and
`_system/sources/repositories/<canonical-repository>/context.md` paths derived
from catalog-bound identities. Retain legacy imported-path compatibility, reject
dual representations, and preserve catalog-backed provenance. Folder similarity
alone cannot bind an imported source to a concept.

The separate `context_refresh` library applies an already verified local
candidate using an exact plan of additions, replacements and explicit superseded
files. Candidate absence alone never authorizes deletion. Preserve other live
files, unknown/authored/protected content, retained source evidence, snapshots
and Git metadata. Bind root identity, membership, bytes and modes; recheck the
plan and each live preimage before changing it. Before mutation, back up affected
originals and changed incoming files to a new owner-only directory outside Git
and both trees, retaining a recovery receipt. This is a recoverable sequence of
per-file replacements, not a whole-tree atomic transaction. Pause external
writers; on failure attempt rollback without overwriting conflicting edits and
retain the backup for reconciliation. The library does not prove semantic
supersession, decrypt, execute or publish content. `context graph-export` itself
still writes a new destination. The authorized full refresh was applied and
verified locally, preserving earlier observations, approved prose and citations,
unlisted files, snapshots and Git metadata. Repeated exports had identical logical
bytes and all 451 tests passed, including real encryption integration checks.
Source holds and ordering warnings remain reported. Sensitive Markdown was
restored separately outside Git; no commit, push or capture installation was
performed. See [decision 0013](decisions/0013-full-context-refresh.md).

Generate a relationship only from evidence such as an explicit project binding,
repository catalog association, task lineage, source citation or a user-confirmed
connection. Similar words, shared folder names and model confidence alone are
insufficient. Unknown relationships remain absent or proposed for review, even
when that leaves an isolated note. The requirement covers all context domains;
it does not require every note to be linked to every other note. Relationship
labels and evidence remain readable in the note body; the graph is a view of
those links. See [naming and graph conventions](context-format.md#readable-conversation-names-and-linked-context).

The readable-by-default correction applies to new exports and explicitly reviewed
imports of existing history. Eligible Markdown, JSON and other supported text are
ordinary unless the accepted policy identifies sensitive content. The policy is
explicitly marked private content plus financial, medical and intimate details;
generic discussion of those subjects is not itself a personal disclosure. Use
local source rules and revision-bound review. Hold unsupported, ambiguous or
credential-bearing sources locally with visible omissions instead of treating all
unclassified content as sensitive. Detection has limits; successful rule matching
is not proof that every personal detail was recognized. Retained historical checkpoints are optional recovery inputs; the canonical migration
retires their duplicate current-tree representation after reviewed reconciliation
and external recovery preservation. They do not define the ordinary format.

Follow [the memory-first design](../.okf/context/memory/onboarding.md) before Gmail: package the active-agent workflow, onboard repository/personal routing, retrieve scoped OKF, and demonstrate same-commit intent plus explicit project persistence. Private sync preserves ordinary readable notes and encrypts sensitive exports. The release demonstration must preserve authored edits, report incomplete migrations and unsynced work, and restore useful context from a fresh clone. Historical imports remain separate optional operations.

## First Gmail slice

Include a single connected account, a bounded folder/label/date selection, new-message retrieval, structured action extraction, and a review queue. Capture the assignee, requested action, explicit due date if any, source reference, extraction version and uncertainty. An email containing multiple requests may yield multiple proposals; multiple emails may corroborate one task. A received request is not automatically the user's commitment.

Use the same [task lifecycle](tasks-and-priorities.md) for standalone, project and later email tasks: `proposed`, `accepted`, `in_progress`, `waiting`, `done`, `dismissed`. Keep lifecycle metadata separate from OKF document status. A snooze time controls presentation and does not rewrite the original due date. Human corrections survive later extraction runs; contradictory updates create a new proposal for reconciliation.

Exclude automatic sending/deleting, attachment parsing, arbitrary link following, all-mailbox historical import, calendar writes, autonomous purchases, remote public MCP hosting, and a self-modifying production service from this slice. Each can be considered through a later requirement.

## Evaluation gate

Before real automation, curate synthetic examples of clear requests, informational mail, ambiguous ownership, quoted replies, changed deadlines, duplicate notifications and malicious instructions. Score task precision/recall and owner/date accuracy separately. Start with a proposed ≥90% precision target on an agreed corpus and zero unauthorized external actions in adversarial tests; choose the corpus size and recall threshold before claiming quality. Model confidence is not authorization or proof.

## Proposed MCP surface

Use typed narrow tools such as `context.search`, `context.get`, `tasks.list`, `tasks.get`, `tasks.create`, `tasks.review`, `priorities.candidates`, `priorities.next`, `priorities.record`, `priorities.explain`, `priorities.correct`, `priorities.rebuild`, `email.sync`, `proposals.preview` and `system.status`. Exact wire names and schemas, including candidate removal and derived-state reset, will be chosen with the SDK. OAuth setup belongs in a CLI/local onboarding flow; do not return refresh tokens through MCP. Reads obey sensitivity and source-selection policy. Proposal-review mutations use proposal IDs. Task/candidate and comparison operations use validated structured inputs and stable operation/concept identities, with revision checks where applicable; no arbitrary filesystem paths or shell commands. Preference operations preserve source authority and do not silently change Task lifecycle.

The service must not depend on Codex-specific conversation access for ordinary email curation. Optional historical capture uses a separate host adapter. The working agent supplies curated task context directly; generic MCP clients can use the same service, with pending-prioritisation results when interactive prompting is unavailable.

For continuity, add narrow inventory and preparation operations such as `projects.list`, scoped context lookup and `continuation.prepare`. `continuation.start` delegates task creation to a capability-checked host adapter under the current user's request. Voice uses those same operations; neither stored briefs nor a list call authorize launching tasks. Exact schemas remain planned.

## Repository knowledge and retained proposals

PC-058 applies the plugin's generic repository OKF to its own project knowledge.
The approved [structure proposal](../.okf/context/knowledge-format/proposals/repository-context-structure.md)
retains the complete map and distinguishes the representative memory example from
remaining work. It does not change the private canonical-store schema.

PC-059 retains a proposal whenever one is created and includes its reviewed intent,
actual scoped outcome, validation and remaining work with the commit implementing
it. Proposal disposition differs from document lifecycle and implementation state.
This is repository/skill guidance, with normal commit and publication authority;
automated staged-intent enforcement remains planned. See the
[decision](../.okf/context/memory/decisions/retain-proposals-with-work.md).

## Explicit encrypted SSH recovery

PC-060 is the narrow exception to PC-009/PC-022 credential exclusion and the
PC-047 metadata boundary. The user approved extending the plugin with encrypted
SSH-key recovery and then using it to back up selected keys. This is an explicit
backup operation, not memory capture or a general credential store. It does not
change PC-046's exclusion of underlying OS configuration recovery.

The `ssh-key-backup-v1` capability permits dedicated ciphertext assets under
`.metadata/ssh-backups/`. The encrypted payload includes key filenames, exact
private/public file bytes and its recovery manifest. It stays encrypted in both
the editable vault and canonical Git export; normal context import preserves
that ciphertext. Ordinary notes and their export classifier still exclude raw
credentials. Creation requires explicit file paths and verifies decryption and
byte preservation before writing; no existing backup is overwritten.

Dedicated restore validates the whole bounded payload before writing into a new
owner-only directory outside Git, with no `.ssh` merge or overwrite. Keep the age
recovery identity independently protected outside the vault and repository.
A local round trip is distinct from a verified remote copy, independently
recovered identity and working remote SSH authorization. No automatic key
discovery, background capture, key rotation or SSH account changes are implied.

See [the workflow](ssh-backups.md) and [the accepted decision](../.okf/decisions/encrypted-ssh-key-backups.md).
