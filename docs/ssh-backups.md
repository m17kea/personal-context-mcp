# Encrypted SSH key recovery

PC-060 adds an explicit recovery workflow for selected OpenSSH private-key files.
It is separate from memory capture and ordinary note export: credentials remain
excluded from those paths. The plugin encrypts an SSH backup before writing it
to the editable vault. Canonical export, refresh and context restoration retain
that encrypted asset without turning it into a readable note.

## Storage and recovery boundary

An asset lives at `.metadata/ssh-backups/<name>.age`; its store declares the
`ssh-key-backup-v1` capability. Choose a generic backup name, since this name,
the ciphertext size and its Git change history are visible in the private export.
Source filenames and key contents stay inside the encrypted payload. An optional
ordinary context note may explain the recovery procedure without embedding keys.

Creation reads only explicitly selected key paths. It includes their paired
`.pub` files when present unless `--no-public` is supplied. It preserves exact
source bytes and any existing key passphrase protection. This first slice
supports software Ed25519, RSA and NIST P-256/P-384/P-521 ECDSA keys in the
OpenSSH private-key container, either unencrypted or using bcrypt with AES
CTR/CBC. It uses one age X25519 recovery recipient. Legacy PEM files,
hardware-backed `sk` keys, other OpenSSH file ciphers and other age recipient
formats are rejected.
Symlinks, hard links, unsafe permissions, duplicate names, invalid inputs and
oversized bundles fail with content-free diagnostics. No private key is passed
as a command argument or included in command output.

Keep the age recovery identity outside the vault and both repositories, with an
independent recovery copy. A successfully decrypted backup using the current
machine's identity proves local recoverability, not recovery after losing that
machine. Existing SSH passphrases are still needed to use passphrase-protected
keys after restoration. Recovery does not test whether remote hosts still
authorize those keys.

## Create and verify

Run the separately installed trusted plugin with `python3 -I`; do not execute
code from a context checkout. All paths below are placeholders. Resolve the real
vault and encryption configuration using the plugin's routing command first.

```bash
python3 -I /trusted/plugin/scripts/cli.py ssh-backup create \
  --vault /private/context-vault \
  --name ssh-keys-2026-11-30 \
  --key /private/ssh/id_ed25519_example \
  --config /private/personal-context-mcp.json

python3 -I /trusted/plugin/scripts/cli.py ssh-backup verify \
  --backup /private/context-vault/.metadata/ssh-backups/ssh-keys-2026-11-30.age \
  --config /private/personal-context-mcp.json
```

Repeat `--key` for each private key to include. Alternatively, provide the public
`--recipient`, the separately protected `--identity` file and `--age-binary`
instead of configuration. Creation requires the recovery identity so it can
decrypt and compare the resulting payload before writing it. It refuses an
existing backup name. Verification authenticates and checks the bounded decrypted
payload in memory and returns a summary without key material or source names.
An ordinary `section check` without an identity validates the asset's structure
only and reports `ssh_backups_verified: false`; use an identity-backed check or
the dedicated verify command before claiming recovery has been verified.

After creation, use the usual reviewed `section prepare-export`, `section export`,
`section check`, `section prepare-refresh` and `section apply-refresh` workflow.
The opaque asset must remain indexed with the canonical export. Do not manually
add unrelated files or weaken the ordinary credential classifier. Review the
exact encrypted changes and follow the configured private Git synchronization
policy. Creation does not commit, push or prove an off-device copy exists.

Export and refresh authenticate SSH assets with the recovery identity; supply
the encryption configuration or explicit identity options for those operations.
Preparation and ordinary note editing may inspect ciphertext structure without
decrypting it. Existing backup paths and ciphertext bytes are immutable across
refresh: add a new named snapshot for later backups instead of replacing or
silently deleting an earlier backup.

## Restore selected backup

First obtain a compatible plugin, the chosen context revision and the independent
age recovery identity. A normal context import restores the backup as ciphertext.
Decrypt the selected asset only through the dedicated restore command:

```bash
python3 -I /trusted/plugin/scripts/cli.py ssh-backup restore \
  --backup /private/context-vault/.metadata/ssh-backups/ssh-keys-2026-11-30.age \
  --destination /private/recovered-ssh \
  --identity /private/recovery/age-identity.txt \
  --age-binary /trusted/age
```

The destination must be new and outside Git. Restore validates the complete
payload before writing, uses an owner-only directory and files, and never merges
into or overwrites an existing `.ssh` directory. Inspect the recovered files
locally before installing them where SSH will use them. Do not display private
key contents in chat, logs or a code review. Keep any recovery receipt limited
to the backup location, verification result and known recovery dependencies.

## Acceptance status

The local implementation passed the full 866-test suite without skips, using
real age encryption. Independent review and standalone tests with disposable
SSH keys also passed, including canonical refresh and re-export preservation.
This is source-level and packaged-workflow validation; installed-plugin refresh,
actual user backups and remote synchronization remain separate operational checks.
No published release or independently recovered identity is established here.
