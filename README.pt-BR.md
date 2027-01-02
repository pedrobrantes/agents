<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="./assets/banner-dark.svg" />
    <source media="(prefers-color-scheme: light)" srcset="./assets/banner-light.svg" />
    <img src="./assets/banner-dark.svg" alt="agents — Skills, regras, hooks e servidores MCP compartilhados" width="100%" />
  </picture>
</p>

# Skills, Regras e Hooks para Agentes de IA

[English version](./README.md)

Este repositorio guarda skills, regras globais, hooks de ciclo de vida e templates compartilhados entre agentes de IA (Antigravity `agy`, opencode, Claude Code, Gemini CLI e similares).

## Instalacao

Clone o repositorio na pasta `.agents` do seu home para que os agentes o detectem automaticamente:

```bash
git clone https://github.com/pedrobrantes/agents.git ~/.agents
```

Com os dotfiles Nix (`~/.config/home-manager`), isso e feito automaticamente por `directories/agents.nix`.

## Visao Geral do Ecossistema

```mermaid
flowchart TB
    subgraph REPO["~/.agents (Core Agnostico de Agente)"]
        RULES["AGENTS.md + skills/"]
        HOOKS["hooks/ (dispatch.py + core/)"]
        MCP["mcp/ (cocoindex_mcp.py, qdrant_mcp.py)"]
        LLM["local-llm/ (serve.py, bench.py, task_runner.py)"]
        TMPL["templates/ (lefthook.yml)"]
    end

    subgraph NIX["~/.config/home-manager (Nix Declarativo)"]
        HM_AGY["programs/antigravity.nix"]
        HM_OC["programs/opencode.nix"]
        HM_MCP["programs/mcp.nix + qdrant.nix"]
        HM_LLM["programs/llama-server.nix"]
    end

    subgraph CLIENTS["Agentes de IA"]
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

## Estrutura

- **AGENTS.md**: Regras globais compartilhadas por todos os agentes (com symlink em `~/.gemini/AGENTS.md` e `~/.config/opencode/AGENTS.md`).
- **agents/**: Subagentes especialistas compartilhados e expostos globalmente no `agy` e no `opencode`: analisadores read-only (`code-reviewer`, `security-auditor`, `test-triage`) combinando ferramentas determinísticas open-source (`gitleaks`, `osv-scanner`, `ruff`, `shellcheck`, `statix`) com analise isolada por LLM, e `knowledge-synthesizer` (sintese multi-fonte citada e compilacao em wiki Markdown/Obsidian com escopo restrito e sem shell).
- **skills/**: Definicoes de skills (`skills/manifest.json` registra fontes de docs vivas, repos upstream e TTLs). Cada subpasta contem um `SKILL.md` cujo `name:` corresponde ao nome da pasta.
- **scripts/**: Utilitarios de manutencao e verificacao, incluindo `check_skills_freshness.py` (validacao offline, checagem de TTL e deteccao de novas releases upstream via GitHub Actions semanal em `.github/workflows/skills-freshness.yml`).
- **hooks/**: Hooks de ciclo de vida cross-agent (Python 3 stdlib). Guardrails de seguranca, economia de tokens, compactacao de saida, checagens Nix/Markdown, auto-format, telemetria, contexto de sessao, quality gate e auto-handoff. Veja [hooks/README.pt-BR.md](./hooks/README.pt-BR.md).
- **local-llm/**: Wrapper local para `llama-server`, auto-tuner de `--n-cpu-moe` e fila de tarefas 24/7 em Git worktrees isolados. Veja [local-llm/README.pt-BR.md](./local-llm/README.pt-BR.md).
- **mcp/**: Wrappers MCP agnosticos de agente (`cocoindex_mcp.py` para busca semantica de codigo com AST Tree-sitter e `qdrant_mcp.py` para memoria semantica persistente no Qdrant). Veja [mcp/README.pt-BR.md](./mcp/README.pt-BR.md).
- **templates/**: Templates reutilizaveis, como `lefthook.yml` para checagens pesadas fora do loop do agente.
- **.skill-lock.json**: Lockfile de versoes e dependencias das skills.

## Uso

- Skills sao descobertas sob demanda a partir de `skills/` e consultam documentacao viva (`google-developer-knowledge`, `context7`, `llms.txt`) antes de gerar codigo.
- Validar estrutura e frescor das skills localmente ou contra repos upstream: `python3 ~/.agents/scripts/check_skills_freshness.py --offline` (ou `--online`, executado semanalmente via `.github/workflows/skills-freshness.yml`).
- Hooks sao conectados a cada agente por adaptadores finos. No `agy`, `~/.config/home-manager/programs/antigravity.nix` gera `~/.gemini/config/hooks.json`.
- Telemetria local dos hooks: `python3 ~/.agents/hooks/stats.py --days 7`.
- Rodar toda a suite de testes: `uv run --with pytest pytest ~/.agents/hooks/tests ~/.agents/mcp/tests ~/.agents/local-llm/tests ~/.agents/skills/a2ui/tests ~/.agents/scripts/tests -q`.
