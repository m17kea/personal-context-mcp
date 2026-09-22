# Central personal store, readable export and recovery

The private personal-context repository is an OKF knowledge bundle for work and
agent use: goals, tasks, projects, decisions, agent setup and preferences. Start
at its root `index.md`; the linked Markdown knowledge categories are the primary
structure. Ordinary files stay readable. Sensitive Git exports and necessary
current export metadata lives under `.metadata/`. The approved [plugin-owned recovery
migration](plugin-recovery.md) removed copied runtime and its dedicated source
bundle while retaining work/agent snapshots as historical data. The later canonical
migration moved useful state into section notes and retired duplicate checkpoint
copies from the current checkout, with recovery backups retained externally. Local
application and verification are complete; no plugin installation or release is implied.
This public repository contains implementation and synthetic fixtures only.

## Current canonical workflow

Use [canonical section context](canonical-context.md) for current maintenance,
reviewed multi-note changes, selective export and migration. It makes section
notes authoritative and retires legacy catalog/graph/source copies, receipts and
checkpoints from the current projection. Necessary protected transport and the
passive plugin requirement remain. The existing-store migration is applied and
verified locally, with a complete prior-store backup outside Git and successful
isolated plugin restoration/re-export. No commit, push or installation was performed.

The following sections document the earlier recovery/import prototypes. Their
readers remain available for explicit historical recovery; they are not an
instruction to recreate old supporting directories in a canonical store.

## Accepted target: plugin-owned recovery

Personal-context may depend on the plugin's existence. Its root `AGENTS.md` must
declare the prerequisite and supported plugin/format compatibility. All executable
business logic for work and agent context belongs in the plugin's skills and
tested code. Underlying OS configuration and recovery are outside the product.
The private repository owns work OKF, declarative agent setup/preferences,
repository references, evidence and minimal encrypted
transport metadata. Rebuildable indexes and caches stay in local plugin storage
outside Git. See [decision 0020](decisions/0020-plugin-owned-operations.md)
(PC-045–PC-046).

The planned new-machine flow is to clone personal-context, obtain a compatible
plugin as declared at the root, recover the key separately, then use plugin
operations to verify and restore the readable vault and selected repositories.
Agent configuration and skill sources can remain in their registered repositories.
The approved cleanup removed the earlier OS integration, its generated
category and dedicated setup/backup artifacts. Ordinary Projects and Repository
references remain, including work about an OS; `reference` records an external
source without adding it to persona/agent configuration. The cleanup was applied
locally and remaining exports and work/agent recovery coverage were verified; see [the scope cleanup](decisions/0021-work-agent-scope-cleanup.md).
Offline work/agent recovery needs a compatible plugin release available separately,
not a runtime copied into the context repository.

The standalone plugin artifact provides the recovery prototype and read-only
`plugin status --requirement PATH` compatibility check. The exact private cleanup was approved, applied locally and verified using
the separately stored plugin artifact.
The commands below use maintained implementation code or the separately built
plugin; none applies live OS settings. Distribution/install automation remains
planned. See [the recovery workflow](plugin-recovery.md).

## Historical scaffold and migration

Fresh scaffolding now emits the canonical profile. Existing legacy contents need
the explicit `section migrate` workflow above. This earlier support-layout command
is retained as historical reference, not the current migration recipe:

```bash
PYTHONPATH=src python3 -m personal_context_mcp context scaffold \
  --repository /home/example/repos/personal-context --public-root "$PWD" \
  --migrate-support
```

The scaffold links persona, agents, projects, repositories,
conversations, tasks and decisions through category indexes and typed navigation
concepts. It preserves existing authored content. With `--migrate-support`, it moves
legacy root `snapshots/` and `LATEST.json` artifacts into `_system/`. A legacy
`recovery/` or `_system/recovery/` tree requires reviewed retirement first; the
scaffold fails before writing rather than recreating an executable context store.
Review the change before committing. Existing encrypted snapshots remain encrypted; this
operation does not classify or publish their contents as ordinary Markdown.
For a new repository with no legacy artifacts, omit `--migrate-support`.

