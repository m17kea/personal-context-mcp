#!/usr/bin/env -S python3 -I
"""Run only the packaged runtime, isolated from cwd, PYTHONPATH and user site."""
import sys

if not sys.flags.isolated:
    sys.exit("Personal Context prerequisite: run this trusted plugin launcher with python3 -I.")

from pathlib import Path

runtime = Path(__file__).resolve().parents[1] / "runtime"
package = runtime / "personal_context_mcp"
if (runtime.is_symlink() or package.is_symlink()
        or not (package / "__init__.py").is_file()
        or not (package / "__main__.py").is_file()
        or not (package / "plugin_runtime.py").is_file()):
    sys.exit("Personal Context prerequisite: the packaged plugin runtime is missing; build or install the complete trusted plugin outside the context store.")

sys.dont_write_bytecode = True
sys.path.insert(0, str(runtime))
try:
    from personal_context_mcp.__main__ import main
    main()
except ImportError:
    sys.exit("Personal Context prerequisite: the packaged plugin runtime is incomplete; rebuild or reinstall the complete trusted plugin.")
