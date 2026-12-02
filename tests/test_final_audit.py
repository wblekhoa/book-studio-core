from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path

from tests.fixtures import _member, build_synthetic_epub


class FinalEpubAuditTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temp_dir = tempfile.TemporaryDirectory()
        self.root = Path(self.temp_dir.name)
        self.source = self.root / "source.epub"
        self.output = self.root / "output.epub"
        self.src = Path(__file__).resolve().parents[1] / "src"

    # BSC-TERM-001
    def test_glossary_audit_uses_cache_and_emits_only_terms_counts_and_ids(self) -> None:
        from bookstudio.cli import _dispatch, build_parser
        from bookstudio.config import load_config
        from bookstudio.epub.final_audit import audit_project
        from bookstudio.translation.packets import next_packet, apply_response

        build_synthetic_epub(self.source, include_image=False)
        repeated = self.root / 'repeated.epub'
        self._rewrite(self.source, repeated, {
            'OEBPS/text/chapter.xhtml': [(b'</section>', b'<p>A primary action guides choice.</p>' * 7 + b'</section>')]
        })
        self.source = repeated
        project = self.root / 'project'
        parser = build_parser()
        _dispatch(parser.parse_args(['init', str(project), '--source', str(self.source), '--target', 'fr']))
        _dispatch(parser.parse_args(['prepare', str(project)]))
        config = load_config(project / 'bookstudio.toml')
        config.paths.glossary.write_text(
            '| Readers | lecteurs / lectrices; public | |\n'
            '| primary action | primary actions / action principale | |\n'
            '| Clarity | clarté | keep acronym |\n'
            '| label | | |\n', encoding='utf-8')
        while (packet := next_packet(config)) is not None:
            response = {'schema_version': 1, 'packet_id': packet['packet_id'],
                        'source_document': packet['source_document'],
                        'translations': [{'block_index': b['block_index'], 'source_sha256': b['source_sha256'],
                                          'translation': 'Public primary action. Clarity reste.'}
                                         for b in packet['blocks']]}
            response_path = self.root / 'response.json'
            response_path.write_text(json.dumps(response), encoding='utf-8')
            apply_response(config, response_path)
        finished = _dispatch(parser.parse_args(['finish', str(project)]))
        receipt = audit_project(config)
        findings = [r for r in receipt['review_findings'] if r['code'] == 'glossary_inconsistent']
        self.assertEqual(1, len(findings))
        self.assertEqual('primary action', findings[0]['term'])
        self.assertEqual(8, findings[0]['count'])
        self.assertEqual(5, len(findings[0]['block_ids']))
        self.assertEqual({'code', 'term', 'count', 'block_ids'}, set(findings[0]))
        self.assertEqual('review_required', receipt['status'])
        self.assertGreater(finished['audit']['review_findings'], 0)
        raw = (config.paths.reports / 'final-audit.json').read_text()
        self.assertNotIn('Readers should not', raw)
        self.assertNotIn('Public primary action. Clarity reste.', raw)
        config.paths.glossary.unlink()
        self.assertFalse(any(r['code'] == 'glossary_inconsistent'
                             for r in audit_project(config)['review_findings']))

    def tearDown(self) -> None:
        self.temp_dir.cleanup()

    def _rewrite(self, source: Path, output: Path, replacements: dict[str, list[tuple[bytes, bytes]]]) -> None:
        with zipfile.ZipFile(source) as archive:
            entries = [(info.filename, archive.read(info)) for info in archive.infolist()]
        with zipfile.ZipFile(output, "w") as archive:
            for name, data in entries:
                for old, new in replacements.get(name, []):
                    data = data.replace(old, new)
                archive.writestr(_member(name, data, stored=name == "mimetype")[0], data)

    def _run(self) -> subprocess.CompletedProcess[str]:
        # Same receipt and exit codes as `bookstudio audit-final`, on two bare EPUBs.
        code = (
            "import json, sys\n"
            "from pathlib import Path\n"
            "from bookstudio.epub.final_audit import AuditError, audit, error_receipt, exit_code\n"
            "try:\n"
            "    receipt = audit(Path(sys.argv[1]), Path(sys.argv[2]))\n"
            "except AuditError as exc:\n"
            "    receipt = error_receipt(str(exc))\n"
            "print(json.dumps(receipt, ensure_ascii=False, indent=2, sort_keys=True))\n"
            "sys.exit(exit_code(receipt))\n"
        )
        return subprocess.run(
            [sys.executable, "-c", code, str(self.source), str(self.output)],
            check=False,
            capture_output=True,
            text=True,
            env={**os.environ, "PYTHONPATH": str(self.src), "PYTHONDONTWRITEBYTECODE": "1"},
        )

    # BSC-AUDIT-001
    def test_flags_invisible_translation_collapsed_deep_nav_and_unchanged_image_text(self) -> None:
        build_synthetic_epub(self.source, include_navigation=True)
        intermediate = self.root / "source-with-deep-nav.epub"
        self._rewrite(
            self.source,
            intermediate,
            {
                "OEBPS/text/chapter.xhtml": [
                    (
                        b"</section>",
                        b'<h2 id="section-two">Second section</h2>'
                        b'<svg xmlns="http://www.w3.org/2000/svg"><text>Source diagram label</text></svg>'
                        b"</section>",
                    )
                ],
                "OEBPS/text/nav.xhtml": [
                    (
                        b"</ol>",
                        b'<li><a href="chapter.xhtml#section-two">Second Section</a></li></ol>',
                    )
                ],
            },
        )
        self.source = intermediate
        self._rewrite(
            self.source,
            self.output,
            {
                "OEBPS/text/chapter.xhtml": [
                    (
                        b"<p>Readers should not have to <em>decode</em> a primary action. <a href=\"#note-1\">One note</a> explains why.</p>",
                        (
                            '<p class="bs-translation">\u200b</p>'
                            '<p class="bs-translation">\u034f</p>'
                        ).encode("utf-8"),
                    )
                ],
                "OEBPS/text/nav.xhtml": [
                    (b">Chapter One</a>", b">Chuong</a>"),
                    (b">Second Section</a>", b">Chuong</a>"),
                ],
            },
        )

        result = self._run()

        self.assertEqual(1, result.returncode, result.stdout + result.stderr)
        receipt = json.loads(result.stdout)
        hard_by_code = {row["code"]: row["count"] for row in receipt["hard_failures"]}
        hard_codes = set(hard_by_code)
        review_codes = {row["code"] for row in receipt["review_findings"]}
        self.assertIn("invisible_translation", hard_codes)
        self.assertEqual(2, hard_by_code["invisible_translation"])
        self.assertIn("navigation_label_collapse", hard_codes)
        self.assertIn("unchanged_figcaption", review_codes)
        self.assertIn("unchanged_alt", review_codes)
        self.assertIn("unchanged_text", review_codes)
        self.assertIn("unchanged_opening_text", review_codes)
        self.assertNotIn("A tiny original image", result.stdout)

    # BSC-AUDIT-001
    def test_passes_when_reviewable_strings_and_navigation_are_localized(self) -> None:
        build_synthetic_epub(self.source, include_navigation=True)
        source_with_external_link = self.root / "source-with-external-link.epub"
        self._rewrite(
            self.source,
            source_with_external_link,
            {
                "OEBPS/text/nav.xhtml": [
                    (
                        b"</ol>",
                        b'<li><a href="https://example.com">External resource</a></li></ol>',
                    )
                ]
            },
        )
        self.source = source_with_external_link
        self._rewrite(
            self.source,
            self.output,
            {
                "OEBPS/content.opf": [
                    (b"Book Studio Synthetic", b"Sach mau Book Studio")
                ],
                "OEBPS/text/title.xhtml": [
                    (b"Synthetic Book", b"Sach mau"),
                    (
                        b"A safe sample for Book Studio.",
                        b"Mot mau an toan cho Book Studio.",
                    ),
                ],
                "OEBPS/text/chapter.xhtml": [
                    (b"Chapter One", b"Chuong Mot"),
                    (b"A synthetic one-pixel example", b"Vi du mot diem anh"),
                    (b"A tiny original image.", b"Mot hinh minh hoa nho."),
                ],
                "OEBPS/text/legal.xhtml": [
                    (b"<title>Legal</title>", b"<title>Phap ly</title>")
                ],
                "OEBPS/text/nav.xhtml": [
                    (b"Contents", b"Muc luc"),
                    (b"Synthetic Book", b"Sach mau"),
                    (b"Chapter One", b"Chuong Mot"),
                ],
                "OEBPS/toc.ncx": [
                    (b"Book Studio Synthetic", b"Sach mau Book Studio"),
                    (b"Synthetic Book", b"Sach mau"),
                    (b"Chapter One", b"Chuong Mot"),
                ],
            },
        )

        result = self._run()

        self.assertEqual(0, result.returncode, result.stdout + result.stderr)
        receipt = json.loads(result.stdout)
        self.assertEqual("pass", receipt["status"])
        self.assertEqual([], receipt["hard_failures"])
        self.assertEqual([], receipt["review_findings"])

    # BSC-AUDIT-001
    def test_unchanged_opening_paragraph_requires_review_without_leaking_text(self) -> None:
        build_synthetic_epub(self.source, include_image=False)
        self._rewrite(
            self.source,
            self.output,
            {
                "OEBPS/content.opf": [
                    (b"Book Studio Synthetic", b"Sach mau Book Studio")
                ],
                "OEBPS/text/title.xhtml": [
                    (b"Synthetic Book", b"Sach mau")
                ],
                "OEBPS/text/chapter.xhtml": [
                    (b"Chapter One", b"Chuong Mot")
                ],
                "OEBPS/text/legal.xhtml": [
                    (b"<title>Legal</title>", b"<title>Phap ly</title>")
                ],
            },
        )

        result = self._run()

        self.assertEqual(2, result.returncode, result.stdout + result.stderr)
        receipt = json.loads(result.stdout)
        self.assertEqual("review_required", receipt["status"])
        review_by_code = {
            row["code"]: row["count"] for row in receipt["review_findings"]
        }
        self.assertEqual(1, review_by_code["unchanged_opening_text"])
        self.assertEqual(1, receipt["opening_documents_compared"])
        self.assertNotIn("A safe sample for Book Studio", result.stdout)

    # BSC-AUDIT-001
    def test_bodymatter_does_not_end_front_matter_before_preface(self) -> None:
        build_synthetic_epub(self.source, include_image=False)
        with zipfile.ZipFile(self.source) as archive:
            entries = [(info.filename, archive.read(info)) for info in archive.infolist()]
        preface = b'''<?xml version="1.0" encoding="UTF-8"?>
<html xmlns="http://www.w3.org/1999/xhtml" xmlns:epub="http://www.idpf.org/2007/ops">
<head><title>Preface</title></head><body epub:type="bodymatter">
<section><h1>Preface</h1><p>This opening explains how the reader should approach the book.</p></section>
</body></html>
'''
        with zipfile.ZipFile(self.source, "w") as archive:
            for name, data in entries:
                if name == "OEBPS/content.opf":
                    data = data.replace(
                        b'<item id="chapter" href="text/chapter.xhtml" media-type="application/xhtml+xml"/>',
                        b'<item id="preface" href="text/preface.xhtml" media-type="application/xhtml+xml"/>\n'
                        b'    <item id="chapter" href="text/chapter.xhtml" media-type="application/xhtml+xml"/>',
                    ).replace(
                        b'<itemref idref="chapter"/>',
                        b'<itemref idref="preface"/>\n    <itemref idref="chapter"/>',
                    )
                archive.writestr(_member(name, data, stored=name == "mimetype")[0], data)
            archive.writestr(_member("OEBPS/text/preface.xhtml", preface)[0], preface)
        self._rewrite(
            self.source,
            self.output,
            {
                "OEBPS/content.opf": [
                    (b"Book Studio Synthetic", b"Sach mau Book Studio")
                ],
                "OEBPS/text/title.xhtml": [
                    (b"Synthetic Book", b"Sach mau"),
                    (b"A safe sample for Book Studio.", b"Mot mau an toan cho Book Studio."),
                ],
                "OEBPS/text/chapter.xhtml": [
                    (b"Chapter One", b"Chuong Mot")
                ],
                "OEBPS/text/legal.xhtml": [
                    (b"<title>Legal</title>", b"<title>Phap ly</title>")
                ],
                "OEBPS/text/preface.xhtml": [
                    (b"<title>Preface</title>", b"<title>Loi noi dau</title>"),
                    (b"<h1>Preface</h1>", b"<h1>Loi noi dau</h1>"),
                ],
            },
        )

        result = self._run()

        self.assertEqual(2, result.returncode, result.stdout + result.stderr)
        receipt = json.loads(result.stdout)
        review_by_code = {
            row["code"]: row["count"] for row in receipt["review_findings"]
        }
        self.assertEqual(1, review_by_code["unchanged_opening_text"])
        self.assertEqual(2, receipt["opening_documents_compared"])
        self.assertNotIn("This opening explains", result.stdout)


if __name__ == "__main__":
    unittest.main()
