<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="./assets/banner-dark.svg" />
    <source media="(prefers-color-scheme: light)" srcset="./assets/banner-light.svg" />
    <img src="./assets/banner-dark.svg" alt="agents — Shared skills, rules, hooks &amp; MCP servers" width="100%" />
  </picture>
</p>

# AI Agent Skills, Rules, and Hooks

[Versao em Portugues (PT-BR)](./README.pt-BR.md)

This repository stores shared skills, global rules, lifecycle hooks, and templates for AI coding agents (Antigravity `agy`, opencode, Claude Code, Gemini CLI, and similar tools).

## Installation

Clone this repository into your home directory's `.agents` folder so agents can detect it automatically:

```bash
git clone https://github.com/pedrobrantes/agents.git ~/.agents
```

When using the Nix dotfiles (`~/.config/home-manager`), this is done automatically by `directories/agents.nix`.

## Ecosystem Overview

```mermaid
flowchart TB
    subgraph REPO["~/.agents (Agent-Agnostic Core)"]
        RULES["AGENTS.md + skills/"]
        HOOKS["hooks/ (dispatch.py + core/)"]
        MCP["mcp/ (cocoindex_mcp.py, qdrant_mcp.py)"]
        LLM["local-llm/ (serve.py, bench.py, task_runner.py)"]
        TMPL["templates/ (lefthook.yml)"]
    end

    subgraph NIX["~/.config/home-manager (Declarative Nix Wiring)"]
        HM_AGY["programs/antigravity.nix"]
        HM_OC["programs/opencode.nix"]
        HM_MCP["programs/mcp.nix + qdrant.nix"]
        HM_LLM["programs/llama-server.nix"]
    end

    subgraph CLIENTS["AI Coding Agents"]
        AGY["Antigravity (agy)"]
        OC["OpenCode (oc)"]
        OTHER["Claude Code / Gemini CLI"]
    end

    HM_AGY --> AGY
    HM_OC --> OC
    HM_MCP --> AGY & OC
    HM_LLM --> OC
    RULES --> AGY & OC & OTHER
    HOOKS --> AGY & OTHER
    MCP --> AGY & OC
    LLM --> OC
```

## Structure

- **AGENTS.md**: Global rules shared by all agents (symlinked into `~/.gemini/AGENTS.md` and `~/.config/opencode/AGENTS.md`).
- **agents/**: Shared specialist subagents wired globally into `agy` and `opencode`: read-only analyzers (`code-reviewer`, `security-auditor`, `test-triage`) combining deterministic open-source tools (`gitleaks`, `osv-scanner`, `ruff`, `shellcheck`, `statix`) with isolated LLM analysis, plus `knowledge-synthesizer` (scoped Markdown/Obsidian wiki and cited multi-source research synthesis without shell access).
- **skills/**: Individual skill definitions (`skills/manifest.json` tracks live-docs sources, upstream repos, and TTLs). Each subfolder contains a `SKILL.md` whose `name:` matches the folder name.
- **scripts/**: Maintenance and verification tools, including `check_skills_freshness.py` (offline validation, TTL check, and GitHub upstream drift detection wired into `.github/workflows/skills-freshness.yml`).
- **hooks/**: Cross-agent lifecycle hooks (Python 3 stdlib). Safety guardrails, token-efficiency guards, output compaction, Nix/Markdown checks, auto-format, audit telemetry, session context, quality gate, and auto-handoff. See [hooks/README.md](./hooks/README.md).
- **local-llm/**: Local `llama-server` wrapper, `--n-cpu-moe` benchmark auto-tuner, and 24/7 Git-worktree task queue runner. See [local-llm/README.md](./local-llm/README.md).
- **mcp/**: Agent-agnostic MCP launcher wrappers (`cocoindex_mcp.py` for Tree-sitter AST semantic code search and `qdrant_mcp.py` for persistent Qdrant semantic memory). See [mcp/README.md](./mcp/README.md).
- **templates/**: Reusable project templates, such as `lefthook.yml` for heavy checks kept outside the agent loop.
- **.skill-lock.json**: Lockfile for skill versions and dependencies.

## Usage

- Skills are discovered from `skills/` on demand and consult live documentation (`google-developer-knowledge`, `context7`, `llms.txt`) before coding.
- Check skill structure and freshness offline or against GitHub upstreams: `python3 ~/.agents/scripts/check_skills_freshness.py --offline` (or `--online`, also automated weekly in `.github/workflows/skills-freshness.yml`).
- Hooks are wired per agent by thin adapters. For `agy`, `~/.config/home-manager/programs/antigravity.nix` generates `~/.gemini/config/hooks.json`.
- Inspect local hook telemetry: `python3 ~/.agents/hooks/stats.py --days 7`.
- Run all unit tests: `uv run --with pytest pytest ~/.agents/hooks/tests ~/.agents/mcp/tests ~/.agents/local-llm/tests ~/.agents/skills/a2ui/tests ~/.agents/scripts/tests -q`.
