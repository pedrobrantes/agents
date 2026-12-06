# Integrating A2UI with MCP and A2A

A2UI complements **MCP (Model Context Protocol)** and **A2A (Agent-to-Agent)** rather than replacing them: MCP connects agents to tools and resources, A2A connects agents across trust boundaries, and A2UI lets any of them render safe native interfaces on the user's client.

```mermaid
flowchart LR
    HOST["Host Client + Native A2UI Renderer"] <-->|"A2UI JSON Stream"| ORCH["Orchestrator Agent"]
    ORCH <-->|"A2A Extension (UI Streams)"| SUB["Remote A2A Subagent"]
    ORCH <-->|"tools/call + a2ui:// resources"| MCP["MCP Server (@a2ui/catalog-mcp)"]
    HOST <-.->|"ui:// sandboxed iframe bridge"| MCPAPP["MCP App Widget"]
```

## Pattern 1: Serve A2UI Templates as MCP Resources (`a2ui://`)

MCP servers can expose reusable declarative A2UI templates under the `a2ui://` URI scheme with MIME type `application/a2ui+json`, and return incremental `updateComponents` / `updateDataModel` payloads inside `tools/call` responses.

## Pattern 2: Invoke Headless MCP Tools from A2UI Surfaces

Using `@a2ui/catalog-mcp` or a host action handler, user interactions (`action` or `callAgentFunction`) trigger MCP `tools/call` requests on the backend and write the structured JSON tool results straight into the surface's `dataModel` via `updateDataModel`.

## Pattern 3: Bridge MCP Apps (`ui://` iframes) and Native A2UI

- **Outer host only supports MCP Apps (`text/html;profile=mcp-app`):** an MCP server bundles an embedded web A2UI renderer inside a `ui://` iframe resource.
- **Outer host has a native A2UI renderer:** third-party MCP App `ui://` widgets can be embedded inside an A2UI surface when sandboxed HTML is explicitly needed.

## Pattern 4: Pass UI Streams Over A2A (`Agent-to-Agent`)

Remote A2A subagents can return A2UI envelopes alongside task responses via the A2A A2UI extension. Because payloads are purely declarative JSON checked against the host client's `catalog.json`, orchestrators can forward subagent UIs safely without exposing internal credentials or executing untrusted scripts.
