# Tasks and pairwise preference learning

Date: 2026-09-20. Requirements: PC-037–PC-044, extending PC-024, PC-029–PC-031
and PC-034–PC-036. Status: design only. The owner's supplied summary refines the
earlier Elo proposal into preference learning over existing portable work
knowledge. Elo is an interchangeable first-model option, not a product requirement.
The standalone task command, central project to-dos and same-chat prompt remain
required. See [decision 0018](decisions/0018-pairwise-preference-learning.md) and
[agent-owned context](../.okf/context/memory/agent-owned-context.md). Command syntax and numeric defaults below
remain recommendations; none of these commands or models is implemented.

## Existing work knowledge and one central view

`new task <description>` saves a small piece of work directly in personal-context.
It needs no Project concept or new chat. Record its intended outcome, next action,
known constraints and optionally a deadline. Do not invent dates or obligations.
An explicit instruction to create a task accepts it as a to-do; it does not grant
permission to execute external actions. Inferred tasks remain proposals.

The working agent also distils open tasks from the project context it is already
using and publishes concise linked entries to the central to-do list. This happens
at creation and meaningful status/checkpoint updates, without rereading every chat
or calling another summarising model. Unavailable sources remain visibly stale;
the list does not claim to observe every repository live.

| Work knowledge | Authoritative content and state | Central personal-context entry |
| --- | --- | --- |
| Standalone task | Readable `Task` concept under `tasks/` | The task itself and a reference from the preference view |
| Repository task or implementation work | Its owning repository's OKF concept | Concise description, next action, observed state, stable source identity/revision and links |
| Repository-free project work | Its existing Project and related concepts in personal-context | References to those concepts, without a second copy |
| Goal, next step, open decision/question or unfinished-work checkpoint | Its existing project/repository concept | A scoped candidate referencing the piece of work, its origin and observed revision |
| Agent-proposed work | A proposal with its origin and rationale | Eligible for preference learning only after the user accepts it as a candidate |

This is a preference layer over existing knowledge, not a separate task universe.
A candidate identifies a concrete piece of work, which need not be a Task or an
accepted commitment. Accepting a candidate for comparison does not accept the
underlying proposal as a commitment, resolve its source decision, or authorize
implementation. The agent cannot silently turn a suggestion into a user priority.

Use stable application identities in metadata for tasks and candidates, with
links to authoritative source concepts, source kind/revision and relevant Project,
repository or conversation provenance. Multiple candidates from one goal must
identify their distinct scope. Reuse an existing identity for the same work;
similar titles alone do not prove duplication. Ordinary filenames are meaningful
and contain no random suffixes. Rename, source migration and later project
association preserve identity and preference evidence, with relocation links.

`tasks/index.md` remains the central to-do view. A linked preference view can
include other admitted work without manufacturing Task concepts or commitments.
Keep typed OKF notes and genuine source links as the durable knowledge surface;
derived indexes and implementation caches do not replace them.

Keep `pc_task_status` values `proposed`, `accepted`, `in_progress`, `waiting`,
`done`, `dismissed` separate from OKF document `status`. These states apply to
Tasks, not automatically to goals or decisions. Done/dismissed tasks leave open
views without erasing history. Reopened work retains evidence but needs a visible
freshness review. A changed title is not a newly added candidate.

Source-owned state is not independently editable in two places. A central request
to complete a repository task must update its authoritative source through the
normal authorized workflow, then refresh the projection. If unavailable, record a
pending change and the last observed state. Do not report success or overwrite a
newer source revision. Central publication and repository commits are separate,
retryable operations; neither implies the other succeeded.

## Short comparisons in the working chat

Proposed interaction: `prioritise` (with `prioritize` as an alias) starts a short
round over admitted, visible candidates in the selected scope. The consistent
question is "Which should I prioritise: A or B?" Explain that this records relative
preference, which is separate from the recommendation of what can be executed now.
Show each candidate's outcome, source, relevant context and readiness. Offer A, B,
equally preferred, skip this pair and finish/later. The agent records the user's
choice; it never casts a vote or treats silence as an outcome.

