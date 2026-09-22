"""Stable readable names and conservative, local Markdown link rewrites.

These helpers never read linked resources. Unicode letters/numbers are retained
in names; punctuation and whitespace become hyphens. IDs, rather than mutable
titles, remain the identity. The rewriter handles conventional inline Markdown
links, reference definitions and frontmatter ``resource`` scalars. Unsupported
syntax is left alone, including external URLs and code examples.
"""

from collections.abc import Mapping
import json
import posixpath
import re
import unicodedata
from urllib.parse import quote, unquote, urlsplit


MAX_FOLDER_BYTES = 160
_ID = re.compile(r"[0-9a-f]{64}\Z")
_RESERVED = {"con", "prn", "aux", "nul", "clock$", ".", "..", ".git", "_system"}
_RESERVED.update(f"{prefix}{number}" for prefix in ("com", "lpt") for number in range(1, 10))


def _truncate(text, byte_limit):
    return text.encode("utf-8")[:byte_limit].decode("utf-8", errors="ignore").rstrip("- .")


def _safe_folder(value):
    return (isinstance(value, str) and bool(value) and value not in {".", ".."}
            and not value.startswith((".", "_")) and not value.endswith((" ", "."))
            and len(value.encode("utf-8")) <= MAX_FOLDER_BYTES
            and not any(char in '/\\<>:"|?*' or unicodedata.category(char).startswith("C") for char in value)
            and value.split(".", 1)[0].casefold() not in _RESERVED)


def _slug(title):
    if not isinstance(title, str):
        raise ValueError("Conversation titles must be text")
    normalized = unicodedata.normalize("NFKC", title).casefold()
    pieces = [char if unicodedata.category(char)[0] in {"L", "N", "M"} else "-" for char in normalized]
    value = re.sub("-+", "-", "".join(pieces)).strip("-")
    if not value:
        value = "untitled-conversation"
    if value in _RESERVED:
        value = "conversation-" + value
    return value


def readable_name(title: str) -> str:
    """Derive a bounded readable basename without adding an identity suffix."""
    return _truncate(_slug(title), MAX_FOLDER_BYTES)


def validate_readable_name(name: str) -> str:
    """Validate a reviewed basename exactly, without silently changing it."""
    if not _safe_folder(name) or _slug(name) != name:
        raise ValueError("Reviewed conversation names must be canonical, bounded readable slugs")
    return name


def _name_key(name):
    return unicodedata.normalize("NFKC", name).casefold()


def conversation_folders(titles: Mapping[str, str], existing: Mapping[str, str] | None = None,
                         *, reviewed: Mapping[str, str] | None = None) -> dict[str, str]:
    """Return stable, portable single folder names keyed by 64-hex identity.

    Existing mappings are validated and reserved, including identities not in
    this batch, so reusing a partial catalog cannot collide with prior records.
    New names have no identity suffix. A collision needs an explicit reviewed
    name, not automatic disambiguation. Existing paths, including legacy names,
    remain unchanged; renaming those requires a separate migration.
    """
    if (not isinstance(titles, Mapping)
            or (existing is not None and not isinstance(existing, Mapping))
            or (reviewed is not None and not isinstance(reviewed, Mapping))):
        raise ValueError("Conversation names must be mappings")
    existing = existing or {}
    reviewed = reviewed or {}
    for identity in set(titles) | set(existing) | set(reviewed):
        if not isinstance(identity, str) or not _ID.fullmatch(identity):
            raise ValueError("Conversation identity must be a lowercase SHA-256 hex string")
    if set(reviewed) - (set(titles) | set(existing)):
        raise ValueError("Reviewed conversation identity is not in the supplied catalog")
    for title in titles.values():
        if not isinstance(title, str):
            raise ValueError("Conversation titles must be text")
    for identity, name in reviewed.items():
        validate_readable_name(name)
        if identity in existing and name != existing[identity]:
            raise ValueError("Renaming an existing conversation requires an explicit migration")
    reserved = set()
    for name in existing.values():
        if not _safe_folder(name):
            raise ValueError("Unsafe persisted conversation folder")
        folded = _name_key(name)
        if folded in reserved:
            raise ValueError("Conversation folder collision; readable name review required")
        reserved.add(folded)
    result = {}
    for identity in sorted(titles):
        if identity in existing:
            result[identity] = existing[identity]
            continue
        name = reviewed.get(identity, readable_name(titles[identity]))
        folded = _name_key(name)
        if folded in reserved:
            raise ValueError("Conversation folder collision; readable name review required")
        reserved.add(folded)
        result[identity] = name
    return result


