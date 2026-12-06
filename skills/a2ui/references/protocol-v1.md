# A2UI v1.0 Protocol Specification & Wire Examples

The A2UI v1.0 protocol is transport-agnostic (SSE, WebSockets, JSONL streams, MCP, or A2A) and communicates through JSON envelopes in two directions: `agent_to_renderer` and `renderer_to_agent`. Every envelope must specify `"version": "1.0"` and **exactly one** payload key.

## Interaction Lifecycle

```mermaid
sequenceDiagram
    participant User
    participant Renderer as Client Renderer
    participant Agent as Server Agent

    Agent->>Renderer: createSurface (surfaceId, catalogId)
    Agent->>Renderer: updateComponents (flat component list)
    Agent->>Renderer: updateDataModel (path="/", value={...})
    Renderer-->>User: Render native widgets bound via @path
    User->>Renderer: Clicks Button / edits TextField
    Renderer->>Agent: action (surfaceId, name, context)
    Agent->>Renderer: updateDataModel / updateComponents
    Renderer->>Agent: callAgentFunction (functionCallId, name, arguments)
    Agent->>Renderer: agentFunctionResponse (functionCallId, result)
    Agent->>Renderer: deleteSurface (surfaceId)
```

## Option 1: Single-Message Surface Instantiation

For self-contained cards or widgets, v1.0 lets `createSurface` bundle initial `components` and `dataModel` in one payload:

```json
{
  "version": "1.0",
  "createSurface": {
    "surfaceId": "user_profile_card",
    "catalogId": "https://a2ui.org/specification/v1_0/catalogs/basic/catalog.json",
    "components": [
      {
        "id": "root",
        "component": "Column",
        "children": ["user_name"]
      },
      {
        "id": "user_name",
        "component": "Text",
        "text": { "@path": "/name" }
      }
    ],
    "dataModel": {
      "name": "John Doe"
    }
  }
}
```

## Option 2: Incremental Streaming Envelopes (`agent_to_renderer`)

For progressive token-by-token UI construction:

### 1. `createSurface`
```json
{
  "version": "1.0",
  "createSurface": {
    "surfaceId": "flight_picker",
    "catalogId": "https://example.com/catalogs/travel/v1/catalog.json",
    "sendDataModel": true
  }
}
```

### 2. `updateComponents`
```json
{
  "version": "1.0",
  "updateComponents": {
    "surfaceId": "flight_picker",
    "components": [
      {
        "id": "root",
        "component": "Card",
        "children": ["card_body"]
      },
      {
        "id": "card_body",
        "component": "Column",
        "children": ["destination_text", "email_input", "book_btn"]
      },
      {
        "id": "destination_text",
        "component": "Text",
        "text": { "@path": "/reservation/destination" }
      },
      {
        "id": "email_input",
        "component": "TextField",
        "value": { "@path": "/reservation/guestEmail" }
      },
      {
        "id": "book_btn",
        "component": "Button",
        "label": "Confirm Booking",
        "action": {
          "name": "confirmBooking",
          "context": {
            "email": { "@path": "/reservation/guestEmail" }
          }
        }
      }
    ]
  }
}
```

### 3. `updateDataModel`
```json
{
  "version": "1.0",
  "updateDataModel": {
    "surfaceId": "flight_picker",
    "path": "/",
    "value": {
      "reservation": {
        "destination": "Kyoto, Japan",
        "guestEmail": "alex@example.com"
      }
    }
  }
}
```

### 4. `deleteSurface`
```json
{
  "version": "1.0",
  "deleteSurface": {
    "surfaceId": "flight_picker"
  }
}
```

## `renderer_to_agent` Envelopes

Valid top-level payload keys are `action`, `callAgentFunction`, `rendererFunctionResponse`, and `error`.

### User Interaction (`action`)
```json
{
  "version": "1.0",
  "action": {
    "surfaceId": "flight_picker",
    "name": "selectFlight",
    "context": {
      "flightId": "UA-901"
    },
    "userMessage": "Selected flight UA-901"
  }
}
```

### Renderer-Initiated RPC (`callAgentFunction`)
```json
{
  "version": "1.0",
  "callAgentFunction": {
    "functionCallId": "fc_987654",
    "surfaceId": "flight_picker",
    "name": "verifyInventory",
    "arguments": {
      "itemId": "UA-901",
      "quantity": 2
    }
  }
}
```

## Dynamic Bindings (`@` Prefixes)

- **`@path`**: Binds component props to JSON Pointer locations inside the surface's `dataModel` (must start with `/`, e.g., `{"@path": "/selectedFlight/price"}`).
- **`@call`**: Evaluates inline expressions or invokes registered functions:

```json
{
  "id": "price_display",
  "component": "Text",
  "text": { "@path": "/selectedFlight/price" },
  "action": {
    "functionCall": {
      "@call": "calculateTax",
      "arguments": {
        "basePrice": { "@path": "/selectedFlight/price" }
      }
    }
  }
}
```

- **`@catalogId` / `@accessibility`**: Envelope and component metadata annotations in v1.0.
