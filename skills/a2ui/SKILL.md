---
name: a2ui
description: Guide for designing, generating, validating, and integrating A2UI v1.0 (Agent-to-User Interface, a2ui.org) declarative generative UIs across native client renderers (React, Lit, Angular, Flutter, SwiftUI, Jetpack Compose), MCP resources (a2ui://), and A2A multi-agent streams.
---

# A2UI v1.0 (Agent-to-User Interface)

[Versao em Portugues (PT-BR)](./README.pt-BR.md)

A2UI is an open-source declarative protocol (Apache 2.0, `https://a2ui.org/`) that lets AI agents stream rich, interactive user interfaces as structured JSON instead of arbitrary HTML or executable JavaScript. Clients render interfaces natively using components from a pre-approved, client-owned catalog.

## Core Principles

- **Security-first (Data over Code):** Agents never emit raw HTML/JS; they reference only trusted primitives declared in a `catalog.json`.
- **Decoupled Ownership:** The agent controls layout structure and data bindings; the client application owns styling, accessibility, security policies, and native widget rendering.
- **Flat Adjacency Lists for LLM Streaming:** Components are emitted as a flat array linked by string IDs (`children: ["id-1", "id-2"]`) rather than deeply nested trees, enabling progressive token-by-token streaming.

## Architecture

```mermaid
flowchart LR
    AGENT["Agent (LLM + Catalog SDK)"] -->|"agent_to_renderer stream (SSE / WS / JSONL)"| RENDERER["Client Renderer (React / Lit / Angular / Flutter / SwiftUI / Compose)"]
    CATALOG["catalog.json (Approved Primitives)"] --> AGENT
    CATALOG --> RENDERER
    RENDERER --> SURFACE["Native UI Surface + Data Model"]
    SURFACE -->|"renderer_to_agent (action / callAgentFunction)"| AGENT
```

## v1.0 Wire Envelopes Quick Reference

Every JSON envelope carries `"version": "1.0"` and **exactly one** top-level payload key:

| Direction | Payload Keys | Purpose |
| :--- | :--- | :--- |
| `agent_to_renderer` | `createSurface` | Initialize a surface mapped to `catalogId` (optionally inline `components` and `dataModel`). |
| `agent_to_renderer` | `updateComponents` | Add or update flat component definitions referencing string IDs. |
| `agent_to_renderer` | `updateDataModel` | Set or replace reactive state at a JSON Pointer `path` (e.g. `/`). |
| `agent_to_renderer` | `deleteSurface` | Remove a surface and release client memory. |
| `agent_to_renderer` | `callRendererFunction`, `agentFunctionResponse` | Bidirectional typed RPC from agent to renderer. |
| `renderer_to_agent` | `action` | User interaction event (e.g. button click) with `surfaceId`, `name`, `context`. |
| `renderer_to_agent` | `callAgentFunction`, `rendererFunctionResponse`, `error` | Renderer-initiated RPC and error feedback to the agent. |

Dynamic bindings in v1.0 use `@` prefixes: `{"@path": "/user/name"}` for reactive data model pointers and `{"@call": "fnName", "arguments": {...}}` for function invocations.

## Development Workflow

1. **Select or define the catalog:** Start with the Basic Catalog (18 primitives) or define a domain-specific `catalog.json`.
2. **Design a flat component graph:** Always use a single layout root (e.g. `root` -> `Column` or `Card` wrapping one `Column`), link children by explicit string IDs, and keep mutable state in `dataModel` bound via `@path`.
3. **Emit valid v1.0 envelopes:** Use single-message `createSurface` for compact cards or incremental streaming (`createSurface` -> `updateComponents` -> `updateDataModel`) for progressive rendering.
4. **Validate before serving:** Run the bundled zero-dependency validator on JSON or JSONL payloads:

```bash
python3 ~/.agents/skills/a2ui/scripts/validate_a2ui.py path/to/ui_stream.jsonl
```

5. **Wire transport & renderer:** Connect via native client SDK, MCP (`a2ui://` resources / `@a2ui/catalog-mcp`), or A2A extension.

## Reference Guides

- [Protocol v1.0 Specification & Wire Examples](./references/protocol-v1.md) — sequence diagram, single-message vs incremental envelopes, RPC, and `@path`/`@call` bindings.
- [Basic Catalog & Client/Agent SDKs](./references/catalog-and-renderers.md) — all 18 standard components, tree rules, custom catalogs, and Web/Mobile/Server SDK matrix.
- [MCP & A2A Integration](./references/mcp-and-a2a.md) — `a2ui://` resources, `@a2ui/catalog-mcp`, `ui://` MCP Apps bridge, and A2A multi-agent UI streams.

## Live Documentation Protocol

Before emitting renderer or SDK code for a newer A2UI revision or client package:
1. Query `google-developer-knowledge` MCP (`search_documents` for `"A2UI"` or `"Agent-to-User Interface"`).
2. Query `context7` MCP (`a2ui`) or check `https://a2ui.org/` and `https://github.com/google/A2UI` for catalog schema and SDK changes.
3. Validate generated envelopes with `python3 ~/.agents/skills/a2ui/scripts/validate_a2ui.py` before serving.
