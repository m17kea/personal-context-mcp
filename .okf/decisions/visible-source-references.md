---
type: Decision
title: Show source evidence without Markdown footnotes
description: Use visible source prose and genuine ordinary links while preserving provenance.
status: stable
sources:
  - id: visible-source-choice
    resource: docs/decisions/0029-visible-source-references.md
    title: Approved source presentation convention
---
# Visible source evidence

PC-054 makes source explanations readable beside the statements they support.
Use `Source:` lines or a short `Sources:` list, and ordinary Markdown links only
when a genuine file or URL exists. Preserve YAML source identities, source wording,
claim associations, uncertainty and historical evidence. Avoid renderer-dependent
footnote syntax in newly curated context; a format change does not verify a fact.

Source: [Owner-approved source presentation decision](../../docs/decisions/0029-visible-source-references.md), 2026-09-22.

The approved scope covers affected context notes and the plugin authoring guidance.
Update the readable vault through reviewed section changes, regenerate its export,
and verify complete content before applying it. Keep changes local and uncommitted.

The approved conversion and installed skill refresh are complete locally. Source
wording, metadata and substantive text are preserved, exact restore is verified,
and 792 tests passed without skips. Recovery copies remain outside Git; no commit
or push was performed.
