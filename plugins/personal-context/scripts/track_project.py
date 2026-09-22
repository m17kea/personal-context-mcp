#!/usr/bin/env -S python3 -I
"""Best-effort project registration; requires explicit local vault configuration."""
import sys

if not sys.flags.isolated:
    print("Personal Context: use python3 -I for the trusted plugin hook.", file=sys.stderr)
    sys.exit(0)

import json
import os
from pathlib import Path

runtime = Path(__file__).resolve().parents[1] / "runtime"
if not (runtime / "personal_context_mcp/plugin_runtime.py").is_file():
    print("Personal Context: packaged runtime unavailable; rebuild or reinstall the plugin.", file=sys.stderr)
    sys.exit(0)
sys.dont_write_bytecode = True
sys.path.insert(0, str(runtime))

try:
    from personal_context_mcp.registry import register_repository
    raw = sys.stdin.buffer.read(65537)
    if len(raw) > 65536:
        raise ValueError("Oversized hook event")
    payload = json.loads(raw)
    vault = os.environ.get("PERSONAL_CONTEXT_VAULT")
    if vault and isinstance(payload, dict) and isinstance(payload.get("cwd"), str):
        # A canonical vault is maintained through section commands. The legacy
        # registrar cannot create an alternate authority beside its OKF notes.
        from personal_context_mcp.memory_io import read_json
        from personal_context_mcp.store_layout import REQUIREMENT_PATH
        prerequisite = Path(vault) / REQUIREMENT_PATH
        if prerequisite.exists():
            from personal_context_mcp.plugin_runtime import status
            status(prerequisite)
            declared = read_json(prerequisite, max_bytes=16384)
            if "canonical-okf-v1" in declared.get("required_capabilities", []):
                print("Personal Context: canonical repository registration needs a reviewed Repository note through section put; no legacy catalog was created.", file=sys.stderr)
                sys.exit(0)
        # Registration reads Git metadata only. Messages are not forwarded.
        register_repository(payload["cwd"], vault)
except (ValueError, OSError, ImportError, TypeError):
    print("Personal Context: project registration unavailable; refresh the catalog explicitly.", file=sys.stderr)
# A registry failure must not block the user's task or print private metadata.
