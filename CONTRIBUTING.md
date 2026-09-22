# Contributing

Start with [the plan](docs/plan.md) and [specification](docs/specification.md). Use requirement IDs in changes; propose a short design note for provider contracts, privacy boundaries, format migrations or new external actions.

Use only invented people, addresses and messages in tests and issues. Do not contribute real email, chat transcripts, credentials or private context. Contributions are under the project's Apache-2.0 license.

Install the project with `python -m pip install -e .`, then run
`PYTHONPATH=src python3 -m unittest discover -s tests -v` before a code change is
ready for review. Add tests for meaningful behavior and failure paths. Set
`PERSONAL_CONTEXT_AGE_TEST_BINARY` to a trusted age executable to include the real
encryption integration tests; CI installs a checksum-verified version. The demo
requires no external accounts. Python dependencies are declared in `pyproject.toml`.

Keep implementation status honest. A fixture renderer is not an extractor; a plugin manifest is not a running MCP server; a workflow file is not a configured protected release process. Include the relevant validation and any limitations in the PR description.

Source contributions belong in [m17kea/personal-context-mcp](https://github.com/m17kea/personal-context-mcp).
Release automation and distribution are proposed in
[conversation-and-gitops.md](docs/conversation-and-gitops.md); source publication
does not establish a packaged release or production-readiness guarantee.
