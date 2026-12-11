# Wrappers MCP Cross-Agent

[English version](./README.md)

Wrappers finos em Python 3 stdlib (agnosticos de agente) para servidores MCP locais, compartilhados entre Antigravity (`agy`), `opencode`, Claude Code e Gemini CLI.

## Componentes

```mermaid
flowchart LR
    CLIENT["Cliente MCP (agy / opencode)"] --> CWRAP["cocoindex_mcp.py"]
    CLIENT --> QWRAP["qdrant_mcp.py"]
    CLIENT --> KWRAP["classroom_mcp.py"]

    CWRAP --> GIT{"Repo Git (nao $HOME)?"}
    GIT -->|Sim| COCO["cocoindex-code serve (AST + .nix)"]
    GIT -->|Nao| IDLE["Modo ocioso JSON-RPC"]

    QWRAP --> TCP{"127.0.0.1:6333 ativo?"}
    TCP -->|Sim| DAEMON["qdrant.service (daemon Rust)"]
    TCP -->|Nao| EMB["~/.local/share/qdrant-mcp-embedded"]

    KWRAP --> OAUTH{"Credenciais OAuth configuradas?"}
    OAUTH -->|Sim| CLASSROOM["npx google-classroom-student-mcp"]
    OAUTH -->|Nao| SETUP["Responder JSON-RPC de setup"]
```

### 1. `cocoindex_mcp.py` — Busca Semantica de Codigo com AST (`cocoindex-code`)
- Usa chunking por AST (Tree-sitter) e indexacao incremental para retornar apenas as funcoes/classes relevantes em vez de ler arquivos inteiros (reducao de ~85-95% no consumo de tokens de leitura).
- **Protecao de `$HOME`:** recusa indexar `$HOME` ou diretorios fora de repositorios Git. Quando o agente abre em `$HOME`, responde em modo ocioso compativel com JSON-RPC MCP sem travar nem indexar o home inteiro.
- **Suporte a Nix:** injeta `.nix` automaticamente via `COCOINDEX_CODE_EXTRA_EXTENSIONS=nix`.
- **Custo zero de API:** usa embeddings locais (`cocoindex-code[embeddings-local]`) por padrao e desativa telemetria (`COCOINDEX_DISABLE_USAGE_TRACKING=1`).

### 2. `qdrant_mcp.py` — Memoria Semantica Persistente Cross-Agent (`mcp-server-qdrant`)
- Armazena e recupera decisoes arquiteturais, causas-raiz de bugs e aprendizados reutilizaveis usando FastEmbed ONNX local (`BAAI/bge-small-en-v1.5`).
- **Transporte hibrido seguro para concorrencia:**
  1. Conecta ao daemon local do Qdrant em Rust (`http://127.0.0.1:6333`, gerenciado por `programs/qdrant.nix`) quando ativo, permitindo multiplas sessoes simultaneas (`agy`, `opencode`, subagentes) sem conflito de lock em disco.
  2. Faz fallback automatico para modo embedded (`~/.local/share/qdrant-mcp-embedded`) caso o daemon nao esteja ativo.

### 3. `classroom_mcp.py` — Ponte Somente Leitura para Google Classroom (`google-classroom-student-mcp`)
- Encapsula `npx -y google-classroom-student-mcp` via stdio sem expor credenciais OAuth no `/nix/store` ou no Git.
- Carrega `GOOGLE_CLIENT_ID`, `GOOGLE_CLIENT_SECRET`, `GOOGLE_REFRESH_TOKEN` (e opcional `GOOGLE_ACCESS_TOKEN`) em tempo de execucao a partir de `~/.config/google-classroom-mcp/credentials.env` (permissao `0600`), com `CLASSROOM_TIMEZONE` padrao em `America/Sao_Paulo`.
- Repassa subcomandos de configuracao (`login`, `setup`, `doctor`) e oferece `init-env` para criar o template de credenciais com seguranca.

## Variaveis de Ambiente

- `COCOINDEX_CODE_ROOT_PATH`: Define explicitamente a raiz do projeto a indexar.
- `COCOINDEX_UVX_FROM`: Sobrescreve o pacote `uvx --from` (padrao `cocoindex-code[embeddings-local]`).
- `COLLECTION_NAME`: Nome da colecao no Qdrant (padrao `agent_memory`).
- `EMBEDDING_MODEL`: Modelo FastEmbed ONNX do Qdrant (padrao `BAAI/bge-small-en-v1.5`).
- `QDRANT_URL` / `QDRANT_LOCAL_PATH`: Sobrescreve a deteccao automatica daemon/embedded.
- `CLASSROOM_CREDENTIALS_FILE`: Sobrescreve `~/.config/google-classroom-mcp/credentials.env`.
- `CLASSROOM_TIMEZONE`: Sobrescreve o fuso padrao `America/Sao_Paulo`.
- `CLASSROOM_MCP_PACKAGE`: Sobrescreve o pacote npm (padrao `google-classroom-student-mcp`).

## Testes

```bash
uv run --with pytest pytest ~/.agents/mcp/tests -v
```
