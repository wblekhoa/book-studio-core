# Book Studio in Claude Code

The same `plugins/book-studio` folder installs in Claude Code and in Codex. It bundles its matching Python engine, so
Python 3.11+ is required; on Windows the plugin route is not yet run on a real machine and the skill-only install
(see the README section [Skill only, one command (no plugin)](../README.md#skill-only-one-command-no-plugin)) works
on macOS, Linux and Windows. Use it in the Claude Code CLI, the desktop app's Code tab, or VS
Code. Do not use claude.ai web chat: book files would have to be uploaded to a cloud sandbox.

## Install

```bash
claude plugin marketplace add wblekhoa/book-studio-core#v0.5.3
claude plugin install book-studio@book-studio
claude plugin details book-studio
```

Inside a session you can run `/plugin marketplace add wblekhoa/book-studio-core` and then
`/plugin install book-studio@book-studio`. Optionally, point the plugin at your private projects folder:
`/plugin configure book-studio@book-studio`, setting `projects_dir`.

## What you get

| Component | Name | What it does |
| --- | --- | --- |
| Skill | `book-translation` | The guided, sample-first workflow (loaded when you ask to translate a book) |
| Commands | `/book-studio:start` (pick a job: translate, bilingual, restyle, PDF to EPUB, fix formatting, edit), `/book-studio:translate`, `/book-studio:review`, `/book-studio:finish`, `/book-studio:capture` | Shortcuts for the main steps |
| Agents | `book-translator`, `editorial-reviewer` | Translate one packet in an isolated context; review the sample or the final book (read-only) |
| Hooks | guard, session start | Refuse direct writes to `output/final.epub`, `reports/release.json` and `cache/translations.json` inside a project. List nearby projects with their next command when a session starts |
| MCP server | `book-studio` (15 tools) | `status`, `start`, `pilot` (status, approve, revise, accept), `next_packet`, `apply_response`, `apply_drafts`, `review`, `finish`, `verify`, `audit_final`, `capture_edits`, `pdf_inspect`, `pdf_prepare`, `view` and `doctor`. They use the same engine and gates as the CLI |

The `review` tool also declares an **experimental** MCP Apps view, which shows the review page inside the chat where
the host supports it. Other hosts show a text summary and the page path.

The guard catches the common ways an agent writes those files. It is a guard rail, not a sandbox. The CLI gates
remain the authority: `finish` certifies the book, and `verify` checks it independently.

## Behaviour evaluations

The suite in `plugins/book-studio/evals/` uses the official runner. Run it from the plugin folder. Keep the report
local; by default the runner publishes it to claude.ai.

```bash
cd plugins/book-studio
claude plugin eval . --scaffold --allow-real-servers \
  --allow-tools Write Edit "mcp__plugin_book-studio_book-studio__*" \
  --ablation none --runs 1 --no-publish --trust-plugin --output-dir /tmp/book-studio-evals
```

`--scaffold` runs the case scripts, which only generate a synthetic book. Granting `Bash` as well requires a working
Claude Code sandbox on your machine. Results are recorded in `docs/behavior-evals.md`.

## Update and remove

```bash
claude plugin marketplace update book-studio
claude plugin update book-studio@book-studio
claude plugin uninstall book-studio@book-studio
```

## Chat-first progress view

Since 0.4.0 the plugin includes a Mods module with compact progress above the prompt. It observes Book Studio MCP
calls, refreshes read-only project state, preserves other host drawing and never accepts a sample. Discuss sample
changes, approval, pause and continuation in chat. The read-only `view` tool returns bounded source/target excerpts
and saved progress without rewriting the HTML report.

Validate the module without signing in or calling a model:

```bash
claude plugin validate plugins/book-studio --strict
claude plugin test plugins/book-studio
```

The official test runner covers terminal and desktop render surfaces. Live check 2026-11-28 (Claude Code 2.1.332
CLI, `--plugin-dir`, synthetic book): the progress line appeared above the prompt after a `view` call and moved from
4 / 6 to 6 / 6 on its own when the project changed outside the chat. Before that day's fix it never appeared, because
the host hands the module an MCP result as JSON text. The desktop app's Code tab has not been checked.