def _logical(path):
    if not isinstance(path, str) or not path or path.startswith("/") or "\\" in path:
        raise ValueError("Expected a relative bundle path")
    if any(unicodedata.category(char).startswith("C") for char in path):
        raise ValueError("Invalid bundle path")
    normalized = posixpath.normpath(path)
    if normalized in {".", ".."} or normalized.startswith("../") or normalized != path.rstrip("/"):
        raise ValueError("Unsafe bundle path")
    return normalized


def _escaped(text, index):
    count = 0
    while index > 0 and text[index - 1] == "\\":
        count += 1
        index -= 1
    return count % 2 == 1


def _code_mask(text):
    """Mask fenced and backtick code without interpreting their contents."""
    mask = bytearray(len(text))
    fence = None
    offset = 0
    for line in text.splitlines(keepends=True):
        marker = re.match(r" {0,3}(`{3,}|~{3,})(.*)", line)
        if fence is not None:
            mask[offset:offset + len(line)] = b"\1" * len(line)
            if marker and marker[1][0] == fence[0] and len(marker[1]) >= fence[1] and not marker[2].strip():
                fence = None
        elif marker and (marker[1][0] != "`" or "`" not in marker[2]):
            fence = (marker[1][0], len(marker[1]))
            mask[offset:offset + len(line)] = b"\1" * len(line)
        offset += len(line)
    position = 0
    while position < len(text):
        if text[position] != "`" or mask[position] or _escaped(text, position):
            position += 1
            continue
        end = position
        while end < len(text) and text[end] == "`":
            end += 1
        width = end - position
        closer = re.compile(r"(?<!`)`{" + str(width) + r"}(?!`)")
        match = next((candidate for candidate in closer.finditer(text, end)
                      if not any(mask[candidate.start():candidate.end()])), None)
        if match:
            mask[position:match.end()] = b"\1" * (match.end() - position)
            position = match.end()
        else:
            position = end
    return mask


def _destination(text, start):
    """Return a destination span (without angle brackets) and syntax end."""
    if start >= len(text):
        return None
    if text[start] == "<":
        end = start + 1
        while end < len(text) and text[end] not in "\r\n":
            if text[end] == ">" and not _escaped(text, end):
                return start + 1, end, end + 1
            end += 1
        return None
    end, depth = start, 0
    while end < len(text):
        char = text[end]
        if char == "\\" and end + 1 < len(text):
            end += 2
            continue
        if char.isspace() or (char == ")" and depth == 0):
            break
        if char == "(":
            depth += 1
        elif char == ")":
            depth -= 1
        end += 1
    return (start, end, end) if depth == 0 and end > start else None


def _inline_end(text, end):
    """Require a closing parenthesis, permitting a conventional link title."""
    if re.match(r"\s*\)", text[end:]):
        return True
    match = re.match(r'''\s+(?:"(?:\\.|[^"\\])*"|'(?:\\.|[^'\\])*'|\((?:\\.|[^)\\])*\))\s*\)''', text[end:])
    return bool(match)


def _has_label(text, closing):
    depth = 0
    for offset in range(closing - 1, -1, -1):
        if text[offset] == "\n" and offset > 0 and text[offset - 1] == "\n":
            break
        if _escaped(text, offset):
            continue
        if text[offset] == "]":
            depth += 1
        elif text[offset] == "[":
            if depth == 0:
                return True
            depth -= 1
    return False


def _rewrite_target(raw, old_path, new_path, moves, *, resource=False):
    # Markdown escapes are syntax, not filename characters. Percent escapes
    # are decoded only after the URL has been separated from its fragment/query.
    unescaped = re.sub(r"\\([!\"#$%&'()*+,\-./:;<=>?@\[\]\\^_`{|}~ ])", r"\1", raw)
    try:
        parsed = urlsplit(unescaped)
    except ValueError:
        return raw
    if parsed.scheme or parsed.netloc or not parsed.path:
        return raw
    decoded = unquote(parsed.path)
    if "\\" in decoded or any(unicodedata.category(char).startswith("C") for char in decoded):
        return raw
    root_relative = decoded.startswith("/")
    if resource and not decoded.startswith(("./", "../", "/")):
        root_relative = True
    target = posixpath.normpath(decoded.lstrip("/") if root_relative else
                                posixpath.join(posixpath.dirname(old_path), decoded))
    if target in {".", ".."} or target.startswith("../"):
        return raw
    moved = target
    directory_note = False
    for source, destination, exact_directory in moves:
        if (target == source and (not exact_directory or decoded.endswith("/"))) or (
                not exact_directory and target.startswith(source + "/")):
            moved = destination + target[len(source):]
            directory_note = exact_directory
            break
    if moved == target and (root_relative or old_path == new_path):
        return raw
    if root_relative:
        result = ("/" if decoded.startswith("/") else "") + moved
    else:
        result = posixpath.relpath(moved, posixpath.dirname(new_path) or ".")
        if decoded.startswith("./") and not result.startswith("."):
            result = "./" + result
    if decoded.endswith("/") and not result.endswith("/") and not directory_note:
        result += "/"
    # Encode spaces, parentheses and literal fragments for portable Markdown.
    # Unicode remains readable; existing URL-escaped Unicode retains that style.
    safe = "/-._~!$&'*+,;=:@"
    if re.search(r"%[0-9a-fA-F]{2}", parsed.path):
        result = quote(result, safe=safe, encoding="utf-8")
    else:
        result = "".join(char if ord(char) > 127 else quote(char, safe=safe) for char in result)
    if parsed.query:
        result += "?" + parsed.query
    if parsed.fragment:
        result += "#" + parsed.fragment
    return result


