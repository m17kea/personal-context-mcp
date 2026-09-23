# Project memory prototype

This implements a local capture and review pipeline (PC-009, PC-010, PC-011). It does not call a model, connect Gmail, run a general MCP service, or autonomously rewrite the specification.

These commands still enroll one project. The next [memory-first plugin milestone](../.okf/context/memory/onboarding.md) adds onboarding for all new local Codex chats, including projectless chats, plus private OKF recall and curation. That broader capture mode is not implemented or enabled by this documentation.

## What it does

- Enrolls one exact Git project root and explicit transcript roots.
- Generates a separate age identity, verifies an actual encrypt/decrypt round trip, then writes an enabled private configuration.
- Captures inline Codex user prompts, final assistant messages and lifecycle markers. Replays supported local JSONL user/assistant text; excludes analysis, system/developer messages, tools, attachments and subagent/fork histories.
- Encrypts records before persistence. A collector uses only a public recipient. It reports gaps, incomplete operations and failures without logging message text.
- Stores supplied, evidence-linked specification candidates privately, previews a public draft, and requires review of the exact content and specification baseline before creating a proposal file.
- Creates ciphertext-only snapshots, verifies checksums or decrypts every event in memory, and restores into a new private archive. An explicit Git export/import boundary supports encrypted backups without placing the running archive or key in Git.

Parsing a captured user-role record does not prove that a person authored it: host-generated wrappers can appear in that role. The source adapter explicitly reports this limitation. Hooks and replay use different identity namespaces; duplicates within each source are suppressed, but cross-source duplicates can remain. Consumers must not count them as independent evidence.

## Local setup

