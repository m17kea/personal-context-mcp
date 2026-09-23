---
type: Decision
title: Git history supplies the MVP recovery versions
description: One private context repository retains sources and knowledge; Git supplies versions and a third backup repository is optional.
status: draft
tags: [architecture, storage, recovery]
generated:
  by: codex/okf-memory-v1
  at: 2026-09-19T08:04:22Z
sources:
  - id: design-review
    resource: "docs/decisions/0004-git-history-recovery.md"
    title: Git history recovery design review
---
# Recovery design

The revised recommendation is a public code repository plus one private context
repository holding curated knowledge and retained source records.
Git commits provide historical versions; a verified push provides an off-device
copy. A third repository is optional. The recovery identity stays outside Git
in the owner's separately configured password manager.[^design-review]

This is a design revision, not a completed migration. The current exporter uses
snapshot directories, and stable-path synchronization, curated OKF encryption
and unattended commit/push remain unimplemented. Preserve existing archives
and snapshots. Do not infer remote setup or successful key backup from the
design recommendation.[^design-review]

The subsequent [memory-first decision](../context/memory/decisions/memory-before-email.md) records the
owner's selective-encryption clarification: ordinary chats and concepts may be
readable in private Git; sensitive/unclassified records use encryption. This
supersedes blanket encryption as the future design, without changing existing
encrypted archives.[^design-review]

See the [authoritative design note](../../docs/decisions/0004-git-history-recovery.md)
and [current operations](../../docs/project-memory.md).

[^design-review]: Git history recovery design review, 2026-09-18.
