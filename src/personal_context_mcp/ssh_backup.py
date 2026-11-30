"""Explicit, encrypted SSH-key recovery assets, separate from readable notes.

Only selected OpenSSH private keys and their optional public companions are read.
Plaintext key bytes and filenames remain in memory until an explicitly requested
restore to a new private directory. The age identity is never part of a backup.
Envelope checks are structural; verify/restore authenticate with age as well.
"""

import base64
import binascii
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import re
import stat
import struct

from . import migration_bundle as boundary
from .memory_io import open_regular, safe_path, write_private
from .memory_store import AgeCipher, _outside_git
from .store_layout import REQUIREMENT_PATH, transport_present


CAPABILITY = "ssh-key-backup-v1"
FORMAT = "personal-context-ssh-key-backup/v1"
PREFIX = ".metadata/ssh-backups/"
MAX_KEYS = 32
MAX_KEY_BYTES = 64 * 1024
MAX_PLAINTEXT_BYTES = 1024 * 1024
MAX_CIPHERTEXT_BYTES = 2 * 1024 * 1024
_SLUG = re.compile(r"[a-z0-9]+(?:-[a-z0-9]+)*\Z")
_NAME = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]{0,155}\Z")
_HASH = re.compile(r"[a-f0-9]{64}\Z")
_AGE_HEADER = re.compile(
    rb"age-encryption.org/v1\n-> X25519 ([A-Za-z0-9+/]{43})\n"
    rb"([A-Za-z0-9+/]{43})\n--- ([A-Za-z0-9+/]{43})\n")
_PRIVATE_BEGIN = b"-----BEGIN OPENSSH PRIVATE KEY-----"
_PRIVATE_END = b"-----END OPENSSH PRIVATE KEY-----"


class SSHBackupError(ValueError):
    """Static diagnostics: no source contents, key names or full paths."""


def _fail(code):
    raise SSHBackupError(code)


def _hash(data):
    return hashlib.sha256(data).hexdigest()


def is_backup_path(path):
    if type(path) is not str or not path.startswith(PREFIX) or not path.endswith(".age"):
        return False
    name = path[len(PREFIX):-4]
    return len(name) <= 80 and _SLUG.fullmatch(name) is not None


def validate_ciphertext(data):
    """Validate the bounded single-X25519 age envelope; return True or raise.

    This does not authenticate ciphertext. Call verify_bytes with an identity
    before reporting successful recovery or accepting a newly created backup.
    """
    if type(data) is not bytes or not 180 <= len(data) <= MAX_CIPHERTEXT_BYTES:
        _fail("invalid-ssh-backup-ciphertext")
    match = _AGE_HEADER.match(data)
    if match is None or len(data) - match.end() < 32:
        _fail("invalid-ssh-backup-age-envelope")
    for encoded in match.groups():
        raw = base64.b64decode(encoded + b"=", validate=True)
        if len(raw) != 32 or base64.b64encode(raw).rstrip(b"=") != encoded:
            _fail("invalid-ssh-backup-age-envelope")
    if any(marker in data for marker in
           (b"-----BEGIN", b"-----END", b"AGE-SECRET-KEY-", b"openssh-key-v1\x00")):
        _fail("plaintext-key-marker-in-ssh-backup")
    return True


def _take_string(data, offset):
    if offset + 4 > len(data):
        _fail("invalid-openssh-private-key")
    size = struct.unpack_from(">I", data, offset)[0]
    offset += 4
    if size > MAX_KEY_BYTES or offset + size > len(data):
        _fail("invalid-openssh-private-key")
    return data[offset:offset + size], offset + size


def _public_fields(blob):
    kind, offset = _take_string(blob, 0)
    fields = []
    count = 1 if kind == b"ssh-ed25519" else 2
    if kind not in (b"ssh-ed25519", b"ssh-rsa", b"ecdsa-sha2-nistp256",
                    b"ecdsa-sha2-nistp384", b"ecdsa-sha2-nistp521"):
        _fail("unsupported-openssh-key-type")
    for _ in range(count):
        value, offset = _take_string(blob, offset)
        if not value:
            _fail("invalid-openssh-private-key")
        fields.append(value)
    if offset != len(blob):
        _fail("invalid-openssh-private-key")
    if kind == b"ssh-ed25519" and len(fields[0]) != 32:
        _fail("invalid-openssh-private-key")
    if kind.startswith(b"ecdsa-"):
        sizes = {b"nistp256": 65, b"nistp384": 97, b"nistp521": 133}
        if (fields[0] != kind[len(b"ecdsa-sha2-"):]
                or len(fields[1]) != sizes.get(fields[0]) or fields[1][0] != 4):
            _fail("invalid-openssh-private-key")
    return kind, fields


