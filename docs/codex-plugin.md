---
id: book-studio-core-codex-plugin-guide
type: runbook
product: book-studio-core
title: "Book Studio Codex plugin"
summary: "Install and verify the bundled Codex plugin, including the experimental in-host sample view and its approval boundaries."
status: active
owner: book-studio-core
updated: 2026-11-02
tags: [area/book, area/ai, area/build, surface/cli]
---
# Book Studio Codex plugin

The plugin contains the canonical translation skill and its matching Python
engine. Only Python 3.11+ and Codex plugin support are required for EPUB work.
Run commands from Terminal, not from a Python prompt.

## Install from GitHub

```bash
codex plugin marketplace add wblekhoa/book-studio-core@v0.5.2
codex plugin add book-studio@book-studio
codex plugin list
```

Python 3.11-3.14 on macOS, Linux or Windows. The plugin manifest starts `python3`. On Windows that command
comes with the python.org Python install manager; the classic installer gives only `py` and `python`. The
Windows plugin route is unblocked but not yet run on a real Windows machine.

Skill only, without the plugin (any OS, no `python3` needed): from a checkout or the unpacked release run
`py plugins\book-studio\scripts\bookstudio.py install --host codex` (`python3 plugins/book-studio/scripts/bookstudio.py …`
on macOS/Linux). It copies the engine and the skill, with absolute run commands, into `$CODEX_HOME/skills`.

## Install from a checkout

```bash
git clone https://github.com/wblekhoa/book-studio-core.git
cd book-studio-core
python3 scripts/install_codex_plugin.py
```

The checkout installer checks prerequisites and bundle integrity, registers this
checkout, installs it with the official Codex CLI, compares the cached files and
tests the installed server. It needs no pip install or new Python dependency.
Use `--dry-run` to check without changing Codex, or `--json` for a receipt. Run it
again after updating the checkout. If Codex fails partway through, completed
registration steps may remain; fix the reported problem and rerun the command.
The installer never creates or modifies a book project.

Open a new thread, select the Book Studio plugin and provide your source file.
The AI asks about missing preferences, prepares a representative pilot and waits
for your review before full translation. Keep book projects outside the clone.
No separate CLI installation is necessary. The plugin uses its own runner even
when a different `bookstudio` executable is installed globally.

If the standalone `book-translation` skill is also installed, select the plugin
explicitly to avoid ambiguity. Installing this plugin does not remove it.

## Update and remove

Pull updates into a clean checkout, rerun doctor, and rerun the marketplace-add
and plugin-add commands, or rerun the checkout installer, to refresh the local
snapshot. Start a new thread.
For a GitHub install, run `codex plugin marketplace upgrade`, then
`codex plugin add book-studio@book-studio`. Each release raises the plugin
version, so Codex fetches a fresh copy.

## Artwork

`assets/logo.png` is drawn as vector shapes. The two screenshots show the
read-only review page of the synthetic test book from `tests/fixtures.py`.
They contain no third-party book content. `public-audit` allows small PNG files
only directly inside `plugins/book-studio/assets/`.

Logo source. Render it at 512×512 with a transparent background (for example
`chrome --headless=new --default-background-color=00000000 --window-size=512,512 --screenshot`):

```svg
<svg xmlns="http://www.w3.org/2000/svg" width="512" height="512" viewBox="0 0 512 512">
  <rect x="16" y="16" width="480" height="480" rx="112" fill="#2f6b4f"/>
  <path d="M256 150 C 210 120, 150 116, 104 128 L 104 376 C 150 364, 210 368, 256 398 Z" fill="#f7f6f2"/>
  <path d="M256 150 C 302 120, 362 116, 408 128 L 408 376 C 362 364, 302 368, 256 398 Z" fill="#e3efe8"/>
  <path d="M256 150 L 256 398" stroke="#2f6b4f" stroke-width="10" stroke-linecap="round"/>
  <g stroke="#9a9890" stroke-width="14" stroke-linecap="round">
    <line x1="140" y1="186" x2="222" y2="196"/><line x1="140" y1="232" x2="222" y2="240"/><line x1="140" y1="278" x2="200" y2="284"/>
  </g>
  <g stroke="#2f6b4f" stroke-width="14" stroke-linecap="round">
    <line x1="290" y1="196" x2="372" y2="186"/><line x1="290" y1="240" x2="372" y2="232"/><line x1="290" y1="284" x2="350" y2="278"/>
  </g>
  <circle cx="372" cy="356" r="50" fill="#f2b84b"/>
  <path d="M350 357 l15 15 l29 -31" fill="none" stroke="#2f6b4f" stroke-width="13" stroke-linecap="round" stroke-linejoin="round"/>
</svg>
```
Preserve private book projects separately. Remove only the installed plugin with:

```bash
codex plugin remove book-studio@book-studio
```

If Codex cannot load its own configuration before running a plugin command,
resolve that Codex version/configuration mismatch first. It is not a Book Studio
runtime error. Do not overwrite user configuration during installation.

## Maintainer contract

`src/bookstudio/` and `skills/book-translation/` own runtime and workflow changes.
`plugins/book-studio/` is a generated distribution, except its plugin manifest.
Regenerate after editing either source:

```bash
python3 scripts/build_plugin.py
python3 scripts/build_plugin.py --check
PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=src python3 -m unittest discover -s tests
PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=src python3 -m bookstudio public-audit . --json
```

The generator records file hashes in `bundle.json`. The check detects stale,
missing, or unexpected files without changing them. CI runs this check, and
tests execute the complete guided synthetic workflow from a standalone copy
with no source checkout or global CLI in its import path. Generated files are
committed so users do not need a build step. Do not hand-edit generated files.
The plugin manifest version is its distribution version, separate from the
legacy CLI version; update it for subsequent plugin releases.

PDF preparation is limited to supported text-layer documents and needs local
Poppler tools. OCR, rendering, and image generation are not bundled. All use
remains subject to the repository's current personal-use license. Structural
tests do not replace editorial review or visual inspection of a real book.

## Chat-first workflow and panel

Since 0.4.0 the plugin also ships root `plugin.json` and `mcp.json` in the plugin folder, following the portable
Agent Plugins layout. It declares local execution and starts the bundled Python server over stdio using
`${PLUGIN_ROOT}`. Existing compatibility manifests remain for earlier hosts. No model provider is bundled.

Readers interact in chat. Source evidence informs intake questions; the agent shows the sample, approval choices
and saved progress without requiring JSON, engine commands or an external browser. The optional MCP Apps view
refreshes through the read-only `view` tool. If the host cannot draw the view, the conversation still works.

The server rejects book paths inside its installation; the agent resolves private absolute paths. Sample
review keeps both explicit-approval guards: the panel and the `view` tool never accept a sample or unlock full
translation. The `review` tool keeps the standard `_meta.ui.resourceUri` and asks Codex for a fullscreen display
(`_meta['openai/ui'].preferredModelDisplayMode`); polling `view` is data-only.

The panel is experimental. On 2026-11-28 it showed in the Codex tab of the ChatGPT desktop app on a synthetic book (stage, 4 of 6 passages, chapters, sample pairs). Whether it appears depends on the Codex host and version; the developer checks behind
it are recorded in [the visual workspace spec](product/specs/2026-10-24-visual-workspace.md), not guaranteed for
other hosts. See [the chat workflow rules](product/logic/chat-workflow.md) for BSC-CHAT-010 and the remaining
host-verification limits.
