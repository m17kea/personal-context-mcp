# Use Git history for MVP recovery

Date: 2026-09-18. Requirements: PC-001, PC-009, PC-010, PC-019.
Status: revised design recommendation following the owner's challenge to the extra backup repository. This records the proposed simplification; it does not claim a storage migration or remote configuration.

Update 2026-09-19: the two-repository recommendation remains. The subsequent [memory-first decision](../../.okf/context/memory/decisions/memory-before-email.md) replaces blanket encryption with readable ordinary records and encrypted sensitive/unclassified records. The original recommendation below records the earlier design; the current exporter still encrypts every record.

The public implementation repository and private context repository remain separate. The MVP can keep encrypted curated knowledge and retained source events in different namespaces within the same private `personal-context` repository. Git commits supply coherent historical versions; a third repository and a separate backup service are not required to provide those versions.

The earlier separate archive repository was an organizational recommendation for different readers, retention policies or storage growth. Those concerns can justify splitting later. They do not require a split for the current single-owner MVP, and another repository under the same account would not independently protect against losing that account.

The proposed sync pipeline is: capture locally, encrypt before Git staging, update only owned ciphertext paths and a consistent manifest, commit, then push to the designated private remote. Preserve existing ciphertext for unchanged records. Use stable opaque paths; commit history supplies old inventories, so repeated full snapshot directory trees are unnecessary. A commit can be atomic while the capture continues; the exporter still needs a consistent source inventory and retry handling. Report the last verified pushed commit separately from the last locally captured event.

Retaining only distilled OKF would not retain the conversations or email evidence from which it was derived. Include the selected encrypted source records when their retention policy requires recovery. Keep decrypted views, local runtime state, OAuth tokens and decryption identities outside Git. Store the key's recovery copy in the owner's selected external password manager; provider choice and setup status are private configuration. Selection alone does not prove key recovery has been configured or tested.

Git recovery covers committed data whose history survives in a clone or remote. It cannot recover uncaptured/uncommitted data, data never pushed after a lost local disk, a lost decryption key, or deletion of every repository copy. An independent offline or separately administered copy can be added later for those repository-loss risks. It is an optional resilience measure rather than an MVP dependency. Ordinary file deletion leaves earlier ciphertext in retained history; historical erasure remains separate work.

The implemented exporter already accepts any suitable private repository separate from the public code repository. It currently creates `snapshots/<manifest-digest>/` directories and leaves commit/push explicit. Stable-path synchronization, curated OKF encryption and unattended commit/push remain unimplemented. Existing backup data is preserved pending a deliberate migration.

References: [Git clone and versioned history](https://git-scm.com/book/en/v2/Git-Basics-Getting-a-Git-Repository), [repository backup options](https://docs.github.com/en/repositories/archiving-a-github-repository/backing-up-a-repository), [current prototype operations](../project-memory.md).
