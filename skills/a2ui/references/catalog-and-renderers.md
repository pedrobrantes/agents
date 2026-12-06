# A2UI Basic Catalog (18 Components) & Official SDKs

## Basic Catalog Components

Reference schema: `https://a2ui.org/specification/v1_0/catalogs/basic/catalog.json`

### Layout (7)
- **`Row`**: Horizontal flex container (`align`, `justify`, `children`).
- **`Column`**: Vertical flex container (`children`).
- **`List`**: Sequential or dynamically bound collection container.
- **`Card`**: Styled surface container. In adjacency-list trees, wrap multiple child elements in a single `Column` or `Row` child inside `Card`.
- **`Tabs`**: Switchable tabbed container.
- **`Modal`**: Overlay dialog layer.
- **`Divider`**: Horizontal or vertical separator line.

### Display and Media (5)
- **`Text`**: Text renderer supporting basic Markdown and `@path` bindings.
- **`Image`**: Displays an image from URL.
- **`Icon`**: Vector or platform icon.
- **`Video`**: Video media player.
- **`AudioPlayer`**: Audio playback controls.

### Inputs and Interactive Controls (6)
- **`Button`**: Triggers `action` or `callAgentFunction` events.
- **`TextField`**: Single or multi-line text input bound to `dataModel`.
- **`CheckBox`**: Boolean toggle input.
- **`ChoicePicker`**: Option selection from a choice list.
- **`Slider`**: Numeric range selector.
- **`DateTimeInput`**: Date and/or time picker.

## Adjacency-List Tree Rules

1. Every component in `components` is a flat object with a unique string `"id"` and `"component"` type.
2. Containers link children exclusively via string ID arrays (`"children": ["id_a", "id_b"]`), never nested component objects.
3. Keep business state in `dataModel` and bind UI properties via `{"@path": "/..."}` so `updateDataModel` updates UI without resending layout JSON.

## Custom Domain Catalogs (`catalog.json`)

When basic primitives are insufficient (e.g., interactive maps, financial charts, molecular viewers):
- Declare custom components in a versioned `catalog.json` owned by the client application.
- Clients reject any component type not registered in the active `catalogId`, preventing UI injection.
- Agents automatically adapt when provided the `catalog.json` schema via the Agent SDK skill generator.

## Official SDK Matrix

| Layer | Ecosystem | Packages / Artifacts |
| :--- | :--- | :--- |
| **Web Renderers** | React | `@a2ui/react` + `@a2ui/web_core` |
| **Web Renderers** | Lit (Web Components) | `@a2ui/lit` |
| **Web Renderers** | Angular | `@a2ui/angular` |
| **Mobile / Desktop** | Flutter (Dart) | `a2ui_flutter` + `a2ui_core` |
| **Mobile / Desktop** | Swift / SwiftUI (SPM) | `A2UISwiftUI` + `A2UISwiftCore` |
| **Mobile / Desktop** | Android (Jetpack Compose) | `androidx.a2ui` |
| **Agent Server SDKs** | Python | `a2ui-agent-sdk` / `a2ui-core` |
| **Agent Server SDKs** | TypeScript / Node.js | `@a2ui/agent` |
| **MCP Bridge** | TypeScript / Catalog | `@a2ui/catalog-mcp` |
