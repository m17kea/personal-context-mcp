# Plugin-owned recovery

Status: approved implementation and data-only cleanup applied locally and
verified on 2026-09-21. PC-045 is the accepted boundary, and [decision 0022](decisions/0022-plugin-owned-recovery.md)
records this migration. Publication, installation/onboarding and voice task
reinstatement remain separate milestones.

The context repository stores OKF knowledge, agent preferences, source identity
and recovery data. Operational code lives in the Personal Context plugin. The
approved migration removed `_system/recovery/` and the dedicated historical
implementation bundle. It preserved Project/Repository concepts, protected context and unrelated
context/agent-source bundles as historical data. The later canonical migration
retired their duplicate current-checkout copies while retaining external recovery
backups. Restoring source does not execute it.

The [canonical section migration](canonical-context.md) is applied and verified
locally. It moved durable state into authoritative section notes and retired
remaining duplicate checkpoint/catalog/graph representations from the current
projection. Historical readers and external recovery backups remain available.
The checkpoint commands below apply to deliberately retained historical copies,
not a requirement that canonical stores contain `_system/snapshots/`.

## Obtain and check the separate artifact

From a reviewed implementation checkout, build into a new directory outside the
context store. The folder name matches the plugin manifest:

```bash
python3 scripts/build_plugin.py --output /private/plugin-package/personal-context
python3 -I /private/plugin-package/personal-context/scripts/cli.py plugin status
```

The package includes runtime, skills, license and deterministic provenance in
`runtime-manifest.json`. Keep a reviewed copy separately for offline recovery;
the current prototype has no published release or installation channel. Building
does not install the plugin, activate hooks, connect email or publish data.

Current stores declare passive requirements at `.metadata/plugin-requirements.json`.
For example:

```json
{
  "format": "personal-context-plugin-requirement/v1",
  "plugin": "personal-context",
  "runtime_contract": 1,
  "required_capabilities": [
    "selective-export-v2", "canonical-okf-v1",
    "project-folders-v1", "distilled-context-v1",
    "owned-decisions-v1", "memory-routing-v1"
  ]
}
```

The current [metadata layout](metadata-layout.md) uses selective export v2.
Old selective v1 exports require their previous plugin; the new reader rejects them.
It contains no code, local launcher path or installation instructions to execute.
Resolve the trusted plugin location independently. Check the contract before any
mutation; unsupported or malformed requirements fail with a controlled error:

```bash
python3 -I /private/plugin-package/personal-context/scripts/cli.py plugin status --requirement /private/personal-context/.metadata/plugin-requirements.json
```

This checks declared compatibility, not origin authenticity, complete capture,
remote sync or account access. Export and snapshot verification are separate.

## Verify and recover

Use the plugin's isolated launcher, a separately recovered key and new private
destinations outside Git. Example paths below are placeholders:

```bash
python3 -I /private/plugin-package/personal-context/scripts/cli.py context verify-export --export /private/personal-context --identity /private/recovered.agekey
python3 -I /private/plugin-package/personal-context/scripts/cli.py context import-export --export /private/personal-context --identity /private/recovered.agekey --destination /private/readable-context
python3 -I /private/plugin-package/personal-context/scripts/cli.py migration verify --bundle /private/personal-context/_system/snapshots/checkpoint --identity /private/recovered.agekey
python3 -I /private/plugin-package/personal-context/scripts/cli.py migration restore --bundle /private/personal-context/_system/snapshots/checkpoint --identity /private/recovered.agekey --destination /private/legacy-context
python3 -I /private/plugin-package/personal-context/scripts/cli.py migration restore-repositories --recovery-root /private/legacy-context --destination /private/restored-repositories
```

Read restored `recovery/coverage.json` for omissions before relying on its data.
Ordinary Markdown remains readable without the plugin. Existing destinations,
authored knowledge and current settings must remain untouched; older source and
instructions cannot authorize new actions. Do not run context-store launchers or
restored scripts as a substitute for the separately obtained plugin.

## Transition from copied runtime

`migration bootstrap` is retired and fails without writes. New snapshot capture
does not accept `implementation` as a source-bundle role; the repository may still
be recorded in the catalog. Existing readers remain available for historical
formats, without automatically executing the recovered code.

Scaffolding preserves authored instructions and existing requirements. It will
not move a legacy `recovery/` tree into `_system/`; either runtime location requires
reviewed retirement before scaffold changes. Historical support migration can move legacy snapshots and their pointer without
changing ciphertext. The canonical profile instead uses explicit section migration
and does not add those duplicate directories to a new store.

Prepare an exact cleanup candidate, verify recovery from the separate relocated
artifact, preserve sensitive ciphertext and user-authored concepts, then obtain
approval before deleting copied files. Keep a private backup outside both repos.
No Git history rewrite, commit, push or plugin installation is implied.
