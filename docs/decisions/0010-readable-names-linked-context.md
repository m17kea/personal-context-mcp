# Readable conversation folders and evidence-backed context links

Date: 2026-09-19. Requirements: PC-030, PC-031; extends PC-022, PC-024, PC-027 and PC-029.

## User requirements

The owner requested human-readable folder names for conversations. The owner
also requested cross-references throughout the entire context where genuine
relationships exist, so the knowledge can be visualised in an Obsidian graph.
This includes relationships across domains rather than only links within the
conversation archive.

The private repository remains an OKF bundle first. Ordinary context remains
readable; sensitive content and revealing metadata are protected only on Git
export. This request does not declassify protected titles or authorize a cloud
model to process the archive.

## Implementation conventions

Derive readable folder names from available source titles, with safe bounded
slugs and stable identity suffixes for collisions. Retain the full application
conversation ID independently of the folder. Provide a typed entry note that
links the conversation's source evidence and established relationships. Keep
chosen paths stable after import; future renames are explicit migrations.

Record old/new paths, update owned links and integrity inventories, and preserve
authored text and unknown frontmatter. A rename must refuse conflicting targets
and report references it cannot safely repair. Application IDs preserve lineage
but do not change OKF's rule that concept identity is path-based.

Use portable Markdown links between actual notes. Relationship text identifies
what the connection means; source metadata, a citation or an explicit user
decision supplies its evidence. Initial links can use recorded project bindings,
repository catalog roles and associations, conversation lineage and existing
source references. A navigational index is useful but is not evidence that all
its listed concepts are related to one another.

Do not manufacture links from shared keywords or link every note merely to
eliminate disconnected nodes. A missing relationship is preferable to an
unsupported assertion. Semantic relationships found by a later model should be
reviewable proposals unless supported by an established source rule. Preserve
user-authored links without relabelling them as independently verified.

Readable names, aliases, link labels and graph relationships can reveal private
details. Apply the existing sensitivity policy to this derived metadata. The
ordinary repository graph must not reveal protected source titles or the content
of excluded records. The complete readable graph belongs in the protected local
view when sensitive notes are included.

## Acceptance and boundaries

Test duplicate and missing titles, unsafe characters, stable IDs, repeated runs,
collision refusal, edited source records, owned link rewrites and stale inventory
rejection. Verify generated links resolve and are backed by the relationship
evidence the generator claims. Cover multiple domains and projectless
conversations; confirm unrelated notes do not become connected through keyword
matching. Preserve sensitive metadata boundaries and the legacy checkpoint.

Obsidian supports ordinary Markdown internal links. Its graph uses notes and
their links, so a folder rename alone does not create the requested knowledge
graph. YAML aliases supply alternate note names but do not replace a path
migration. These compatibility claims were checked against the official
[internal link](https://obsidian.md/help/links),
[graph](https://obsidian.md/help/plugins/graph) and
[alias](https://obsidian.md/help/aliases) documentation on 2026-09-19.

The bounded prototype uses explicit relationships already present in source
metadata. It does not establish exhaustive semantic curation of all history,
ongoing cross-host synchronization or live Obsidian acceptance. File/link tests
and an actual Obsidian graph inspection are distinct verification steps. No
Obsidian installation, settings change or sync service is implied.

See [the specification](../specification.md) and
[context conventions](../context-format.md#readable-conversation-names-and-linked-context).
