"""Materialize the portable plugin from canonical sources; --check never writes."""
from __future__ import annotations

import argparse
import hashlib
import re
import json
from pathlib import Path
import sys
import tomllib

ROOT = Path(__file__).resolve().parents[1]
DEST = ROOT / 'plugins/book-studio'
RUNNER = '''"""Run the engine shipped with this plugin, without pip or a global CLI."""
import os
import sys
from pathlib import Path


def _newer_python():
    # Hosts start this with whatever "python3" they find first; on macOS that is often the stock 3.9.
    import shutil
    if os.name == "nt":
        launcher = shutil.which("py")
        return [launcher, "-3"] if launcher else None
    extra = ["/opt/homebrew/bin", "/usr/local/bin", "/Library/Frameworks/Python.framework/Versions/Current/bin"]
    search = os.pathsep.join([os.environ.get("PATH", "")] + extra)
    for minor in range(20, 10, -1):
        found = shutil.which("python3.%d" % minor, path=search)
        if found:
            return [found]
    return None


if sys.version_info < (3, 11):
    newer = None if os.environ.get("BOOKSTUDIO_REEXEC") else _newer_python()
    if newer:
        os.environ["BOOKSTUDIO_REEXEC"] = "1"  # one hop only: a still-old interpreter stops with the message below
        command = newer + [str(Path(__file__).resolve())] + sys.argv[1:]
        if os.name == "nt":
            import subprocess
            raise SystemExit(subprocess.call(command))
        os.execv(command[0], command)
    raise SystemExit(
        "Book Studio requires Python 3.11 or newer; this is Python %d.%d. "
        "Run the same command with a newer Python (python3.13, python3.12, or py -3 on Windows), "
        "or install one from https://www.python.org/downloads/ first." % sys.version_info[:2]
    )
sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "runtime"))
from bookstudio.cli import main
if __name__ == "__main__":
    raise SystemExit(main())
'''
RUNTIME_GUIDANCE = '''
## Plugin runtime

This plugin includes its matching Python engine. Resolve this skill's location
to the plugin root (two parent directories above this skill folder). For every
`bookstudio ...` command in this skill and its references, execute
`python3 "<plugin-root>/scripts/bookstudio.py" ...` instead. Use an absolute,
quoted path and Python 3.11 or newer. Do not use a separately installed global
CLI or pip-install another engine. Run the bundled `doctor --json` first.

Python check, before the first command: run `python3 --version` (Windows:
`py -3 --version`; if `python3` opens the Microsoft Store, use `py -3` or
`python` with the same arguments from then on).
- 3.11 or newer: use it.
- Missing or older (macOS often ships 3.9): look for a newer one already on the
  machine (`python3.13`, `python3.12`, `python3.11`, `/opt/homebrew/bin/python3`,
  `py -3.13`, `py -3.12`) and use its absolute path when found.
- None found: tell the user, in their language, that Book Studio needs Python
  3.11 or newer and propose one install route for their system: macOS
  `brew install python@3.13` when Homebrew exists, otherwise the installer from
  python.org/downloads; Windows `winget install Python.Python.3.13` or the
  python.org installer; Linux the distribution's package manager when it offers
  3.11 or newer. Ask before installing anything. Run the command only after the
  user agrees; hand commands that need sudo, an admin prompt or a password to
  the user. Then rerun `doctor --json`.
Optional PDF tools are reported by doctor and are needed only for PDF input.
Keep all private project files outside the plugin installation directory.
In Claude Code the plugin root is `${CLAUDE_PLUGIN_ROOT}`. When the `book-studio`
MCP tools are available, you may call them instead of shell commands; they run
the same engine and gates (accept a pilot only with `user_confirmed: true` after
the user explicitly approved the reviewed sample).

'''


# Plugin-only files maintained by hand (manifests, artwork, agent-host wiring, evals).
HAND_MAINTAINED = (
    r'\.codex-plugin/plugin\.json', r'\.claude-plugin/plugin\.json', r'\.mcp\.json', r'hooks/hooks\.json',
    r'assets/[^/]+\.png', r'agents/[^/]+\.md', r'commands/[^/]+\.md', r'evals/.+\.(md|yaml|sh|py)',
    r'hooks/chat-view\.js', r'evals/chat-view\.test\.ts', r'plugin\.json', r'mcp\.json',
)


def _hand_maintained(name):
    return any(re.fullmatch(pattern, name) for pattern in HAND_MAINTAINED)


# Hand-maintained manifests whose "version" pyproject.toml owns (BSC-SKILL-013).
VERSIONED_MANIFESTS = ('plugin.json', '.codex-plugin/plugin.json', '.claude-plugin/plugin.json')
VERSION_FIELD = re.compile(r'("version"\s*:\s*")([^"]*)(")')


def manifest_version_drift():
    """Return {manifest: text with the package version} for manifests that disagree."""
    version = tomllib.loads((ROOT / 'pyproject.toml').read_text())['project']['version']
    drift = {}
    for name in VERSIONED_MANIFESTS:
        text = (DEST / name).read_text()
        if json.loads(text).get('version') != version:
            drift[name] = VERSION_FIELD.sub(lambda match: match[1] + version + match[3], text, count=1)
    return drift


def expected_files():
    files = {'scripts/bookstudio.py': RUNNER.encode(), 'LICENSE': (ROOT / 'LICENSE').read_bytes()}
    for source, target in [('src/bookstudio', 'runtime/bookstudio'), ('skills/book-translation', 'skills/book-translation')]:
        for path in sorted((ROOT / source).rglob('*')):
            if path.is_symlink():
                raise ValueError('Symlink in canonical plugin input')
            if not path.is_file() or '__pycache__' in path.parts or path.suffix == '.pyc':
                continue
            relative = path.relative_to(ROOT / source).as_posix()
            data = path.read_bytes()
            if source.startswith('skills') and relative == 'SKILL.md':
                text = data.decode()
                end = text.index('\n---', 3) + 4
                data = (text[:end] + '\n' + RUNTIME_GUIDANCE + text[end:]).encode()
            files[target + '/' + relative] = data
    files['bundle.json'] = (json.dumps({'schema_version': 1, 'sha256': {name: hashlib.sha256(data).hexdigest() for name, data in sorted(files.items())}}, indent=2) + '\n').encode()
    return files


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check', action='store_true')
    args = parser.parse_args()
    files = expected_files()
    existing = {p.relative_to(DEST).as_posix() for p in DEST.rglob('*') if p.is_file()}
    extras = {name for name in existing - files.keys() if not _hand_maintained(name)}
    if extras:
        print('Unexpected bundle files; inspect manually: ' + ', '.join(sorted(extras)))
        return 1
    drift = [name for name, data in files.items() if not (DEST / name).is_file() or (DEST / name).read_bytes() != data]
    manifests = manifest_version_drift()
    for name, text in manifests.items():
        files[name] = text.encode()
        drift.append(name)
    if args.check:
        print('Bundle matches canonical sources.' if not drift else 'Bundle drift: ' + ', '.join(drift))
        return int(bool(drift))
    for name in drift:
        target = DEST / name
        if target.is_symlink() or any(p.is_symlink() for p in target.parents):
            raise ValueError('Symlink in bundle destination')
        target.parent.mkdir(parents=True, exist_ok=True)
        temporary = target.with_name(target.name + '.tmp')
        with temporary.open('xb') as stream:
            stream.write(files[name])
        temporary.replace(target)
    print(f'Generated {len(files)} files from canonical sources.')
    return 0


if __name__ == '__main__':
    sys.exit(main())
