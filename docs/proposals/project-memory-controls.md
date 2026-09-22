# Requirement proposal: project-memory-controls

Status: draft. Review of this proposal does not accept or implement its requirements.

Specification baseline (SHA-256): `52198b539b29eae5c7ce0b46cfbb4463cac634496308eb920b07ceeea782aba1`.

Source references remain in the private proposal record.

## PC-017: Report project capture coverage

Expose captured sources, observed gaps and unfinished operations so a user can assess project-memory completeness.

Acceptance criteria:

- Filter by the enrolled project before reading transcript bodies.
- Repeated supported source revisions do not duplicate stored events.
- Interrupted or unsupported capture produces a visible status gap.

## PC-018: Review distilled specification proposals

Keep captured evidence private while presenting a sanitized specification proposal for exact-content review.

Acceptance criteria:

- Retain provenance only in the encrypted candidate record.
- Reject a proposal whose source evidence is missing.
- Require the reviewed content hash and current specification baseline before creating a public draft.
