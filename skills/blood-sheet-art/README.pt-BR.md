# Blood Sheet Art (PT-BR)

[English version (SKILL.md)](./SKILL.md)

Fluxo reutilizavel para adaptar a engenharia visual de `blood-lang.org` (halftone escalonado, cabos `scribble`, molas amortecidas, transicao `destination-out` e `simClock` com 0% de CPU em repouso) para **qualquer objeto** sem reescrever o motor a cada projeto.

## Como funciona

1. **Motor fixo (`scripts/blood-sheet-fx.js`)**: copie uma vez para o projeto (`window.BloodSheetFX`). Ja inclui ruido deterministico, halftone (`screen`/`shade`), curva metalica (`steel`), `surface()`, cabos `scribble()`, molas (`makeSpring()`), `simClock()`, suporte a `dark`/`light` e icones de categoria (`categoryIcon()`).
2. **Receita pequena (`references/object-recipe-template.js`)**: para cada novo objeto, gere apenas a geometria SDF/2D nas versoes `solid` e `outline`, partes moveis guiadas por mola/cinematica inversa e ancoras dos cabos (60-120 linhas).

## Regras principais

- Texto e legendas sempre no DOM (HTML/SVG), nunca dentro do `<canvas>`.
- Compativel com CSP estrita (`script-src 'self'`, `img-src 'self' data:`, sem `style=` inline).
- Sempre usar `simClock()` (pausa fora da tela, aba oculta e apos estabilizar) e respeitar `prefers-reduced-motion`.
- Em `scribble(route, seed, wobble)`, usar `1 + 3*M` pontos (4 para 1 curva cubica, 7 para 2).
- Para icones de terceiros, copiar apenas assets com licenca permissiva comprovada e registrar em `ATTRIBUTION.md`.
