#!/usr/bin/env python3
"""Generate src/bookstudio/wave_tokens.py from WAVE's wave-core.css (BSC-WAVE-001).

The WAVE checkout is found through WAVE_CORE_CSS (a path to wave-core.css), else through
~/JAK/hq/lib/jak-paths.cjs (id "wave"). Public CI has no WAVE: this script then exits 2 and the drift test skips.

    python3 scripts/sync_wave_tokens.py          # write src/bookstudio/wave_tokens.py
    python3 scripts/sync_wave_tokens.py --check  # exit 1 when the file differs from WAVE
"""

from __future__ import annotations

import os
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUTPUT = ROOT / "src" / "bookstudio" / "wave_tokens.py"
CSS_RELATIVE = "packages/tokens/dist/css/wave-core.css"
COMMAND = "python3 scripts/sync_wave_tokens.py"

# The Core names the panel and review page use (intent in the comment). Sorted on output.
NAMES = [
    # surface
    "--surface-page-neutral-primary", "--surface-page-neutral-subtle", "--surface-neutral-default",
    "--surface-neutral-subtle", "--surface-neutral-secondary",
    # text
    "--text-color-neutral-default", "--text-color-neutral-subtle", "--text-color-neutral-secondary",
    "--text-color-neutral-dim", "--text-color-on-color", "--text-color-info-default",
    "--text-color-success-default", "--text-color-danger-default",
    # icon
    "--icon-color-neutral-default", "--icon-color-neutral-secondary", "--icon-color-on-color", "--icon-color-brand-default",
    # border
    "--border-color-neutral-subtle", "--border-color-neutral-matte", "--border-color-neutral-soft",
    "--border-width-default",
    # fill: neutral, info (accent), success, danger
    "--fill-neutral-dim", "--fill-info-default", "--fill-info-subtle", "--fill-success-default",
    "--fill-success-subtle", "--fill-danger-default", "--fill-danger-subtle",
    # shape
    "--control-sm", "--control-md", "--surface-lg", "--surface-xl", "--radius-max",
    # space
    "--spacing-0-5", "--spacing-1", "--spacing-1-5", "--spacing-2", "--spacing-3", "--spacing-4",
    "--spacing-5", "--spacing-6", "--spacing-8", "--spacing-10",
    "--spacing-xs", "--spacing-sm", "--spacing-md", "--spacing-lg", "--spacing-xl", "--spacing-2xl",
    # type
    "--font-family-body", "--font-family-mono", "--font-weight-scale-regular", "--font-weight-scale-medium",
    "--font-weight-scale-semibold", "--text-scale-sm", "--text-scale-base", "--text-scale-md",
    "--text-scale-lg", "--text-scale-xl", "--text-scale-2xl", "--leading-scale-16", "--leading-scale-20",
    "--leading-scale-24", "--leading-scale-28", "--leading-scale-32",
    # focus
    "--focus-ring-color", "--focus-ring-width-md", "--focus-ring-offset",
]

_BLOCK = re.compile(r"^(:root|\[data-theme=\"dark\"\])\s*\{(.*?)^\}", re.S | re.M)
_DECL = re.compile(r"^\s*(--[\w-]+)\s*:\s*(.+?);\s*$", re.M)
_VAR = re.compile(r"^var\((--[\w-]+)\)$")


def locate() -> Path | None:
    env = os.environ.get("WAVE_CORE_CSS")
    if env:
        return Path(env).expanduser().resolve()
    script = ("const p=require(process.env.HOME+'/JAK/hq/lib/jak-paths.cjs').jakPath('wave');"
              "if(p)console.log(p)")
    try:
        out = subprocess.run(["node", "-e", script], capture_output=True, text=True, timeout=20, check=False)
    except (OSError, subprocess.SubprocessError):
        return None
    path = out.stdout.strip()
    return Path(path) / CSS_RELATIVE if path else None


def parse(css: str) -> tuple[dict[str, str], dict[str, str]]:
    blocks: dict[str, dict[str, str]] = {}
    for match in _BLOCK.finditer(css):  # the first :root and the dark block; later :root blocks are @media overrides
        blocks.setdefault(match.group(1), {name: value for name, value in _DECL.findall(match.group(2))})
    if ":root" not in blocks or '[data-theme="dark"]' not in blocks:
        raise SystemExit("wave-core.css: :root or [data-theme=\"dark\"] block not found")
    light = blocks[":root"]
    return light, {**light, **blocks['[data-theme="dark"]']}


def resolve(name: str, table: dict[str, str]) -> str:
    seen: list[str] = []
    value = table.get(name)
    while value is not None:
        match = _VAR.match(value)
        if not match:
            if "var(" in value:
                raise SystemExit(f"{name}: unresolved var() in {value!r}")
            return value
        ref = match.group(1)
        if ref in seen or ref == name:
            raise SystemExit(f"{name}: var() cycle")
        seen.append(ref)
        value = table.get(ref)
    raise SystemExit(f"{name}: not found in wave-core.css (chain {seen})")


def block(table: dict[str, str]) -> str:
    return "".join(f"{name}:{resolve(name, table)};" for name in sorted(NAMES))


def render(css: str) -> str:
    provenance = next((line for line in css.splitlines() if "wave-provenance:" in line), "")
    match = re.search(r"wave-provenance:\s*(\{.*\})", provenance)
    if not match:
        raise SystemExit("wave-core.css: wave-provenance line not found")
    light, dark = parse(css)
    wave_css = f"/* WAVE Core tokens, generated: do not edit */:root{{color-scheme:light dark;{block(light)}}}@media (prefers-color-scheme: dark){{:root{{{block(dark)}}}}}"
    return (
        '"""WAVE Core tokens for the panel and review page. Generated; do not edit.\n\n'
        f"Source: {CSS_RELATIVE} (WAVE repo)\n"
        f"wave-provenance: {match.group(1)}\n"
        f"Command: {COMMAND}\n"
        '"""\n\n'
        f"WAVE_CSS = {wave_css!r}\n"
    )


def main(argv: list[str]) -> int:
    path = locate()
    if path is None or not path.is_file():
        print("WAVE not found (set WAVE_CORE_CSS to wave-core.css)", file=sys.stderr)
        return 2
    text = render(path.read_text(encoding="utf-8"))
    if "--check" in argv:
        if not OUTPUT.is_file() or OUTPUT.read_text(encoding="utf-8") != text:
            print(f"drift: {OUTPUT.relative_to(ROOT)} differs from WAVE; run {COMMAND}", file=sys.stderr)
            return 1
        print("wave_tokens.py matches WAVE")
        return 0
    OUTPUT.write_text(text, encoding="utf-8")
    print(f"wrote {OUTPUT.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
