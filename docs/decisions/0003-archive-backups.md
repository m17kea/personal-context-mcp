# Encrypted archive backups

Date: 2026-09-10. Requirements: PC-009, PC-010, PC-019.

The separate-repository recommendation below is historical. The [2026-09-18 design review](0004-git-history-recovery.md) recommends using the private context repository's Git history for the MVP. Existing snapshots and the completed local drill remain valid.

The owner asked for safe recovery of the local archive and raised Git with encryption as a destination. The implementation now supports ciphertext snapshots and an explicit Git export/import boundary. Encryption precedes Git object creation; the running archive, identity, enrollment configuration and plaintext review material stay outside the backup repository.

When asked for a repository-layout recommendation, the assistant recommended a separate private backup repository, preserving `personal-context` for curated knowledge. This is the chosen local prototype layout, not a claim that a remote host or offsite service has been selected. No AWS resources or immutable retention were selected. Live archive retention remains until explicitly deleted.

Snapshots include encrypted event records, their public recipient binding and a versioned inventory. Each restore decrypts and validates every event in memory before publishing a new directory. A separately retained expected manifest digest can detect inventory replacement; age integrity does not prove authorship or full capture coverage. Existing destinations and active capture configuration are preserved.

A local real-archive restore drill and a fresh local Git clone/import/restore demonstrate that the current identity can recover the current snapshot. A separate local backup repository now holds the explicitly allowlisted encrypted snapshot and a static recovery note. Device-loss recovery still requires an off-device copy and an independently recovered identity. Recommended key recovery uses a trusted password manager or separately protected offline media. No independent key backup or remote push is claimed.

Git history is useful for versions but cannot protect against deletion of the entire remote or every clone. Historical snapshots can reintroduce deleted events. Backup expiry, erasure tombstones, signed manifests and a quiet scheduled backup monitor remain future work.

The seven project capture handlers were reviewed individually through Codex's normal hook UI and verified trusted. This supersedes the earlier pending-trust status in decision 0002; capture completeness and compatibility gaps remain explicit.
