# Initial design brief

Date: 2026-09-10. Provenance: project owner's opening conversation and two subsequent preference answers. This is a sanitized requirements summary, not a transcript or a claim of complete automatic capture.

- Build an open-source Codex plugin and reusable MCP context service.
- Represent curated knowledge using Open Knowledge Format.
- Keep the public implementation separate from a private personal-context repository.
- Start with incoming email: infer to-do proposals, review them, and later automate suitable work.
- Support Gmail initially and other email providers through adapters.
- Use OAuth with approachable onboarding.
- Capture project conversations privately, distill specifications, and progressively build from accepted specifications.
- Use Git review workflows and versioned releases.
- Design explicitly for sensitive personal data and consider optional cloud infrastructure.
- Confirmed preference: local storage, with selected content allowed to be processed by a chosen cloud model.
- Confirmed license: Apache-2.0.

The initial source was first stored as a Git-ignored plaintext bootstrap. During the project-memory spike it was migrated into the encrypted local archive, decrypted for verification, and the temporary plaintext duplicate removed. Automatic hook activation, complete source coverage and autonomous distillation remain implementation work.
