"""Shared Unicode term matching and glossary rows."""

from __future__ import annotations

import re
from functools import lru_cache
from pathlib import Path

from ..config import ProjectConfig


def _forms(word: str) -> set[str]:
    forms = {word, word + 's', word + 'es', word + 'ed', word + 'ing'}
    if re.search(r'[bcdfghjklmnpqrstvwxyz][aeiou][bcdfghjklmnpqrstvz]$', word):
        forms.update({word + word[-1] + 'ed', word + word[-1] + 'ing'})
    if word.endswith('y'):
        forms.update({word[:-1] + 'ies', word[:-1] + 'ied'})
    if word.endswith('e'):
        forms.update({word + 'd', word[:-1] + 'ing'})
    return forms


@lru_cache(maxsize=2048)
def _pattern(term: str) -> re.Pattern[str]:
    words = term.casefold().split()
    last = words[-1]
    roots = {last}
    if last.endswith(('ies', 'ied')) and len(last) > 3:
        roots.add(last[:-3] + 'y')
    for suffix in ('s', 'es', 'ed', 'ing'):
        if last.endswith(suffix) and len(last) > len(suffix) + 1:
            roots.add(last[:-len(suffix)])
    if last.endswith(('ed', 'ing')):
        stem = last[:-2] if last.endswith('ed') else last[:-3]
        roots.add(stem + 'e')
        if len(stem) > 2 and stem[-1] == stem[-2]:
            roots.add(stem[:-1])
    forms = set().union(*(_forms(root) for root in roots))
    prefix = ''.join(re.escape(word) + r'\s+' for word in words[:-1])
    return re.compile(r'(?<!\w)' + prefix + '(?:' + '|'.join(
        re.escape(form) for form in sorted(forms, key=lambda value: (-len(value), value))
    ) + r')(?!\w)')


def term_matches(term: str, text: str) -> bool:
    """BSC-TERM-MATCH-001: only the final word receives simple English inflections."""
    return bool(term.strip()) and _pattern(term).search(text.casefold()) is not None


def glossary_rows(path: Path) -> list[dict[str, str]]:
    if not path.is_file():
        return []
    rows = []
    for line in path.read_text(encoding='utf-8').splitlines():
        if not line.strip().startswith('|'):
            continue
        columns = [column.strip() for column in line.strip().strip('|').split('|')]
        if len(columns) < 2 or columns[0].casefold() == 'source term' or set(columns[0]) <= {'-', ':'}:
            continue
        rows.append({'source_term': columns[0], 'preferred_rendering': columns[1],
                     'usage_note': columns[2] if len(columns) > 2 else ''})
    return rows


STOPWORDS = frozenset('a an the and or but of to in on at by for from with as is are was were be been being '
                      'it its this that these those i you he she we they my your his her our their '
                      'not no so if then than when while can could would should will may must do does did'.split())
WORD = re.compile(r"[^\W_]+(?:['’][^\W_]+)*", re.UNICODE)


def term_candidates(config: ProjectConfig, limit: int = 40) -> dict:
    """BSC-TERM-002: deterministic suggestions, never glossary decisions."""
    from collections import Counter, defaultdict
    from ..config import atomic_write_json
    from ..errors import BookStudioError
    from .coverage import target_index

    if type(limit) is not int or limit < 1:
        raise BookStudioError(code='TERM_LIMIT_INVALID', message='Term limit must be a positive integer.',
                              next_action='Pass --limit N with N at least 1.')
    _, _, block_map = target_index(config)
    glossary = glossary_rows(config.paths.glossary)
    counts = Counter()
    blocks = defaultdict(set)
    first_paths = {}
    for file in block_map['files']:
        path = file['source_path']
        for block in file['blocks']:
            if not block.get('canonical') or block.get('watermark'):
                continue
            # Do not form phrases across punctuation or sentence boundaries.
            for segment in re.split(r'[^\w\s\u2019\u0027]|[\r\n]', block['text']):
                words = WORD.findall(segment)
                spans = {(start, start + size) for start in range(len(words))
                         for size in range(1, 4) if start + size <= len(words)}
                start = 0
                while start < len(words):
                    end = start
                    while end < len(words) and words[end][0].isupper():
                        end += 1
                    if end - start >= 2:
                        spans.add((start, end))
                    start = max(start + 1, end)
                for start, end in sorted(spans):
                    phrase = [word.casefold() for word in words[start:end]]
                    if phrase[0] in STOPWORDS or phrase[-1] in STOPWORDS or not any(
                        char.isalpha() for word in phrase for char in word
                    ):
                        continue
                    term = ' '.join(phrase)
                    counts[term] += 1
                    blocks[term].add((path, block['block_index']))
                    first_paths.setdefault(term, path)
    ranked = sorted((term for term in counts if counts[term] >= 3 and len(blocks[term]) >= 2),
                    key=lambda term: (-counts[term] * len(term.split()), -counts[term], term))
    candidates = []
    for term in ranked:
        if any(term_matches(row['source_term'], term) for row in glossary):
            continue
        candidates.append({'term': term, 'count': counts[term], 'blocks': len(blocks[term]),
                           'first_source_path': first_paths[term]})
        if len(candidates) == limit:
            break
    receipt = {'schema_version': 1, 'status': 'pass', 'candidates': candidates}
    atomic_write_json(config.paths.reports / 'term-candidates.json', receipt)
    return receipt
