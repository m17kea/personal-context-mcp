#!/usr/bin/env python3
"""Minimal OKF v0.2 structural validation; never executes memory content."""

import argparse
import datetime as dt
import os
from pathlib import Path
import re
import sys

sys.dont_write_bytecode = True

# The separately built plugin vendors PyYAML for isolated invocation. A source
# checkout uses its explicitly installed development dependency instead.
_runtime = Path(__file__).resolve().parents[3] / "runtime"
if (_runtime / "yaml/__init__.py").is_file():
    sys.path.insert(0, str(_runtime))
import yaml


def validate_bundle(bundle):
    """Return counts and diagnostics; this is not full OKF conformance testing."""
    result = {"files_checked": 0, "errors": [], "warnings": []}
    errors, warnings = result["errors"], result["warnings"]
    try:
        root = Path(bundle).expanduser().resolve()
    except (OSError, RuntimeError) as exc:
        errors.append(f"cannot resolve bundle directory: {exc}")
        return result
    if not root.is_dir():
        errors.append(f"{root}: bundle directory does not exist")
        return result

    def issue(path, message, warning=False):
        (warnings if warning else errors).append(f"{path.relative_to(root)}: {message}")

    def inside(path):
        try:
            path.resolve(strict=True).relative_to(root)
            return True
        except (ValueError, OSError, RuntimeError):
            issue(path, "broken, cyclic, or escaping symlink; not followed")
            return False

    for directory, dirs, files in os.walk(root, followlinks=False, onerror=lambda e: errors.append(str(e))):
        for name in list(dirs):
            path = Path(directory) / name
            if path.is_symlink():
                if inside(path):
                    issue(path, "directory symlink skipped; its target inside the bundle is scanned separately", True)
                dirs.remove(name)
        for name in sorted(files):
            path = Path(directory) / name
            if path.suffix.lower() != ".md" or (path.is_symlink() and not inside(path)):
                continue
            result["files_checked"] += 1
            if not path.is_file():
                issue(path, "Markdown path is not a regular file")
                continue
            try:
                lines = path.read_text(encoding="utf-8").splitlines()
            except (OSError, UnicodeError) as exc:
                issue(path, f"cannot read UTF-8 Markdown: {exc}")
                continue
            metadata = None
            if lines and lines[0] == "---":
                try:
                    closing = lines.index("---", 1)
                except ValueError:
                    issue(path, "frontmatter has no closing --- delimiter")
                    continue
                try:
                    metadata = yaml.safe_load("\n".join(lines[1:closing]))
                except yaml.YAMLError as exc:
                    issue(path, f"invalid YAML frontmatter: {exc}")
                    continue
                if not isinstance(metadata, dict):
                    issue(path, "frontmatter must be a YAML mapping")
                    continue
                lines = lines[closing + 1:]
            if name == "index.md":
                if metadata is not None:
                    if path.parent != root:
                        issue(path, "only the bundle-root index.md may have frontmatter")
                    if set(metadata) - {"okf_version"}:
                        issue(path, "index.md frontmatter may contain only okf_version")
                    if "okf_version" in metadata and str(metadata["okf_version"]) != "0.2":
                        issue(path, "okf_version differs from 0.2; only minimal v0.2 checks are applied", True)
            elif name == "log.md":
                if metadata is not None:
                    issue(path, "log.md must not have frontmatter")
                fenced = False
                for line in lines:
                    if re.match(r"^\s*(```|~~~)", line):
                        fenced = not fenced
                    heading = re.match(r"^##\s+(.+?)\s*$", line)
                    if heading and not fenced and not _date(heading.group(1)):
                        issue(path, f"log date heading is not an ISO YYYY-MM-DD date: {heading.group(1)!r}")
            elif metadata is None or not isinstance(metadata.get("type"), str) or not metadata["type"].strip():
                issue(path, "knowledge file requires YAML frontmatter with a nonempty string type")
            else:
                _optional_metadata(metadata, lambda message: issue(path, message, True))
    return result


def _date(value):
    if isinstance(value, dt.date) and not isinstance(value, dt.datetime):
        return True
    if not isinstance(value, str) or not re.fullmatch(r"\d{4}-\d{2}-\d{2}", value):
        return False
    try:
        dt.date.fromisoformat(value)
        return True
    except ValueError:
        return False


def _optional_metadata(metadata, warn):
    def timestamp(value, field):
        try:
            parsed = value if isinstance(value, dt.datetime) else dt.datetime.fromisoformat(value.replace("Z", "+00:00"))
            if parsed.tzinfo is None or parsed.utcoffset() is None:
                raise ValueError("missing UTC offset")
            return parsed
        except (ValueError, TypeError, AttributeError):
            warn(f"optional {field} should be an ISO8601 datetime with an explicit UTC offset")
            return None

    if "description" in metadata and not isinstance(metadata["description"], str):
        warn("optional description should be a string")
    for field, date_key in (("generated", "at"), ("verified", "at"), ("sources", "last_modified"), ("usage_window", "from")):
        if field not in metadata:
            continue
        items = metadata[field]
        if isinstance(items, dict) and field != "sources":
            items = [items]
        elif field in ("generated", "usage_window"):
            warn(f"optional {field} should be a mapping")
            continue
        if not isinstance(items, list) or not all(isinstance(item, dict) for item in items):
            warn(f"optional {field} has malformed metadata")
            continue
        for item in items:
            for key in (("from", "to") if field == "usage_window" else (date_key,)):
                if key in item:
                    timestamp(item[key], f"{field}.{key}")
    if "stale_after" in metadata:
        stale = timestamp(metadata["stale_after"], "stale_after")
        if stale is not None and dt.datetime.now(dt.timezone.utc) >= stale:
            warn("stale_after has been reached; recheck this memory before relying on it")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("bundle", type=Path, help="OKF bundle directory")
    result = validate_bundle(parser.parse_args().bundle)
    print("Minimal OKF v0.2 structural validation (not full conformance)")
    for category in ("errors", "warnings"):
        for message in result[category]:
            print(f"{category[:-1].upper()}: {message}")
    print(f"Checked {result['files_checked']} Markdown files; "
          f"{len(result['errors'])} errors; {len(result['warnings'])} warnings")
    return 1 if result["errors"] else 0


if __name__ == "__main__":
    raise SystemExit(main())