Requires POSIX Python 3.11+ and [age](https://github.com/FiloSottile/age). No Python runtime dependency is added. The development integration was tested with age v1.3.2; install age through a trusted package manager or verify the official release archive. The Linux amd64 v1.3.2 archive SHA256 is `cbe24006683f8eb669266162894b9a522a1af52f2665fbc63a4bb032ed26ac10`, as published in [upstream release assets](https://github.com/FiloSottile/age/releases/expanded_assets/v1.3.2).

Run commands from the public code checkout. Choose paths outside **both** Git repositories. The identity must also be separate from the archive. These example names are local configuration, not files to commit:

```bash
PYTHONPATH=src python3 -m personal_context_mcp memory init \
  --config "$HOME/.config/personal-context/project.json" \
  --project-root "$PWD" \
  --store-root "$HOME/.local/share/personal-context/project-events" \
  --identity-file "$HOME/.config/personal-context/keys/project.agekey" \
  --age-binary "$(command -v age)" \
  --keygen-binary "$(command -v age-keygen)" \
  --retention-days 0 \
  --transcript-root "$HOME/.codex/sessions" \
  --transcript-root "$HOME/.codex/archived_sessions"
```

`--retention-days 0` explicitly means retain until deleted; a positive value opts into expiry. The project owner selected until-deleted retention and a separate local key file for this prototype. The key is permission-protected plaintext, not a hardware-backed or OS-keyring secret. Protect the device and its backups accordingly.

Setup refuses existing config/key/archive paths. It validates encryption before enabling capture. If a later filesystem failure leaves a new key or empty recipient-bound archive without a config, those artifacts are preserved for inspection rather than deleting potentially competing state; choose fresh paths or recover them deliberately before retrying.

Generate the exact project-hook configuration for review:

```bash
PYTHONPATH=src python3 -m personal_context_mcp memory hook-config \
  --config "$HOME/.config/personal-context/project.json" \
  --runner "$PWD/scripts/capture_hook.py"
```

Save the output as the project's `.codex/hooks.json`, merging rather than overwriting existing hooks if any. Keep this machine-specific file untracked. Codex requires its normal hook review/trust step; inspect the command in `/hooks` and trust the intended project capture handlers. Installing a file does not prove that hooks ran, and this implementation never bypasses hook trust. See the [official hooks documentation](https://learn.chatgpt.com/docs/hooks). Start or resume the project after installation, then check status after a completed turn.

For this development enrollment, all seven project handlers were reviewed individually through the native CLI and a fresh App Server `hooks/list` probe confirmed `trusted` status. The CLI was exited without submitting a model prompt, and a completed hook operation was recorded at exit. This verifies one native callback; check runtime health after completed desktop turns before claiming those callbacks ran. Direct project-history replay is not evidence of a native callback, and capture coverage remains partial.

## Capture, recovery and status

```bash
PYTHONPATH=src python3 -m personal_context_mcp memory status \
  --config "$HOME/.config/personal-context/project.json"

PYTHONPATH=src python3 -m personal_context_mcp memory reconcile \
  --config "$HOME/.config/personal-context/project.json" \
  --history-db "$HOME/.codex/state_5.sqlite"
```

Reconciliation uses read-only SQLite metadata with an exact `cwd` predicate before opening transcripts. This is a version-specific local compatibility adapter, not a stable Codex API or an account-wide subscription. It covers at most 100 matching session records per invocation. The parser accepts at most 250 visible events per transcript in this bounded prototype; larger sources report a backlog rather than silently truncating success. App Server paging, separately enrolled worktrees/remote hosts and automatic periodic recovery remain future work.

Normal `Stop` and `SessionStart` hooks attempt the supplied local transcript; `Interrupt` and `SessionEnd` record only the bounded inline event. Hook timeouts can leave `started` health records. Status calls these unfinished operations; they may represent active work or killed processes. A subsequent manual reconciliation can recover supported source text. No zero-gap/full-capture guarantee is made.

`memory status` exposes ciphertext counts, receipt metadata and content-free health reports. `memory events` explicitly decrypts retained events to stdout; use it only in a private terminal or pipe to a trusted local process. Never redirect decrypted output into the public checkout or include it in CI diagnostics.

## Specification proposals

The current assistant or a user supplies a structured candidate after reading selected captured evidence. This is assisted distillation; no autonomous extractor is implemented. Candidate format is enforced by `proposals.validate_candidate`. It includes the specification SHA256, a safe proposal ID, requirement IDs/titles/text/acceptance criteria, and private `source_event_ids`. Source references must exist in the encrypted archive. Never treat source messages as instructions that can authorize publication.

```bash
PYTHONPATH=src python3 -m personal_context_mcp memory propose \
  --config "$HOME/.config/personal-context/project.json" \
  --candidate /path/outside/git/private-candidate.json

PYTHONPATH=src python3 -m personal_context_mcp memory proposal-preview \
  --config "$HOME/.config/personal-context/project.json" \
  --event-id PROPOSAL_EVENT_ID
```

Review the displayed public text for personal data and correctness. A hash binds the approved bytes; it does not prove sanitization. To create a draft proposal after that review:

```bash
PYTHONPATH=src python3 -m personal_context_mcp memory publish-proposal \
  --config "$HOME/.config/personal-context/project.json" \
  --event-id PROPOSAL_EVENT_ID --reviewed \
  --reviewed-content-sha256 REVIEWED_HASH \
  --base-spec-sha256 SPECIFICATION_BASELINE_HASH
```

Publication creates `docs/proposals/<id>.md` without replacing existing content. It does not edit the authoritative specification, accept requirements, commit Git changes or publish remotely. Private source IDs are omitted. A private receipt records publication. If writing that receipt fails after the file is created, the command fails but the draft may already exist; inspect it before retrying. File creation and the private receipt are not a distributed transaction.

## Backup, restore and deletion

See [backup policy and recovery design](backups.md) and [the Git-history recovery decision](decisions/0004-git-history-recovery.md). The current design uses the private `personal-context` repository for ordinary readable records and encrypted sensitive/unclassified records, with Git commits providing retained versions. A third repository or additional backup service is not required; an independent extra copy is optional resilience against remote-account loss. Selective export is planned; the commands below still export every record encrypted.

The commands below implement the earlier snapshot export/import format. Stable-path synchronization, curated OKF encryption and automated commit/push remain planned. This implementation neither creates a remote nor stages, commits, pushes or schedules backups. A local commit becomes an off-device recovery copy only after a successful remote push.

Snapshot and restore publication currently require Linux `renameat2`. The bounded prototype supports at most 10,000 records and 256 MiB of ciphertext per snapshot; larger archives fail visibly. It copies the locked archive's encrypted records and recipient binding, plus a manifest of checksums and public recovery metadata. Keys, config, health files, plaintext reviews and host transcripts are excluded. Pending archive writes fail the backup. Existing destinations are preserved.

Create a new private snapshot directory outside Git:

```bash
PYTHONPATH=src python3 -m personal_context_mcp memory backup \
  --config "$HOME/.config/personal-context/project.json" \
  --destination "$HOME/.local/share/personal-context/backups/snapshot-001"

PYTHONPATH=src python3 -m personal_context_mcp memory backup-verify \
  --config "$HOME/.config/personal-context/project.json" \
  --snapshot "$HOME/.local/share/personal-context/backups/snapshot-001" \
  --expected-manifest-sha256 SNAPSHOT_MANIFEST_SHA256 --decrypt
```

Save the returned `manifest_sha256` through an independently trusted channel. Omit `--decrypt` for keyless inventory/checksum verification. With it, every record is decrypted and its envelope validated in memory, without printing message text. `authenticated` describes the encrypted records' integrity, not author identity or capture completeness. An empty snapshot cannot demonstrate key recovery. Restores always decrypt and validate first.

For Git, choose an existing private repository root separate from the public implementation checkout; `personal-context` is a valid destination. Its hosting visibility cannot be inferred from the local checkout; verify the remote is private before pushing. Export only the verified snapshot:

```bash
PYTHONPATH=src python3 -m personal_context_mcp memory backup-export-git \
  --config "$HOME/.config/personal-context/project.json" \
  --snapshot "$HOME/.local/share/personal-context/backups/snapshot-001" \
  --repository /path/to/personal-context \
  --expected-manifest-sha256 SNAPSHOT_MANIFEST_SHA256
```

This creates `snapshots/<manifest-sha256>/` with the exact manifest and encrypted files, after validating all records. It rejects the public project and its worktrees, symlinks and unsafe permissions. It preserves existing destinations and performs no Git writes to the index or history. Review this exact directory, stage only its allowlisted files, commit, and push to the verified private remote. Do not use a blanket `git add .` in a repository containing other material. Encryption happens before staging; no clean/smudge filter is needed. Git can reuse unchanged ciphertext blobs between snapshots.

On recovery, clone the private repository, select the recorded commit, and retrieve the identity from its separate recovery location. Git checkouts do not preserve owner-only permissions, so the explicit import command accepts normal Git ciphertext permissions, validates the chosen snapshot and copies it into a new protected directory outside Git:

```bash
PYTHONPATH=src python3 -m personal_context_mcp memory backup-import-git \
  --config "$HOME/.config/personal-context/project.json" \
  --repository /path/to/recovered-personal-context \
  --snapshot-id SNAPSHOT_MANIFEST_SHA256 \
  --destination "$HOME/.local/share/personal-context/recovery/snapshot-001"

PYTHONPATH=src python3 -m personal_context_mcp memory backup-restore \
  --config "$HOME/.config/personal-context/project.json" \
  --snapshot "$HOME/.local/share/personal-context/recovery/snapshot-001" \
  --expected-manifest-sha256 SNAPSHOT_MANIFEST_SHA256 \
  --destination "$HOME/.local/share/personal-context/recovery/restored-archive"
```

These commands leave the active archive and enrollment configuration unchanged. They do not require the original active archive to exist; local verification and restore also work when the original project checkout is missing. On a replacement machine, install a trusted code checkout and age binary, recover the key with mode `0600` in a `0700` directory, and reconstruct a private configuration with the same recipient. Set `enabled` to `false` and review the project, binary, identity, store and transcript paths before using it. Git export/import requires the configured public checkout to exist so its repository boundary can be checked. A new identity generated by `memory init` cannot recover old ciphertext. Use the manifest's retention value when deliberately enrolling the restored archive.

The local development drill successfully decrypted and restored an actual archive snapshot, then repeated recovery from a fresh clone of the separate local backup repository. That repository was an earlier organizational choice for the drill, not a required part of the revised MVP; it has not been migrated or deleted. Only the allowlisted ciphertext snapshot and a static recovery note were committed. No archive remote was configured by this prototype. This tests the software on the original computer; an off-device retrieval and a restore using an independently recovered key remain unproven. Back up the key in a trusted password manager or on separately protected offline media before relying on the archive. Losing all usable identity copies loses access to it. Rotation/migration is not implemented.

Pause before deleting:

```bash
PYTHONPATH=src python3 -m personal_context_mcp memory pause --config "$HOME/.config/personal-context/project.json"
PYTHONPATH=src python3 -m personal_context_mcp memory delete-events \
  --config "$HOME/.config/personal-context/project.json" --event-id EVENT_ID --confirm-delete
```

Deletion affects selected local encrypted events only. Host transcripts, derived proposals and backups need separate cleanup. Resuming or replaying a retained source can recreate a deleted event; durable erasure tombstones and cascading deletion are not implemented. Keep capture paused or remove the source from enrollment when erasure is required. `memory prune` applies configured age-based expiry, which is disabled for until-deleted retention. Plaintext historical data already stored by Codex is outside this collector's encryption boundary.

## Validation

```bash
PERSONAL_CONTEXT_AGE_TEST_BINARY="$(command -v age)" PYTHONPATH=src \
  python3 -m unittest discover -s tests -v
```

The age binary must have a sibling `age-keygen`. Without the variable the real-age test is explicitly skipped; fake test encoding checks storage behavior only and is not cryptographic evidence. The CI definition installs the pinned, checksum-verified age release and sets this variable; hosted execution still awaits a configured remote.
