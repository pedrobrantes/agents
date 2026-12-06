# Inferencia LLM Local e Executor de Tarefas 24/7 em Worktrees

[English version](./README.md)

Ferramentas agnosticas em Python 3 stdlib (zero dependencias externas) para rodar `llama.cpp` (`llama-server`) em GPUs de 8GB VRAM com offload parcial de experts MoE, calibrar parametros por benchmark e executar tarefas 24/7 via `opencode` em Git worktrees isolados.

## Componentes

```mermaid
flowchart LR
    BENCH["bench.py (varredura --n-cpu-moe)"] --> ENV["~/.config/llama-server/model.env"]
    ENV --> SERVE["serve.py (llama-server 127.0.0.1:8080)"]
    NOTEBOOK["Notebook cliente (llm-tunnel)"] -. "SSH via Tailscale" .-> SERVE
    RUNNER["task_runner.py (timer 5m)"] --> SERVE
    RUNNER -. "fallback opcional" .-> CLOUD["API na Nuvem"]
```

```mermaid
stateDiagram-v2
    [*] --> Inbox
    Inbox --> HealthCheck : run-once (flock)
    HealthCheck --> Inbox : Servidor local offline e sem fallback
    HealthCheck --> Running : Local saudavel ou fallback ativo
    Running --> VerifyGate : opencode run em git worktree
    VerifyGate --> Done : verify_cmd passou e commit em agent-task/id
    VerifyGate --> Failed : verify_cmd falhou (main intacta)
    Done --> [*]
    Failed --> [*]
```

- `config.py`: Le e grava `~/.config/llama-server/model.env`, resolve binarios `llama-server` / `llama-bench` (`LLAMA_*_BIN` > `~/.local/bin` > `PATH`) e injeta `/usr/lib/wsl/lib` no `LD_LIBRARY_PATH` em hosts WSL2.
- `serve.py`: Entrypoint systemd para o `llama-server`, escutando apenas em `127.0.0.1` com `-fa on`, KV cache quantizado (`q8_0`), `--cache-reuse`, `--jinja` e `--n-cpu-moe`.
- `bench.py`: Verifica RAM exposta no WSL2 (alertando sobre `.wslconfig`), VRAM da GPU e testa `--n-cpu-moe` via `llama-bench` para gerar `~/.config/llama-server/model.env` (`--write-env`).
- `task_runner.py`: Executor de fila (`inbox/` -> `running/` -> `done/` | `failed/`) em `~/.local/share/agent-tasks/`. Cada tarefa roda em um Git worktree descartavel na branch `agent-task/<id>`, verifica `/health` local (com fallback opcional para nuvem), executa `verify_cmd`, commita apenas se passar nos testes e nunca faz push nem altera `main`.

## Uso

Checar hardware e memoria do WSL2:

```bash
python3 ~/.agents/local-llm/bench.py
```

Calibrar `--n-cpu-moe` para um modelo GGUF e gravar `model.env`:

```bash
python3 ~/.agents/local-llm/bench.py --model ~/models/Qwen3-Coder-30B-A3B-IQ4_XS.gguf --write-env
```

Enfileirar uma tarefa 24/7:

```bash
python3 ~/.agents/local-llm/task_runner.py add \
  --repo ~/projects/my-app \
  --prompt "Add unit tests for parser.py" \
  --verify "pytest -q"
```

Rodar testes unitarios:

```bash
uv run --with pytest pytest ~/.agents/local-llm/tests -v
```
