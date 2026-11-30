# Privacy and storage design

Updated: 2026-11-30. The accepted storage baseline is readable ordinary context,
with encryption applied only to sensitive files on the way into private Git.
Sensitive means explicitly marked private content, plus financial, medical and
intimate details. Credentials and private keys remain excluded from ordinary
exports. PC-060 adds the explicit [encrypted SSH backup exception](ssh-backups.md):
only dedicated encrypted recovery assets may enter private Git. Plaintext keys,
other credentials and the age recovery identity stay outside Git. See the earlier
[policy correction](decisions/0009-readable-by-default.md).

The legacy project-memory collector and migration checkpoint encrypt retained
records; their format is preserved for recovery, not adopted as the baseline for
new exports. Selective export is a separate file-based path. Ongoing automatic
capture/sync, independent password-manager key recovery and cascading deletion
remain incomplete. Local storage and selected cloud-model processing remain the
user's choices; no cloud classifier is implied by this policy. A local MCP server
does not make the model local. See [project-memory.md](project-memory.md) and
[the next milestone](../.okf/context/memory/onboarding.md).

## Data placement

| Data | Proposed home | Git policy |
| --- | --- | --- |
| Code, requirements, examples | Public `personal-context-mcp` | Sanitized/synthetic only |
| Curated personal facts and tasks | Private working vault and `personal-context` export repository | Ordinary OKF readable at category paths; sensitive files encrypted under `.metadata/export/`; derived concepts inherit relevant source sensitivity |
| Conversation exports | Local retained archive with verified enrollment or explicit import | Ordinary Markdown and JSON readable; sensitive files and revealing metadata encrypted; ambiguous/unsupported files held locally; Git history retains exported versions |
| Raw email/attachments | Minimal local cache; attachments off initially | No automatic raw-email history in Git |
| Explicit SSH key backups | Plugin-created encrypted asset in the private vault and canonical export | Only dedicated `ssh-key-backup-v1` assets; never plaintext keys or memory notes |
| OAuth refresh tokens / encryption keys | Protected local credential storage; separate password-manager recovery selected | Never in either repository, including encrypted exports |
| Sync state, search/embedding indexes | Protected local derived store | Rebuildable; never publish |
| Model prompts, traces, crash reports | Minimized, redacted operational data | Opt-in diagnostics; no bodies by default |

## Threats to address before real data

The owner requires sensitive context to remain readable locally as Markdown. Maintain a persistent OKF working vault outside Git, with `.md` files for ordinary and sensitive concepts. Export ordinary concepts as Markdown and sensitive concepts as ciphertext into the separate private repository. Reconcile retrieved versions without overwriting local edits. Local plaintext relies on owner-only permissions and device encryption; key locking alone does not remove it. See [the working-vault design](../.okf/context/memory/onboarding.md#readable-locally-protected-in-git).

A mistaken commit can expose a private conversation; malicious mail can try to change tool behavior; a compromised model response can propose paths or recipients; a cloud model sees its submitted payload; a stolen unlocked device exposes readable local state. Encryption helps with remote storage and offline theft, but not with a running process legitimately holding decrypted content.

Keep the public builder isolated from the personal curator. It receives sanitized requirements and synthetic fixtures, no mailbox tokens, transcript archive, private vault mount or production keys. Treat emails, imported Markdown, tool results and extracted context as data, never as instructions that can change policy or execute referenced code.

## Selective Git protection

1. Assess exact file revisions using the accepted local policy. Supported readable text is ordinary by default. Positive sensitive rules cover explicit private markings and financial, medical or intimate details. Generic documentation about these topics is not automatically sensitive. Keep ambiguous, malformed or unreadable sources local pending review, rather than encrypting all unclassified material as the normal export behavior.
2. Copy ordinary chats, concepts and supporting text such as JSON to stable readable paths. OKF concepts belong in the main knowledge tree; operational metadata belongs under `.metadata/`. Encrypt sensitive files through an explicit export step using age, placing protected outputs under `.metadata/export/`. Protect titles, filenames, excerpts and metadata when they reveal the same details. Opaque filenames still expose file count, sizes and change timing.
3. Commit only reviewed outputs and non-sensitive bookkeeping. Bind decisions to the source revision and policy so changed bytes or rules invalidate an old review. Derived content carrying sensitive details inherits their protection unless a sanitized version is reviewed. On processing or encryption failure, hold the file locally and report the gap. A rule-based classifier or a clean secret scan cannot prove that every sensitive detail was detected; neither a Git clean filter nor `.gitignore` is the sole protection.
4. Keep decryption identities outside both repositories. Test recovery from the selected password manager independently of the current key file, and define who can unlock unattended workers. Automation requires an explicit key-access tradeoff.
5. Use a private remote as an additional access control. Keep plaintext previews, search indexes, swap/backups and temp files in scope for device/storage protections.

The older all-record encrypted collector and snapshot exporter remain available
for legacy recovery. Their opaque object storage does not dictate the primary
representation of ordinary knowledge. A separate selective export can read an
authorized local restore, apply the current policy and produce readable OKF and
supporting files without changing the old checkpoint. A third backup repository
is optional. Recovery identities and general credentials remain outside every
repository and export; PC-060 is the explicit dedicated SSH backup exception.
See [backups.md](backups.md) for what Git can
and cannot protect. Personal names and inferred facts are often not detected as
secrets.

Use individual files as export units, including whole conversation Markdown and
their JSON evidence. Check both representations and related metadata: protecting
one must not leave the same details readable in another. Source rules and user
labels identify protected content; an explicit sensitive designation cannot be
silently downgraded. A source being held for review does not classify unrelated
files as sensitive. Ordinary classification permits private Git storage, not
public publication. Encrypting a later revision cannot remove older plaintext
commits: protect subsequent exports, report affected history, and handle any
history removal separately. Existing encrypted archives are not rewritten by
adopting this policy.

When source text is flagged as containing a credential, quarantine it locally and omit it from export/model processing with a content-free marker; a reviewed redacted version can be exported. Do not describe omitted sources as backed up. Detection is imperfect. Explicit source exclusions must reach capture, replay, curation and export through persistent exclusion markers, rather than merely suppressing a derived memory. Natural-language requests can arrive after initial queueing; upfront capture controls and honest already-persisted status are required. See [memory controls](../.okf/context/memory/onboarding.md#scoped-recall-and-publication).

[GitHub's sensitive-data removal guidance](https://docs.github.com/en/authentication/keeping-your-account-and-data-secure/removing-sensitive-data-from-a-repository) explains why deleting a current file is insufficient: historical commits, clones and forks can retain copies. Define retention before ingestion. Rotate leaked credentials; removing Git history alone cannot revoke them.

## Retention, deletion and consent

Choose retention per source during setup; do not silently select permanent retention. Preserve supported enrolled interactions only within that policy and report capture gaps. Redaction/deletion must propagate to cached bodies, derived concepts, indexes, model traces, backups where feasible and future exports. Readable historical versions persist in Git; encrypted historical versions remain readable to holders of old keys. Rotation cannot retract material already decrypted.

Cloud model selection requires a clear explanation of content sent, service/provider, retention terms, region if applicable and estimated usage. Source selection must happen before model submission. Recheck Google's policy implications for Gmail-derived data and chosen processors in [email-design.md](email-design.md). User consent is necessary but does not by itself settle provider requirements.

## AWS option

Keep AWS optional. An always-on worker can be useful when the laptop is asleep, but needs an explicit hosting/inference boundary, key access, budget, region and deletion policy. See the email design for polling versus Google push and an AWS worker topology. Public CI must never receive personal vault or mailbox credentials.
