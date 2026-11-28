---
id: book-studio-core-decisions
type: decision
product: book-studio-core
title: "Book Studio Core — Decisions"
status: active
updated: 2026-11-29
summary: "Product decisions covering the provider-neutral engine, pilot and finishing gates, distribution, host integrations, and the approved direction toward an interactive in-host workspace."
tags: [area/translation, area/book, area/security, area/release, stack/python, surface/cli]
---

# Book Studio Core — Decisions (append-only, newest first)

## 2026-11-29 · Views are icon-first English for every book (supersedes the same-day Vietnamese views)

- **Owner request** (paraphrased): the UI should be English, with the least text and as many icons as possible, because
  the product is for international readers and long English text is unfriendly to people who do not read it.
- **Decision**: the progress line, the Codex panel and `reports/review.html` drop the per-language tables. Status,
  counts, stage and badges are an icon (inline SVG with an English `aria-label`; WGL4 glyphs on the terminal
  line) plus a number or one word. One sentence appears only for sample proposed, sample ready, updates unavailable
  and final file changed. Kept from the entry below: the folded command on the review page. JSON for the AI unchanged.
- **Evidence**: spec `specs/2026-11-29-icon-first-views.md`; `src/bookstudio/icons.py`, `review.py`, `chat_ui.py`,
  `plugins/book-studio/hooks/chat-view.js`; `tests/test_review.py` (BSC-REVIEW-001, 007, 009); `evals/chat-view.test.ts`.
- **Reversal**: a new entry here; the icon set lives in one file.

## 2026-11-29 · Views speak the book's target language; the review page folds its command

- **Context**: the owner's readers are Vietnamese and mostly never open a terminal, yet the progress line, the Codex
  panel and `reports/review.html` were English, and the review page showed `pilot accept … --confirm` as the next
  step. The 2026-10-13 entry made the page English and command-led.
- **Decision**: view text follows the project's `target_language`: Vietnamese for `vi`/`vi-*`, English otherwise.
  The review page's visible hint says what to tell the AI in chat; the exact command moves into a folded "Using a
  terminal?" section. JSON the AI reads (`next_command`, `hint`, `message`) stays English and unchanged. Owner OK
  2026-11-29 ("update theo đề xuất của bạn").
- **Evidence**: `src/bookstudio/review.py` (`PAGE_TEXT`), `src/bookstudio/chat_ui.py`, `plugins/book-studio/hooks/chat-view.js`;
  `tests/test_review.py` (BSC-REVIEW-001, 009); `plugins/book-studio/evals/chat-view.test.ts` (BSC-CHAT-005).
- **Reversal**: drop the `vi` tables and unfold the command; a new entry here.

## 2026-11-25 · The skill asks before installing Python and before the full run

- **Owner request** (paraphrased): review whether the tool proactively confirms a Python install and asks for enough
  context; then fix all four gaps found.
- **Decision**: the skill checks for Python 3.11+ (including newer versions already installed) and proposes one
  install route per system, run only after the user agrees; the engine's old-Python error names the next step. After
  the sample is accepted, the agent states the remaining passages and asks for a pace. Intake asks the reading purpose
  and the names or terms to keep (recorded in `glossary.md`). The finished book still covers the whole source:
  `finish` needs complete coverage, so "scope" is offered as pace, not as skipping chapters.
- **Evidence**: `python3 scripts/build_plugin.py --check`; the bundled runner on Python 3.9.6 prints the new message;
  full test suite.
- **Reversal**: revert the guidance in `scripts/build_plugin.py` and `skills/book-translation/`, rebuild the bundle.

## 2026-11-25 · Claude Code and Codex on Windows; a skill-only install

- **Owner request** (paraphrased): do not block Windows in Claude Code and Codex, make it easy to install there,
  and optimise for people who want the skill without a full plugin.
- **Decision**:
  - Supersedes the 2026-11-24 line that Windows inside Claude and Codex is not claimed.
  - `bookstudio install --host claude-code|codex` installs the engine and the skill only, with absolute,
    forward-slash run commands, so it works on every OS without `python3` and without a plugin (BSC-HOST-007/008).
  - The Codex plugin installer no longer refuses Windows; plugin manifests and hooks keep `python3` (present with
    the python.org install manager) and the agent is told to fall back to `py -3` (BSC-HOST-009, not built until
    a real Windows run).
