#!/usr/bin/env python3
"""Project hook runner. Failures are visible, never return source content to Codex."""
import argparse
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))


def main():
    from personal_context_mcp.memory import MAX_INPUT, capture_hook, load_config, replay
    parser = argparse.ArgumentParser()
    parser.add_argument("--config", required=True)
    args = parser.parse_args()
    try:
        data = sys.stdin.buffer.read(MAX_INPUT + 1)
        if len(data) > MAX_INPUT:
            raise ValueError("Oversized hook")
        payload = json.loads(data)
        cfg = load_config(args.config)
        report = capture_hook(cfg, payload)
        # Normal completion/resume reconciles supported local transcript text.
        # Interrupt and SessionEnd keep to the short host timeout and inline data.
        if (not report.get("ignored") and not report.get("paused") and
                payload.get("hook_event_name") in {"Stop", "SessionStart"} and
                payload.get("transcript_path")):
            report = replay(cfg, payload["transcript_path"],
                            expected_session_id=payload.get("session_id"))
        if report.get("gaps"):
            print("Personal Context: capture is partial; inspect the private capture status.", file=sys.stderr)
        # No stdout: captured text must never become injected hook context.
        return 0
    except Exception:
        print("Personal Context: encrypted capture failed; source history was not deleted. Run memory status.",
              file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
