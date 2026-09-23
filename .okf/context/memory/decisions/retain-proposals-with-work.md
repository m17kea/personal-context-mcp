---
type: Decision
title: Retain proposals with the work they authorize
status: stable
---
# Retain proposals with the work they authorize

Requirement PC-059. On 2026-09-23 the owner requested that the current proposal
be included with the commit implementing it, and that future proposals follow
the same convention.

When a proposal is created, retain it as a typed OKF Reference with a readable,
owner-scoped name. Preserve its reviewed intent, alternatives and scope; record
approval, rejection, deferral or substantive revisions explicitly. These are
proposal dispositions, separate from the document lifecycle and work completion.

Include the proposal and the actual implemented scope, validation and remaining
work in the same authorized commit as the corresponding change. For staged
implementation, record each completed slice without claiming the whole proposal
is finished. Git binds the exact proposal, outcome and implementation versions;
a note never needs its own future commit hash. A relevant proposal follows work
that moves into a repository, subject to its destination's disclosure policy.

The [memory skill](../../../../plugins/personal-context/skills/okf-memory/SKILL.md#keep-proposals-with-their-implementation)
provides this behavior as working-agent guidance, and the repository's
[agent instructions](../../../../AGENTS.md) apply it to local contributions.
This does not require a proposal for every small edit or add commit/push authority.
Deterministic commit enforcement remains planned under PC-034.

The [documentation-structure proposal](../../knowledge-format/proposals/repository-context-structure.md)
is the first example: it retains the full reviewed plan while identifying only
the representative memory migration as implemented in this step.