def _check_unencrypted(private, kind, fields):
    if private[:4] != private[4:8]:
        _fail("invalid-openssh-private-key-checkints")
    inner_kind, offset = _take_string(private, 8)
    if inner_kind != kind:
        _fail("invalid-openssh-private-key")
    values = []
    count = 2 if kind == b"ssh-ed25519" else 6 if kind == b"ssh-rsa" else 3
    for _ in range(count):
        value, offset = _take_string(private, offset)
        if not value:
            _fail("invalid-openssh-private-key")
        values.append(value)
    if kind == b"ssh-ed25519":
        if values[0] != fields[0] or len(values[1]) != 64 or values[1][32:] != fields[0]:
            _fail("invalid-openssh-private-key")
    elif kind == b"ssh-rsa":
        if values[:2] != [fields[1], fields[0]]:
            _fail("invalid-openssh-private-key")
    elif values[:2] != fields or len(values[2]) > 67:
        _fail("invalid-openssh-private-key")
    _comment, offset = _take_string(private, offset)
    padding = private[offset:]
    if len(padding) > 16 or padding != bytes(range(1, len(padding) + 1)):
        _fail("invalid-openssh-private-key-padding")


def _private_public_blob(data):
    """Read the public component of an OpenSSH container without decrypting it."""
    if type(data) is not bytes or not 1 <= len(data) <= MAX_KEY_BYTES:
        _fail("invalid-openssh-private-key")
    lines = data.splitlines()
    if (len(lines) < 3 or lines[0] != _PRIVATE_BEGIN or lines[-1] != _PRIVATE_END
            or any(not line or len(line) > 76 for line in lines[1:-1])):
        _fail("ssh-backup-requires-openssh-private-key-format")
    try:
        raw = base64.b64decode(b"".join(lines[1:-1]), validate=True)
    except (ValueError, binascii.Error):
        _fail("invalid-openssh-private-key")
    magic = b"openssh-key-v1\x00"
    if not raw.startswith(magic):
        _fail("invalid-openssh-private-key")
    offset = len(magic)
    cipher, offset = _take_string(raw, offset)
    kdf, offset = _take_string(raw, offset)
    options, offset = _take_string(raw, offset)
    if not cipher or not kdf or any(byte < 33 or byte > 126 for byte in cipher + kdf):
        _fail("invalid-openssh-private-key")
    if cipher == b"none":
        if kdf != b"none" or options:
            _fail("invalid-openssh-private-key")
    else:
        if (cipher not in (b"aes128-ctr", b"aes192-ctr", b"aes256-ctr",
                           b"aes128-cbc", b"aes192-cbc", b"aes256-cbc")
                or kdf != b"bcrypt"):
            _fail("unsupported-openssh-key-encryption")
        salt, option_offset = _take_string(options, 0)
        if (len(salt) < 16 or option_offset + 4 != len(options)
                or struct.unpack_from(">I", options, option_offset)[0] == 0):
            _fail("invalid-openssh-key-encryption-options")
    if offset + 4 > len(raw) or struct.unpack_from(">I", raw, offset)[0] != 1:
        _fail("ssh-backup-requires-single-key-container")
    public, offset = _take_string(raw, offset + 4)
    private, offset = _take_string(raw, offset)
    # This first format supports OpenSSH containers with no trailing material.
    if offset != len(raw) or not public or len(private) < 16:
        _fail("invalid-openssh-private-key")
    kind, fields = _public_fields(public)
    if len(private) % (8 if cipher == b"none" else 16):
        _fail("invalid-openssh-private-key")
    if cipher == b"none":
        _check_unencrypted(private, kind, fields)
    return kind, public