- **Evidence**: `tests/test_install.py`; Windows CI on the pushed branch.
- **Reversal**: if the plugin route fails on Windows, document the skill-only install as the Windows path.

## 2026-11-24 · Other AI hosts and Windows through one install command

- **Owner request** (paraphrased): make the plugin usable on Windows and in any AI tool a reader already has
  (Codex, Claude, Antigravity, Kimi, OpenCode, Cursor, …). The owner approved: skill plus local stdio MCP per host
  through one `bookstudio install --host <name>` command; users install Python 3.11+ themselves (no uv, no
  executable); first hosts Cursor, Antigravity, Kimi Code and OpenCode; Windows checked by a `windows-latest` CI
  leg plus one owner run on a real Windows machine. Then: continue the remaining phases.
- **Decision**:
  - Supersedes the Windows exclusion of 2026-10-13: Windows is back in the CI matrix and in scope.
  - The installer writes absolute paths (`sys.executable`, the engine runner) so `python3`/`py`/`python` naming
    stops mattering, and sets `PLUGIN_ROOT` so the installation-folder guard applies.
  - Someone else's `book-studio` entry is refused, never overwritten (`INSTALL_ENTRY_CONFLICT`).
  - Claude and Codex keep their plugin manifests (`python3`) this round; Windows inside those two hosts is not
    claimed.
- **Evidence**: `tests/test_install.py`, `tests/test_mcp.py` (BSC-WIN-001), `tests/test_packets.py` (BSC-WIN-003);
  the four earlier Windows CI failures (cp1252 console, CRLF brief identity, backslash ZIP fixture, TOML path
  rewrite in a test) are each addressed. Installed on one macOS machine into all four hosts; each config's entry
  started the server and listed 12 tools, and OpenCode reported it connected.
- **Not yet verified**: Windows CI (needs a pushed branch), a real Windows machine, and the Cursor, Antigravity and
  Kimi desktop apps loading the entry.
- **Reversal**: drop `windows-latest` from CI and restore the exclusion text; `bookstudio uninstall` removes the
  host wiring.

## 2026-10-24 · Install and exercise the Codex preview locally

- **Owner instruction** (paraphrased): keep going autonomously, install the preview into Codex, test the real chat
  flow, and finish it so other people can install and use it easily.
- **Decision**: refresh the local installed Book Studio snapshot and test a synthetic book through actual chat
  MCP tools. Add a checked one-command checkout installer; keep book data outside installed plugin folders.
- **Evidence**: the Codex installation/chat checkpoint in `specs/2026-10-24-visual-workspace.md`.
- **Limits**: this authorization covers local plugin installation and tests. It does not publish source, approve
  a book sample, or turn unobserved custom desktop rendering into a passed check. Updating in an active turn
  may close its tool connection; use a fresh session, preserving durable private project state.

## 2026-10-24 · Autonomous implementation of the chat-first direction

- **Owner instruction** (paraphrased): implement the proposal autonomously.
- **Decision**: implement the proposed chat-first workflow, source-informed intake, optional in-host progress
  adapters and portable local MCP packaging. Reuse the existing restrained visual style and retain macOS/Linux
  as implementation defaults. No new provider, dependency or Windows support is introduced.
- **Evidence**: the implementation and local verification receipt in `specs/2026-10-24-visual-workspace.md`.
  Native test-kit and browser bridge results are distinct from actual desktop host acceptance.
- **Review correction**: standalone EPUB edits have an independent private transform/verification route; existing
  Core projects retain `edits.json` plus `finish`/`verify`. Do not invent a translation cache or Core certification.
- **Release boundary**: released in 0.4.0 on 2026-11-02 after owner approval; no public directory submission or
  deployment.
- **Reversal**: record a new owner decision before changing the chat-only interaction direction.

## 2026-10-24 · Direction: an interactive workspace inside the AI host

- **Context**: the reader wants other people to install and use Book Studio easily, get content-informed translation
  or editorial advice, and see and interact with the book's progress. A static review snapshot does not meet this goal.
