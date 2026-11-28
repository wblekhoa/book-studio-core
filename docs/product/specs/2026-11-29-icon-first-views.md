---
id: book-studio-core-spec-2026-11-29-icon-first-views
type: spec
product: book-studio-core
title: "Book Studio Core — Icon-first English views (spec)"
status: approved
approvedBy: "Project owner (chat, 2026-11-29)"
approvedAt: 2026-11-29
updated: 2026-11-29
summary: "Progress line, MCP Apps panel and review page go back to English with the least text: status, counts and badges become icons plus numbers; only action and failure states keep one short sentence."
tags: [area/translation, area/ai, stack/python, surface/cli, surface/web]
relations:
  changes: [book-studio-core-ux-review-page, book-studio-core-logic-review-page, book-studio-core-logic-chat-workflow]
---
# Book Studio Core — Icon-first English views

## Why

Owner, 2026-11-29: the UI is for international readers, so it is English, uses the least text and as many icons as
possible; long English text is unfriendly to people who do not read English. This supersedes the same-day change that
switched the views to Vietnamese for `vi` books (`decisions.md`).

Kept from that change: the review page's chat-directed hint and the folded command (its summary is now the word "Terminal").

## Rules

- One language: English. No per-language tables.
- Status, counts, stage and badges: an icon plus a number or one word. Every icon has an English `aria-label`/`title`.
- One short sentence only where the reader must act or something failed: sample proposed, sample ready for review,
  updates unavailable, final book changed since the check.
- Icons are inline SVG with `currentColor` (panel CSP has no `img-src`; review page stays script-free with no external
  reference). The terminal line uses WGL4 glyphs only, no emoji (default Windows console fonts; CJK-width rendering of `○ ● ·` UNKNOWN).
- JSON the AI reads (`next_command`, `hint`, `message`) is unchanged.

## Design contract — progress line (Claude Code, above the prompt)

The user is a reader running a translation through chat; they glance at the line between turns to know how far the
book is and whether they owe the AI an answer. The first thing to read is the passage count; the rare, high-risk
moment is the sample review gate. Host limits: two text rows in a terminal, no images, monochrome-safe.

**User + job:** a reader checks, without asking, how far the book is and whether it is waiting on them.
**First-read object:** the passage meter `████░░ 4/6`.
**Primary action:** none on the line; when the stage needs the reader, the line says "Reply in chat" (sample proposed / ready).
**Density:** compact: two rows in a terminal footer.
**Hierarchy:** book title + meter + count → stage glyph and one word → "Reply in chat" only when waiting on the reader.
**Interaction model:** status line.
**Responsive priority:** at 60 columns the title truncates first; meter and count stay.
**References:** none: layout kept (two rows).
**Forbidden defaults:** emoji or double-width glyphs; a sentence on every stage; colour as the only stage signal.
**Finish evidence:** eval asserts for meter/count, the waiting cue, and the failure text; one live Claude Code CLI run.

## Design contract — MCP Apps panel (Codex)

Same reader, inside Codex; the panel sits beside the chat and refreshes every 5 s. First read is the progress meter
and count; the decision moment is reading the sample pairs before telling the AI to approve.

**User + job:** a reader follows progress and reads the sample source beside the translation before replying in chat.
**First-read object:** stage icon + progress bar with `4 / 6`.
**Primary action:** reply in chat (approve or ask for changes) when the sample is ready; the panel states this in one sentence.
**Density:** balanced: one column, pairs in two columns above 520 px.
**Hierarchy:** title → stage icon + bar + count → (waiting: one sentence) → chapter rows (icon + n / m) → sample pairs.
**Interaction model:** read-only status card + comparison list.
**Responsive priority:** below 520 px pairs stack source above translation; counts never wrap away from their row.
**References:** none: layout kept.
**Forbidden defaults:** `slop-*` generic status card with paragraphs of help text; labels repeated on every pair
(use one header row); icons without accessible names.
**Finish evidence:** headless host harness screenshots light + dark at 480 px for full_active and pilot_review_required;
JS syntax check; failure text visible when the bridge errors.

## Design contract — review page (`reports/review.html`)

Same reader, opening a saved snapshot in a browser, often on a phone. First read is where the project stands; the
high-risk moment is the sample gate and a changed final file.

**User + job:** a reader sees where the book stands, reads the sample, and knows what to tell the AI next.
**First-read object:** the stage row (icons, current one highlighted) with the progress bar.
**Primary action:** tell the AI in chat (one sentence, only when the stage waits on the reader); the CLI command stays folded.
**Density:** balanced.
**Hierarchy:** title → stage icons + bar + count → waiting sentence → chapters (icon + n / m) → sample pairs → choices → final book (icon badges) → folded terminal section.
**Interaction model:** static report.
**Responsive priority:** at 375 px the stage row shows icons only with the current stage's word; pairs stack.
**References:** none: layout kept.
**Forbidden defaults:** paragraphs of explanation per section; text badges where a check/cross icon plus a word does;
CLI command visible outside the fold.
**Finish evidence:** screenshots light + dark at 1280 and 500 px (headless Chrome minimum) for pilot_review_required and
finished; `tests/test_review.py`; script-free/CSP test unchanged.

## Acceptance

- `PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=src python3 -m unittest discover -s tests` passes.
- `claude plugin test plugins/book-studio` passes; `python3 scripts/build_plugin.py --check` matches.
- The Finish evidence above is captured; a first-time viewer can name the progress count and, when waiting, the reply-in-chat action.

## Change log

- 2026-11-29: created. Built; panel captured at 500 px (headless Chrome minimum, still below the 520 px breakpoint),
  not 480 px. Design-edit round 1 (fresh reviewer): one stage table for all views; changed-final sentence in the
  stage card; bar before the sentence; one language header row; Choices folded; paths on hover; terminal glyphs limited
  to WGL4 (`○ ► ● √ ! █ ░`) instead of `▰ ✎ ◉ ✓ ⚠`, which default Windows console fonts may lack.
