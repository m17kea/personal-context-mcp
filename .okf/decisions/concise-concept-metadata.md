---
type: Decision
title: Keep concept metadata concise
description: Preserve operational identity and source evidence while making descriptive context readable.
status: accepted
sources:
  - id: concise-metadata-choice
    resource: docs/decisions/0030-concise-concept-metadata.md
    title: Approved concise-metadata design
---
# Concise concept metadata

The owner approved the recommendation recorded in PC-055: retain one stable
identity and useful operational fields, derive section/profile from path/store,
and put preferences, inventories and observations in readable body sections.
Keep explicit sensitive markers, repository recovery values, project membership,
ownership, relations and sources. Preserve unique evidence before removing known
bookkeeping; unknown data and authored content survive.

Source: [Owner-approved metadata decision](../../docs/decisions/0030-concise-concept-metadata.md), 2026-09-22.

`concise-metadata-v1` requires canonical OKF. Existing notes need a separate
candidate and verified restoration before an exact reviewed refresh with an
external backup. Do not partially delete fields in an older declared profile.
The implementation, local migration and installed-plugin refresh are verified.
All 815 tests passed without skips, including real age encryption. Source evidence,
identities, catalog, links and logical counts are preserved; restoration and
idempotence passed. Note headers are 49.8% smaller. Export and vault agree, with
recovery retained outside Git and unchanged Git HEAD/index. No commit or push
was performed; this does not establish a public release.
