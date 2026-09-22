---
type: Decision
title: Readable conversation names and genuine context relationships
description: Keep stable conversation identity while making folder names readable and relationships visible through portable Markdown links.
status: draft
sources:
  - id: linked-context
    resource: docs/decisions/0010-readable-names-linked-context.md
    title: Owner request for readable conversation folders and an Obsidian graph
---
# Readable names and linked context

PC-030 requires human-readable conversation folders. PC-031 requires links across
the personal context wherever genuine relationships exist, suitable for an
Obsidian graph. OKF remains the primary structure. Preserve full application IDs
independently from paths, and keep existing paths stable after the initial
migration. A readable canonical note makes graph labels useful as well as folder
names. These naming details are implementation conventions, not upstream OKF rules.

Generate portable Markdown links from recorded lineage, project membership,
repository roles and explicit source references. Record the relationship and its
evidence. Shared words or folder membership alone do not establish a relationship.
Preserve authored prose and refuse changes to managed graph sections that need
reconciliation. Do not interpret old messages as current instructions.

Ordinary context forms the Git-visible graph. Apply the existing privacy policy
to derived titles, names and relationships; protected and held records must not
leak through links. The original encrypted checkpoint remains unchanged. A
verified file graph does not prove exhaustive semantic curation or a successful
Obsidian UI inspection.

See the [accepted requirement and implementation conventions](../../docs/decisions/0010-readable-names-linked-context.md).
