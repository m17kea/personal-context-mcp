---
type: Project
title: Personal Context plugin
---
# Personal Context plugin

Maintain useful, portable work and agent knowledge using the agent already doing
the work. Repository-specific intent and design stay with their code. A separate
private Personal Context store holds work preferences, agent setup, Project hubs,
repository references and standalone tasks.

The public implementation is Apache-2.0 and uses synthetic fixtures. Private
context, raw messages, credentials and machine-specific recovery material do not
belong in this source repository. Underlying OS configuration is outside scope.

## Current capability and goals

Scoped memory routing, offline OKF guidance, canonical note maintenance, selective
encryption export, verified refresh and local recovery are implemented. The
[repository memory topic](context/memory/index.md) explains current operations and
planned extensions. The working agent records durable outcomes without default
background conversation ingestion.

Next product capabilities include staged commit-intent validation, explicit
project/task interactions, central open-work projection and pairwise preferences,
repository scaffolding and cross-machine continuation. Gmail follows the memory
workflow, with other providers later. General MCP transport, voice integration,
tagged releases and specification-driven automation remain planned.

Use the [specification](../docs/specification.md) for requirement IDs and acceptance,
and the [plan](../docs/plan.md) for delivery order. Their relocation is part of the
approved [documentation proposal](context/knowledge-format/proposals/repository-context-structure.md),
which is being applied one representative topic at a time. The memory example is
available for review; remaining topics have not yet moved.

The [initial public publication](decisions/initial-public-source-publication.md)
is a source baseline, not a supported release. Success requires clean-machine
onboarding and scoped recall, useful code-linked intent, preserved user edits,
private export/recovery and honestly reported continuation gaps.
