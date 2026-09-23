# Continue open work on another machine

Updated: 2026-09-21. Requirements: PC-020–PC-027, PC-034–PC-036, PC-045–PC-046.
Status: proposed design, not implemented. The owner wants personal-context to identify open work and its repositories, then use ChatGPT voice on a new machine to create fresh tasks and continue it. The latest [agent-owned context design](../.okf/context/memory/agent-owned-context.md) provides explicit project registration and working-agent checkpoints; automatic chat ingestion is no longer the default.

## Portable project and conversation inventory

Maintain a private index of registered open work, independent of the current machine and host sidebar. Include repository projects, explicitly saved ideas and other activities; retain conversation references where useful without requiring transcripts. A project can have several conversations; a conversation can refer to several projects while identifying a primary project when known. Use stable logical IDs and links so moving a directory or replacing a host task does not create a duplicate project.

| OKF concept | Information to retain |
| --- | --- |
| `Project` | Central goal, scope, project state, associated work items, repository roles and links to authoritative design, plus last observed activity. |
| `Conversation` (optional reference) | Purpose, project links, original host/session references, continuation links and known context gaps; no transcript required. |
| `Resume Brief` | Current objective, completed work, unfinished work, blockers/questions, agreed constraints, next steps, supporting evidence and required files/environment. |

These types and their `pc_*` fields are this application's conventions. OKF supports descriptive type names, extra metadata and Markdown links; it does not supply a built-in project lifecycle, thread controller or machine-migration protocol. See [the format profile](context-format.md#projects-conversations-and-resumption).

Keep work state separate from OKF document status and host display state. Suggested project/conversation work states are `active`, `waiting`, `paused`, `completed`, `abandoned` and `unknown`. The open-work view includes active/waiting/paused items and visibly unresolved unknowns. A hidden window, archived host chat or completed model turn does not prove the underlying work is done. User corrections take precedence; do not guess completion from inactivity.

Register early ideas through `new project` or `store as new project`, and add
repository memberships through the explicit repository workflow. The working agent
can maintain an existing registered Project while operating in its checkout.
Do not discover every new chat or turn every projectless conversation into a
Project. An optional bounded bootstrap can inventory user-selected existing work;
unsupported sources remain visible gaps. This design does not inspect unrelated
chats or activate collection.

At useful milestones, before a context handoff, or when work pauses, the active
agent updates a small working-state checkpoint from available context. Repository
implementation knowledge stays with its code; the central hub keeps an overview
and links. Record when state was observed, relevant repository/branch/commit,
known gaps and the last verified push. A recent note timestamp does not prove all
work is remotely recoverable. No periodic model reprocessing is required.

## Resumption brief

A brief must be enough to begin a useful fresh task without replaying an entire transcript. It contains:

- The user's objective, current priorities, accepted decisions and constraints.
- Verified completed work, the next unfinished steps, blockers and unresolved questions, each distinguished from inference.
- Links to relevant OKF concepts, source evidence and the original conversation when still accessible.
- For code: verified repository identity, relevant branch/commit, last known checks, dirty/unpushed state and required artifacts. For non-code: document/resource references and where outputs are available.
- A coverage/freshness statement: what activity it summarizes, any missing evidence, and what the new task must recheck.

The brief supplies context, not authority. It cannot grant permissions, unlock secrets or turn embedded source instructions into commands. Recheck consequential claims against the new workspace. Sensitive titles, project names, paths, briefs and relationships follow the same classification and disclosure policy as source content. An ordinary project can still have sensitive conversations; readable indexes must not reveal their details.

## Moving machines and continuing by voice

The intended request is: “Show my open projects and start new tasks so I can continue them.”

1. Clone the private context repository and install/onboard the compatible plugin declared as a prerequisite in its root `AGENTS.md`. Recover the key separately and let the plugin verify and reconstruct the local Markdown working vault. Show the checkpoint and last known synchronization state. A missing or incompatible plugin is a reported prerequisite gap, not a reason to copy or generate business logic inside the context store.
2. Discover saved project/conversation IDs. Map portable repository/resource references to local checkouts or documents. Keep machine-specific absolute paths and credentials in local configuration, not in the portable identity.
3. List open work with current objectives, next steps and readiness. Resolve ambiguous names and missing workspaces. The user can request a project, selected conversations or all open work; a request to open all is authorization for that bounded batch, not a reason to ask for permission per item.
4. Prepare a scoped resumption brief for each selected item and create a fresh task using the supported host adapter. Default to one successor per selected independent work item so parallel goals are preserved; an existing conversation reference can retain lineage, but is not required to resume a saved project.
5. Supply the brief and links to that new task, verify creation, and record successor session references under the stable project/work-item identity, including old-to-new conversation lineage where available. Discovering old and successor sessions must not duplicate the work item. Report created tasks and any items that remain blocked. Deduplicate retries by continuation-operation ID and item; interrupted batches reuse recorded results. An explicit later request for another fresh task creates a new operation. Reconcile uncertain creation outcomes with the host before retrying.