- **Owner choices** (paraphrased):
  - A Codex/Claude plugin with a local UI; users already have the corresponding AI application.
  - Only a panel inside Codex/Claude; the owner acknowledged dependence on each host's display capabilities.
  - Chat with the AI plus actions on the UI; AI advises, and the UI supports sample approval, feedback, and
    requests to pause or continue.
  - Research both hosts, including Claude Code Mods, before deciding the implementation.
  - Later clarification: interact through chat only, to keep it simple for users. This supersedes requiring
    controls on the visual surface: requests, approvals, revisions and pause/continue instructions go through chat.
- **Decision**: preserve the local plugin direction and in-host-only experience. These are product requirements,
  with chat as the interaction surface and optional in-host visuals for sample/progress visibility. They are not
  a claim that the current review page implements them. The host-specific visual route
  remains proposed until a live capability probe establishes rendering, progress updates, and restart behaviour.
- **Not selected for this iteration**: a standalone application, an externally hosted website, and an external
  browser fallback. No long-term platform exclusion is implied.
- **Consequence**: use the draft `specs/2026-10-24-visual-workspace.md` for the research and open choices. Keep the
  existing engine, source and cache safeguards, and finishing path. Do not require a separate dashboard or UI
  buttons to complete the workflow. Initial OS coverage remains open; no new
  dependency, provider integration, host configuration change, release, or publication was approved by these choices.
- **Evidence**: owner direction and interaction choices; official host documentation cited in the draft spec.
- **Reversal**: a new owner decision, recorded here; do not silently replace the in-host requirement with a browser.

Entries before 2026-10-11 are reconstructed from commits, `CHANGELOG.md`, `AGENTS.md` and `docs/` in this repo; each
cites its source.

## 2026-10-13 · One plugin for Claude Code and Codex, with hooks, MCP tools, agents and evals

- **Context**: the owner asked for a professional Claude plugin that uses the full plugin feature set. The official
  docs (fetched 2026-10-13) list skills, commands, agents, hooks, MCP and LSP servers, output styles, monitors,
  `userConfig` and evals.
- **Decision**:
  - Ship one `plugins/book-studio` folder with both manifests.
  - Add a PreToolUse guard and a SessionStart status hook, a stdlib MCP server that reuses the CLI dispatch with an
    experimental MCP Apps review view, two agents, four commands, an optional `projects_dir` setting, and an official
    eval suite. The hook and MCP logic live in `src/bookstudio`, so they are unit-tested and bundled like the rest of
    the engine.
  - Skip LSP servers, output styles and monitors, which add nothing to book translation.
  - Exclude claude.ai web chat, because it would upload the book.
- **Evidence**:
  - 262 tests;
  - `claude plugin validate --strict` passes for both the plugin and the marketplace;
  - a clean-room `CLAUDE_CONFIG_DIR` install reports 5 skills/commands, 2 agents, 2 hooks, 1 MCP server and about
    294 always-on tokens;
  - a Codex run with the plugin installed shows no errors.
- **Not yet evidenced**: the live Claude eval run, which is blocked because the local `claude` CLI is logged out. A
  Bash-granting eval also cannot run on this machine while `~/.docker` holds a symlink.
- **Reversal**: remove the Claude-only files and the marketplace; Codex is unaffected.

## 2026-10-13 · Release 0.2.0 to the community: macOS and Linux, one version, artwork, hardened edits

- **Context**: before sharing the plugin, the following ran:
  - a clean-room install from GitHub with an isolated `CODEX_HOME`, then the e2e/review/edits/drafts suites through the
    installed runner;
  - three live Codex behaviour scenarios;
  - a security review of the new code;
  - a CI matrix across Linux, macOS and Windows.
- **Findings**:
  - The review found two high-severity holes in declared edits: renaming a scripted document to `.txt` skipped the
    markup check, and capture wrote through a symlinked `assets/edits` folder. It also found denylist bypasses and a
    drafts preflight gap.
  - Windows CI exposed five existing engine portability failures: a cp1252 console, CRLF in identity hashes,
    backslash member names, and block-map identity.
