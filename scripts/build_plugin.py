#!/usr/bin/env python3
"""Build the project-owned plugin runtime from the reviewed Python source."""

import argparse
import hashlib
import json
import importlib.metadata
import re
from pathlib import Path
import shutil


def _json(value):
    return (json.dumps(value, sort_keys=True, separators=(",", ":")) + "\n").encode()


def main():
    root = Path(__file__).resolve().parents[1]
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, help="New standalone plugin directory")
    args = parser.parse_args()
    source = root / "plugins/personal-context"
    if args.output:
        if args.output.exists() or args.output.is_symlink():
            parser.error("output must not exist")
        if any(path.is_symlink() for path in args.output.parents):
            parser.error("unsafe output directory")
        shutil.copytree(source, args.output, ignore=shutil.ignore_patterns("runtime", "runtime-manifest.json", "__pycache__"))
        output = args.output
    else:
        output = source
    runtime = output / "runtime/personal_context_mcp"
    # Generated code only. Never copy executable recovery into a context store.
    if runtime.is_symlink() or runtime.parent.is_symlink():
        parser.error("unsafe generated runtime path")
    if runtime.exists():
        shutil.rmtree(runtime)
    runtime.mkdir(parents=True)
    for file in sorted((root / "src/personal_context_mcp").glob("*.py")):
        if file.is_symlink() or not file.is_file():
            parser.error("unsafe runtime source")
        shutil.copy2(file, runtime / file.name)
    # Vendor the reviewed pure-Python parser so isolated execution does not
    # depend on a source checkout, system yaml installation or native extension.
    import yaml
    parsed_version = re.fullmatch(r"([0-9]+)\.([0-9]+)\.([0-9]+)", yaml.__version__)
    if not parsed_version or not (6, 0, 3) <= tuple(map(int, parsed_version.groups())) < (7, 0, 0):
        parser.error("build requires installed PyYAML >=6.0.3,<7 (no network install is performed)")
    yaml_source = Path(yaml.__file__).resolve().parent
    yaml_target = output / "runtime/yaml"
    if yaml_target.is_symlink():
        parser.error("unsafe generated dependency path")
    if yaml_target.exists():
        shutil.rmtree(yaml_target)
    yaml_target.mkdir()
    for file in sorted(yaml_source.glob("*.py")):
        if file.is_symlink() or not file.is_file():
            parser.error("unsafe parser source")
        shutil.copy2(file, yaml_target / file.name)
    distribution = importlib.metadata.distribution("PyYAML")
    licenses = [file for file in (distribution.files or []) if str(file).endswith("/licenses/LICENSE")]
    if len(licenses) != 1:
        parser.error("installed PyYAML license could not be identified")
    license_source = Path(distribution.locate_file(licenses[0]))
    if license_source.is_symlink() or not license_source.is_file():
        parser.error("unsafe parser license source")
    license_target = output / "runtime/licenses"
    if license_target.is_symlink():
        parser.error("unsafe generated license directory")
    license_target.mkdir(exist_ok=True)
    shutil.copy2(license_source, license_target / "PyYAML-LICENSE")
    shutil.copy2(root / "LICENSE", output / "LICENSE")
    metadata = json.loads((output / ".codex-plugin/plugin.json").read_text())
    files = {}
    for file in sorted(output.rglob("*")):
        relative = file.relative_to(output)
        if "__pycache__" in relative.parts or relative.as_posix() == "runtime-manifest.json":
            continue
        if file.is_symlink():
            parser.error("plugin artifacts must not contain symlinks")
        if file.is_file():
            data = file.read_bytes()
            files[relative.as_posix()] = {"bytes": len(data), "sha256": hashlib.sha256(data).hexdigest()}
    manifest = {"format": "personal-context-plugin-build/v1", "plugin": metadata["name"],
                "version": metadata["version"], "dependencies": {"PyYAML": {"version": yaml.__version__, "implementation": "pure-python", "license": "runtime/licenses/PyYAML-LICENSE"}}, "files": files,
                "content_sha256": hashlib.sha256(_json(files)).hexdigest()}
    (output / "runtime-manifest.json").write_bytes(_json(manifest))
    print("Built self-contained Personal Context plugin runtime; runtime-manifest.json records content hashes, not a release signature")


if __name__ == "__main__":
    main()