def _check_public(data, expected):
    if type(data) is not bytes or not 1 <= len(data) <= MAX_KEY_BYTES or b"\x00" in data:
        _fail("invalid-ssh-public-key")
    lines = data.splitlines()
    if len(lines) != 1:
        _fail("invalid-ssh-public-key")
    fields = lines[0].split(None, 2)
    try:
        blob = base64.b64decode(fields[1], validate=True) if len(fields) >= 2 else b""
    except (ValueError, binascii.Error):
        _fail("invalid-ssh-public-key")
    if len(fields) < 2 or (fields[0], blob) != expected:
        _fail("ssh-public-key-does-not-match-private-key")


def _read_source(path, *, private):
    path = safe_path(path)
    _outside_git(path)
    with open_regular(path, private=private) as stream:
        before = os.fstat(stream.fileno())
        if (before.st_uid != os.getuid() or before.st_nlink != 1
                or stat.S_IMODE(before.st_mode) & 0o022 or before.st_size > MAX_KEY_BYTES):
            _fail("unsafe-ssh-key-source")
        data = stream.read(MAX_KEY_BYTES + 1)
        after = os.fstat(stream.fileno())
        if boundary._signature(before) != boundary._signature(after):
            _fail("ssh-key-changed-during-read")
    if not data or len(data) > MAX_KEY_BYTES:
        _fail("ssh-key-exceeds-read-bound")
    return data


