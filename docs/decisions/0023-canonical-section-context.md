# Make section notes the authority for all current context

Date: 2026-09-21. Requirements: PC-029–PC-031, PC-045, PC-047–PC-048.
Status: owner-authorized migration applied and verified locally on 2026-09-21.

The owner asked to move all remaining durable supporting information into the
proper OKF sections, remove redundant representations, and make the plugin
operate on those sections. This follows the earlier separation of business
logic from the private store. A readable note must own its useful state, rather
than act as a summary whose authoritative values remain hidden in operational
JSON or duplicated import records.

The application profile retains OKF v0.2 and adds stable `pc_id`,
`pc_schema_version: 2` and `pc_section` metadata to section concepts. Repository
notes own complete portable catalog rows; Project notes own reciprocal repository
membership. Agent preferences and observed capability sources become agent
concepts. Source identity, name/adoption reviews, relationships and migration
fingerprints remain with their owning notes. Reference evidence does not invent
additional work Projects. Preserve unknown metadata and authored prose.

`_system/` is limited to a passive plugin requirement, selective encrypted
transport and optional typed guidance/navigation. Legacy JSON catalog/graph
indexes, source stubs, alias-like imports, receipts, pointers and checkpoint
copies are retired only after useful knowledge and provenance are reconciled.
Historical Git objects and separate recovery backups remain outside the current
projection. Removing a duplicate does not establish remote durability or erase
historical copies.

The plugin now validates and lists canonical sections, accepts reviewed complete
notes with exact revision checks, applies a bounded multi-note change with an
external recovery backup, prepares/reviews selective exports and derives a
disposable catalog adapter. Batch changes allow reciprocal Project/Repository
updates without temporarily accepting inconsistent membership. They are
recoverable sequences of file replacements, not a claim of whole-tree atomicity.
Fresh scaffolding follows the same profile; legacy stores use explicit migration.

The existing-store migration was applied with an external backup of the complete
prior store. Verification preserved stable identities and selected names, catalog
values, authored content and sensitivity, and checked schema, memberships and
links. All 662 tests passed without skips; the isolated packaged plugin restored
and re-exported the current store. Superseded current files were removed only
after that preservation work. Historical checkpoint and source-bundle copies
remain outside the current repository and in earlier Git history. Git heads and
indexes were unchanged. No release, plugin installation, commit or push was
performed. Source material remains evidence and cannot authorize execution.

These are low-level context-maintenance operations. The previously agreed
project/task interactions, task distillation, pairwise preference learning,
Gmail integration and voice continuation remain planned. See
[the canonical context guide](../canonical-context.md) for the implemented
commands and limits.
