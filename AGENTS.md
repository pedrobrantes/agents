# Global Agent Rules (`~/.agents/AGENTS.md`)

Shared across all AI coding agents (`agy`, `opencode`, Claude Code, Codex, etc.).

## Communication & Execution
- Respond in the same language as the user (usually PT-BR), keeping code, commits, file names, and technical identifiers in English unless requested otherwise.
- Be concise, direct, and factual. Always verify changes with tests or commands before concluding.
- Avoid emojis in Markdown documentation (`README.md`, guides, `AGENTS.md`, etc.) — keep headings, callouts, and lists clean and text-only unless explicitly requested.
- Write primary Markdown documentation (`README.md`, guides, `AGENTS.md`, etc.) in English, and provide Portuguese versions in separate `*.pt-BR.md` files (e.g., `README.pt-BR.md`) linked at the top.
- Prefer CLI tools already installed (`gh`, `gcloud`, `nix`, `uv`, `rg`, `fd`) over heavy MCP servers when both can solve the task.

## Token Efficiency & Semantic Retrieval
- For exact symbol/path lookups, use `rg` and `fd`.
- For exploratory or conceptual codebase questions ("where is auth handled?", "how does X pipeline work?"), query the `cocoindex-code` MCP (`search` with small `limit`, e.g. `5`) first instead of reading full files blindly, then read only the matched `start_line`–`end_line` slices.
- Use `qdrant-memory` (`qdrant-find` / `qdrant-store`) to recall and persist reusable cross-project architectural decisions, non-obvious debugging fixes, and environment conventions without bloating `AGENTS.md`.

## Long-Term Memory & Cross-Agent Continuity
- Never rely on chat history alone for durable project knowledge or state.
- Persist important project context in versioned Markdown files inside the workspace:
  - `AGENTS.md` — concise project architecture, rules, and folder map.
  - `PROGRESS.md` — current status, milestones, and open questions.
  - `HANDOFF.md` — compact session handoff (goal, completed work, files changed, next steps) when switching between agents (e.g., `agy` ↔ `opencode`) or model families.
- When resuming work in a project, check `HANDOFF.md`, `PROGRESS.md`, and `git status` first.
- Never switch model provider families (e.g., Gemini <-> Claude) mid-conversation in `agy`: each provider writes incompatible cryptographic thought signatures into the trajectory history, causing permanent HTTP 400 `INVALID_THOUGHT_SIGNATURE` (`Corrupted thought signature`) errors even on `/compact`. Before changing model families, persist state to `HANDOFF.md` and `PROGRESS.md` and open a fresh conversation.

## Dotfiles & Nix Conventions (`~/.config/home-manager`)
- Nix flakes only see git-tracked files: always `git add` new files before running `./switch.sh`.
- Every module in `programs/<name>.nix` requires a matching test in `tests/programs/test_<name>.py`.
- Keep secrets in `sops-nix` (referenced by path / `{file:...}`), never hardcoded in `/nix/store`.
- Global skills live in `~/.agents/skills/<name>/SKILL.md` with directory name strictly matching the YAML frontmatter `name:` field.
- After modifying global rules or skills in `~/.agents`, commit and push the changes to `origin/main`.
