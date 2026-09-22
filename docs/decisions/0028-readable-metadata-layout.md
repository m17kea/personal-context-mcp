# 0028: Readable metadata under a hidden directory

Date: 2026-09-22. Requirements: PC-029, PC-047–PC-053.

## Owner choices

The owner requested names that describe the current passive metadata design and
human-readable JSON. They requested a dot-prefixed replacement for `_system`,
waived backward compatibility, and approved the concrete `.metadata` layout:
`plugin-requirements.json`, `export/manifest.json`, `export/inventory.json`,
plus the existing guide and navigation. Work remains local and uncommitted.

## Implementation decision

Use selective format v2 with an `inventory` manifest descriptor and deterministic
two-space JSON. Keep `inventory.age` for sensitive inventory. Update current
readers, writers, guards, scaffold, skills, examples and validation together.
Reject old/mixed/incomplete layouts instead of falling back to plaintext reading.
Keep ordinary note bytes, stable identities, relationships and sensitivity intact.
Regenerate through the plugin and apply an exact reviewed migration with an
external backup. Keep old Git history and recovery material.

The directory and descriptive filenames were agent recommendations subsequently
approved by the owner. Format versioning and explicit rejection guards implement
that approved change; they do not introduce a new storage or privacy policy.

## Status

Implemented and migrated locally. All 792 tests passed without skips; standalone
restore, exact content/catalog preservation and installed-package verification
passed. The old current-tree metadata was removed with external recovery backups
retained. Git HEAD/index stayed unchanged; no commit, push or release occurred.
See [the current format](../metadata-layout.md).
