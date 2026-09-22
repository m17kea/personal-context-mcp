# Give every Project a readable folder and a home for its context

Date: 2026-09-21. Requirements: PC-029–PC-031, PC-035–PC-036, PC-047–PC-049.
Status: owner-approved layout migration and plugin skill update applied and
verified locally on 2026-09-21.

The owner requested a readable folder for every Project and somewhere to keep
context that is not owned by a code repository. They approved
`projects/<slug>/project.md`, navigation in `index.md`, and `context/index.md` for
related knowledge. This is a Personal Context profile convention, not an upstream
OKF requirement.

The typed Project record retains its stable identity and reciprocal repository
membership. A Project may have no repositories. Project-wide goals, constraints,
background and continuation context remain central when a first or additional
repository is added. Implementation-specific intent, code design and verification
belong in that repository's OKF and are linked centrally. Central tasks, decisions
and conversations keep their canonical section authority; do not duplicate or
retag them to place them inside a Project folder.

The implementation adds a passive `project-folders-v1` capability and bounded
organisation preparation. It preserves source IDs and reviewed readable names,
authored prose, unknown metadata, catalog rows, provenance and sensitivity while
updating actual Markdown, source and relationship links. Navigation must lead to
the authoritative concepts. An explicit optional `pc_project_id` binding records
verified ownership of a related note. Existing context groups without a Project
and historical source References must not silently create Projects or acquire
membership from title similarity or old host identifiers.

The updated memory skill retrieves scoped Project/context notes and uses
actual low-level maintenance commands. Generic `section put` and `section apply`
are not a complete high-level project-creation workflow. Organisation prepares a
separate candidate for verification and reviewed selective export; it does not
publish changes, install a plugin, start capture or synchronize Git. Applying a
candidate uses exact preimages and an external recovery backup.

The approved local migration is applied and verified. Project hubs now have
readable folders and context navigation; existing identities, catalog values,
authored context and sensitivity were preserved. All 684 tests passed without
skips. Exact standalone-plugin restore/export and organisation idempotence passed.
Recovery copies of the prior store, editable vault and plugin source remain
outside Git. No commit, push or plugin installation was performed.

Higher-level new/store-project interactions, repository scaffolding and scoped
context transfer, task distillation, pairwise preferences, Gmail and voice
continuation remain planned. See [the canonical context guide](../canonical-context.md).