After successfully saving a genuinely new task or registering newly admitted
project work, the working agent starts that comparison flow in the current chat.
An agent suggestion waits for candidate acceptance; that acceptance alone does
not change Task lifecycle or other source-owned state. The proposed default is at
most three comparisons per round, one at a time, with continuation on request.
Batch creation produces one bounded round rather than one interruption per item.
An empty peer pool needs no comparison; a single peer allows one. New candidates
can participate without being compared with every existing item.

Persist pending prioritisation tied to candidate identity and the creation or
admission operation. Duplicate callbacks, retries and renames do not start another
round. Defer/skip/interruption leaves saved work intact and pending state visible;
an explicit `prioritise` can resume it. Do not reopen a closed chat or schedule an
unsolicited background task. The saving agent provides the prompt, not a global
chat observer. Non-interactive clients receive pending work instead of a false
claim that a comparison was shown.

## Choose informative comparisons

Selection should favor useful questions: similarly preferred candidates, genuinely
uncertain orderings when supported by the model, new or sparsely compared work,
stale evidence and relevance to the current Project/repository or working context.
Avoid repeated, obvious or redundant pairs. Keep selection scope distinct from
the durable preference pool so a temporary project filter does not erase evidence.

Start with a transparent bounded heuristic using model score distance, previous
pair coverage, evidence age and context relevance. Explain briefly why a pair was
selected. Compare the new candidate with a suitable existing peer, then adapt to
the answer instead of constructing an exhaustive tournament. The exact weighting,
tie-breaks and stopping criteria need evaluation; no measured improvement or
optimal question budget is claimed yet.

Use calibrated uncertainty only if the chosen model actually supplies it. Elo
alone has no uncertainty estimate in this design. Comparison counts, recency and
score proximity are useful heuristics, not confidence probabilities. Show
unranked/provisional labels and evidence gaps, especially between disconnected
groups of comparisons; numeric seeds alone do not establish a supported order.

## Preference and executable work are different views

The inferred value represents user preference. A separate next-work recommendation
also considers dependencies/blockers, deadlines/urgency, available effort/time,
resources, current Project/repository and work already in progress. Use explicit
rules and report unknown inputs; do not silently encode these factors in ratings.
The initial implementation need not invent a weighted optimizer.

Conceptually, `next-work = f(preference, urgency, dependencies, effort, context)`.
The recommendation should explain how preference and readiness affected its
result. An inference or recommendation never authorizes execution.

Blocked, waiting or snoozed work can remain highly preferred and participate in
comparisons; it is excluded or deferred from executable-now recommendations as
appropriate. Preference eligibility means admitted, relevant and displayable,
not executable now. Done, dismissed or removed work can be hidden from current
views while historical evidence remains available. Any readiness filter used for
a comparison round is explicit, rather than silently lowering a blocked item's
preference or preventing its initial comparison.

## Interchangeable ranking models

The required behavior is to infer a useful relative preference ordering from
pairwise user choices without exhaustive comparisons. Keep explicit choices
distinct from the model's inferred values and order. Support a versioned model
interface for adding candidates, consuming evidence, explaining results and
rebuilding state. Model changes must preserve original choices and provenance;
numeric values from different models are not automatically comparable.

Elo is a proposed simple online first model. Bradley–Terry or another pairwise
model may be evaluated later, including whether it supplies useful uncertainty.
Neither alternative is selected or implemented, and the product contract does
not require Elo-specific numbers or update mechanics.

