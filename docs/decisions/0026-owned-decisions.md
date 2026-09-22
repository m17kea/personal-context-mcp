# Keep decisions with the work or policy they govern

Date: 2026-09-21. Requirements: PC-034–PC-036, PC-047–PC-051.
Status: owner-approved ownership migration and skill update applied and
verified locally on 2026-09-21.

The owner approved removing the central decisions collection and keeping rationale
with its relevant scope. The `owned-decisions-v1` profile has five roots: persona,
agents, projects, repositories and tasks. Decisions remain typed OKF notes, with
stable identity and evidence; this changes their central placement, not upstream
OKF or repository-local `.okf/decisions/` conventions.

Repository-specific intent, code design and rationale stay in that repository's
OKF. Enduring project-wide choices belong in `projects/<slug>/context/`, with
`pc_project_id` matching the Project's `pc_project.id`. Small Task rationale
normally stays inline; a separate Decision is optional and its `pc_task_id` binds
to the actual Task's `pc_id`. Personal work policies belong in persona;
agent-use policies belong in agents. Maintain one authoritative home and genuine
links from other scopes. Do not create a cross-project catchall or invent a
Project to give a decision a destination.

The bounded `section organise-decisions` command prepares a separate candidate
from an exact reviewed movement/replacement plan. Preserve authored text, stable
IDs, unknown metadata, provenance, catalog relationships and sensitivity while
updating references. Scope choice comes from the reviewed plan, not title matching
or inference from a source filename. This command does not automatically transfer
knowledge into external repositories or perform semantic project creation.

The migration and skill update are applied and verified locally using an exact
refresh with external recovery backups. All 732 tests passed without skips.
The five-section repository export and editable vault validate with identities,
provenance, catalog values and protection preserved. Owner bindings and links
were checked. Git heads and indexes remained unchanged; no commit, push or
plugin installation was performed. Earlier canonical, Project-folder and empty-conversation
migration evidence remains historical; their placement rules are refined here.
Higher-level project/task, preference-learning, email and voice work remains
planned. See [the ownership guide](../canonical-context.md#decision-ownership).
