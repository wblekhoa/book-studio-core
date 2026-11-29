---
id: book-studio-core-spec-2026-11-29-audit-final-and-kindle-profile
type: spec
product: book-studio-core
title: "Book Studio Core — audit-final in the engine and a Kindle profile (spec)"
status: verified
approvedBy: "Project owner (chat, 2026-11-29)"
approvedAt: 2026-11-29
updated: 2026-11-29
summary: "The final-EPUB audit moves from a skill script into the engine (CLI, MCP tool, advisory run inside finish), and edits.json gains an apply_profile operation with one generic built-in kindle profile."
tags: [area/translation, area/book, area/release, stack/python, surface/cli]
relations:
  changes: [book-studio-core-logic-agent-host-integration]
---
# audit-final in the engine and a Kindle profile

## Why

Assessment item 5 (book-studio `ai-memory/plans/core-completeness-assessment.md`): the final-EPUB audit lives only in
the skill's `scripts/audit_final_epub.py`, so hosts without the skill never run it, and Kindle styling is hand-written
per book in the private workspace. Owner decisions 2026-11-29: the audit only **warns** (finish still writes the book);
the engine ships a **generic** `kindle` profile, and book-specific CSS stays in that book's own `edits.json`.

## Rules

- BSC-AUDIT-001: `bookstudio audit-final PROJECT [--json]` audits `output/final.epub` against the project's source
  EPUB with the logic now in `src/bookstudio/epub/final_audit.py` (moved from the skill script, behaviour unchanged),
  writes `reports/final-audit.json` and prints the receipt. Exit 0 pass, 2 review_required, 1 error (as the script).
- BSC-AUDIT-002: `finish` runs the audit after the build and adds `audit: {status, hard_failures, review_findings,
  report}` (counts are class counts) to its payload. The audit never changes finish's exit code or `release.json`.
- BSC-AUDIT-003: MCP tool `audit_final` (argument `project`) returns the same receipt; the server lists 15 tools.
- BSC-AUDIT-004: the skill script is removed; the skill, its references and `commands/finish.md` call the CLI/MCP.
- BSC-EDIT-PROFILE-001: `edits.json` accepts `{"op": "apply_profile", "profile": "kindle", "note"?}`. The build
  puts the profile CSS at the top of every `.css` member, after any `@charset`/`@import`/`@namespace`, so the book's own rules win the cascade (`src/bookstudio/profiles/__init__.py` `PROFILES["kindle"]`, Python text so public-audit's file allowlist holds; behind the comment `/* book-studio profile: kindle */`), after the other edits, deterministically; it counts as one applied edit. An unknown profile
  name fails with `EDITS_SCHEMA_INVALID`.
- The kindle profile holds only generic reflow rules (page margin, paragraph wrapping/orphans, heading breaks, image
  max-width, links, sup, nav list), no book selectors and no book text. Public-audit must pass.

## Acceptance

- `PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=src python3 -m unittest discover -s tests` passes;
  `python3 scripts/build_plugin.py --check` matches; `claude plugin validate plugins/book-studio --strict` passes.
- `tests/test_e2e.py` covers start → finish (with `audit` in the payload) → audit-final → verify over MCP.
- Two builds with an `apply_profile` edit give the same SHA-256.

## Evidence

Checked 2026-11-29 14:45 +07:00 on `8f7dd28` (autonomy run, item `auto-spec-book-studio-core-8e13430cf5`):

- `PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=src python3 -m unittest discover -s tests` → `Ran 314 tests … OK`.
- `python3 scripts/build_plugin.py --check` → `Bundle matches canonical sources.`
- `claude plugin validate plugins/book-studio --strict` → `Validation passed`.
- `bookstudio public-audit <git archive HEAD export> --json` → `pass`, 246 files.
- BSC-AUDIT-001..004: `630323d`, `d486ae9`; `tests/test_e2e.py` start → finish (`audit` in payload, not in
  `release.json`) → `audit_final` over MCP → `audit-final` CLI; `tests/test_mcp.py` asserts 15 tools;
  `tests/test_distribution.py` covers the removed skill script.
- BSC-EDIT-PROFILE-001: `6e1c8c0`, `c510053`, `4beaa57`; `tests/test_edits.py`
  (`test_kindle_profile_goes_once_before_each_css_members_own_rules`: placement before the book's own rules, applied
  once, two builds give the same SHA-256; `test_unknown_profile_is_rejected`: `EDITS_SCHEMA_INVALID`).
- Logic rows live in `docs/product/logic/agent-host-integration.md` and `docs/product/logic/declared-edits.md`.

## Change log

- 2026-11-29: created from the owner's two answers.
- 2026-11-29: verified — every REQ built and tested (evidence above); `shipped` stays with the owner.