- **Decision**:
  - Fix every high and medium finding with tests (BSC-EDIT-010…011, BSC-DRAFT-004), along with the low ones on
    permissions and review path containment.
  - Ship 0.2.0 for macOS and Linux only. Windows is documented as not yet supported and is left out of CI until those
    failures are fixed.
  - The plugin and engine share one version (BSC-SKILL-013), replacing the separate plugin numbering used earlier the
    same day.
  - Plugin artwork is allowed only as small PNGs in `plugins/book-studio/assets/` (BSC-SKILL-014/015).
- **Evidence**:
  - The clean-room run passed 22 tests through the installed runner.
  - All three behaviour scenarios passed (`docs/behavior-evals.md`).
  - The four real migrated books rebuild to their certified hashes under the hardened checks.
  - CI on macOS and Linux with Python 3.11-3.14.
- **Reversal**: add Windows back to the CI matrix after the portability fixes. Remove the artwork and its audit
  exception.

## 2026-10-13 · Skill references follow the gated finishing path; plugin versioned on its own

- **Context**: an audit of the skill found that `final-book-quality.md` and the production-brief contract still told
  the AI to write a deterministic finalizer or postprocessor after `finish`. That is the pattern behind the four
  uncertified deliveries. The new commands were mentioned once each, `init` was never explained, and the plugin stayed
  at `0.1.0` across three behaviour changes, so Codex kept a stale cached copy.
- **Decision**: references now route every post-build correction through `edits.json`, document the drafts format
  for `apply-drafts`, tell the agent to point the user to `review`, and keep guided work on `start` (not `init`).
  Contract tests guard all of this (BSC-SKILL-011…013). The plugin carries its own version (`0.2.0`) and bumps it on
  every plugin change. The engine stays at `0.1.0`, because its version is a public release contract that only moves
  with a published release.
- **Evidence**: `tests/test_skill_contract.py`; the references diff in this commit.
- **Reversal**: revert the references and the version; a new entry here.

## 2026-10-13 · Post-build corrections move inside the gate; drafts get a core command

- **Context**: in the private workspace, all four delivered Vietnamese editions differed from the EPUB that `finish`
  had certified. Per-book scripts had changed them afterwards: wording, contents pages, CSS, a cover mark. Roughly 35
  per-book scripts repeated four needs. Book work happens in Codex (299 sessions, against 5 in Claude Code), and there
  is no external audience yet.
- **Decision**: add `PROJECT/edits.json`, which declares hash-pinned `replace_text`, `replace_member` and `add_member`
  operations that `build` applies, so `finish` certifies the delivered book. Add `apply-drafts` for whole-chapter
  drafts through the unchanged packet contract. A cover mark is drawn outside the core (it needs an imaging library)
  and enters the book as a declared `add_member`, so the core stays standard-library only. The workspace scripts are
  frozen; no new features go there. A Claude Code port, an MCP Apps widget and plugin artwork are deferred.
- **Evidence**: `tests/test_edits.py` (BSC-EDIT-001…007), `tests/test_drafts.py` (BSC-DRAFT-001…004). On a private
  copy of a real book, 14 captured operations reproduced the delivered edition member for member, and the gate hash
  equalled `final.epub`.
- **Reversal**: delete `edits.json` from a project (its build returns to the plain core output). Removing the feature
  means reverting `epub/edits.py`, `translation/drafts.py` and their CLI wiring, then regenerating the plugin bundle.

## 2026-10-13 · Add a read-only local review page before any in-chat widget

- **Context**: people judge the sample and follow progress through JSON and terminal text. Agent hosts can render
  MCP Apps (`ui://`) widgets, but Codex Desktop support was unconfirmed when this was decided: it sat behind a
  feature flag, and nested calls did not render. A widget would also need an MCP server and a JS bridge dependency.
  Book text must never leave the machine.
- **Decision**: add `bookstudio review PROJECT`. It writes one self-contained, script-free HTML page to
  `reports/review.html` using only the standard library, and it works the same in Codex, Claude Code, or a plain
  terminal. Approving and revising stay CLI commands; the page prints the exact next command. Interface text is
  English, matching the CLI. A later in-chat widget can reuse this page.
- **Evidence**: `src/bookstudio/review.py`; `tests/test_review.py` (BSC-REVIEW-001…007); `logic/review-page.md`.
- **Reversal**: remove the `review` command, `review.py`, and its tests, then regenerate the plugin bundle; a new entry
  here.

