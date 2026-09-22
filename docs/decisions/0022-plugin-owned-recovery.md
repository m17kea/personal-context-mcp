# Keep recovery code in the required plugin

Date: 2026-09-21. Requirements: PC-019, PC-023, PC-026–PC-027, PC-029, PC-045.
Status: exact cleanup approved, applied locally and verified on 2026-09-21.

The owner accepted dependence on the Personal Context plugin and requested that
all business logic remain there. After the approved OS cleanup, they asked to
continue with the remaining copied recovery runtime. Projects, repository links,
work/agent preferences and useful source knowledge remain personal context.

The implementation retires embedded bootstrap without writing fallback
code. Recovery uses a separately built plugin artifact and a passive contract in
the store. Status reports supported capabilities and formats; it neither executes
store content nor establishes source authenticity. The build records deterministic
runtime provenance and can be relocated independently of source and context.

The approved data-only migration removed the copied runtime, launcher and related copied
metadata/instructions, plus the dedicated historical implementation bundle. It
keeps ordinary knowledge, sensitive payloads, genuine graph relationships and
unrelated context/agent-source bundles. Their contents are historical data, not
execution authority. Git history and external backups remain intact.

Scaffolding must preserve authored instructions, emit the passive requirement for
new stores, and fail before writes if copied recovery code still needs retirement.
New snapshot capture must not re-embed the implementation. Older format readers
remain available for explicit recovery.

The exact plan was approved after all 562 tests passed, including real encryption
and standalone recovery. Relocated-plugin verification covered current export,
legacy checkpoint, offline repository recovery and repeat graph export. Application
preserved protected bytes and authored concepts, saved original/incoming files and
a separate plugin artifact, and verified the live output afterward. Git heads and
indexes remain unchanged; no commit, push or installation was performed.

Publication, installation/onboarding, independently recovering a lost key and
real second-machine voice reinstatement remain separate acceptance work.

See [plugin-owned recovery](../plugin-recovery.md) for implemented
commands and [the operations boundary](0020-plugin-owned-operations.md) for scope.
