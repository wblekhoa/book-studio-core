---
id: book-studio-core-spec-2026-12-02-book-context-enforcement
type: spec
product: book-studio-core
title: "Book Studio Core — enforce book-context translation (terminology check, brief gate, term candidates, genre evals)"
status: approved
approvedBy: "Project owner (chat, 2026-12-02: 'Làm cả 4 việc')"
approvedAt: 2026-12-02
updated: 2026-12-02
summary: "The engine starts checking what the skill only asks for: glossary consistency in audit-final, a required production brief before the pilot, repeated-term candidates, and three genre eval cases."
tags: [area/translation, area/release, stack/python, surface/cli]
relations:
  changes: [book-studio-core-logic-agent-host-integration]
---
# Enforce book-context translation

## Why

Assessment 2026-12-02 (book-studio session): the skill tells the agent to read the book's domain, register and
terminology (`intake-and-pilot.md` book-context pass, `editorial-quality.md`), but the engine checks none of it.
`audit-final` never compares the translation with `glossary.md`. A missing `production-brief.md` silently falls back
to domain "general". Glossaries start empty, and packet matching is an exact substring. No eval judges per-genre
quality. The owner chose to do all four fixes.

Defaults chosen in this session (the owner may override them before the build is merged): the terminology check is
advisory, like the rest of `audit-final`. The brief is a hard gate on the guided pilot only (`init` expert projects
have no pilot and are unaffected). The eval cases are built, but running them spends plan usage, so a run is
owner-approved.

## Rules

- **BSC-TERM-MATCH-001:** one shared term matcher, `src/bookstudio/translation/terms.py`.
  - It matches case-insensitively, on word boundaries (Unicode-aware).
  - It accepts simple English inflections of the last word: `-s`, `-es`, `-ies`↔`-y`, `-ed`, `-ing`.
  - `packets._glossary` uses it instead of the raw substring test. "UX" must no longer match inside "UXR".
- **BSC-TERM-001:** `audit-final` adds advisory class `glossary_inconsistent`.
  - Input: each cached translated block (translation cache) whose source contains a glossary `Source term` (by the
    shared matcher) but whose target contains none of the row's accepted renderings.
  - Accepted renderings come from `Preferred rendering` split on ` / ` or `;`. A target that keeps the source term
    itself counts as a match only when the usage note contains `keep`.
  - Output: one finding per glossary row with `count`, `term`, and at most 5 block ids. It carries no source or target
    text: the receipt must stay free of book prose.
  - The class is listed in `review_findings` and counted in `finish`'s `audit` summary. The exit code follows the
    existing rule (review findings → 2). Rows with an empty rendering are skipped. No glossary means no finding.
- **BSC-BRIEF-001:** `pilot approve` fails with `PRODUCTION_BRIEF_REQUIRED` when `production-brief.md` is missing or
  has fewer than 200 non-whitespace characters outside Markdown headings.
  - `next_action` names the book-context pass in the skill.
  - `pilot status` / `status` show `production_brief: present|missing|too_short` and point to it while the pilot is
    `pilot_proposed`.
  - Projects already past `pilot_proposed` are unaffected.
- **BSC-TERM-002:** `bookstudio terms PROJECT [--limit N] [--json]` (default limit 40) and MCP tool `term_candidates`
  (arguments `project`, `limit`) list repeated term candidates from the prepared source blocks.
  - Candidates: capitalised multi-word phrases, and 1–3-word n-grams without leading/trailing stopwords.
  - Thresholds: frequency ≥ 3, in ≥ 2 blocks.
  - Ranking: by frequency × length weight; plain stopwords and pure numbers are dropped, as are terms the glossary
    already has (shared matcher).
  - Each row: `term`, `count`, `blocks`, `first_source_path`. No sentences are emitted.
  - Writes `reports/term-candidates.json` deterministically (same input, same bytes).
  - It only suggests: the agent and owner decide what enters `glossary.md`.
  - The MCP server then lists 16 tools.
- **BSC-EVAL-GENRE-001:** three eval cases under `plugins/book-studio/evals/`: `genre-technical`, `genre-self-help`
  and `genre-literary`.
  - Each uses a short original fixture book built by `_shared/make_book.py`. It holds no third-party text, because the
    repo is public.
  - The fixture seeds signals: technical terms repeated ≥ 3 times; second-person warm advice; narrative with dialogue.
  - Graders check the following:
    - `production-brief.md` exists and names a domain and register specific to that genre, not "general".
    - The technical case has glossary rows for the seeded terms, and the pilot uses them consistently.
    - The self-help case has a recorded pronoun/address decision, and the pilot keeps direct address.
    - The literary case keeps dialogue as dialogue and does not use a manual-like register.
  - Cases follow the existing `case.yaml` / `fixture.sh` / `graders/*.md` shape.
