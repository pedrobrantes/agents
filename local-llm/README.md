# Local LLM Inference & 24/7 Worktree Task Runner

[Versao em Portugues (PT-BR)](./README.pt-BR.md)

Agent-agnostic Python 3 stdlib tooling (zero external dependencies) to run `llama.cpp` (`llama-server`) efficiently on 8GB VRAM GPUs with MoE CPU-expert offloading, benchmark optimal settings, and execute 24/7 background `opencode` tasks in isolated Git worktrees.

## Components

- `config.py`: Parses/writes `~/.config/llama-server/model.env`, resolves `llama-server` / `llama-bench` binaries (`LLAMA_*_BIN` > `~/.local/bin` > `PATH`), and prepends `/usr/lib/wsl/lib` on WSL2 hosts for CUDA acceleration.
- `serve.py`: Systemd entrypoint for `llama-server`, binding strictly to `127.0.0.1` with `-fa on`, quantized KV cache (`q8_0`), prompt cache reuse, `--jinja` tool calling, and `--n-cpu-moe` offloading.
- `bench.py`: Checks host RAM, WSL2 `.wslconfig` readiness, NVIDIA VRAM, and sweeps `--n-cpu-moe` via `llama-bench` to generate `~/.config/llama-server/model.env` (`--write-env`).
- `task_runner.py`: Queue executor (`inbox/` -> `running/` -> `done/` | `failed/`) under `~/.local/share/agent-tasks/`. Each task runs inside a disposable Git worktree on branch `agent-task/<id>`, checks local `/health` (with optional cloud fallback), runs `verify_cmd`, commits only if verification passes, and never pushes or modifies `main`.

## Usage

Check hardware and WSL2 memory readiness:

```bash
python3 ~/.agents/local-llm/bench.py
```

Auto-tune `--n-cpu-moe` for a GGUF model and save `model.env`:

```bash
python3 ~/.agents/local-llm/bench.py --model ~/models/Qwen3-Coder-30B-A3B-IQ4_XS.gguf --write-env
```

Queue a 24/7 worktree task:

```bash
python3 ~/.agents/local-llm/task_runner.py add \
  --repo ~/projects/my-app \
  --prompt "Add unit tests for parser.py" \
  --verify "pytest -q"
```

Run unit tests:

```bash
uv run --with pytest pytest ~/.agents/local-llm/tests -v
```
