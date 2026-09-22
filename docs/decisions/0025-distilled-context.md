# Distil conversation outcomes into six owning context sections

Date: 2026-09-21. Requirements: PC-010–PC-011, PC-029, PC-033–PC-036, PC-047–PC-050.
Status: owner-approved empty-section retirement and skill update applied and
verified locally on 2026-09-21.

The owner approved removing the empty root conversations folder. The durable
store should contain useful work and agent knowledge, with conversation outcomes
kept where they belong. This refines the earlier seven-section profile and its
historical import conventions; those earlier decisions remain evidence of their
original scope.

The current profile declares `distilled-context-v1` and six authoritative
sections: persona, agents, projects, repositories, tasks and decisions. These are
Personal Context application conventions, not an upstream OKF taxonomy.
Repository-specific intent and design belong in that repository's OKF.
Project-wide and repository-free context belongs with the known Project. Tasks,
accepted decisions and stated persona/agent preferences have their existing
owning sections. No new Conversation concept or competing transcript bucket is
created. Update an existing concept rather than duplicate its authority.

Useful historical source IDs, dates, uncertainty and genuine links remain in
owning-note metadata or references. Preserving provenance does not require storing
a transcript or inventing a live locator. Historical import/recovery readers
remain opt-in compatibility tools for deliberately selected old formats; their
output is not a current-store destination or a reason to enable ingestion.

The bounded `section retire-conversations` operation writes a separate candidate.
A private review binds the exact root and recognized empty conversation indexes.
It removes only the empty section index and standard root navigation entry,
declares the capability, and preserves the other logical records. Additional
conversation files, unknown authored content, malformed or stale review, and
broken remaining links require reconciliation rather than deletion. This command
does not summarise populated conversations or decide which knowledge to discard.

Application follows verification of preserved identities, catalog rows, source
provenance, links and sensitivity, with an exact refresh and external recovery
backup. The approved migration and skill update are applied and verified locally.
All 703 tests passed without skips, including legacy-write guards. Both the
repository export and editable vault validate as six-section stores, preserving
all existing concepts, repository rows and protected records. Recovery backups
remain outside Git; Git heads and indexes were unchanged. No commit, push or
plugin installation was performed, and no background ingestion or automatic
synchronization was enabled. Project/task lifecycle commands, pairwise priorities, email and voice
continuation remain separate planned work. See
[the canonical context guide](../canonical-context.md#distil-conversation-outcomes).