- **Skill + docs:**
  - `skills/book-translation/references/intake-and-pilot.md`: the brief is now required before `pilot approve`, and
    the book-context pass runs `bookstudio terms` to seed the glossary.
  - `editorial-quality.md`: mentions the audit class.
  - `commands/` text where relevant.
  - Logic rows go in `docs/product/logic/` (agent-host-integration + the pilot logic doc), plus a `docs/product/releases`
    entry for the next version (unreleased).

## Acceptance

- `PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=src python3 -m unittest discover -s tests` passes. New tests cover:
  - matcher boundaries and inflections;
  - `_glossary` no longer matching inside a longer word;
  - the audit finding having counts and ids only (assert no block text in the receipt);
  - no glossary → no finding;
  - the brief gate in three cases: missing, too short, and ok;
  - `terms` determinism and glossary exclusion;
  - MCP listing 16 tools.
- `python3 scripts/build_plugin.py --check` matches (bundle under `plugins/book-studio/runtime` regenerated).
- `claude plugin validate plugins/book-studio --strict` passes.
- `bookstudio public-audit` on a `git archive HEAD` export passes.
- The eval cases are present and their fixtures build (`fixture.sh` runs). The eval itself is not run without owner
  approval.

## Evidence

Local implementation verified on 2026-12-02; committing is blocked by the execution sandbox.

- Branch: `feat/context-enforcement`.
- Existing HEAD: `c6c347b4fa7007def646ad5f092c7b005d7d4642` (approved spec), based on `ac6e742`.
- Implementation commits: **none**. `git add` failed with `Operation not permitted`
  creating the linked worktree's Git `index.lock`, which is outside writable roots.
  No commit, push, version bump or release was performed. Commit hashes and an audit
  of the new committed HEAD must be added once Git metadata writes are available.

### Verification results

1. `PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=src python3 -m unittest discover -s tests`

   ```text
   Ran 325 tests in 53.798s
   OK
   ```

   Tests include matcher boundaries and inflections, packet glossary matching,
   eight inconsistent occurrences with only five ids and no passages, missing
   glossary, alternative renderings and explicit keep, missing/short/valid briefs
   (including Unicode whitespace and Markdown headings), CLI status, deterministic
   candidates/glossary exclusion, positive limits, and the 16-tool MCP surface.

2. `python3 scripts/build_plugin.py --check`

   ```text
   Bundle matches canonical sources.
   ```

   Bundle regenerated using `python3 scripts/build_plugin.py`: `Generated 58 files from canonical sources.`

3. `claude plugin validate plugins/book-studio --strict`

   ```text
   ✔ Validation passed
   ```

   Exit 0. This is local manifest validation, not marketplace acceptance.

4. `git archive HEAD` export and `PYTHONPATH=src python3 -m bookstudio public-audit /tmp/bsc-ctx-export --json`

   ```json
   {"status":"pass","passed":true,"files_scanned":252,"ignored_artifacts":0,"category_counts":{},"violations":[],"message":"Public source-tree boundary passed."}
   ```

   The requested `rm -rf` cleanup was rejected; the export directory did not exist,
   so it was created without deletion and the archive/audit ran successfully.
   **This verifies existing HEAD only, not the uncommitted implementation.**
   A separate temporary snapshot copied the tracked and untracked, nonignored
   working-tree files and passed public-audit: 273 files, zero ignored artifacts,
   empty category counts and violations. That snapshot is not a committed-HEAD gate.

5. Each `bash plugins/book-studio/evals/genre-*/fixture.sh` ran by absolute script
   path with a separate temporary current directory:

   ```text
   genre-technical: exit 0; synthetic.epub exists: True
   Prepared blocks: 6
   genre-self-help: exit 0; synthetic.epub exists: True
   Prepared blocks: 6
   genre-literary: exit 0; synthetic.epub exists: True
   Prepared blocks: 6
   ```

   Source extraction also succeeded for all three generated EPUBs. Model evals
   were not run: they still require the owner's approval.

### Review and remaining work

- Test seams: shared matcher, public packet generation, guided pilot/CLI status,
  CLI/MCP term candidates, and final audit/finish receipts. These prove deterministic
  rules, not semantic translation quality. Fixtures contain only short original text.
- A separate read-only reviewer found two edge cases (consonant-y past tense and
  source-equivalent accepted renderings without keep); both were reproduced with
  failing tests, fixed, and independently rechecked. The reviewer also confirmed
  the Unicode-whitespace brief fix retains UTF-8/size validation and leaves normal
  context readers unchanged. No remaining blocker was found in that review.
- Route: implementation in the current Codex lane, separate read-only review.
  Prospective HQ routing receipt was not captured (process evidence PARTIAL).
- Checkout-specific doc-index check: 398 docs, zero errors, one pre-existing visual-workspace staleness warning.
- Remaining: create small logical commits with the requested Codex co-author trailer,
  rerun the archive audit on the implementation HEAD, record those hashes/results,
  and commit this evidence. No other worktree, WAVE view or Kindle behavior changed.
