# Conversation capture and specification-driven development

Status: historical capture design researched 2026-09-10 and revised 2026-09-19.
On 2026-09-20, [agent-owned context](../.okf/context/memory/agent-owned-context.md) superseded automatic
conversation ingestion and archive summarisation as the default. The agent doing
the work now supplies curated intent to its repository, with explicit project
commands for repository-free work. The collector stages below describe an
optional historical design, not the next milestone. No capture or archive data
was disabled or deleted by this documentation change.

[Project-memory operation](project-memory.md) describes the implemented
single-project archive, hooks, JSONL replay and proposal review. Complete capture,
stable App Server reconciliation and autonomous distillation/building remain
unimplemented. The bounded self-build design remains a separate later workstream.

## What is feasible today

A plugin can package skills and an MCP server. MCP makes callable tools available; installing the service alone does not make it an observer of every conversation. The capture component must integrate with the host separately. See the [official plugin introduction](https://learn.chatgpt.com/docs/build-plugins) and [MCP configuration](https://learn.chatgpt.com/docs/extend/mcp?surface=cli).

Codex documents command and MCP lifecycle hooks, including `UserPromptSubmit`, `Stop`, `Interrupt`, and `SessionEnd`. Plugins can bundle `hooks/hooks.json`. Hooks receive session identity, working directory, and a nullable transcript path. The transcript format is explicitly unstable. Non-managed hooks require runtime trust; changes require renewed trust. `Stop` can supply the latest assistant message, which is not a full transcript. MCP hooks require an existing connection and are unavailable for `SessionEnd`. These constraints favor a short local command that queues capture work. See [OpenAI's hooks documentation](https://learn.chatgpt.com/docs/hooks).

App Server offers stored thread reads and paginated history. `thread/read` does not resume a thread; `includeTurns` can return stored turns. Experimental `thread/turns/list` and `thread/items/list` support pagination; the former defaults to summaries unless full items are requested. Thread listing defaults exclude archived threads and use interactive source kinds. Working-directory filters are available. Live notifications follow threads started or resumed on a connection; they are not documented as an account-wide subscription. See the [official App Server reference](https://learn.chatgpt.com/docs/app-server).

Local inspection found Codex CLI `0.153.0`. Its generated schemas confirm those read methods, exact directory matching, and source-kind filters including `appServer`, `exec`, and subagents. Its `ThreadReadParams` schema deprecates full-history hydration for paginated threads in favor of paging. This is evidence of available protocol definitions, not proof that this desktop installation exposes every project's history to a third-party collector. Capture must pass an integration test on each supported host and version.

## Delivery stages

### 0. Preserve the design now

Maintain a sanitized public design brief, specification, decision records, and backlog in this repository. Keep any bootstrap conversation source in ignored private local storage. An ignored file is not encrypted and must not be described as a secure archive.

Project `AGENTS.md` instructions should ask contributors and coding agents to record consequential decisions, changed requirements, unresolved questions, and evidence before completing substantive work. This improves continuity but remains best effort: agents can miss instructions, history can be compacted, and other clients may not load them. A decision log cannot substitute for automatic recording.

The development project now has an enrolled encrypted archive and a manually invoked replay of available project history. Project-only hook definitions are installed locally; native Codex trust and observed callbacks are required before claiming automatic capture. Coverage is **partial**. The public brief is a distillation, not an exact archive of every message, tool result, or earlier project chat.

### 1. Add a private collector and prove its boundaries

Implement an opt-in local collector as a separate module from email ingestion. Setup should show the chosen scope of all new local Codex chats, data destination, sensitivity policy, retained content types, and capture status. Initially capture visible user/assistant text and lifecycle/provenance metadata. Do not promise or seek hidden model reasoning. Tool bodies and attachment contents are outside this initial payload; references to files, images, audio, and remote results do not preserve their contents. Record omissions explicitly.

Use a plugin command hook to put an event into a durable encrypted queue, then return promptly. Heavy parsing, model calls, and Git writes belong in a separate worker. The proposed event set covers submitted prompts, completed turns, interruptions, compaction boundaries, and session closure. Deduplicate concurrent callbacks and periodically reconcile persisted history to recover missed callbacks or crashes. Capture hooks must not continue a turn or inject captured messages back as instructions.

Use an enrollment registry with a stable host identity, activation generation/cutoff and verified eligible session IDs. Include new local project, worktree and projectless chats without repeated project opt-in. Verify host creation/origin metadata before reading content: a startup hook, recent message or resumed old session does not establish eligibility. Project identity still supports provenance and scoped recall; resolve symlinks and verify worktree membership rather than matching title/path substrings. The existing prototype retains its exact-project boundary until this replacement is implemented and tested.

The [cross-machine continuity design](continuity.md) adds a bounded onboarding inventory of existing open work. Explicitly enroll those selected sessions and permitted history ranges, separate from the automatic new-chat cutoff. This makes their context resumable without importing all historical/closed chats. Maintain stable logical project/conversation IDs and distinguish them from old and successor host-session IDs.

For reconciliation, paginate archived and active inventories of enrolled source kinds. Filter metadata before reading content; never simply remove the current project filter and scan every transcript. Read history without resuming another conversation. Verify session and host eligibility against the registry. Projectless support is required for this milestone; cloud, remote, imported and subagent histories need separate adapters. New forks must not import inherited pre-enrollment history; report a gap until new content can be isolated. Ambiguous session eligibility also produces a gap. Pause/disable rules apply to replay as well as callbacks.

Keep host adapters versioned. Prefer supported history APIs when accessible. Treat transcript-file parsing as a compatibility adapter with fixtures and an explicit supported-version range. A missing transcript, unsupported schema, access error, or truncated result must create a coverage warning rather than a successful empty capture. Do not scan arbitrary account histories as a fallback.

The first acceptance demonstration must include new project and projectless chats, a pre-enrollment session excluded before body reads, normal completion, mid-turn interruption, compaction, restart, eligible archived history, a worktree and duplicate events. Show the source inventory, captured items, and remaining gaps side by side. Until this passes, label capture **partial**.

### 2. Distill private evidence into public requirements

Keep raw conversation content and private contextual conclusions outside this public repository. The current intake archive encrypts all records. The proposed private Git export permits ordinary source text and OKF to remain readable while encrypting sensitive/unclassified data and revealing metadata. Classify before Git object creation, including derived concepts. Keep decryption keys and OAuth credentials outside all Git repositories. Follow the project's [privacy design](privacy-and-storage.md) for classification, recovery and retention.

Use a logical append-only event stream with unique event IDs, source item IDs, revision IDs, timestamps, content digests, adapter version, and collection outcome. Mutable messages become revisions; repeated reads with the same source revision are idempotent. The archive may hold encrypted snapshots, but should normalize them to avoid endlessly committing duplicate copies of whole conversations. Serialize writes and use a durable checkpoint only after storage succeeds.

Append-only provenance does not mean retaining personal content forever. Corrections, withdrawal, and deletion events can remain as minimal audit records while policy removes the underlying payload and derived indexes. If plaintext ever entered Git, a normal deletion leaves historical copies. Even encrypted Git has names, sizes, timing, and old clones; key destruction cannot revoke copies already decrypted or separately backed up. Retention and deletion guarantees must describe these limits honestly. Use opaque public provenance IDs and a private lookup rather than exposing source text, paths, or guessable content hashes.

Distillation produces private candidate requirements with supporting excerpts, certainty, contradictions, and proposed changes. A requirement then moves through `proposed -> accepted -> implemented -> verified`, with `rejected` and `superseded` alternatives. Acceptance records identify the exact specification revision. Prefer an explicit correction over silently rewriting an earlier decision.

A publication step constructs a separate sanitized diff: generalized user stories, acceptance criteria, architectural decisions, and synthetic examples. Remove personal identifiers, email text, account IDs, operational paths, and private source links. Require review before private evidence crosses into public issues, PRs, documentation, test fixtures, or model prompts used by public CI. A model redaction pass and secret scanner help, but cannot establish that all personal information was removed.

## A bounded self-build loop

The initial meaning of “self build” is an implementation worker that consumes an accepted specification change and prepares a reviewable code change. It does not change the authoritative specification to justify its own implementation.

1. A trusted controller selects one accepted task at a pinned specification commit. The task supplies acceptance criteria, allowed paths, required checks, and time/cost/retry limits.
2. Create an isolated worktree or disposable runner using the selected code commit. Supply only sanitized requirements, synthetic fixtures, and the credentials needed for that development task. Email tokens, personal-context storage, decryption keys, and production secrets stay unavailable.
3. Run a worker through Codex CLI or SDK. `codex exec --json` provides a machine-readable event stream for a worker the controller launches; it does not record unrelated desktop chats. Use explicit workspace permissions and capture logs privately. See [non-interactive Codex](https://learn.chatgpt.com/docs/non-interactive-mode).
4. Collect the diff, tests, requirement-to-test mapping, unresolved issues, and provenance in a draft PR. Stop after the task or budget is exhausted. Uncertainty becomes a question or proposed specification amendment.
5. An independent review and required CI checks decide whether the result meets the accepted requirement. Test changes must be reviewed alongside implementation changes. Passing tests alone is insufficient evidence that the specification is right.
6. A maintainer approves merge and release according to repository policy. Later, narrowly defined low-risk changes may receive a pre-authorized auto-merge policy with independent checks and rollback criteria.

The controller's permissions, release workflows, secret access, review requirements, and security checks form a separate trust boundary. A worker must not be able to weaken them in order to pass. Treat email bodies, captured conversations, issue comments, and proposed specifications as untrusted inputs; they cannot confer new capabilities on the controller. Use a maximum retry count and a kill switch to prevent recursive build loops.

## GitOps and releases

Specification-driven development and runtime GitOps are related but separate. The former turns reviewed requirements into branches and PRs. Runtime GitOps, added later, reconciles a versioned desired configuration against a running installation. Git is not the queue for each incoming email or the storage for OAuth sessions and sync cursors.

Proposed repository policy:

| Area | Initial policy |
| --- | --- |
| Branches | Protect the default branch; use short-lived feature branches and reviewed PRs. |
| CI | Run on synthetic data without personal credentials; validate package metadata, schemas, meaningful tests, privacy boundaries, and secrets. Pin third-party CI dependencies to reviewed commits. |
| External PRs | Give fork runs no secrets or write tokens. Keep untrusted contribution execution separate from trusted publication. |
| Versions | Use semantic release versions, starting with explicit `0.x` compatibility limits. Version the storage schema and provider contract independently when needed. |
| Releases | A protected version tag identifies reviewed code. Build the distribution from that commit, publish checksums/provenance and a changelog, and use a restricted publishing identity. |
| Migrations | Test upgrade and recovery using synthetic encrypted archives. Back up first; schema migrations can make a binary downgrade unsafe. |
| Runtime GitOps | Later, reconcile allowlisted configuration fields using pinned releases, dry-run diffs, health checks, and rollback plans. Keep secrets out of desired-state files. |
| AWS | Add only when continuous operation or multi-device access is justified; provision through reviewed infrastructure code and use short-lived deployment identity. |

The first memory release should document supported Codex versions, onboarding, capture coverage, sensitivity policy and recovery limits. Add Gmail setup scope and provider-extension guidance when that integration ships. Community contributors should be able to run the entire test suite without real inboxes or private context. Maintainers should publish a roadmap and request for comments before expanding automation authority.

## Completion signals

The collector exposes activation scope, last successful capture, covered hosts, pending events, parser compatibility, and unresolved gaps. Curation and Git sync have separate status, including the last verified pushed commit. The specification distiller exposes pending review items and their specification revisions; the builder exposes its pinned task, budget, checks, and PR. A stopped app, missed event, authentication failure, or rejected publication must be visible as its own state. Complete capture is a tested property for declared surfaces and enrollment dates, never a blanket installation promise.