For the optional Elo prototype, the ordinary update is documented by the
[author of the elo implementation](https://eheinzen.github.io/elo/articles/intro.html).
Proposed defaults are initial rating 1000, scale 400 and fixed K = 32:

```text
E_A = 1 / (1 + 10 ** ((R_B - R_A) / 400))
delta = K * (S_A - E_A)
R_A_next = R_A + delta
R_B_next = R_B - delta
```

Use both pre-comparison values. `S_A` is 1 for A, 0 for B and 0.5 for equally
preferred. Skip/defer supplies no preference outcome and no rating update. A tie
between unequal ratings moves them together; it is not skipping. From 1000 each,
choosing A yields 1016 and 984. Version the numeric rule and round only display.
The initial value is a computational seed, not earned preference or confidence.

## Durable evidence, portable state and user correction

Keep these representations separate:

1. **Explicit evidence:** candidate admission/removal, user comparisons, corrections
   and overrides, with stable candidate identities, source revisions, relevant
   Project/repository context, outcome, timestamp and operation/event identity.
   Preserve model/interaction version where needed to interpret a choice and
   known causal predecessors. Raw conversations are not required.
2. **Portable inferred state:** a readable OKF preference view/snapshot referencing
   the evidence revision, model/parameter version, generated time, inferred values
   or ordering, provisional/stale status and explanation links. It is derived,
   never presented as an explicit vote. A restored snapshot can be inspected even
   if its model is unavailable; it must not be reported as recomputed or current.
3. **Model-specific caches:** versioned operational artifacts in local plugin
   storage outside Git, rebuildable from evidence and configuration. They are not the only durable
   record of choices or the portable result.

A proposed readable layout is `prioritisation/index.md`, typed
`prioritisation/evidence.md` and `prioritisation/state.md`, linked from the root
and task/project indexes. These are application conventions, not new upstream
OKF types. IDs belong in metadata or records, not random filenames. Exact record
schemas, storage segmentation and model adapters remain planned.

The user must be able to inspect supporting choices and distinguish them from
inference; correct or retract a comparison; add a visible preference override;
remove an inappropriate candidate; reset inferred state; and rebuild from retained
evidence, including with another supported model. Corrections target the original
event and preserve its provenance. Overrides remain explicit instead of silently
fabricating votes. Excluding a candidate from future selection does not silently
erase its historical influence. Removing its evidence as well must be a separate
explicit operation followed by rebuild, with the consequences shown. Resetting
derived state is not deletion of durable choices.

Deduplicate operation/event identities and reject conflicting reuse. Do not merge
mutable numeric scores or count an answer twice. Merge durable evidence first,
validate it, then rebuild using a versioned deterministic rule. For an online,
order-dependent model such as Elo, preserve known causal order and break concurrent
ties by stable event identity; timestamps alone do not establish order. Offline
state can change after reconciliation and must be marked provisional. Missing
predecessors, causal cycles and conflicting corrections prevent claiming a
complete result. Model migrations create a new derived state linked to the same
evidence, with reported differences and remaining gaps.

## Privacy and first acceptance slice

Personal comparisons, reasons and cross-project preferences belong in private
personal-context, even if source work is public. Protect sensitive titles, links,
evidence and inferred state through the existing local-readable/selective-export
policy. Derived values inherit input sensitivity, including transitive influence
through earlier comparisons. Keep affected values outside ordinary source notes;
a mixed preference view can require protection while task descriptions remain
readable. Scoped recall determines what the current chat may display. If a safe
comparison cannot be shown, leave pending state without revealing private work.

Before claiming this slice works, demonstrate with synthetic data:

- Create several candidates from an existing Project's goal, next step, decision
  and checkpoint, plus standalone/repository tasks. Preserve source links and
  admission evidence without duplicating underlying concepts or inventing
  commitments. Repeated publication and status updates preserve user edits.
- Ask a small bounded set of A-versus-B questions and update a visible inferred
  ordering after each answer. Subsequent selection uses evidence, staleness and
  context; repeated obvious pairs are avoided. Explain ordering and selection
  without fabricated certainty or unsupported quality claims.
- Add new work incrementally without exhaustive pairing or rebuilding unrelated
  source knowledge. Creation/admission prompts once in the same chat; empty pools,
  ties, skip/defer, interrupted rounds, batches and non-interactive saves behave
  honestly. Unsupported model operations report their limits.
- Correct a prior choice, apply/remove an explicit override, remove a candidate,
  reset inferred state and rebuild consistently from retained evidence. Prove
  separation of evidence, portable inferred state and disposable caches.
- Keep a blocked high-preference item highly preferred while excluding it from
  executable-now recommendations and explaining the difference.
- Restore evidence and the portable result from a fresh checkout/context restore;
  rebuild reproduces the declared model's result. Concurrent evidence and reversed
  merge order converge or report explicit gaps; source migration keeps identity.
- Personal ranking stays out of public repositories and sensitive inputs protect
  dependent views/caches. Unavailable source revisions and incomplete publication
  remain visible instead of silently overwriting authoritative work.

Build this before Gmail, after the first repository commit-intent slice. The
existing synthetic email Task renderer does not implement candidate admission,
preference learning, central reconciliation or same-chat interaction.
