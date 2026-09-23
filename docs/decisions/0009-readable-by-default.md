# Readable ordinary files and selective sensitive Git exports

Date: 2026-09-19. Requirements: PC-009, PC-019, PC-022, PC-023, PC-029.

## User choice

The owner corrected the storage baseline: most context should **not** be
encrypted. Ordinary readable files should remain readable, with encryption
applied only to sensitive files on the way into Git. This reinforces the choice
of OKF as the dominant private repository structure.

The confirmed sensitivity policy is explicitly marked private content, plus
financial, medical and intimate details. Credentials and private keys stay out
of Git in either representation. The earlier recommendation to encrypt all
unclassified content is superseded for new selective exports; the owner did not
select universal encryption as the normal knowledge format.

Sensitive Markdown must still be readable locally outside Git. Retention until
explicit deletion, separate key recovery, selected cloud processing and the
separation between public implementation and private context remain unchanged.

## Implementation choices

Use file-level export from protected local sources into the private context
checkout. Eligible ordinary text is the default. Markdown concepts retain their
normal OKF category paths; ordinary JSON and other supported text also stay
readable. Encrypt positively identified sensitive files beneath
`_system/protected/`, including associated names or metadata that would reveal the
same details. A generic discussion of these subjects is not automatically a
sensitive personal disclosure.

Apply local source rules and review to exact content revisions. Changed bytes or
policy invalidate prior review. Explicit sensitive labels take precedence and
cannot be silently downgraded. Related conversation Markdown, evidence JSON and
derived concepts must not expose details protected in another representation.
Hold ambiguous, unreadable or unsupported inputs locally with visible omissions,
instead of turning uncertainty into a blanket encrypted export. Exclude sources
containing credentials or private keys even from encrypted output; reviewed
redacted copies may be exported separately.

Rules and pattern matching have limits. They do not prove complete understanding
of financial, medical or intimate details, and a clean scan is not a guarantee.
This change does not use or authorize a cloud classifier. Future assistance must
respect the existing model/source processing policy.

Preserve the legacy encrypted checkpoint for recovery. Its encryption does not
make every original file sensitive. An explicitly selected local restore can
pass through the new policy and produce readable files without rewriting that
checkpoint or claiming the older archive has already been fully curated.

## Acceptance and boundaries

Exercise readable ordinary Markdown and JSON, explicit private labels, each
sensitive category, credential exclusion, held unsupported inputs, changed file
revisions, and related metadata. Verify that sensitive Git exports restore as
readable local Markdown, ordinary files retain useful Git diffs, and authored
content is preserved on repeated export. Preserve the old snapshot bytes.

Public code and fixtures remain synthetic. A successful manual export is not
evidence of complete semantic classification, automatic chat capture, background
sync or a verified remote push. New sensitivity labels protect future exports;
they cannot retract plaintext already present in old Git commits or other clones.
Report those limits and keep history removal separate from normal export.

See [privacy and storage](../privacy-and-storage.md),
[the memory-first design](../../.okf/context/memory/onboarding.md), and
[the specification](../specification.md).
