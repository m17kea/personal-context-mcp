# Plugin-owned memory routing and operation

Status: owner-approved takeover, local installation, routing, consolidation and
source/store retirement applied and verified. Requirement PC-052.

The Personal Context plugin replaces the standalone memory skill and the separate
personal-memory destination. It must retain scoped recall before substantive work,
durable updates at milestones/completion, actual-worktree routing, generic OKF
validation, stable non-Git mappings and the chosen synchronization policy.
Repository-local `.okf` remains in each repository. The central store retains its
canonical five-root profile and separate private editable vault.

## Resolve before reading or writing

Use the separately packaged plugin launcher, not code in the context checkout:

```bash
plugin_cli=/private/plugin-package/personal-context/scripts/cli.py
python3 -I "$plugin_cli" routing resolve --cwd /work/example --scope auto
python3 -I "$plugin_cli" routing resolve --cwd /work/example --scope personal
```

The default configuration is `${CODEX_HOME:-~/.codex}/personal-context.json`;
`PERSONAL_CONTEXT_CONFIG` or `--config ROUTING_CONFIG` overrides it. This JSON must
be private and outside Git. It contains locations and policy, never credential or
key contents. A synthetic shape is:

```json
{
  "format": "personal-context-routing/v1",
  "context_repository": "/private/context-export",
  "context_origin": "https://github.com/example/personal-context.git",
  "vault": "/private/editable-context",
  "encryption_config": "/private/context-keys.json",
  "sync": "auto",
  "contexts": [
    {"id": "example-work", "paths": ["/work/idea"], "target": "projects/example/context"}
  ],
  "project_overrides": [
    {"root": "/work/example", "bundle": "docs/knowledge"}
  ],
  "retired_origins": ["https://github.com/example/previous-memory.git"]
}
```

Use reviewed existing owners and real configured paths, not these example values.
Preserve `auto`/`manual` and existing identities when rebinding machine paths.
An unmapped non-Git activity requires setup; it must not invent a Project or a
fallback knowledge root. A malformed config or failed Git inspection cannot be
interpreted as a repository-free folder. Retired origins must not become active
memory destinations again.

The resolver returns the actual repository root/bundle when applicable and central
`personal_root`, `vault`, `personal_dir`, `agent_dir`, `export_repository`,
`encryption_config` and `sync` information. Read only the relevant indexes and
concepts from each applicable scope. The central vault supplies protected local
Markdown. Its contents never enter Git directly. A repository without a remote
still owns its memory; nested repositories and active worktrees must stay distinct.
Honor existing bundle overrides and do not write into `.git` or through escaping
symlinks. Repository setup can continue when unrelated personal setup is missing.

## Use the appropriate validator and writer

Generic repository bundles retain descriptive types and unknown metadata. They
do not inherit the central five roots or its required `pc_*` fields. The plugin
packages the user-owned generic validator and its format guidance:

```bash
python3 -I /private/plugin-package/personal-context/skills/okf-memory/scripts/validate_bundle.py /work/example/.okf
```

The validator checks minimal OKF v0.2 structure with optional metadata/freshness
warnings; it does not prove full conformance, sources or truth. It also works with
isolated `-I -S` using the packaged YAML dependency. Keep project notes with their
related authorized code change under the normal project Git workflow.

Central canonical notes instead use `section check` and reviewed `section put`
or `section apply` in the private vault. Prepare/review a selective export and
verify it, then prepare the exact refresh:

```bash
python3 -I "$plugin_cli" section prepare-refresh --repository /private/context-export \
  --export /private/new-export --output /private/refresh-review \
  --public-root /work/personal-context-mcp --config /private/context-keys.json
python3 -I "$plugin_cli" section apply-refresh --plan /private/refresh-review/plan.json \
  --backup /private/backups/reviewed-refresh --config /private/context-keys.json
```

Inspect the private plan before application. Both operations verify exports,
identity/protection and exact preimages; changed inputs require fresh review.
A normal refresh cannot drop existing concept IDs. A retired Repository may carry
`pc_retired: true` to remain historical while leaving the derived active catalog.
When the owner explicitly requests removal of that record, use a separately
reviewed maintenance plan: remove its references, preserve migrated knowledge
and recovery, and validate the vault and selective export. The ordinary refresh
identity guard remains in place. `--config` on these section commands is the returned encryption-config
path, not `personal-context.json`. Neither operation stages, commits or pushes.

## Synchronize and retire old sources deliberately

Preserve the chosen sync policy. `auto` authorizes reviewed memory commits and
normal pushes at task completion; it does not authorize blanket staging of
preexisting migration changes or unreviewed outgoing commits. A dirty migration
remains unsynced until reconciled, even with `auto` configured. Report local saves,
local commits and verified remote pushes separately. Follow the packaged
[synchronization procedure](../plugins/personal-context/skills/okf-memory/references/sync.md)
for cooperative locking, exact-path staging, origin/privacy checks, coherent
export groups, conflicts and remote verification. No background sync is installed.

Before retiring a standalone installation or its source repository, verify plugin
discovery and routing, reconcile durable memories into their canonical owners,
and keep verified recovery copies of original data, Git history, configuration
and user-owned skill source outside Git. Preserve metadata, authored content,
source evidence and sensitivity; repository-local project memories remain intact.
Update only the applicable global memory instruction and source repository README.
The plugin owns its skill source; no duplicate maintained copy belongs in a
personal skills repository, and no bundled skills are copied.

Deleting a named old remote is a separate destructive step requiring the owner's
explicit authorization and verified recovery; a locally prepared candidate is
insufficient evidence of completion. The approved takeover is now applied and
verified locally: installed plugin manifest/skill files, scoped routing and consolidated
context passed their checks. The standalone installation/source and former local
and remote memory destination were retired after verified recovery. The skills
source retirement was committed and pushed. Recovery copies remain outside Git.
All 780 tests passed without skips. The private canonical store remains local and unsynced by the owner’s explicit choice.
Fresh-task skill loading, public distribution, clean-machine onboarding acceptance, full voice continuation,
higher-level project/task commands, priorities, Gmail and general MCP remain
separate milestones. Public implementation changes remain local.
