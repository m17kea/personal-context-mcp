---
type: Decision
title: Keep offline OKF knowledge in the plugin
description: Bundle pinned upstream format knowledge and the local profile while personal output retains user context.
status: accepted
sources:
  - id: plugin-format-choice
    resource: docs/decisions/0031-plugin-owned-offline-format.md
    title: Plugin-owned offline format decision
---
# Plugin-owned offline format knowledge

The owner requested that the plugin's memory skill own reusable OKF instructions
and contain enough upstream knowledge for ordinary memory work without internet
access. PC-056 packages the complete pinned OKF v0.2 specification, Apache-2.0
license and provenance/hash record with the existing Personal Context profile.

Source: [Owner request and implementation boundary](../../docs/decisions/0031-plugin-owned-offline-format.md), 2026-09-22.

Keep upstream rules separate from local extensions. Visible Source lines are an
explicit departure from upstream footnote attribution; minimal structural
validation is not full OKF conformance. Review version, license, source hashes,
examples and validation when upgrading, rather than fetching during memory work.

Personal-context retains user facts, actual synchronization/retention/context
preferences, evidence and stable identities plus a minimal plugin prerequisite.
It does not own the plugin's format manual. This introduces no runtime schema or
capability change. Implementation, offline packaging and the approved one-note
cleanup are verified locally. All 817 tests passed without skips; relocated
resource/hash checks, network-disabled validation and independent offline
create/update examples passed. Preferences, source evidence, links, identities
and logical counts remain intact. Exact restore, vault/export agreement and
installed package/cache verification passed. Git HEAD/index are unchanged;
changes remain local, uncommitted and unpushed.
