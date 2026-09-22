# Metadata layout and readable JSON

Requirement: PC-053. Status: implemented, migrated and verified locally on 2026-09-22.

The owner approved `.metadata/` as the hidden support directory, descriptive
filenames and human-readable JSON. Backward compatibility with the previous
current layout is not required. This refines PC-029 and PC-047–PC-052; it does not
change upstream OKF or the five authoritative knowledge sections.

```text
.metadata/
  index.md
  README.md
  plugin-requirements.json
  export/
    manifest.json
    inventory.json
```

The plugin requirement declares capabilities; it is not an installable plugin
manifest or executable configuration. The two Markdown files provide navigation
and a typed guide. `export/` contains the format manifest, its inventory and any
encrypted payloads. It is present even when every context file is ordinary.

The selective export format is `personal-context-selective-files`, version 2.
Its manifest has an `inventory` descriptor with a path, encryption flag, byte
length and SHA-256 checksum. Each inventory entry retains logical and stored-file
paths, classification, sizes, checksums and executable state. These records verify
the exported bytes; they do not become another authority for personal knowledge.

Generated JSON uses two-space indentation, readable Unicode, stable field ordering
and a final newline. File entries are ordered by logical path. Checksums bind the
actual formatted bytes, so the plugin regenerates the inventory and manifest
together. Ordinary authored content is preserved byte-for-byte unless a reviewed
metadata link or guide needs the new path.

When sensitive records exist, `inventory.age` replaces `inventory.json`; it keeps
their names and paths encrypted alongside the payloads. Sensitive Markdown remains
readable in the private working vault outside Git. Credentials and private keys
remain excluded. This naming change does not reclassify any knowledge.

## Verification

All 792 tests passed without skips, including actual encryption integration. The
standalone package restored and checked the complete candidate, and the installed
plugin was refreshed and verified against its build manifest. The current export
and readable vault match; catalog values and concept identities are preserved.
The superseded `_system` tree was removed, external recovery backups retained,
and Git HEAD/index left unchanged. No commit, push or public release was performed.
Fresh-task skill pickup remains a host acceptance check.

## Migration boundary

Current writers generate the new layout. Current readers reject the old
`_system/plugin.json` and `_system/protected/` layout, mixed layouts, and incomplete
export directories. They must not silently interpret failed export detection as
an editable vault. Old selective v1 recovery material requires its previous plugin;
this change does not add compatibility readers or rewrite historical records.

Verify the previous store with its compatible runtime before switching. Prepare
the new readable vault and updated links in a separate private candidate, then
use the new plugin to export, check and restore it. Compare complete logical
contents, concept identities, project/repository membership and classification.
Apply exact reviewed replacements with an external recovery backup; delete only
superseded files and directories proven empty. Preserve unrelated work and Git
history. Updating the checkout does not authorize a commit or push.

Use a copy or restore operation that includes hidden files. The plugin's scans and
restoration include `.metadata`; a shell wildcard such as `source/*` does not.

Historical import evidence can retain earlier source paths in provenance. Those
strings describe their original source and are not current metadata locations.
Legacy snapshot/source import tools are separate from the current selective format.
