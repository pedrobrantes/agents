---
name: webmcp
description: Guide for exposing and consuming browser-native WebMCP tools so web applications publish typed JSON Schema actions directly to AI agents without brittle DOM scraping.
---

# WebMCP (Browser-Native Model Context Protocol)

WebMCP (`https://webmachinelearning.github.io/webmcp/`) lets web applications declaratively and imperatively register structured tools (`name`, `description`, JSON Schema `inputSchema`) directly inside the browser page so AI agents execute actions cleanly instead of fragile CSS-selector scraping or OCR clicks.

## Why WebMCP Beats DOM Scraping

```mermaid
flowchart LR
    APP["Web App UI State"] -->|"Registers typed tool + schema"| BROWSER["Browser WebMCP Registry"]
    BROWSER <-->|"Structured call + JSON result"| AGENT["In-Browser / Connected Agent"]
```

- **Contract over Heuristics:** Tools are versioned contracts authored by the web app itself, resilient to CSS refactors and responsive layout changes.
- **User-in-the-Loop & Origin Safety:** Runs within the active browser session origin, reusing authenticated user state cleanly while keeping permission boundaries and confirmation prompts under browser/site control.

## Integration Guidelines

1. **Keep tools narrow and idempotent where possible:** Expose clear domain actions (`filter_orders`, `draft_invoice`) rather than low-level UI primitives (`click_button_3`).
2. **Strict JSON Schema inputs:** Provide explicit types, enums, and concise descriptions for every parameter so LLMs populate arguments accurately on the first attempt.
3. **Validate server-side too:** Treat WebMCP tool calls arriving at backend APIs identically to normal browser user requests—enforce auth, CSRF/origin checks, and business authorization on the backend.
4. **Progressive fallback:** Design pages so humans and standard assistive technologies work identically without an agent attached.

## Live Documentation Protocol

WebMCP is an active W3C Web Machine Learning / Chrome specification whose exact `navigator.modelContext` / DOM attributes are evolving:
1. Query `google-developer-knowledge` MCP (`search_documents` for `"WebMCP"`).
2. Query `context7` MCP (`webmcp`) and inspect `https://webmachinelearning.github.io/webmcp/` and `https://github.com/webmachinelearning/webmcp` for current API surface and Chrome flag/origin trial status.
