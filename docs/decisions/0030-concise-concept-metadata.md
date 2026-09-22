# 0030: Concise concept metadata

Date: 2026-09-22. Requirements: PC-029, PC-047–PC-049, PC-052, PC-055.

The agent recommended reducing repeated schema, section and identity metadata,
keeping operational fields structured and putting descriptive context in the
readable body. The owner approved that recommendation and the migration.

Declare `concise-metadata-v1` once in the store's passive plugin requirement; it
requires `canonical-okf-v1`. Section concepts keep `type`, one stable `pc_id`, and
useful title/description. Infer section from the path and omit per-note schema,
section and ordinary-sensitivity fields. Keep explicit sensitive markers and
existing protection floors.

Repository metadata retains `role`, `name`, `origin`, `project_id`, `branch`,
`commit`, `dirty_count` and `untracked_count` for catalog/recovery operations.
Derive catalog `id` from the full `pc_id` and `kind` from `role`; remove duplicate
identity/kind aliases. Project metadata keeps only `repository_ids`;
`pc_id: project:example` supplies project identifier `example`. Related context
keeps explicit `pc_project_id`. Preserve existing IDs and reciprocal membership.

Preferences, plugin inventories and observations move into readable body sections.
Sources, genuine relations, ownership and unique evidence remain. Drop only known
migration bookkeeping after preserving useful source locators, dates, hashes and
other evidence. Preserve unknown data and authored prose. Formatting changes do
not make historical observations current or establish new user approvals.

The implemented `section simplify-metadata` command writes a separate candidate,
leaving its source unchanged. Verify logical content, catalog values, source
evidence, links, protection and restoration before applying an exact reviewed
refresh with an external recovery backup. Earlier Git history and recovery
copies remain; this migration does not authorize a commit, push or release.

Status: applied and verified locally. The migration changed 33 notes and the
passive capability marker while preserving 53 logical files, 33 concepts, four
Projects and 12 Repository records. Source evidence, identities, catalog values,
links, restoration and idempotence checks passed. Note header bytes fell from
44,389 to 22,266, a 49.8% reduction. All 815 tests passed without skips, including
real age encryption.

The installed plugin `0.2.4+codex.20260922191756` matches its build artifact.
Export and readable vault agree; private recovery backups remain outside Git.
Git HEAD/index are unchanged, and no commit or push was performed. See
[the profile and workflow](../canonical-context.md#concept-profile).
