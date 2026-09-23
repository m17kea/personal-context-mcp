---
type: Decision
title: Let the plugin own the scoped memory workflow
status: stable
---
# Let the plugin own the scoped memory workflow

Date: 2026-09-21. Requirements: PC-020–PC-023, PC-047–PC-052.
Status: owner-approved takeover, local installation, routing, consolidation and
source/store retirement applied and verified.

The owner approved the plugin replacing the standalone memory skill, consolidating
the separate personal memory store into canonical Personal Context and retiring
the old installation/source. Remote deletion is authorized only after verified
recovery. Repository-local project memory remains owned by the actual checkout.
This does not authorize copying bundled skills or keeping competing skill sources.

The replacement retains the old workflow's useful contracts: scoped recall before
substantive work, durable updates at milestones/completion, active-worktree routing,
existing bundle overrides, stable non-Git mappings, generic OKF format guidance
and structural validation, and the chosen manual/auto synchronization policy.
Private location-only `personal-context.json` configuration identifies the central
export, editable vault, encryption-config location and retired origins. Missing or
invalid setup must not silently select a new destination or invent a Project.

Generic repository OKF remains separate from the central canonical profile.
Central writes go through reviewed private-vault notes, selective export and exact
prepare/apply refresh with external recovery. A retired Repository may remain a
historical concept excluded from the derived active catalog. The owner subsequently
requested removal of the obsolete memory-store Repository concept itself (PC-052).
That explicit choice supersedes retaining its historical repository record: remove
its incoming references, preserve the migrated memories and verified recovery,
and validate the remaining store. Ordinary refresh still preserves identities;
this removal uses a separate exact maintenance plan. No decrypted vault content
or keys become Git input.

The working agent's sync procedure coordinates shared edits, preserves unrelated
work, stages exact coherent export paths, checks origin/private visibility and all
outgoing commits, pushes normally, and verifies the remote result. Auto policy
never means blanket-commit an existing dirty migration. Until that work is reviewed
and synchronized it must be reported as unsynced; policy is not silently changed.
This is an agent workflow, not an installed background sync service.

Verify consolidation, provenance, metadata, sensitivity and independently usable
recovery copies before retiring the old source/store and switching global routing.
Verify plugin discovery instead of treating a built artifact as an installation.
At the 2026-09-21 takeover milestone, the installed plugin manifest/skill files,
scoped routing and consolidated context were verified, and the old standalone installation/source and local/remote memory
destination have been retired after recovery verification. Skills-source retirement
was committed and pushed. All 780 tests passed without skips; recovery copies
remain outside Git. At that milestone the private canonical store remained local and unsynced by the
owner's choice, and public implementation changes were local. Those are historical
receipts, not current synchronization state. The subsequent
[source publication](../../../decisions/initial-public-source-publication.md)
established the public baseline. Fresh-task skill loading, clean-machine onboarding acceptance,
higher-level project/task flows, preference learning, email, general MCP and voice
continuation remain separate work. See
[the operation guide](../routing.md).
