---
name: blood-sheet-art
description: Build printed-sheet halftone illustrations, hand-drawn scribble cables, spring-driven hardware diagrams, and category icons using the reusable BloodSheetFX engine adapted from blood-lang.org. Use whenever creating interactive technical diagrams, object metaphors, icons, or visual explainers in the Blood editorial aesthetic.
---

# Blood Sheet Art

[Versao em Portugues (PT-BR)](./README.pt-BR.md)

Reusable workflow for adapting the `blood-lang.org` printed-sheet visual engineering (`Halftone.ts`, `Scribble.ts`, `Spring`, `destination-out` wipes, `simClock`) to **any object** without rewriting boilerplate Canvas/WebGL code each time.

## Architecture: Fixed Engine vs. Small Object Recipe

Never rewrite the halftone, noise, spring, scribble, or clock math per diagram. Keep two layers strictly separate:

1. **Fixed Engine (`scripts/blood-sheet-fx.js`)** — copy into your project's static assets (`window.BloodSheetFX`):
   - Deterministic `seed()`, `noise()` (256x256 value noise), `lightDir(-0.77, -0.64)`, `steel(normal, u)`.
   - Staggered square halftone renderer: `plate()`, `centeredTile()`, `screen()`, `shade()`.
   - Dual-plate ink transition: `surface(ctx, w, h, [solidCanvas, outlineCanvas], fill)` via `destination-out`.
   - Endpoint-pinned hand-drawn wires: `scribble(route, seedVal, wobble)` using cubic Bezier sampling and a `sqrt(sin(pi * i / n))` jitter envelope.
   - Closed-form damped spring: `springStep()` / `makeSpring()`.
   - Idle-zero animation clock: `simClock()` (`IntersectionObserver` + `visibilitychange` + auto-stop at rest + `prefers-reduced-motion`).
   - Theme-aware palettes (`palette("dark" | "light")`) and cached `categoryIcon(cat, theme)` data-URL generator.
2. **Object Recipe (`references/object-recipe-template.js`)** — the only file you author per new object (typically 60-120 lines):
   - Logical canvas dimensions (`w`, `h`, `scale`).
   - `drawPlate(ctx, outline, pal)`: 2D SDF / geometric shapes shaded with `shade()` + `steel()` for both `solid` (`outline === false`) and wireframe (`outline === true`) states.
   - Optional moving parts (`drawMoving(ctx, state, pal)`) driven by `makeSpring()` or inverse kinematics (`Math.acos` law of cosines).
   - Optional reversible dust scatter: capture `[x, y, side, rand1, rand2]` inside the halftone pass so toggling state scatters and reassembles the exact same grains (as in `blood-lang.org`'s `Borrowing.tsx`).

## Non-Negotiable Rules

1. **DOM-only text**: Never draw captions, UI labels, or paragraphs inside `<canvas>`. Render typography as HTML/SVG over the canvas so text stays sharp, selectable, and accessible.
2. **Strict CSP safe**: Zero inline `style="..."` attributes, zero external CDNs, zero eval. Serve `blood-sheet-fx.js` from `'self'` and category data-URLs under `img-src 'self' data:`.
3. **Zero idle CPU**: Always drive animation loops through `BloodSheetFX.simClock()` and return `false` once springs and cable sparks settle.
4. **Reduced motion**: When `BloodSheetFX.reducedMotion()` is true, render a single settled frame and do not schedule `requestAnimationFrame`.
5. **Dual-theme parity & dark-plate contrast**: Read colors from `BloodSheetFX.palette(theme)` and rebuild cached plates/icons when `data-theme` switches between `dark` and `light`. Use `pal.plateFg` (not page-ground `pal.good`) for LEDs or traces drawn inside dark halftone plates or CRT screens.
6. **Global font & overlay rules**: Declare typography CSS variables and base `a` / `::selection` / `:focus-visible` rules on `:root` / `html, body` (never solely on an inner page wrapper), so modals/drawers/bars mounted outside the wrapper inherit cleanly. Lock scroll on both `html` and `body` when overlays open, and `clearTimeout` close timers on reopen.
7. **Honest scribble routing**: `scribble(route, seed, wobble)` expects `1 + 3*M` control points (4 points = 1 cubic, 7 points = 2 cubics). Measure DOM element bounds dynamically with `ResizeObserver` so wires never cross device plates.

## Quick Workflow

1. Copy `scripts/blood-sheet-fx.js` into the target project (e.g. `site/blood-sheet-fx.js`) and load it before app code.
2. Start from `references/object-recipe-template.js` to author the new object(s).
3. Wire mode/tab changes to `makeSpring()` targets and `scribble()` spark pulses (`stroke-dasharray=".2 2" pathLength="1"`).
4. For icons under strict CSP, either copy verified MIT/permissive upstream logos verbatim into `site/icons/` (with an `ATTRIBUTION.md`) or generate halftone category tiles via `BloodSheetFX.categoryIcon(category, theme)`.
5. Verify syntax (`node --check`), confirm zero inline `style=` violations, and verify live rendering in both `dark` and `light` themes (plus `prefers-reduced-motion`).
