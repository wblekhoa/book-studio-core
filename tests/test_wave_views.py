"""The panel and review page are styled only with WAVE Core variables (BSC-WAVE-001..003)."""

from __future__ import annotations

import importlib.util
import os
import re
import subprocess
import sys
import unittest
from pathlib import Path

from bookstudio.chat_ui import REVIEW_APP
from bookstudio.review import STYLE
from bookstudio.wave_tokens import WAVE_CSS

ROOT = Path(__file__).resolve().parents[1]
SYNC = ROOT / "scripts" / "sync_wave_tokens.py"
LITERAL_COLOUR = re.compile(r"#[0-9a-fA-F]{3,8}\b|\brgba?\(|\bhsla?\(")


def _sync_module():
    spec = importlib.util.spec_from_file_location("sync_wave_tokens", SYNC)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _panel_css() -> str:
    return REVIEW_APP.split("<style>")[1].split("</style>")[0]


class WaveViewTests(unittest.TestCase):
    # BSC-WAVE-001
    def test_generated_tokens_carry_provenance_and_both_themes(self) -> None:
        text = (ROOT / "src" / "bookstudio" / "wave_tokens.py").read_text(encoding="utf-8")
        self.assertIn("wave-provenance:", text)
        self.assertIn("packages/tokens/dist/css/wave-core.css", text)
        self.assertIn("scripts/sync_wave_tokens.py", text)
        self.assertIn(":root{", WAVE_CSS)
        light, dark = WAVE_CSS.split("@media (prefers-color-scheme: dark){")
        for name in ("--fill-info-default", "--surface-page-neutral-primary", "--text-color-neutral-default",
                     "--fill-success-subtle", "--fill-danger-subtle", "--spacing-4", "--surface-xl"):
            self.assertIn(name + ":", light)
            self.assertIn(name + ":", dark)
        value = lambda css, name: re.search(re.escape(name) + r":([^;]*);", css).group(1)  # noqa: E731
        self.assertNotEqual(value(light, "--surface-page-neutral-primary"), value(dark, "--surface-page-neutral-primary"))
        self.assertNotIn("var(", WAVE_CSS)

    # BSC-WAVE-002
    def test_views_have_no_colour_literal_outside_wave_css(self) -> None:
        self.assertIn(WAVE_CSS, _panel_css())
        self.assertIn(WAVE_CSS, STYLE)
        for name, css in (("panel", _panel_css()), ("review", STYLE)):
            rest = css.replace(WAVE_CSS, "")
            self.assertIsNone(LITERAL_COLOUR.search(rest), name)

    # BSC-WAVE-002, BSC-WAVE-003
    def test_views_use_only_defined_wave_variables(self) -> None:
        defined = set(re.findall(r"(--[\w-]+):", WAVE_CSS))
        for name, css in (("panel", _panel_css()), ("review", STYLE)):
            used = set(re.findall(r"var\((--[\w-]+)\)", css.replace(WAVE_CSS, "")))
            self.assertEqual(set(), used - defined, name)
            self.assertNotRegex(css.replace(WAVE_CSS, ""), r"border-left\s*:", name)  # slop-01

    # BSC-WAVE-001
    def test_sync_check_passes_against_the_local_wave_checkout(self) -> None:
        located = _sync_module().locate()
        if located is None or not located.is_file():
            self.skipTest("WAVE is not available here")
        result = subprocess.run([sys.executable, str(SYNC), "--check"], capture_output=True, text=True,
                                env={**os.environ, "PYTHONDONTWRITEBYTECODE": "1"})
        self.assertEqual(0, result.returncode, result.stderr)


if __name__ == "__main__":
    unittest.main()
