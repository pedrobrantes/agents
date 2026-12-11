# Cross-Agent MCP Wrappers

[Versao em Portugues (PT-BR)](./README.pt-BR.md)

Thin, agent-agnostic Python 3 stdlib wrappers around local MCP servers, shared across Antigravity (`agy`), `opencode`, Claude Code, and Gemini CLI.

## Components

```mermaid
flowchart LR
    CLIENT["MCP Client (agy / opencode)"] --> CWRAP["cocoindex_mcp.py"]
    CLIENT --> QWRAP["qdrant_mcp.py"]
    CLIENT --> KWRAP["classroom_mcp.py"]

    CWRAP --> GIT{"Git repo (not $HOME)?"}
    GIT -->|Yes| COCO["cocoindex-code serve (AST + .nix)"]
    GIT -->|No| IDLE["Idle JSON-RPC responder"]

    QWRAP --> TCP{"127.0.0.1:6333 up?"}
    TCP -->|Yes| DAEMON["qdrant.service (Rust daemon)"]
    TCP -->|No| EMB["~/.local/share/qdrant-mcp-embedded"]

    KWRAP --> OAUTH{"OAuth credentials set?"}
    OAUTH -->|Yes| CLASSROOM["npx google-classroom-student-mcp"]
    OAUTH -->|No| SETUP["Setup-status JSON-RPC responder"]
```

### 1. `cocoindex_mcp.py` — AST Semantic Code Search (`cocoindex-code`)
- Uses Tree-sitter AST chunking and incremental indexing to return exact functions/classes instead of reading whole files (~85-95% token reduction on codebase exploration).
- **$HOME safety guard:** refuses to index `$HOME` or non-Git directories. When an agent is launched in `$HOME`, serves a spec-compliant idle JSON-RPC responder instead of crashing or indexing the entire home tree.
- **Nix support:** automatically registers `.nix` via `COCOINDEX_CODE_EXTRA_EXTENSIONS=nix`.
- **Zero cloud cost:** defaults to local embeddings (`cocoindex-code[embeddings-local]`) with telemetry disabled (`COCOINDEX_DISABLE_USAGE_TRACKING=1`).

### 2. `qdrant_mcp.py` — Persistent Cross-Agent Semantic Memory (`mcp-server-qdrant`)
- Stores and retrieves reusable architectural decisions, bug root causes, and cross-session notes using local ONNX FastEmbed (`BAAI/bge-small-en-v1.5`).
- **Concurrency-safe hybrid transport:**
  1. Connects to the local Rust Qdrant daemon (`http://127.0.0.1:6333`, managed via `programs/qdrant.nix`) when available so multiple `agy`, `opencode`, and subagent sessions can run concurrently without file-lock collisions.
  2. Automatically falls back to embedded storage (`~/.local/share/qdrant-mcp-embedded`) if the daemon is not running.

### 3. `classroom_mcp.py` — Read-Only Google Classroom Bridge (`google-classroom-student-mcp`)
- Wraps `npx -y google-classroom-student-mcp` over stdio without putting OAuth secrets in `/nix/store` or Git.
- Loads `GOOGLE_CLIENT_ID`, `GOOGLE_CLIENT_SECRET`, `GOOGLE_REFRESH_TOKEN` (and optional `GOOGLE_ACCESS_TOKEN`) at runtime from `~/.config/google-classroom-mcp/credentials.env` (mode `0600`) and defaults `CLASSROOM_TIMEZONE` to `America/Sao_Paulo`.
- Passes through one-time setup subcommands (`login`, `setup`, `doctor`) and provides `init-env` to scaffold the credentials template safely.

## Environment Overrides

- `COCOINDEX_CODE_ROOT_PATH`: Explicitly set project directory to index.
- `COCOINDEX_UVX_FROM`: Override `uvx --from` package spec (default `cocoindex-code[embeddings-local]`).
- `COLLECTION_NAME`: Qdrant collection name (default `agent_memory`).
- `EMBEDDING_MODEL`: FastEmbed ONNX model for Qdrant (default `BAAI/bge-small-en-v1.5`).
- `QDRANT_URL` / `QDRANT_LOCAL_PATH`: Override automatic daemon/embedded detection.
- `CLASSROOM_CREDENTIALS_FILE`: Override `~/.config/google-classroom-mcp/credentials.env`.
- `CLASSROOM_TIMEZONE`: Override default `America/Sao_Paulo`.
- `CLASSROOM_MCP_PACKAGE`: Override npm package spec (default `google-classroom-student-mcp`).

## Testing

```bash
uv run --with pytest pytest ~/.agents/mcp/tests -v
```