## 2026-10-11 · Product docs live in `docs/product/` with REQ-IDs next to the tests

- **Context**: behaviour was described in engineering docs (`docs/*.md`) and tests, but there was no product-level
  goal, per-feature rule list, decision log or release record.
- **Decision**: keep a goal, UX and logic docs for three features (translation pipeline, guided intake and pilot,
  portable skill and plugin), this log and a release list in `docs/product/`. Every live rule carries a REQ-ID
  (`BSC-PIPE`, `BSC-PILOT`, `BSC-SKILL`) as a one-line comment next to its test. Comments go in `tests/` only, because
  any byte change under `src/bookstudio/` or `skills/book-translation/` drifts the generated plugin bundle.
  Engineering docs stay where they are and are linked, not copied.
- **Evidence**: this commit; `docs/product/logic/*.md`.
- **Reversal**: remove `docs/product/` and the `# BSC-…` comments; a new entry here.

## 2026-09-13 · Ship an installable Codex plugin that bundles its own engine

- **Context**: installing a Python CLI plus a separate skill was a barrier, and a global CLI could differ from the
  version the skill expects.
- **Decision**: add `plugins/book-studio` with the skill and a byte-identical copy of the engine, generated by
  `scripts/build_plugin.py`; CI fails on bundle drift. The standalone CLI and skill remain supported.
- **Evidence**: commit `e027d96`; `docs/codex-plugin.md`; `tests/test_plugin.py`; REQ BSC-SKILL-001…003.
- **Reversal**: remove the plugin folder, the marketplace file and the CI step; a new entry here.

## 2026-09-02 · Personal-use licence instead of MIT

- **Context**: the workflow processes copyrighted books; an MIT licence said nothing about what may be done with the
  generated books.
- **Decision**: replace MIT for current and future distributions with the source-available Book Studio Personal Use
  License 1.0; generated books stay private and non-commercial; commercial use needs written permission from both the
  software licensor and every rights holder.
- **Evidence**: commit `1671d21`; `CHANGELOG.md` (Unreleased); `LICENSE`;
  `skills/book-translation/references/personal-use-and-rights.md`.
- **Reversal**: a licence change is a new entry here; earlier MIT-licensed copies keep their licence.

## 2026-09-02 · PDFs enter through a fail-closed gateway, not OCR

- **Context**: readers also hold PDFs, but scans, sparse text and complex layouts cannot be converted reliably.
- **Decision**: add `pdf inspect` / `pdf prepare` using optional local Poppler tools; only sources with a sufficient
  text layer are prepared, into a semantic EPUB that must be reviewed (exit 2, `source_review_required`) before
  translation. No OCR and no new Python dependency.
- **Evidence**: commit `1671d21`; `docs/pdf-source-preparation.md`; `tests/test_pdf_source.py`.
- **Reversal**: remove the `pdf` commands; a new entry here.

## 2026-08-30 · A representative pilot must be accepted before the whole book

- **Context**: a whole-book run with the wrong tone, terminology or image policy wastes the run.
- **Decision**: guided `start` locks the reader's answers and proposes one representative chapter; full scope unlocks
  only after `pilot accept --confirm`, and later drift in the locked policy fails closed.
- **Evidence**: commit `6abd800`; `CHANGELOG.md` (0.1.0); `docs/guided-intake.md`; REQ BSC-PILOT-007…013.
- **Reversal**: a new entry here; direct `init` projects already run without a pilot.

## 2026-08-30 · Provider-neutral, standard-library-only engine that never calls a model

- **Context**: tying the engine to one AI provider or adding dependencies would widen the trust and supply-chain
  surface for a tool that handles private books.
- **Decision**: Python 3.11+ standard library only; the engine emits packets and accepts responses as local JSON; no
  bundled provider client; AI output is untrusted until validated; the public tree is guarded by an allowlist-first
  `public-audit`.
- **Evidence**: commit `6abd800`; `AGENTS.md`; `pyproject.toml` (`dependencies = []`); `docs/architecture.md`;
  REQ BSC-PIPE-005…012.
- **Reversal**: adding a dependency or adapter needs an explicit maintainer decision recorded here.
