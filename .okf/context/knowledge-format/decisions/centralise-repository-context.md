---
type: Decision
title: Centralise repository context in OKF
status: stable
---
# Centralise repository context in OKF

Requirement PC-058. The owner approved the proposed structure on 2026-09-23 and
a representative memory topic before applying it throughout the repository.
The [proposal](../proposals/repository-context-structure.md) retains the reviewed
structure, complete mapping, implementation scope and outstanding work.

Project knowledge belongs in the repository's existing `.okf/` bundle: one
Project overview, requirements, delivery plan and topic-owned design/Decision
notes, with Task concepts for actual confirmed work. Use the plugin's existing
generic OKF support; no central-store schema, five-root profile or `pc_id` fields
are introduced here. Names remain human-readable and links represent actual
relationships. Root discovery files and independently packaged product/dependency
assets retain their operational locations.

Consolidate overlapping authorities without losing unique rationale, requirements
or useful evidence. Distinguish current contracts from historical compatibility;
fix dated claims rather than merely moving them. The memory example moves three
guides and four detailed Decisions, incorporating three former OKF summaries.
Other topics and the legacy proposal renderer's `docs/` paths remain unchanged
until the broader migration is reviewed.

This structural decision is approved; review of the resulting representative
content and the remaining migration is still pending. It is not a claim that
all documentation has moved or that a generic storage schema has changed.
