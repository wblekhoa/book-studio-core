"""Required links between the product docs of the translation-pipeline flow.

A link that is deleted, points to another existing doc or has the wrong type
still parses, so the doc index stays silent and a reader is simply never sent to
the dependent rule. This list is written by hand on purpose: it is the
independent answer the docs are checked against. Change it only when the flow's
real dependencies change.
"""

from __future__ import annotations

import re
import unittest
from pathlib import Path


DOCS = Path(__file__).resolve().parents[1] / "docs/product"
PREFIX = "book-studio-core-"

REQUIRED = (
    ("ux-translation-pipeline", "dependsOn", "logic-translation-pipeline"),
    ("logic-translation-pipeline", "specifiedBy", "ux-translation-pipeline"),
    ("ux-declared-edits", "dependsOn", "ux-translation-pipeline"),
    ("logic-declared-edits", "dependsOn", "logic-translation-pipeline"),
    ("logic-draft-apply", "dependsOn", "logic-translation-pipeline"),
    ("logic-guided-pilot", "dependsOn", "logic-translation-pipeline"),
    ("logic-review-page", "dependsOn", "logic-translation-pipeline"),
)


def _declared_relations() -> set[tuple[str, str, str]]:
    found: set[tuple[str, str, str]] = set()
    for path in DOCS.rglob("*.md"):
        parts = re.split(r"^---$", path.read_text(encoding="utf-8"), maxsplit=2, flags=re.MULTILINE)
        if len(parts) < 3 or parts[0]:
            continue
        doc_id = re.search(r"^id:\s*(\S+)", parts[1], re.MULTILINE)
        block = re.search(r"^relations:[ \t]*\n((?:[ \t]+.*\n|\n)*)", parts[1], re.MULTILINE)
        if not doc_id or not block:
            continue
        kind = ""
        for raw in block.group(1).splitlines():
            line = re.sub(r"\s+#\s.*$", "", raw)
            key = re.match(r"\s+(\w+):(?:\s+(.*))?$", line)
            if key:
                kind, value = key.group(1), key.group(2) or ""
            else:
                value = re.sub(r"^\s*-\s+", "", line)
            for target in value.strip().strip("[]").split(","):
                found.add((doc_id.group(1), kind, target.strip().strip("\"'")))
    return found


class DocRelationTests(unittest.TestCase):
    def test_translation_pipeline_flow_keeps_every_required_relation(self) -> None:
        declared = _declared_relations()
        missing = [
            f"{source} {kind} {target}"
            for source, kind, target in REQUIRED
            if (PREFIX + source, kind, PREFIX + target) not in declared
        ]
        self.assertEqual([], missing, "restore the relation, or update REQUIRED if the dependency really changed")


if __name__ == "__main__":
    unittest.main()
