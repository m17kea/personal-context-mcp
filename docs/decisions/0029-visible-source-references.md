# 0029: Visible source references

Date: 2026-09-22. Requirements: PC-029, PC-048, PC-052, PC-054.

The owner reported that footnote references did not resolve in the Markdown
previews they use. They approved replacing them with visible source lines in the
affected context notes and updating the plugin's authoring convention.

Place `Source: ...` beside its supported paragraph or list item, or use a short
`Sources:` list for several sources. Preserve source wording, claim associations,
YAML source IDs and provenance, unknown metadata and existing genuine links.
Use ordinary descriptive Markdown links when there is an actual file or URL.
Historical observations without a retained destination remain readable source
descriptions. Do not fabricate links or restore a conversation archive.

This is an authoring convention, not a change to upstream OKF or the export
schema. The working agent maintains source presentation through the existing
reviewed section commands. It does not add a background converter or reinterpret
old statements as newly verified facts. Existing unrelated historical fixtures
and documents are outside this approved conversion.

Status: applied and verified locally. Plugin guidance and its installed package
are refreshed; reviewed section writes and regenerated export preserve metadata,
source evidence, content and catalog state. Exact standalone restoration passed,
as did all 792 tests without skips. Recovery copies remain outside Git.
Git HEAD/index are unchanged; no commit or push was performed.
