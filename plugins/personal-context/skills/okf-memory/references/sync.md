# Synchronize reviewed personal context

This is the working agent's procedure, not a background Git daemon. It applies
only to the configured central export repository. Repository-local `.okf` follows
that repository's normal task/commit/PR workflow; a memory update alone does not
authorize an extra code-repository commit or push.

Preserve the configured `sync` choice. `auto` authorizes reviewed memory commits
and normal pushes at task completion; `manual` leaves changes unstaged until an
explicit sync request. Local-only instructions take precedence. Neither choice
authorizes staging unrelated migration work, changing origins or publishing to a
new destination. Report existing dirty migration work as unsynced until its exact
content and outgoing commits have been reconciled; do not silently switch policy.

## Coordinate and inspect

- Confirm the configured export checkout's exact Git root and both fetch/push
  origins. They must match `context_origin`; never change origin to pass a check.
- Use an atomic `mkdir` lock named `personal-context-agent.lock` under the resolved
  `git rev-parse --git-common-dir`, with a task identity/time owner note. Hold it
  across shared vault edits, export review, refresh, commit and push. Remove only
  your own lock. Establish an existing owner's inactivity before retiring its lock;
  otherwise coordinate or report pending persistence. This lock is cooperative.
- Inspect branch, upstream, index and working tree. Detached HEAD, conflict,
  merge/rebase, unexpected upstream or unexplained staged/outgoing changes prevent
  automatic publication. Preserve them; never auto-stash, reset or discard work.
- Confirm expected GitHub identity and private visibility with
  `gh repo view OWNER/REPO --json nameWithOwner,isPrivate` before publication.
  A failed online check permits local work, not a claim of privacy or a push.
- Fetch only the intended origin branch when online. Fast-forward a clean behind
  checkout with `git merge --ff-only origin/BRANCH`; preserve divergent histories
  for deliberate reconciliation. Never force-push. Offline changes remain local.

## Export before Git

Edit canonical concepts only in the separate private vault through reviewed
`section put` or `section apply`. Validate the complete vault, prepare and review a
selective export, then verify the new export. Run `section prepare-refresh` with
the current repository and new export, inspect its private `plan.json`, then use
`section apply-refresh --plan PLAN --backup NEW_PRIVATE_BACKUP` with the encryption
configuration. The main skill gives the complete flags. Changed inputs require
fresh preparation. The vault,
plaintext keys, recovery identities, configuration and decrypted sensitive notes
never become Git input. Explicit SSH recovery assets are the sole dedicated key
backup exception: only the plugin-created encrypted `.metadata/ssh-backups/`
payloads enter the reviewed canonical export under `ssh-key-backup-v1`.

A valid export is not automatically approved for public disclosure. The destination
must remain the configured private repository, and explicit sensitivity, revealing
links and credential exclusions still constrain every export.

## Commit exact reviewed changes

Re-read the resulting files and inspect `git diff`, untracked files and the entire
index. Stage only the exact reviewed paths with `git add -- PATH...`; never use
`git add .` or `git add -A`. Include a coherent export manifest, inventory and
ciphertext set. Do not split that integrity group or combine it with unexplained
preexisting changes. If a file includes unrelated authored work, coordinate its
review before staging; no blanket commit is authorized by `auto`.

Recheck the complete staged path list and `git diff --cached`. Unexpected staged
work stops this commit; do not unstage or commit another task's work. Commit only
under `auto` or an explicit sync request. Reuse an already-created commit on retry.
Review every outgoing commit, including earlier unpushed commits; do not silently
publish historical local work with the current note.

## Push and verify

Recheck origin, private visibility, branch and the intended outgoing commits.
Use a normal push to the configured branch, for example
`git push origin HEAD:refs/heads/BRANCH` with the actual branch substituted; never
push all branches or tags. On rejection, fetch once for diagnosis and preserve
local commits for reconciliation. Stop repeated authentication/network retries.

After success, compare `git ls-remote` or the hosting API with the local commit.
If the remote advanced, fetch and establish that the local commit is an ancestor
of that tip. Report saved locally, committed locally and verified pushed as distinct
states. Missing evidence means synchronization is pending. No unattended retry or
scheduler is created by this procedure.