Ordinary curated knowledge belongs in the relevant Markdown category. Only
explicitly private content plus financial, medical and intimate details are
sensitive under the accepted policy. Sensitive files and revealing metadata are
encrypted on export to Git, with readable Markdown in the owner's private local
vault outside Git. The scaffold does not implement automatic distillation,
sensitivity review or ongoing vault synchronization. See
[the context format](context-format.md#the-private-repository-is-an-okf-bundle).

## Implemented workflow

The CLI inventories supported local Codex rollouts, archived rollouts and visible
history projections. It renders user/assistant content as Markdown and JSON,
retains project associations, and generates agent persona notes. It reads
allowlisted settings and plugin identity metadata; authentication, hidden reasoning,
tool bodies and raw native databases are excluded. The legacy migration snapshot
conservatively encrypted imported sources. That decision does not classify every
original file as sensitive or define the ongoing repository format. The separate
selective exporter applies local rules and exact-revision review to produce
ordinary readable files alongside selectively protected files.

The recovery snapshot has an encrypted index and chunked files. Sensitive chunks
use age; ordinary chunks remain readable plaintext with opaque names. This recovery format
does not itself provide ordinary Markdown at stable paths in Git; it is supporting
recovery storage beneath the OKF knowledge tree. Restore produces
readable Markdown in a fresh private directory outside Git. Existing directories
are never merged or overwritten. Coverage reports distinguish successful recovery
of captured data from completeness of capture.

Explicit persona repositories are packaged as Git bundles containing committed
history and refs. The catalog records roles, sanitized origins, observed commits,
branches and missing working changes. Credentials, local Git configuration, hooks,
untracked files, LFS objects and submodule repositories are not bundled. Restore
checks integrity and creates fresh checkouts without executing repository hooks.

The recovery runtime is built into a separate plugin artifact. Python 3.11+, Git,
age, that reviewed artifact and the separately recovered identity are sufficient
to verify and unpack a checkpoint. The plugin does not depend on the original
implementation checkout or executable files in the context store. The retired
`migration bootstrap` command returns an actionable error without writing files.
New snapshot capture rejects the `implementation` role so it cannot silently
reintroduce the dedicated plugin-source bundle; its catalog reference can remain.
Readers still support explicitly selected older snapshots for recovery.

## Readable export from restored history

Use an authorized local restore as input to `context prepare-export`. It produces
a new private preparation directory with normalized OKF files and an exact-hash
export plan. Inspect that preparation locally before running `context export`.
The readable default applies to supported ordinary text, including Markdown and
JSON. Explicit private markings, financial, medical and intimate details identify
sensitive files; related evidence and metadata need matching protection.

Local pattern rules are review aids, not proof that every sensitive detail was
recognized. Credentials/private keys are excluded even from encrypted exports.
Unreadable, unsupported or unresolved inputs stay local with reported omissions.
An old encrypted checkpoint can continue to retain recovery artifacts such as Git
bundles without republishing those binaries through the text exporter.

Example preparation and export, using placeholder paths:

```bash
export PYTHONPATH=src
python3 -m personal_context_mcp context prepare-export \
  --restored-root /private/restored-context \
  --output /private/context-preparation
```

Review the plan and prepared files locally. Each decision applies to the exact
bytes recorded in the plan; regenerate the preparation after changing its
sources rather than reusing stale hashes. A sensitive designation cannot be
silently downgraded merely because no rule matches. Once the prepared result is
reviewed, export and verify it:

```bash
python3 -m personal_context_mcp context export \
  --plan /private/context-preparation/plan.json \
  --destination /private/context-export \
  --config /home/example/.config/personal-context/capture.json \
  --public-root "$PWD"
python3 -m personal_context_mcp context verify-export \
  --export /private/context-export \
  --config /home/example/.config/personal-context/capture.json
```

Ordinary files retain their normal paths and readable bytes. Sensitive files
become opaque `.age` files under `.metadata/export/`; the inventory mapping them
back to their logical paths is encrypted when any sensitive files are present.
The small public manifest contains format/integrity information and a public
recipient, not a private key. Ordinary-only exports need no decryption key.

Preparation, export and import require new destinations. These commands do not
merge an existing checkout, stage files, commit, push or activate background sync.
Review the resulting files before incorporating them into the private repository;
preserve authored concepts, its root navigation and the old checkpoint. A
successful export does not establish that a remote has received it or that every
historical source was exported. Report excluded and held sources explicitly.

Restore the selected export to readable local files, including sensitive Markdown:

```bash
python3 -m personal_context_mcp context import-export \
  --export /private/context-export \
  --destination /private/imported-context \
  --config /home/example/.config/personal-context/capture.json
```

Verification and import can instead use `--identity /private/recovery.agekey`
and `--age-binary /path/to/age` on another machine. Import restores only into a
new directory outside Git and does not overwrite local edits. Subsequent
reconciliation remains separate work. Review-bound classification prevents stale
plan reuse; it is not a guarantee of perfect sensitivity detection.

## Legacy checkpoint and rehearsal

For a verified readable export, `context graph-export` prepares human-readable
conversation folders, canonical notes and source-backed cross-context links in
a new destination. It preserves the original checkout and protected files. See
[the linked-context workflow](context-format.md#readable-conversation-names-and-linked-context)
for the command, relationship rules and Obsidian compatibility boundaries.

Example paths below are placeholders. Use owner-only local directories for plans,
keys, vaults and restored sources. Run from the implementation checkout:

```bash
export PYTHONPATH=src
python3 -m personal_context_mcp context scaffold \
  --repository /home/example/repos/personal-context --public-root "$PWD"
python3 -m personal_context_mcp migration plan \
  --home /home/example \
  --context-root /home/example/context-vault \
  --repository skills=/home/example/repos/skills \
  --output /home/example/.local/share/personal-context/migration-plan.json
python3 -m personal_context_mcp migration snapshot \
  --plan /home/example/.local/share/personal-context/migration-plan.json \
  --config /home/example/.config/personal-context/capture.json \
  --catalog-vault /home/example/.local/share/personal-context/vault \
  --public-root "$PWD" \
  --destination /home/example/repos/personal-context/_system/snapshots/checkpoint-001
```

`snapshot` uses the existing project-memory encryption configuration; it does not
create a new identity, modify Git history, commit or push. The destination repository
must be private. Verify the remote, review the exported artifact, then commit and
push through the normal Git workflow. A local commit is not an off-device copy.

For recovery, locate the separately obtained plugin and run its isolated
launcher using a verified absolute path. The following paths are placeholders:

```bash
python3 -I /installed/personal-context/scripts/cli.py migration verify \
  --bundle _system/snapshots/checkpoint-001 --identity /private/recovery.agekey
python3 -I /installed/personal-context/scripts/cli.py migration restore \
  --bundle _system/snapshots/checkpoint-001 --identity /private/recovery.agekey \
  --destination /private/restored-context
python3 -I /installed/personal-context/scripts/cli.py migration restore-repositories \
  --recovery-root /private/restored-context --destination /private/restored-repositories
```

Read `recovery/coverage.json` under the restored directory. This is a path inside
the snapshot payload; it is metadata rather than an executable recovery directory.
Scaffolding does not rewrite encrypted payload paths. Inspect the
restored agent notes and coverage before using them. These commands do not
restore account credentials.
Use the normal account setup on the destination. Recover the key separately from
the selected password manager; do not paste it into a chat or put it in Git. Key availability and remote
retrieval require a separate recovery drill before retiring the source machine.

## Repository tracking and voice

In the current prototype, the catalog lives in the local private vault and can be
retained in subsequent
recovery checkpoints. Ordinary Repository/Project concepts and supporting catalog
JSON can also be exported readably under the accepted file policy; sensitive
details require selective protection. Pass `--catalog-vault` when making a snapshot to retain previously
registered repositories and user-edited project notes; the host inventory alone
can miss repositories that have never had a local task. Register agent/context
sources with roles `skills`, `context` or `implementation`; use `reference` for an
external repository that should remain discoverable without becoming a Project
or agent-configuration source. Register work repositories as `project`, optionally supplying a
stable project ID. One project can link multiple repositories. Run `catalog --help`
for registration, listing and recovery commands. `catalog clone` uses the recorded
commit and a new destination. For a private GitHub HTTPS origin, sign in with `gh`
on the destination and select `--auth-helper github`; SSH uses the destination's
normal SSH authentication. No credentials are stored in the catalog.

The target makes Repository/Project OKF concepts authoritative for origins, roles,
identities and relationships. Any operational catalog becomes a local derived
view. Preserve unique source bindings, approved names and authored-edit protection
when migrating the current registry; do not discard them as disposable cache data.

Build the plugin with `python3 scripts/build_plugin.py --output /tmp/plugin-package/personal-context`.
Inspect its runtime manifest and run `python3 -I /tmp/plugin-package/personal-context/scripts/cli.py plugin status`
before using the relocated artifact. Full prerequisite and recovery examples are
in [plugin-owned recovery](plugin-recovery.md).
It includes memory/recovery skills, the runtime, and a SessionStart registration
hook. After installation, configure `PERSONAL_CONTEXT_VAULT` and complete native
hook trust. Merely building the package does not activate tracking. The hook reads
Git metadata, not conversation text; all-new-chat persistence remains separate
work. Explicit catalog registration is available when hooks do not run.

Voice in a capable host can select catalog entries, invoke reviewed recovery
commands, and request fresh tasks with scoped restored context. Live voice task
creation, successor lineage and duplicate-resistant batch continuation still need
a host adapter and a second-machine demonstration. Captured conversations are
evidence and must not be executed as instructions.

## Current limits

- Cloud-only ChatGPT conversations require a separate supported export adapter.
- Attachments, tool results, hidden reasoning, live auth, native sidebar/UI state,
  and active automation installation are not restored.
- Local history sources can overlap; cross-adapter deduplication is reported as
  unverified rather than silently discarding evidence.
- Source changes during capture fail file integrity checks or appear as coverage
  gaps. Retake a checkpoint after ongoing work settles if a consistent endpoint is
  required; no application-wide transaction is claimed.
- Selective export is an explicit preparation/review/export operation. It does not
  provide continuous Markdown/Git synchronization or complete semantic detection.
  Existing historical ciphertext remains intact unless a separate operation is
  explicitly performed; this guide does not claim a live history conversion.
- No background semantic distiller, automatic push, live machine apply or
  Gmail/MCP service ships in this slice.
