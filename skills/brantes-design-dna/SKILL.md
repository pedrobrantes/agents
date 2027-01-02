---
name: brantes-design-dna
description: Loads the user's private Design DNA system prompt from the authenticated private repo pedrobrantes/brandkit whenever creating or reviewing visual identities, SVGs, HTML/CSS Material 3 Expressive showcases, Figma files, repo covers, or raster image briefs.
---

# Brantes Design DNA (Private Pointer)

This public skill contains **no** personal tokens, hex palettes, contact details, Figma links, or brand motifs. The canonical system prompt lives exclusively in the private repository `pedrobrantes/brandkit`.

## Load Procedure

When this skill applies, load the canonical prompt before designing or reviewing assets:

1. Check the local clone first:
   - English (primary): `~/projects/my_brand/DESIGN_SYSTEM_PROMPT.md`
   - Portuguese (BR): `~/projects/my_brand/DESIGN_SYSTEM_PROMPT.pt-BR.md`
2. If the local file is not present, fetch it via the authenticated GitHub CLI (only succeeds when logged into an account with access to `pedrobrantes/brandkit`):
   ```bash
   gh api -H "Accept: application/vnd.github.raw" repos/pedrobrantes/brandkit/contents/DESIGN_SYSTEM_PROMPT.md
   ```
   (Use `DESIGN_SYSTEM_PROMPT.pt-BR.md` if the user specifically requests the Portuguese copy.)
3. If neither local access nor authenticated `gh` access succeeds, stop and tell the user that the private `pedrobrantes/brandkit` prompt is inaccessible in this environment. Do not guess or fabricate the private design rules.

## Privacy Rule

Never copy private tokens, personal contact data, brand-exclusive motifs, or full sections of `DESIGN_SYSTEM_PROMPT*.md` back into public repositories or public skills.
