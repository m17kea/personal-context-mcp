"""Read-only compatibility contract for separately installed plugin operations.

This is a maintained capability list, not a claim that an arbitrary store has
been verified or that a matching plugin build has been released.
"""

from .memory_io import read_json

PLUGIN = "personal-context"
VERSION = "0.2.5"
RUNTIME_CONTRACT = 1
REQUIREMENT_FORMAT = "personal-context-plugin-requirement/v1"
CAPABILITIES = (
    "selective-export-v2",
    "legacy-snapshot-v1",
    "repository-catalog-v1",
    "repository-restore-v1",
    "canonical-okf-v1",
    "project-folders-v1",
    "distilled-context-v1",
    "owned-decisions-v1",
    "memory-routing-v1",
    "concise-metadata-v1",
    "ssh-key-backup-v1",
)
OWNED_DECISION_PREREQUISITES = frozenset({"canonical-okf-v1", "distilled-context-v1", "project-folders-v1"})
FORMATS = (
    {"format": "personal-context-selective-files", "version": 2},
    {"format": "personal-context-machine-bundle", "version": 1},
    {"format": "personal-context-machine-index", "version": 1},
    {"format": "personal-context-repository-catalog/v1", "version": 1},
    {"format": "personal-context-repositories/v1", "version": 1},
    {"format": "personal-context-canonical-okf", "version": 2},
    {"format": "personal-context-project-folders", "version": 1},
    {"format": "personal-context-distilled-context", "version": 1},
    {"format": "personal-context-owned-decisions", "version": 1},
    {"format": "personal-context-routing/v1", "version": 1},
    {"format": "personal-context-concise-metadata", "version": 1},
    {"format": "personal-context-ssh-key-backup", "version": 1},
)


class PluginRequirementError(ValueError):
    """Fixed public diagnostic; never include untrusted requirement contents."""


def requirement_document(capabilities=None, *, canonical=False):
    """Return the passive prerequisite for currently supported recovery data."""
    selected = (list(capabilities) if capabilities is not None else
                [value for value in CAPABILITIES
                 if value not in {"project-folders-v1", "distilled-context-v1", "owned-decisions-v1", "memory-routing-v1", "concise-metadata-v1", "ssh-key-backup-v1"}
                 and (canonical or value != "canonical-okf-v1")])
    if (any(type(value) is not str or value not in CAPABILITIES for value in selected)
            or len(set(selected)) != len(selected)
            or ("owned-decisions-v1" in selected and not OWNED_DECISION_PREREQUISITES.issubset(selected))
            or ("concise-metadata-v1" in selected and "canonical-okf-v1" not in selected)):
        raise PluginRequirementError("Unsupported plugin requirement capabilities.")
    if "ssh-key-backup-v1" in selected and "canonical-okf-v1" not in selected:
        raise PluginRequirementError("SSH backup capability requires canonical context.")
    return {"format": REQUIREMENT_FORMAT, "plugin": PLUGIN,
            "runtime_contract": RUNTIME_CONTRACT,
            "required_capabilities": selected}


def _requirement(path):
    try:
        value = read_json(path, max_bytes=16384)
    except (ValueError, OSError, UnicodeError, RecursionError):
        raise PluginRequirementError("Plugin requirement is missing, unreadable or invalid; use a compatible Personal Context plugin.") from None
    if (not isinstance(value, dict)
            or set(value) != {"format", "plugin", "runtime_contract", "required_capabilities"}
            or value["format"] != REQUIREMENT_FORMAT
            or value["plugin"] != PLUGIN
            or type(value["runtime_contract"]) is not int
            or value["runtime_contract"] != RUNTIME_CONTRACT
            or not isinstance(value["required_capabilities"], list)
            or len(value["required_capabilities"]) > 32
            or any(type(capability) is not str for capability in value["required_capabilities"])
            or len(set(value["required_capabilities"])) != len(value["required_capabilities"])
            or not set(value["required_capabilities"]).issubset(CAPABILITIES)
            or ("owned-decisions-v1" in value["required_capabilities"]
                and not OWNED_DECISION_PREREQUISITES.issubset(value["required_capabilities"]))
            or ("concise-metadata-v1" in value["required_capabilities"]
                and "canonical-okf-v1" not in value["required_capabilities"])
            or ("ssh-key-backup-v1" in value["required_capabilities"]
                and "canonical-okf-v1" not in value["required_capabilities"])):
        raise PluginRequirementError("Plugin requirement is unsupported; install a compatible Personal Context plugin before changing the store.")
    return value


def status(requirement=None):
    if requirement is not None:
        _requirement(requirement)
    return {"format": "personal-context-plugin-status/v1", "plugin": PLUGIN,
            "version": VERSION, "release_status": "prototype",
            "runtime_contract": RUNTIME_CONTRACT,
            "capabilities": list(CAPABILITIES),
            "supported_formats": [dict(value) for value in FORMATS],
            "requirement_checked": requirement is not None,
            "compatible": True if requirement is not None else None}


def add_commands(commands):
    plugin = commands.add_parser("plugin", help="Inspect the installed plugin compatibility contract")
    actions = plugin.add_subparsers(dest="plugin_command", required=True)
    command = actions.add_parser("status", help="Read-only capabilities and optional context prerequisite check")
    command.add_argument("--requirement", help="Passive .metadata/plugin-requirements.json from the context store")


def run(args):
    return status(args.requirement)