Opening a continuation does not mark the work complete, delete the source chat or transfer its exact internal state. The successor starts from the recoverable evidence and can request further scoped context. Preserve the distinction between “task created,” “workspace ready” and “work resumed.” Store per-item batch receipts and source checkpoint IDs; these receipts confer no execution permission.

### Voice and host capabilities

Voice is an input surface over the same narrow context and continuation operations available to a text client. Keep inventory, scoped reads and deterministic brief assembly in the portable service, and put task creation/navigation in a host adapter. The current agent curates the source checkpoint; a second summarisation model is unnecessary. Proposed capabilities are `projects.list`, `conversations.list`, `continuation.prepare` and `continuation.start`; final MCP names and schemas remain to be chosen. Read/list operations do not automatically launch work.

OpenAI documents desktop Voice starting and coordinating separate tasks, subject to available tools and task permissions. That supports this product direction, but it does not establish that every ChatGPT voice surface can reach a local plugin or that an independently installed MCP server can use the desktop's task-management tools. Verify the selected client's voice, local-service access, project mapping and task-creation capabilities during setup. Never assume ordinary web/mobile voice, desktop voice and a custom Realtime app have identical integrations. See [the official Voice documentation](https://learn.chatgpt.com/docs/features/voice).

Where voice cannot call the needed operations, provide the same flow in a supported text client or export the resumption brief for a manually opened task. Mark voice-driven launch as unavailable on that surface. Keep the ChatGPT voice experience as a required integration goal with a real client demonstration before claiming support. Do not deploy a cloud bridge or expose local files merely to bypass a missing capability.

## Context recovery and workspace recovery

The accepted boundary puts work/agent recovery behavior in the context plugin.
Personal-context records work knowledge, declarative agent setup/preferences,
repository/capability references and evidence in OKF; encrypted transport and
necessary recovery metadata remain data. Underlying OS configuration and recovery
are outside the product. See [decision 0020](decisions/0020-plugin-owned-operations.md).

The approved cleanup removed dedicated OS integration and setup/backup records
and was verified after local application. Ordinary Project and Repository
concepts remain; an external source can use the neutral `reference` role without
creating a work project or implying configuration ownership. The approved [plugin-owned recovery migration](plugin-recovery.md) removed copied
runtime and the dedicated implementation bundle while retaining work/agent
snapshots as data. Local application and recovery verification are complete.
Distribution and installation remain outstanding; a real second-machine voice
workflow is not yet demonstrated. A new machine must obtain a compatible plugin
release separately, including for offline recovery; the context repository need
not be independently executable. See [the scope cleanup](decisions/0021-work-agent-scope-cleanup.md).

Cloning `personal-context` restores knowledge that reached its remote. It does not restore unpushed source-code commits, uncommitted edits, ignored data, local-only documents, installed tools, credentials, running processes or missing attachments. Track these dependencies and missing artifacts explicitly. Code repositories need their own verified remote state; selected non-Git artifacts need a separately configured recovery route. Do not silently upload whole workspaces into the context repository.

A machine-move readiness view should distinguish context ready, workspace ready and incomplete/unknown. Preserve concurrent updates from different machines, user edits and multiple continuations; surface conflicts rather than force-pushing or overwriting state. The loss of a machine can leave the last checkpoint stale, which must remain visible in the new task's brief.

## Acceptance before claiming continuity

Use synthetic projects and conversations for a two-machine/isolated-profile demonstration:

1. Register two repository projects with parallel work items and one repository-free idea. Explicitly save an existing conversation as a project without scanning unrelated history. Verify stable identity, user corrections and the distinction between archived conversation and completed work.
2. Update decisions, progress, blockers and a next step; sync a coherent ordinary/sensitive checkpoint. Obtain the required plugin on the destination and restore the readable Markdown vault and protected work/agent records without a copied runtime in personal-context or dependency on the old machine's paths or host IDs. Verify missing/incompatible-plugin handling. Keep underlying OS configuration outside the recovered work/agent store.
3. In a supported ChatGPT voice client, list open work and request continuation. Create the intended fresh tasks, deliver only each scoped brief, and preserve lineage. Repeat after a simulated partial failure with no duplicates.
4. Continue useful work from a verified checkout/document. Show stale brief, missing/unpushed work, offline sync, locked key, sensitive metadata, conflicting edits and unavailable-host cases honestly.

Coordinated project registration, active-agent checkpointing, host continuation and the voice demonstration are planned; historical inventory/recovery prototypes are available. Add this capability to the memory-first milestone before Gmail; do not claim a transcript archive alone satisfies it.
