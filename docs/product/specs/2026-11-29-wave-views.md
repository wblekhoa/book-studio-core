---
id: book-studio-core-spec-2026-11-29-wave-views
type: spec
product: book-studio-core
title: "Book Studio Core — WAVE look for the panel and review page (spec)"
status: approved
approvedBy: "Project owner (chat, 2026-11-29)"
approvedAt: 2026-11-29
updated: 2026-11-29
summary: "The Codex panel and review.html take WAVE Core tokens (slate neutrals, soft radius, spacing, type) through a generated CSS block, with WAVE blue as Book Studio's accent."
tags: [area/translation, stack/python, surface/web]
relations:
  changes: [book-studio-core-spec-2026-11-29-icon-first-views, book-studio-core-ux-review-page]
---
# Book Studio Core — WAVE look for the views

## Why

Owner, 2026-11-29: the icon-first views "are not very pretty" and did not follow WAVE. Decisions (chat form):
WAVE tokens with a Book Studio accent; the accent is **blue** (WAVE `blue-*`, via the `info` intent names);
tokens arrive as a **generated** CSS block, never hand-copied (floor rule 1). Icon-first English rules from
`2026-11-29-icon-first-views` stay; the terminal line is out of scope (no styling there).

## Rules

- BSC-WAVE-001: `scripts/sync_wave_tokens.py` reads WAVE's `packages/tokens/dist/css/wave-core.css` (path from
  `WAVE_CORE_CSS`, else `~/JAK/hq/lib/jak-paths.cjs` id `wave`), keeps only the Core names the views use, resolves
  their `var()` chains to literal values for light (`:root`) and dark (`[data-theme="dark"]`), and writes
  `src/bookstudio/wave_tokens.py` (`WAVE_CSS`: `:root{…}` plus `@media (prefers-color-scheme: dark){:root{…}}`).
  The file header names the source, WAVE's `wave-provenance` line and the command. Python text, not `.css`, so the
  public-audit allowlist holds. `--check` exits 1 when the generated file differs; the drift test skips when WAVE is
  absent (public CI has no WAVE).
- BSC-WAVE-002: the panel (`chat_ui.py`) and review page (`review.py`) inject `WAVE_CSS` and style only with those
  variables: no hex/rgb literals left in their CSS. Accent = `info` intent (bar, current stage, links, ask box tint);
  success green only for done/check; danger only for errors; neutrals slate only; max 2 accents per view.
- BSC-WAVE-003: shape and space follow WAVE: soft-large radius from the `shape` group for cards, rows and the ask
  box; spacing from the `space` group; body font `--font-family-body`, sizes from `--text-scale-*`. Group by
  proximity before adding dividers.
- Panel CSP and the review page's script-free rule are unchanged; no external CSS, font or image.

## Design contract — MCP Apps panel (Codex)

A reader follows a translation inside Codex and reads the sample before replying in chat (from the icon-first spec).
**User + job:** a reader follows progress and reads the sample source beside the translation before replying.
**First-read object:** stage icon + blue progress bar with `4 / 6`.
**Primary action:** reply in chat when the sample is ready (one sentence in a soft blue box).
**Density:** balanced → spacious: WAVE target feel; one column.
**Hierarchy:** title → stage + bar + count → ask box (when waiting) → chapter rows → sample pairs.
**Interaction model:** read-only status card + comparison list.
**Responsive priority:** below 520 px pairs stack; counts stay on their row.
**References:** none: layout kept, look changed to WAVE.
**Forbidden defaults:** slop-01 (side-stripe ask box), slop-03 (card inside card for pairs), slop-07 (coloured glow),
slop-12 (dark card in a light view); hex colours outside `WAVE_CSS`; sharp 2–4 px corners.
**Finish evidence:** headless Chrome captures light + dark at 500 px for full_active and pilot_review_required;
`npm run wave:review -- --json <html>` in WAVE with no error; tests.

## Design contract — review page (`reports/review.html`)

**User + job:** a reader sees where the book stands, reads the sample and knows what to tell the AI.
**First-read object:** the stage row with the blue current stage and the bar.
**Primary action:** tell the AI in chat (one sentence, only when waiting); CLI command stays folded.
**Density:** spacious.
**Hierarchy:** title → stage row + bar + count → waiting sentence → chapters → sample pairs → choices → final book → terminal fold.
**Interaction model:** static report.
**Responsive priority:** at 500 px the stage row shows icons with the current stage's word; pairs stack.
**References:** none: layout kept, look changed to WAVE.
**Forbidden defaults:** as the panel, plus text badges where an icon + word does.
**Finish evidence:** captures light + dark at 1280 and 500 px for pilot_review_required and finished (changed);
`wave:review` with no error; `tests/test_review.py`; script-free/CSP tests unchanged.

## Acceptance

- `PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=src python3 -m unittest discover -s tests` passes;
  `python3 scripts/build_plugin.py --check`; `python3 scripts/sync_wave_tokens.py --check` passes locally.
- A test asserts no hex/rgb literal in the panel and review CSS outside `WAVE_CSS`.
- Finish evidence above captured; design-edit run (fresh reviewer) before calling it done.

## Change log

- 2026-11-29: created after the owner's review of the icon-first captures.
- 2026-11-29: built (generated tokens, blue accent); design-edit round 1 fixed 7 of 8. Owner asked for clearer chapter
  icons: rows show a progress ring (blue arc = share translated). Owner asked to publish before WAVE's open icon set
  lands, so icons stay project-drawn and `wave:review` still reports `hand-rolled-icon` for them (request
  `design-system/inbox/2026-11-29-open-icon-set-for-public-repos.md`); design-edit round 2 waits for that swap.
