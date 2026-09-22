---
type: Decision
title: Keep passive metadata hidden and readable
description: Approved metadata paths and readable generated JSON for the current context store.
status: stable
sources:
  - id: approved-layout
    resource: docs/decisions/0028-readable-metadata-layout.md
    title: Owner-approved metadata layout
---
# Passive metadata naming

PC-053 replaces current `_system/` support with `.metadata/`. The owner approved
`plugin-requirements.json`, `export/manifest.json`, `export/inventory.json`, the
guide and navigation. JSON is indented and deterministic; sensitive inventory
remains `inventory.age`. The owner explicitly waived backward compatibility.[^approved-layout]

The repository root remains the OKF bundle with five authoritative sections.
Business logic stays in the plugin. Version the new selective format and reject
old/mixed/incomplete layouts; do not guess an editable-vault fallback. Migrate
through verified regeneration, preserving content, identities, membership and
sensitivity. Keep external recovery copies and Git history; no commit or push
is authorized by this local format migration.

Implementation and local migration are verified: 792 tests passed without skips,
standalone restore and installed-artifact checks passed, and the old current-tree
metadata was removed. External backups remain; no commit or push occurred.

See [the metadata format](../../docs/metadata-layout.md) for current behavior
and verification status. Historical source paths remain valid provenance.

[^approved-layout]: [Approved decision](../../docs/decisions/0028-readable-metadata-layout.md), 2026-09-22.