def rewrite_links(data: bytes, old_document_path: str, new_document_path: str,
                  moves: Mapping[str, str]) -> bytes:
    """Rebase supported local links after a document or target moves.

    Paths are bundle-relative POSIX names. Exact and directory-prefix moves are
    accepted; the longest matching prefix wins. A move whose source ends with
    ``/`` matches that directory link exactly, so it can target a graph note
    without modifying its descendants. Ordinary Markdown links are
    relative to their document. An OKF frontmatter ``resource`` is bundle-root
    relative unless it explicitly starts with ``./`` or ``../``. Literal code,
    external URLs, fragments, unrelated text and line endings are preserved.
    """
    old_document_path, new_document_path = _logical(old_document_path), _logical(new_document_path)
    normalized_moves = sorted(((_logical(source), _logical(target), source.endswith("/"))
                               for source, target in moves.items()),
                              key=lambda item: (len(item[0]), item[2]), reverse=True)
    text = data.decode("utf-8")
    mask = _code_mask(text)
    replacements = []
    for match in re.finditer(r"\]\([ \t\r\n]*", text):
        if mask[match.start()] or _escaped(text, match.start()) or not _has_label(text, match.start()):
            continue
        span = _destination(text, match.end())
        if span and _inline_end(text, span[2]) and not any(mask[span[0]:span[1]]):
            start, end = span[:2]
            value = _rewrite_target(text[start:end], old_document_path, new_document_path, normalized_moves)
            if value != text[start:end]:
                replacements.append((start, end, value))
    for match in re.finditer(r"(?m)^ {0,3}\[(?!\^)[^\]\r\n]+\]:[ \t]*", text):
        if mask[match.start()]:
            continue
        span = _destination(text, match.end())
        if span:
            start, end = span[:2]
            value = _rewrite_target(text[start:end], old_document_path, new_document_path, normalized_moves)
            if value != text[start:end]:
                replacements.append((start, end, value))
    # Only the first YAML document is metadata; transcript excerpts elsewhere
    # that happen to say "resource:" remain untouched.
    frontmatter = re.match(r"\A\ufeff?---\r?\n.*?\r?\n---(?:\r?\n|\Z)", text, re.S)
    if frontmatter:
        for match in re.finditer(r"(?m)^[ \t]*(?:-[ \t]+)?resource:[ \t]*([^\r\n]+)", frontmatter[0]):
            scalar = match[1]
            scalar = re.split(r"[ \t]+#", scalar, maxsplit=1)[0].rstrip()
            if not scalar or scalar[0] in "|>{[&*!":
                continue
            quoted = scalar[0] if scalar[0] in "\"'" else None
            try:
                if quoted == '"':
                    value = json.loads(scalar)
                elif quoted == "'" and scalar.endswith("'"):
                    value = scalar[1:-1].replace("''", "'")
                elif quoted:
                    continue
                else:
                    value = scalar
            except (ValueError, TypeError):
                continue
            if not isinstance(value, str):
                continue
            updated = _rewrite_target(value, old_document_path, new_document_path, normalized_moves, resource=True)
            if updated != value:
                if quoted == '"':
                    updated = json.dumps(updated, ensure_ascii=False)
                elif quoted == "'":
                    updated = "'" + updated.replace("'", "''") + "'"
                replacements.append((match.start(1), match.start(1) + len(scalar), updated))
    for start, end, value in sorted(set(replacements), reverse=True):
        text = text[:start] + value + text[end:]
    return text.encode("utf-8")
