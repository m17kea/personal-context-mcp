# Archive backup and recovery

PC-009 requires both protected storage and demonstrated recovery. A backup is useful only if the archive **and its matching identity** survive independently of the original computer and can be recovered. Encryption protects confidentiality; separate copies and restricted deletion protect availability.

The owner selected local storage, a separate permission-protected age identity, live archive retention until explicitly deleted, and Git recovery. On 2026-09-19 the owner clarified that encryption is needed for sensitive data, not ordinary chats. The revised MVP uses the private `personal-context` repository for readable ordinary knowledge/sources and encrypted sensitive or unclassified records, with Git commits providing retained versions. A third repository or additional backup service is not required. See [the Git-history recovery decision](decisions/0004-git-history-recovery.md) and [selective-encryption design](../.okf/context/memory/onboarding.md#selective-encryption).

Stable-path synchronization, classification-gated mixed exports and curated OKF encryption remain planned. The current implementation exports fully encrypted archive snapshots; its commands and tested local recovery are documented in [project-memory.md](project-memory.md). Snapshot publication currently requires Linux. No archive remote, offsite upload, backup scheduler or independently recovered key copy is configured or verified by this prototype. Creating a second directory on the same disk does not establish disaster recovery.

## Proposed operating policy

For the MVP, classify before Git object creation and encrypt sensitive/unclassified records. Commit consistent versions in the private context repository, push to its verified private remote, and test recovery from a fresh clone using an independently recovered key for protected records. Git history retains committed versions; only a successful remote push establishes the off-device copy. Capture status and commit/push status must remain visible so uncaptured or unsynchronized data is not mistaken for recoverable data.

An additional independent copy, such as an unplugged external disk, can later protect against loss or deletion of the remote account. It is optional additional resilience, not a separate-repository requirement. Multiple directories or branches on the same device do not provide that independence. AWS is optional.

The proposed recovery target is at most 24 hours of lost captured data, with a verified daily remote update and catch-up after an offline period. Proposed restore target: one working day once a trusted replacement computer is available. Neither is a configured guarantee. Alert on a failed run or a last verified offsite copy older than the target; unchanged healthy runs should stay quiet. Report capture gaps separately: a successful backup cannot recover messages never captured.

## What to copy and verify

The current snapshot export covers the encrypted event archive, including encrypted capture receipts and specification proposals already stored there. The snapshot contains only `archive/.recipient`, archived age files and a manifest with the format, public recipient, retention and checksums; filenames and metadata still reveal counts, sizes and timing. Do not recursively copy the parent directory: it may contain plaintext review drafts, operational metadata or other private material. The snapshot excludes the private identity, OAuth credentials, Codex transcripts, health directory, plaintext previews and machine-specific configuration. Keep recovery instructions and any private enrollment notes separately protected.

Take a consistent snapshot using the archive's locking rules; do not treat an interrupted copy as complete. Preserve unique snapshot identities. Verify the inventory, sizes and hashes after creation and again after retrieving the destination copy. A future transport adapter should record destination, snapshot ID, object/version IDs, completion time and verification outcome without exposing message text. It should upload a completion record only after all objects are present, retry idempotently, and never mirror local deletion automatically into backups.

Hashes detect accidental corruption. If an attacker can replace both files and their manifest, those hashes do not establish authenticity or completeness. Preserve the expected manifest digest through a separately trusted channel; a future signed manifest or protected offsite receipt can make that practical. age validates encrypted payload integrity during decryption, but public-key encryption does not authenticate who created an event. Neither a successful upload nor a matching download checksum proves that the recovery identity can decrypt it.

## Recover the identity separately

The local age identity is a plaintext secret protected by filesystem permissions. Keep a recovery copy in a trusted password manager with independently recoverable access, or on an encrypted removable device stored offsite. A second offline recovery copy reduces dependency on one account or device. Keep its unlock secret and recovery instructions available after loss of the computer; do not store them only on that computer or alongside an unprotected identity.

Do not put the identity in either Git repository or in the normal archive backup. A dedicated recovery principal may retrieve ciphertext, but the routine uploader must never receive the age identity. Record the public recipient/fingerprint with the recovery instructions so the correct key can be selected without exposing it. Test a restored key copy; checking that its file exists is insufficient.

Losing every usable identity copy makes retained ciphertext unrecoverable. Key rotation cannot revoke a stolen key's access to historical backups or retract material already decrypted. Recipient migration and key rotation remain unimplemented; preserve matching historical identities until the corresponding retained backups are deliberately retired.

## Git with encryption

A private Git remote stores ordinary content readably under the selected policy, while sensitive/unclassified records need encryption **before staging and Git object creation**. Keep the running archive and sensitive decrypted views outside Git. Git itself does not provide encryption, and neither a clean filter nor `.gitignore` is the only barrier to sensitive plaintext entering history. The private age identity must never enter Git, including a private repository.

The recommended layout separates curated knowledge from source records within `personal-context`, and distinguishes ordinary readable records from protected ciphertext. Export only changed records to stable paths, preserving ciphertext bytes for unchanged encrypted records, and commit a consistent inventory and manifest without sensitive metadata. Git commits then provide historical snapshots without repeated snapshot-directory trees. Preserve user edits and use a narrowly scoped export boundary; private configuration, health directories, sensitive review drafts and keys are excluded. This synchronization contract and curated OKF encryption are planned, not implemented.

The existing export command remains usable: validate an entire snapshot and copy only its allowlisted ciphertext and public recovery metadata into a new `snapshots/<manifest-sha256>/` directory. Its destination may be `personal-context` or another designated private checkout separate from the public implementation repository. Export preparation, local commit and remote push are distinct operations; exact commands and activation status belong in [project-memory.md](project-memory.md).

The earlier separate archive-backup repository recommendation was organizational: it can help when archive access, retention or repository growth differs from curated knowledge. Those differences do not require a third repository for the current MVP. The separate local repository already used for recovery testing remains an implementation artifact; this design change neither migrates nor deletes it. Never place captured conversations in the public implementation repository. Use non-sensitive repository names and commit messages; age does not hide Git commit metadata or the visible inventory.

Reuse the original encrypted event bytes across snapshots. Git's content-addressed object store can reuse identical blobs even when different snapshot paths reference them. New encrypted events and changed manifests add objects, and history continues growing. Re-encrypting the whole archive for every snapshot would produce different ciphertext and lose that exact-content reuse. See [Git's object model](https://git-scm.com/book/en/v2/Git-Internals-Git-Objects).

Git history provides recoverable committed versions but is not append-only storage: authorized users can rewrite refs or delete a remote repository. Restrict force pushes and deletion where the selected host supports it, and keep remote-account recovery independently accessible. An optional independent copy can protect against account or administrator failure. For recovery, retrieve the recorded commit and exported inventory, verify them against a separately trusted receipt, then decrypt outside Git using the off-device key backup. History cannot recover uncaptured or uncommitted records; a remote also cannot recover unpushed commits or a lost age identity.

Deleting a snapshot in a later commit leaves its ciphertext in history. Retention cleanup may require deliberately rewriting history, and cannot erase existing clones or copies held elsewhere. This is a property to explain before choosing Git retention; [GitHub's sensitive-data removal guidance](https://docs.github.com/en/authentication/keeping-your-account-and-data-secure/removing-sensitive-data-from-a-repository) documents those limits. No history rewrite or remote deletion is part of routine backup export.

## Optional AWS destination

S3 is an optional alternative or additional storage adapter. It is not required for the Git design. Upload age ciphertext from the local computer; AWS does not need its decryption identity. Before provisioning, select the account, region, cost limit, authentication method and finite backup retention.

- Enable all four Block Public Access settings for the dedicated bucket and review account-level settings. Disable ACLs and use explicit IAM/bucket policies. AWS documents these controls in [S3 security practices](https://docs.aws.amazon.com/AmazonS3/latest/userguide/security-best-practices.html) and [Block Public Access](https://docs.aws.amazon.com/AmazonS3/latest/userguide/access-control-block-public-access.html).
- Require TLS in the bucket policy. Follow AWS's [transport-condition guidance](https://docs.aws.amazon.com/AmazonS3/latest/userguide/amazon-s3-policy-keys.html), including its service-principal caveat if AWS service integrations are introduced.
- Use short-lived credentials: an interactive federated login initially, and a separately designed role-based flow for unattended operation. Restrict the uploader to its prefix and necessary upload operations, without delete, retention-bypass, policy-editing or account-administration permissions. Use a separate restore identity for version listing and retrieval, with independently recoverable MFA. This applies AWS's [temporary-credential and least-privilege guidance](https://docs.aws.amazon.com/IAM/latest/UserGuide/best-practices.html).
- Enable [S3 Versioning](https://docs.aws.amazon.com/AmazonS3/latest/userguide/Versioning.html) and retain exact version IDs in private backup receipts. Versioning preserves older versions after ordinary overwrites or delete markers; a principal able to delete versions can still destroy them.
- Consider **Object Lock governance mode** for a finite recovery window, with bypass permission absent from the laptop and routine uploader. Governance allows an explicitly privileged recovery administrator to override retention. Compliance mode prevents shortening retention or deleting protected versions even through ordinary root-account access; do not enable it without an explicit retention decision. Lock applies per version, and delete markers can still hide protected versions. Restore must retrieve the recorded versions. See [Object Lock modes](https://docs.aws.amazon.com/AmazonS3/latest/userguide/object-lock.html) and [governance bypass](https://docs.aws.amazon.com/AmazonS3/latest/userguide/object-lock-managing.html).

Server-side S3 encryption adds another layer; client-side age remains the confidentiality boundary. If customer-managed KMS keys are later selected, their authorization, deletion protection and recovery become additional dependencies. A separate AWS backup account can reduce shared administrative failure, but does not replace an independent offline copy or key recovery.

## Restore drill

Run a drill after the first offsite backup, after changes to keys or storage, and quarterly thereafter; these are proposed operational checks, not scheduled jobs. Use a fresh protected directory on a trusted replacement environment, outside Git. Keep restored capture paused until paths and project enrollment have been reviewed.

1. Retrieve a recorded snapshot through the restore identity, independently of the original laptop's credentials. Also exercise recovery when its normal login/MFA device is unavailable.
2. Obtain the age identity from its separate recovery location. Restore it with owner-only permissions, outside the archive and both repositories.
3. Validate the downloaded inventory against the separately trusted expected digest. Restore to a new destination, preserving the live archive.
4. Decrypt and parse every archived event locally without printing message bodies into logs. Confirm expected record counts and selected private evidence. A synthetic round trip tests the software; decrypting an actual retrieved backup with the recovered identity tests that backup.
5. Record snapshot ID, counts, result and elapsed recovery time in a private, content-free drill receipt. Check reported capture gaps. Review paths and retention before explicitly resuming capture.

A drill using a second directory on the original machine tests the restore code but leaves device-loss, independent-key and offsite-access recovery unproven.

## Deletion and limitations

Changing an ordinary item to sensitive protects future exports but leaves its earlier plaintext in Git history and other clones. Report that exposure; history rewriting is a separate deliberate remediation. Ordinary deletion has the same historical-copy limitation. The existing fully encrypted archive is not automatically decrypted or rewritten to adopt selective export.

Until-deleted **live archive** retention does not select immutable **backup** retention. Choose a finite recovery window explicitly before enabling locks. A requested deletion may remain recoverable in historical snapshots until their retention expires; compliance retention prevents ordinary early removal. Show that delay and ensure expiry covers noncurrent versions as well as current objects. Keep deletion handling separate from backup upload authorization.

The prototype does not implement cloud transport, backup expiry, deletion propagation, durable erasure tombstones, signed manifests, key recovery automation or scheduled drills. Restoring or replaying old data can reintroduce a deleted event. Keep capture paused and resolve deletion scope before restoring such snapshots. Host transcripts and derived plaintext files require their own protection and deletion procedures.
