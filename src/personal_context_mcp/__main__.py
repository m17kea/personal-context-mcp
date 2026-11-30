"""Run with PYTHONPATH=src python3 -m personal_context_mcp demo --output DIR."""

import argparse
import json
import sqlite3
import subprocess

from .demo import DEMO, read_fixture, write_demo


def main():
    parser = argparse.ArgumentParser(description="Personal Context prototypes")
    commands = parser.add_subparsers(dest="command", required=True)
    demo = commands.add_parser("demo", help="Render synthetic, pre-extracted action proposals")
    demo.add_argument("--input", help="Synthetic JSON fixture; defaults to a built-in example")
    demo.add_argument("--output", required=True, help="Destination bundle directory (POSIX)")
    from .memory import add_commands, run
    add_commands(commands)
    from .migration import add_commands as migration_commands, run as migration_run
    migration_commands(commands)
    from .registry import add_commands as catalog_commands, run as catalog_run
    catalog_commands(commands)
    from .context_scaffold import add_commands as context_commands, run as context_run
    context_commands(commands)
    from .plugin_runtime import add_commands as plugin_commands, run as plugin_run, PluginRequirementError
    from .migration import BootstrapRetiredError
    from .context_scaffold import LegacyRecoveryRetirementRequired
    plugin_commands(commands)
    from .section_commands import add_commands as section_commands, run as section_run, SectionError
    section_commands(commands)
    from .routing import add_commands as routing_commands, run as routing_run, RoutingError
    routing_commands(commands)
    from .ssh_backup import add_commands as ssh_commands, run as ssh_run
    ssh_commands(commands)
    args = parser.parse_args()
    try:
        if args.command == "ssh-backup":
            report = ssh_run(args)
        elif args.command == "routing":
            report = routing_run(args)
        elif args.command == "section":
            report = section_run(args)
        elif args.command == "plugin":
            report = plugin_run(args)
        elif args.command == "memory":
            report = run(args)
        elif args.command == "migration":
            report = migration_run(args)
        elif args.command == "catalog":
            report = catalog_run(args)
        elif args.command == "context":
            report = context_run(args)
        else:
            report = write_demo(read_fixture(args.input) if args.input else DEMO, args.output)
    except RoutingError as error:
        parser.exit(2, "error: Memory routing failed (" + error.code + "); check private configuration and local paths. No source content is logged.\n")
    except SectionError:
        parser.exit(2, "error: Section operation failed; check the reviewed note, exact revision, canonical structure and private vault permissions. No source content is logged.\n")
    except BootstrapRetiredError:
        parser.exit(2, "error: Embedded recovery bootstrap is retired; use the separately built Personal Context plugin.\n")
    except LegacyRecoveryRetirementRequired:
        parser.exit(2, "error: Copied recovery code requires reviewed retirement; use the separately built Personal Context plugin to prepare a verified migration.\n")
    except PluginRequirementError as error:
        parser.exit(2, "error: " + str(error) + "\n")
    except (ValueError, TypeError, OSError, UnicodeError, sqlite3.Error, subprocess.SubprocessError):
        parser.exit(2, "error: Operation failed. Check input, permissions, key configuration and private status; no source text is logged.\n")
    print(json.dumps(report, sort_keys=True, indent=2))
    if args.command == "routing" and report["route"] == "setup_required":
        parser.exit(2)
    if args.command == "section" and args.section_action == "check" and not report["valid"]:
        parser.exit(2)
    if args.command == "demo":
        print("Synthetic demo only. Existing files are preserved without reconciliation.")


if __name__ == "__main__":
    main()
