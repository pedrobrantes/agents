# Global Agent Rules (`~/.agents/AGENTS.md`)

Shared across all AI coding agents (`agy`, `opencode`, Claude Code, Codex, etc.).

## Communication & Execution
- Respond in the same language as the user (usually PT-BR), keeping code, commits, file names, and technical identifiers in English unless requested otherwise.
- Be concise, direct, and factual. Always verify changes with tests or commands before concluding.
- Avoid emojis in Markdown documentation (`README.md`, guides, `AGENTS.md`, etc.) — keep headings, callouts, and lists clean and text-only unless explicitly requested.
- Write primary Markdown documentation (`README.md`, guides, `AGENTS.md`, etc.) in English, and provide Portuguese versions in separate `*.pt-BR.md` files (e.g., `README.pt-BR.md`) linked at the top.
- Prefer CLI tools already installed (`gh`, `gcloud`, `nix`, `uv`, `rg`, `fd`) over heavy MCP servers when both can solve the task.
- For shared engineering and code-review conventions (module sizing, commit granularity, and template standards), read `~/.dev/AGENTS.md`.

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

## Orchestration & Quota Delegation
- Act as orchestrator by default: planning, decomposition, review, and integration stay with you; bounded implementation subtasks with a clear acceptance/verification command should be delegated to cheaper workers instead of consuming expensive quota.
- Model preference order for workers (user-defined, 2026-12-12): `opencode/muse-ember-1.1-free` first, then `opencode/deepseek-v4.1-flash-free`, then `opencode/hy4-flash-free`, then the remaining `opencode/*-free` models, and only then the local models (`llama-local/local-coder`). Do not hardcode these IDs: resolve the live chain with `llm-chain` (`python3 ~/.agents/local-llm/model_chain.py`), which re-derives the order by family from the current `opencode models` catalog so retired/renamed/new free models are absorbed without config edits; use its first entry as `--model` and the remainder as `--fallback-model`. Exception: sensitive/private code goes to the local model first — but this only fully applies when the orchestrator is also local (a llama-local session) or the user runs the worker directly. If a cloud orchestrator (e.g. agy) already received the sensitive context, local-first does not restore privacy; it only avoids spreading the code to additional free-cloud providers, so choose the worker by the normal order above and minimize context shared. Free tiers are rate-limited; on failure, advance to the next model in the order.
- Delegation channels:
  1. Async queue (24/7 runner on the GPU desktop): `agent-task add --repo <abs-repo> --model opencode/muse-ember-1.1-free --fallback-model "opencode/deepseek-v4.1-flash-free,opencode/hy4-flash-free,llama-local/local-coder" --allow-fallback --prompt "<bounded task incl. verify instruction>" --verify "<cmd>" --timeout 1800` — the comma-separated fallback chain is tried in order on failure; executes in a disposable clone, commits only if verify passes, branch `agent-task/<id>` is fetched back. From the notebook, run it over `ssh brantes@desktop "..."`. Review with `git diff main..agent-task/<id>` before merging; never merge unreviewed worker output.
  2. Sync worker (free-cloud models in the preference order above, local last): in a fresh clone/workdir, `opencode run --standalone --auto --agent local-worker -m <model> "<task>; verify with <cmd>"` (for local models on the notebook, start `llm-tunnel` first).
- Keep delegation prompts self-contained (files, constraints, exact verify command) and require a concise report back (files changed + verify result) to save orchestrator context.
- Do not delegate: secret handling, credential/permission changes, destructive git operations, or tasks whose verification you cannot run yourself afterwards.
- If a delegated attempt fails verification twice on the same subtask, stop delegating it and implement it yourself or escalate to the user with the failure reports (`~/.local/share/agent-tasks/failed/*.report.md` on the desktop).

## Dotfiles & Nix Conventions (`~/.config/home-manager`)
- Nix flakes only see git-tracked files: always `git add` new files before running `./switch.sh`.
- Every module in `programs/{core,ai,extras}/<name>.nix` requires a matching test in `tests/programs/test_<name>.py`.
- Keep secrets in `sops-nix` (referenced by path / `{file:...}`), never hardcoded in `/nix/store`.
- Global skills live in `~/.agents/skills/<name>/SKILL.md` with directory name strictly matching the YAML frontmatter `name:` field.
- After modifying global rules or skills in `~/.agents`, commit and push the changes to `origin/main`.
