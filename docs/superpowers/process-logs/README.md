# Process logs

Raw artifacts of the superpowers-driven build of this repo (Claude Code writes code, Codex reviews).

- `prompt1.txt` .. `prompt5.txt` — prompts given to `claude -p` (phase 1: brainstorm + plan; phase 2: subagent-driven execution; phases 3-5: fixing Codex review rounds 1-3). Phases were chained with `--resume`.
- `codex-prompt*.txt` / `codex-review-*.md` — read-only `codex exec` review prompts and their verbatim outputs (3 rounds).
- `skill-invocations.md` — top-level `Skill`/`Agent` tool calls extracted from the Claude Code stream-json logs: evidence that the superpowers skills were actually loaded. The SessionStart hook of the plugin also fired in phase 1.

Raw stream-json logs are not committed (local paths, session metadata).
