---
type: Decision
title: Support explicitly requested encrypted SSH key backups
description: A dedicated recovery workflow keeps selected OpenSSH keys encrypted throughout canonical context storage.
status: stable
---
# Encrypted SSH recovery assets

The owner requested extending Personal Context to support encrypted SSH private-key
backups and then using that workflow to back up selected local keys. PC-060 accepts
this bounded exception to the earlier blanket exclusion of private keys from
encrypted Git exports. The ordinary note, capture and export classifier must
continue rejecting credentials. This does not authorize a generic secret store,
background key discovery, underlying OS backup or public-source publication.

The implementation choice is a dedicated age-encrypted recovery asset under
`.metadata/ssh-backups/`, with an optional store capability. Keep source filenames,
private/public key contents and restoration metadata inside the encrypted payload;
keep that asset encrypted even in the local editable vault. Explicit key selection,
bounded parsing and byte-preserving restoration into a new owner-only directory
make recovery independent of the note-writing interface. The age identity stays
outside the context store, and local verification must not be described as an
independent recovery drill.

The [workflow](../../docs/ssh-backups.md) documents the implemented commands and
boundaries. The full suite passed 866 tests without skips with real age encryption.
Independent review and standalone disposable-key tests passed, including
canonical refresh and re-export preservation. Installed-plugin refresh, actual
backup and remote synchronization outcomes remain separate operational checks;
independent age-identity recovery is not established by these tests. This note
contains no personal filenames, key contents or backup identifiers.