def _json_object(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            _fail("invalid-ssh-backup-payload")
        result[key] = value
    return result


def _decode_payload(data):
    if type(data) is not bytes or not 1 <= len(data) <= MAX_PLAINTEXT_BYTES:
        _fail("invalid-ssh-backup-payload-size")
    try:
        payload = json.loads(data, object_pairs_hook=_json_object)
    except (ValueError, UnicodeError, RecursionError):
        _fail("invalid-ssh-backup-payload")
    if (type(payload) is not dict or set(payload) != {"format", "created_at", "files"}
            or payload["format"] != FORMAT or type(payload["created_at"]) is not str
            or type(payload["files"]) is not list or not 1 <= len(payload["files"]) <= MAX_KEYS * 2):
        _fail("invalid-ssh-backup-payload")
    try:
        timestamp = datetime.fromisoformat(payload["created_at"])
        if timestamp.utcoffset() is None:
            _fail("invalid-ssh-backup-date")
    except ValueError:
        _fail("invalid-ssh-backup-date")
    files, kinds = {}, {}
    for row in payload["files"]:
        if (type(row) is not dict or set(row) != {"name", "kind", "sha256", "data"}
                or type(row["name"]) is not str or not _NAME.fullmatch(row["name"])
                or row["name"] in files or row["kind"] not in ("private", "public")
                or type(row["sha256"]) is not str or not _HASH.fullmatch(row["sha256"])
                or type(row["data"]) is not str or len(row["data"]) > MAX_KEY_BYTES * 2):
            _fail("invalid-ssh-backup-file-record")
        try:
            contents = base64.b64decode(row["data"], validate=True)
        except (ValueError, binascii.Error):
            _fail("invalid-ssh-backup-file-record")
        if not 1 <= len(contents) <= MAX_KEY_BYTES or _hash(contents) != row["sha256"]:
            _fail("ssh-backup-file-integrity-failed")
        if (row["kind"] == "private") == row["name"].endswith(".pub"):
            _fail("invalid-ssh-backup-key-name")
        files[row["name"]] = contents
        kinds[row["name"]] = row["kind"]
    private = {name: _private_public_blob(contents) for name, contents in files.items()
               if kinds[name] == "private"}
    if not 1 <= len(private) <= MAX_KEYS:
        _fail("invalid-ssh-backup-key-count")
    for name, contents in files.items():
        if kinds[name] == "public":
            if name[:-4] not in private:
                _fail("unpaired-ssh-public-key")
            _check_public(contents, private[name[:-4]])
    return files, len(private)


def _decrypt(data, cipher):
    validate_ciphertext(data)
    if cipher is None:
        _fail("ssh-backup-verification-needs-identity")
    try:
        plaintext = cipher.decrypt(data)
    except Exception:
        _fail("ssh-backup-decryption-failed")
    files, count = _decode_payload(plaintext)
    return plaintext, files, count


def _summary(count, files):
    return {"format": FORMAT, "keys": count, "public_keys": len(files) - count,
            "verified": True, "key_contents_included": False, "published": False}


def verify_bytes(data, cipher):
    """Authenticate and validate a complete encrypted bundle; return counts only."""
    _plaintext, files, count = _decrypt(data, cipher)
    return _summary(count, files)


def _read_backup(backup):
    with open_regular(safe_path(backup)) as stream:
        before = os.fstat(stream.fileno())
        if before.st_size > MAX_CIPHERTEXT_BYTES:
            _fail("ssh-backup-exceeds-read-bound")
        data = stream.read(MAX_CIPHERTEXT_BYTES + 1)
        if boundary._signature(before) != boundary._signature(os.fstat(stream.fileno())):
            _fail("ssh-backup-changed-during-read")
    validate_ciphertext(data)
    return data


def verify(backup, cipher):
    return verify_bytes(_read_backup(backup), cipher)


def create(vault, name, keys, cipher, *, include_public=True):
    """Add an authenticated immutable snapshot and opt-in capability to a vault."""
    from .canonical_context import validate_files
    from .section_commands import _inventory, _vault_lock
    if type(name) is not str or not is_backup_path(PREFIX + name + ".age"):
        _fail("invalid-ssh-backup-name")
    if not isinstance(keys, (list, tuple)) or not 1 <= len(keys) <= MAX_KEYS:
        _fail("ssh-backup-requires-explicit-bounded-key-list")
    if type(include_public) is not bool or cipher is None:
        _fail("invalid-ssh-backup-options")
    vault = safe_path(vault)
    _outside_git(vault)
    if transport_present(vault):
        _fail("ssh-backup-create-requires-editable-vault")
    rows, observed = [], {}
    for selected in keys:
        source = safe_path(selected)
        if (not _NAME.fullmatch(source.name) or source.name.endswith(".pub")
                or source.name in observed):
            _fail("duplicate-or-invalid-ssh-key-name")
        if source == getattr(cipher, "identity", None):
            _fail("ssh-backup-cannot-contain-recovery-identity")
        data = _read_source(source, private=True)
        expected = _private_public_blob(data)
        observed[source.name] = data
        rows.append({"name": source.name, "kind": "private", "sha256": _hash(data),
                     "data": base64.b64encode(data).decode("ascii")})
        public = source.with_name(source.name + ".pub")
        if include_public and (public.exists() or public.is_symlink()):
            contents = _read_source(public, private=False)
            _check_public(contents, expected)
            observed[public.name] = contents
            rows.append({"name": public.name, "kind": "public", "sha256": _hash(contents),
                         "data": base64.b64encode(contents).decode("ascii")})
    payload = {"format": FORMAT, "created_at": datetime.now(timezone.utc).isoformat(),
               "files": sorted(rows, key=lambda row: row["name"])}
    plaintext = (json.dumps(payload, sort_keys=True, separators=(",", ":")) + "\n").encode()
    _decode_payload(plaintext)
    try:
        ciphertext = cipher.encrypt(plaintext)
    except Exception:
        _fail("ssh-backup-encryption-failed")
    recovered, files, count = _decrypt(ciphertext, cipher)
    if recovered != plaintext or files != observed:
        _fail("ssh-backup-roundtrip-verification-failed")
    relative = PREFIX + name + ".age"
    with _vault_lock(vault) as (root, identity):
        current = _inventory(root, private=True)
        if not validate_files(current)["valid"]:
            _fail("ssh-backup-requires-valid-canonical-vault")
        if relative in current:
            _fail("ssh-backup-name-already-exists")
        old_requirement = current[REQUIREMENT_PATH]
        requirement = json.loads(old_requirement)
        if CAPABILITY not in requirement["required_capabilities"]:
            requirement["required_capabilities"].append(CAPABILITY)
        new_requirement = (json.dumps(requirement, sort_keys=True, indent=2) + "\n").encode()
        proposed = dict(current, **{REQUIREMENT_PATH: new_requirement, relative: ciphertext})
        if not validate_files(proposed)["valid"]:
            _fail("ssh-backup-proposed-vault-is-invalid")
        if _inventory(root, private=True) != current:
            _fail("ssh-backup-vault-changed-during-validation")
        info = root.stat()
        if (info.st_dev, info.st_ino) != identity:
            _fail("ssh-backup-vault-moved-during-write")
        changed = new_requirement != old_requirement
        if changed:
            write_private(root / REQUIREMENT_PATH, new_requirement, replace=True)
        try:
            write_private(root / relative, ciphertext)
        except BaseException:
            if changed:
                with open_regular(root / REQUIREMENT_PATH, private=True) as stream:
                    still_current = stream.read(len(new_requirement) + 1) == new_requirement
                if still_current:
                    write_private(root / REQUIREMENT_PATH, old_requirement, replace=True)
            raise
    return {**_summary(count, files), "created": True, "backup": relative,
            "ciphertext_sha256": _hash(ciphertext), "exported": False}


def restore(backup, destination, cipher):
    """Restore authenticated bytes to a new private directory; never overwrite."""
    destination = safe_path(destination)
    _outside_git(destination)
    if any((candidate / REQUIREMENT_PATH).exists()
           for candidate in (destination, *destination.parents)):
        _fail("ssh-backup-restore-must-be-outside-context-store")
    if destination.exists() or destination.is_symlink():
        _fail("ssh-backup-restore-requires-new-directory")
    _plaintext, files, count = _decrypt(_read_backup(backup), cipher)
    identity = getattr(cipher, "identity", None)
    if identity is not None:
        identity = safe_path(identity)
        if destination == identity or destination in identity.parents:
            _fail("ssh-backup-restore-must-be-separate-from-identity")
    with boundary._new_tree(destination) as root:
        for name, data in sorted(files.items()):
            boundary._write(root, name, data)
    return {**_summary(count, files), "restored": True, "overwrote_existing": False}


def add_commands(commands):
    command = commands.add_parser("ssh-backup", help="Explicit encrypted SSH-key backup and recovery")
    actions = command.add_subparsers(dest="ssh_backup_action", required=True)
    for action in ("create", "verify", "restore"):
        parser = actions.add_parser(action)
        parser.add_argument("--config", help="Existing private Personal Context encryption configuration")
        parser.add_argument("--identity", help="Independent age recovery identity, never included in backups")
        parser.add_argument("--recipient", help="age X25519 public recipient required for create without --config")
        parser.add_argument("--age-binary", default="age")
        if action == "create":
            parser.add_argument("--vault", required=True)
            parser.add_argument("--name", required=True, help="New immutable snapshot name; no private identifying details")
            parser.add_argument("--key", action="append", required=True, help="Explicit OpenSSH private key; repeat for each selected key")
            parser.add_argument("--no-public", action="store_true", help="Do not include paired .pub files")
        else:
            parser.add_argument("--backup", required=True)
        if action == "restore":
            parser.add_argument("--destination", required=True)


class _RecoveryCipher(AgeCipher):
    """Identity-only age reads; no public recipient is needed for decryption."""

    def __init__(self, binary, identity):
        self.binary = os.fspath(binary)
        self.identity = safe_path(identity)
        self.recipient = None

    def encrypt(self, data):
        _fail("ssh-backup-encryption-requires-public-recipient")


def run(args):
    if args.config:
        if args.identity or args.recipient:
            _fail("ssh-backup-use-config-or-explicit-key-options")
        from .memory import load_config
        config = load_config(args.config, require_project=False)
        cipher = AgeCipher(config["age_binary"], config["recipient"], config["identity_file"])
    else:
        if not args.identity:
            _fail("ssh-backup-requires-recovery-identity")
        if args.ssh_backup_action == "create":
            if not args.recipient:
                _fail("ssh-backup-create-requires-public-recipient")
            cipher = AgeCipher(args.age_binary, args.recipient, args.identity)
        else:
            cipher = _RecoveryCipher(args.age_binary, args.identity)
    if args.ssh_backup_action == "create":
        return create(args.vault, args.name, args.key, cipher, include_public=not args.no_public)
    if args.ssh_backup_action == "verify":
        return verify(args.backup, cipher)
    if args.ssh_backup_action == "restore":
        return restore(args.backup, args.destination, cipher)
    _fail("unknown-ssh-backup-command")
