# Project memory storage and capture spike

Date: 2026-09-10. Requirements: PC-009, PC-010, PC-011. Status: owner authorized implementation; choices below were supplied explicitly during setup.

- Retain captured project chats until the owner explicitly deletes them; no automatic expiry for this enrollment.
- Use a separate permission-protected local encryption identity outside both repositories for the prototype. Capture uses only the public recipient. Offline key backup is a user responsibility, not an action this change claims to have completed.
- Keep the encrypted event archive outside both Git repositories. Curated OKF export to the private context repository remains separate work.
- Implement project-scoped inline capture and bounded local history replay with explicit gaps. Do not represent partial history or hook installation as complete automatic capture.
- Store supplied specification candidates privately with captured evidence references. Require an exact-content review before creating a public draft. Autonomous model-driven distillation is a later integration.

The local project was enrolled and available supported history was replayed through the real encryption pipeline. Project-only hook definitions are installed as untracked machine configuration; native Codex trust and observed callbacks are still needed. Synthetic tests cover failure recovery, duplication, boundaries and review gates; real age tests cover encryption and restore.
