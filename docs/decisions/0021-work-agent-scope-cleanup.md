# Remove dedicated OS integration while preserving work references

Date: 2026-09-21. Requirements: PC-026–PC-027, PC-029, PC-031, PC-045–PC-046.
Status: approved cleanup applied locally and verified.

## User choices

Personal Context focuses on work and agent use. The owner requested removal of
material added specifically to manage underlying OS setup from this implementation
and the private context repository. The owner clarified that ordinary Projects
about the OS and its Repository records may remain. Their identity and useful
work relationships must survive this cleanup.

The owner approved the exact verified cleanup plan before application. This
approval covers that plan only; the requirement to review future proposed changes
remains.

## Applied implementation

Remove the dedicated setup discovery adapter, special repository role, generated
machine-setup category, graph associations to machine preferences and instructions
for restoring OS settings. Keep generic repository registration, cloning and
work/agent recovery. An external source uses the neutral `reference` role when
it should remain discoverable without that registration creating a Project or
treating it as persona/agent configuration. Independently saved host projects
remain genuine project evidence; a reference role does not erase them.

The private cleanup removes dedicated setup notes, source copies and OS backup
payloads, with corresponding coverage and integrity metadata updated. Preserve
ordinary Project and Repository concepts, their source identities and genuine
work relationships. Refresh copied compatibility modules only as required to
keep the retained recovery path coherent. Do not place private source content,
repository identities or backup paths in this public record.

Migrate an existing operational catalogue alongside its exported copies when it
still uses the removed role: preserve the repository identity, origin and revision,
change it to a neutral reference, and move its generated catalogue note and index
link to the repository category. This prevents old role metadata from blocking
future registrations and snapshots. Review and back up these local changes too.

## Verification and application boundary

The implementation suite passed: 544 tests with six skips. OKF and local links,
export/checkpoint integrity, fresh restoration and repeat graph export were
verified. Repository/project identities and retained protected source bytes were
preserved. The local operational catalogue accepts the migrated reference and
repeat registration does not create a duplicate note.

The exact live/candidate bytes and modes were rechecked before application.
Replaced and removed files have a private recovery backup outside both
repositories. The applied export and checkpoint match the reviewed candidate;
Git heads and indexes remain unchanged.

The separate setup repository, installed skills and live OS configuration stay
unchanged. Existing Git history and historical objects inside other retained
repository bundles are not rewritten; this is current-file cleanup, not history
erasure. No commit, push or installation was performed. Broader removal of the copied work/agent
runtime remains separate from this scope.

See [the operations boundary](0020-plugin-owned-operations.md),
[the context layout](../context-format.md) and [recovery](../migration.md).
