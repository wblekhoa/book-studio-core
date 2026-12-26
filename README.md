<img src="plugins/book-studio/assets/cover.png" alt="The first page of Alice in Wonderland in English, beside the same page translated into Vietnamese with its picture kept" width="100%">

# Book Studio Core

Translate an EPUB you own with the AI you already use. You get a short sample first, and the full book only starts
after you approve it. The original pictures, chapters and links stay in place.

The sample above is a real run: the opening of *Alice's Adventures in Wonderland* (public domain), translated from
English to Vietnamese.

## How it works

1. **Ask.** Tell your AI agent which book you want to read and in which language. It asks only about what you left out.
2. **Read a sample.** It translates a representative part. Ask for changes until it reads right to you.
3. **Get the book.** It translates the rest in small pieces, checks that nothing is missing, and builds a new EPUB.

You can stop at any point and continue later. The output can be the translation alone or both languages together.
English to Vietnamese is the pair used most so far; the workflow itself works with other languages.

## Install

You need Python 3.11 or newer. There is no separate API key to set up: the translation is done by the agent you
already have.

### Claude Code

```bash
claude plugin marketplace add wblekhoa/book-studio-core#v0.5.3
claude plugin install book-studio@book-studio
```

### Codex

```bash
codex plugin marketplace add wblekhoa/book-studio-core@v0.5.3
codex plugin add book-studio@book-studio
```

Then start a new conversation and ask:

> Help me translate this book. Ask about the choices I haven't specified and prepare a sample first.

The plugin has not been run on a real Windows machine yet. On Windows, use the skill-only install below.

### Skill only, one command (no plugin)

For Claude Code or Codex on macOS, Linux or Windows:

```bash
git clone https://github.com/wblekhoa/book-studio-core.git
cd book-studio-core
python3 plugins/book-studio/scripts/bookstudio.py install --host claude-code
```

Use `--host codex` for Codex, and type `py` instead of `python3` on Windows. The command copies the engine and the
skill to your user folder and changes no other settings. `--dry-run --json` shows the plan first, and
`uninstall --host claude-code` removes the skill. Restart the app afterwards.

Cursor, Antigravity, Kimi Code, OpenCode and the standalone command line are covered in the
[CLI and install guide](docs/cli-guide.md#install).

## Where your book goes

The engine runs on your computer and uploads nothing. Your AI agent does read the text it translates, so that text
goes to whichever AI service you use. Projects, translations and finished books stay in a private folder on your
computer. Do not use claude.ai web chat for this, because it would require uploading the book.

## What it handles

| Source | Result |
| --- | --- |
| EPUB | Translated, with pictures, chapters and links kept |
| PDF with real text | Turned into an EPUB first, which you check before translating (needs the free Poppler tools) |
| Scanned PDF, encrypted files | Not supported |

Tables, equations and exact page layouts in PDFs are not reproduced. This is alpha software: read the result before
you rely on it.

## Personal use only

Book Studio is for books you have the right to process, for your own reading, study, accessibility or personal
research. Do not sell, publish, upload or share the books it makes. The
[personal use and rights boundary](skills/book-translation/references/personal-use-and-rights.md) has the full terms.

The code is source-available under the [Book Studio Personal Use License 1.0](LICENSE), not an open-source license.
Commercial use of the software requires a separate written commercial license from the software Licensor and binding
written authorization from every applicable rights holder for the material being processed. Neither permission
substitutes for the other. Versions previously distributed under MIT retain the terms attached to those earlier
distributions; the current license is not retroactive.

## Learn more

- [CLI and install guide](docs/cli-guide.md): every command, PDF preparation, the review page and later edits
- [Claude Code](docs/claude-plugin.md) and [Codex](docs/codex-plugin.md) plugin details
- [Architecture](docs/architecture.md), [AI packets](docs/ai-packets.md), [guided intake](docs/guided-intake.md) and
  [safety](docs/safety.md)

## Develop

```bash
PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=src python3 -m unittest discover -s tests -v
PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=src python3 -m bookstudio public-audit . --json
```

The audit blocks book files, project outputs, personal paths, account addresses and secret-like values. Only reusable
code, documentation and synthetic fixture builders belong in this repository. See [CONTRIBUTING.md](CONTRIBUTING.md).
