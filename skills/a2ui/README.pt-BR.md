# A2UI v1.0 (Agent-to-User Interface)

[English version (SKILL.md)](./SKILL.md)

Guia e ferramentas para projetar, gerar, validar e integrar interfaces generativas declarativas usando o protocolo **A2UI v1.0** (`https://a2ui.org/`, licenca Apache 2.0).

## Visao Geral

Em vez de devolver apenas texto/Markdown ou HTML/JavaScript arbitrario, agentes compatíveis com A2UI transmitem um **stream JSON** descrevendo componentes de um catalogo aprovado pelo cliente (`catalog.json`). O aplicativo cliente renderiza a interface com widgets nativos (**React, Lit, Angular, Flutter, SwiftUI ou Jetpack Compose**).

```mermaid
flowchart LR
    AGENT["Agente (LLM + Catalog SDK)"] -->|"stream agent_to_renderer (SSE / WS / JSONL)"| RENDERER["Renderer Cliente (React / Lit / Angular / Flutter / SwiftUI / Compose)"]
    CATALOG["catalog.json (Primitivas Aprovadas)"] --> AGENT
    CATALOG --> RENDERER
    RENDERER --> SURFACE["Surface Nativa + Data Model"]
    SURFACE -->|"renderer_to_agent (action / callAgentFunction)"| AGENT
```

## Validacao Local (Zero Dependencias)

Valide qualquer payload JSON, array de envelopes ou stream JSONL do A2UI v1.0 antes de entregar ao cliente:

```bash
python3 ~/.agents/skills/a2ui/scripts/validate_a2ui.py caminho/para/stream.jsonl
```

Executar testes unitarios do validador:

```bash
uv run --with pytest pytest ~/.agents/skills/a2ui/tests -v
```

## Guias de Referencia (em Ingles)

- [Protocolo v1.0 e Exemplos Wire](./references/protocol-v1.md)
- [Catalogo Basico (18 Componentes) e SDKs](./references/catalog-and-renderers.md)
- [Integracao com MCP e A2A](./references/mcp-and-a2a.md)
