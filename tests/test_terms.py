from __future__ import annotations

import unittest

from bookstudio.translation.terms import term_matches


class TermMatcherTests(unittest.TestCase):
    # BSC-TERM-MATCH-001
    def test_unicode_boundaries_and_last_word_inflections(self) -> None:
        for term, text in [
            ('UX', 'ux matters'), ('café', 'CAFÉ!'),
            ('design system', 'Design systems'), ('box', 'boxes'),
            ('policy', 'policies'), ('policies', 'policy'),
            ('test', 'tested testing'), ('run', 'running'), ('running', 'run'),
            ('study', 'studied'), ('studied', 'study'), ('try', 'tried'),
            ('design', 'designed'), ('configure', 'configuring'), ('design system', 'design systeming'),
        ]:
            with self.subTest(term=term, text=text):
                self.assertTrue(term_matches(term, text))
        for term, text in [('UX', 'UXR'), ('cat', 'catalog'), ('café', 'caféteria'),
                           ('design system', 'designs system'), ('', 'anything')]:
            with self.subTest(term=term, text=text):
                self.assertFalse(term_matches(term, text))

class TermCandidateTests(unittest.TestCase):
    # BSC-TERM-002
    def test_cli_candidates_are_deterministic_ranked_and_glossary_excluded(self) -> None:
        import json
        import tempfile
        import zipfile
        from pathlib import Path
        from bookstudio.cli import _dispatch, build_parser
        from tests.fixtures import build_synthetic_epub

        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            source = root / 'source.epub'
            build_synthetic_epub(source, include_image=False)
            with zipfile.ZipFile(source) as archive:
                entries = [(info, archive.read(info)) for info in archive.infolist()]
            with zipfile.ZipFile(source, 'w') as archive:
                for info, data in entries:
                    if info.filename.endswith('chapter.xhtml'):
                        data = data.replace(b'</section>', b'<p>Signal Grid tracks signal grid.</p>'
                                            b'<p>Signal Grid guides signal grid.</p>'
                                            b'<p>The and 123 the and 123 the and 123.</p></section>')
                    archive.writestr(info, data)
            parser = build_parser()
            project = root / 'project'
            def run(*args):
                return _dispatch(parser.parse_args(list(args)))
            run('init', str(project), '--source', str(source), '--target', 'fr')
            run('prepare', str(project))
            first = run('terms', str(project), '--json')
            candidates = first['candidates']
            self.assertEqual({'term': 'signal grid', 'count': 4, 'blocks': 2,
                              'first_source_path': 'OEBPS/text/chapter.xhtml'}, candidates[0])
            self.assertFalse(any(row['term'] in {'the', 'and', '123'} for row in candidates))
            report = project / 'reports/term-candidates.json'
            before = report.read_bytes()
            self.assertEqual(first, run('terms', str(project), '--json'))
            self.assertEqual(before, report.read_bytes())
            self.assertEqual(1, len(run('terms', str(project), '--limit', '1')['candidates']))
            (project / 'glossary.md').write_text('| Signal grids | grille | |\n', encoding='utf-8')
            self.assertNotIn('signal grid', [row['term'] for row in run('terms', str(project))['candidates']])
            self.assertNotIn('tracks signal grid', json.dumps(first))
