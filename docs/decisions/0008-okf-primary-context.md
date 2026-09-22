# OKF as the primary structure of the context repository

Date: 2026-09-19. Requirements: PC-002, PC-009, PC-020, PC-023, PC-026–PC-029.

## User choice

The owner explicitly requires OKF to remain the dominant structure of the
personal-context repository and requested a scaffold aligned with that requirement.
The clarification applies to the private context repository, not to the public
plugin implementation repository.

This refines the central-store decision: the primary experience is browsing and
curating linked knowledge, not navigating a recovery archive or a JSON catalog.
The prior choices remain in force. Ordinary knowledge may be readable in private
Git; sensitive knowledge and revealing metadata stay encrypted there and readable
locally as Markdown outside Git. A new layout does not authorize declassification.

## Implementation choices

Make the private Git checkout itself an OKF v0.2 bundle. Its root `index.md` links
the persona, agents, projects, repositories, conversations, tasks and
decisions categories. Each has an index and a typed navigation concept. These
category names and concept types are an application profile, not a taxonomy
required by the upstream OKF specification. This list reflects the current
work/agent scope; [decision 0021](0021-work-agent-scope-cleanup.md) removes the
earlier dedicated OS category while preserving ordinary Projects and Repository
references.

Keep recovery runtime, snapshots and the latest-checkpoint pointer beneath
`_system/`. Provide an explicit support migration for the earlier root layout.
Leave ciphertext intact and retain snapshot payload paths so previous captures
remain recoverable. This historical layout included `_system/recovery/`; the
[plugin-owned recovery candidate](0022-plugin-owned-recovery.md) supersedes that
embedded-runtime model with a separate plugin and passive storage requirements.

The scaffold adds missing navigation and preserves authored concepts and indexes.
Repeating it must not discard user edits. Conflicting support destinations must
fail visibly rather than overwrite existing artifacts. Generic guides explain
where future ordinary concepts belong and how protected content is recovered;
they do not pretend that historical chats have been semantically curated.

Repository records, JSON lookup data and recovery metadata are supporting
representations. Curated repository purpose, project relationships, preferences,
decisions and continuity should be expressed through typed Markdown concepts and
links. Ongoing synchronization and sensitivity review remain separate work.

## Acceptance and remaining work

PC-029 requires a navigable OKF root, typed non-index knowledge documents,
preserved user content and protected metadata, with operational artifacts
subordinate to the knowledge tree. Validate synthetic new and existing layouts,
repeat scaffolding after user edits, reject unsafe or conflicting paths, and
confirm that support migration preserves snapshot bytes and recovery references.

This slice establishes structure. It does not establish automatic curation,
classification, stable-path export of imported history, continuous capture or
end-to-end voice reinstatement. See [the context format](../context-format.md) and
[migration workflow](../migration.md) for the layout, commands and current limits.
