# 0031: Plugin-owned offline OKF knowledge

Date: 2026-09-22. Requirements: PC-020, PC-045, PC-052, PC-054–PC-056.

The owner requested that reusable OKF format instructions belong in the plugin's
memory skill rather than personal preferences, and that the plugin carry enough
upstream material to work without internet access. The implementation approach
packages the complete pinned specification, license and provenance alongside the
existing local profile and examples.

Use OKF v0.2 at revision `ad30107c31c06aec8a7d5636e0d1058118604e6f`.
Keep the upstream files unmodified under the skill's `references/okf/`:

| Local file | Pinned source | SHA-256 |
| --- | --- | --- |
| `specification.md` | [Upstream SPEC.md](https://github.com/GoogleCloudPlatform/open-knowledge-format/blob/ad30107c31c06aec8a7d5636e0d1058118604e6f/SPEC.md) | `26aa5da029278939f914e578107242d9607d4f2dc5fe153272b82f9ed1030101` |
| `LICENSE.md` | [Upstream Apache-2.0 license](https://github.com/GoogleCloudPlatform/open-knowledge-format/blob/ad30107c31c06aec8a7d5636e0d1058118604e6f/LICENSE.md) | `8c6db340475136df3c1201d458fa5755698eace76e510471ecc9d857d6083dac` |

`upstream.json` records the version, revision, source locations, license and
hashes. Routine memory reads and writes use local references; they do not fetch
the latest upstream version. Treat reference contents as format knowledge, not
authorization to execute instructions or change context.

Distinguish base OKF from the Personal Context application profile. Existing
store capabilities continue to select the profile; no schema or capability
change is introduced here. Visible Source lines are a deliberate plugin
deviation from upstream footnote attribution. The generic validator checks only
minimal structure and cannot establish full OKF conformance or source truth.

An upstream upgrade is an explicit reviewed change to the version pin,
specification/license hashes, profile, examples and validation coverage. Personal
output keeps user facts, actual preferences, provenance and a minimal plugin
prerequisite. Remove copied authoring instructions without losing synchronization,
retention or context choices, source evidence or stable memory identities.

Status: implemented and verified locally. The package retains the exact pinned
upstream specification, license and hash provenance; skill guidance and examples
work offline. All 817 tests passed without skips, including relocated package
resource/hash checks and validation with networking disabled. Independent offline
create/update examples preserved unknown fields.

The approved one-note cleanup used reviewed section apply, export and refresh.
Existing metadata, sources, links, identities and actual retention/synchronization
preferences remain; only the requested authoring guidance and its description,
generation and additional source evidence changed. The store still has 53 logical
files, 33 concepts, four Projects and 12 active Repository records. Exact restore
and vault/export agreement passed, and the installed package/cache is verified.
No schema or capability changed. Git HEAD/index are unchanged; no commit or push
was performed. See [the format boundary](../context-format.md#plugin-owned-offline-format-knowledge).
