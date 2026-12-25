# FrontierScope 0.12 · Antigravity quick start

You are on the 0.12 source branch. The project is at this directory's root. No upload or external archive is required for offline development.

1. Read AGENTS.md and HANDOFF.md here. Check the latest origin/main:HANDOFF.md for later checkpoints. README.md covers this release. CODEX_HANDOFF.md is older Docker setup context.
2. Check git status and preserve any local changes. Work from frontier-0.12 in a fresh development branch for 0.13. Do not reset to the older main application.
3. Run the baseline tests from this directory using the environment steps in HANDOFF.md. The expected count is 121. No vehicle or Docker daemon is needed for the native offscreen run.
4. Start milestone 1 in HANDOFF.md. Use truck_run.ID_FRAME and ACCEPTED, consult.SURVEY and virtual_ecu.py. Make the decoder testable without hardware. Keep TCC interpretations experimental. The raw USB captures are deliberately excluded from this public tree.
5. Report changed files, tests, unresolved questions and the next physical validation. Update the living handoff on main after each milestone, keeping concurrent updates intact. Do not merge application code into main as part of a handoff update.

If this workspace still shows only 0.11.1, fetch the branch from https://github.com/Medfordj88/frontierscope and verify the remote URL.
