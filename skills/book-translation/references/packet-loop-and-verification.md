# Packet loop and verification

Use this reference for every AI packet exchange and the final local gate.

## Translate one bounded packet

Request the next allowed work:

```bash
bookstudio next PROJECT --json
```

The packet contains one `source_document`, at most the configured batch size,
the book profile, an optional private `production_brief`, bounded chapter
context, and an exact `response_schema`. Read all of those inputs before
producing a local JSON file with exactly these top-level keys:

```json
{
  "schema_version": 1,
  "packet_id": "copy exactly from the packet",
  "source_document": "copy exactly from the packet",
  "translations": [
    {
      "block_index": 0,
      "source_sha256": "copy exactly from the target block",
      "translation": "Natural target-language text"
    }
  ]
}
```

Translate only packet `blocks` whose `translate` value is true. Copy
`block_index` and `source_sha256` without conversion or normalization. Each row
may additionally contain only `translation_xhtml`, `explanation`,
`image_annotations`, `image_companions`, and `market_contexts`, and only when
the active policy and content justify them. Do not add prose around the JSON.

When a target block carries `inline_markup`, its flattened `text` lost source
emphasis, links, superscripts, subscripts, or code. Return a
`translation_xhtml` that keeps each listed element, with its listed `href`,
around the matching translated words, alongside the plain `translation`. Do
not add noterefs or anchors that are not listed; the builder restores them.

Every translation must contain visible target content. Whitespace,
non-breaking spaces, zero-width characters, or other default-ignorable Unicode
are not valid placeholders. If OCR debris, a print index, or another block
should not appear, resolve it through semantic source preparation or the
supported coverage/exclusion contract; never hide it with an invisible cache
value that can leave blank layout behind.

Apply it through the sole cache mutation path:

```bash
bookstudio apply PROJECT RESPONSE.json --json
```

Then request a fresh packet. Never reuse an old packet after applying work or
changing approved inputs. Do not open or patch `cache/translations.json` to
repair a response.

Packet IDs bind the source identity, neighboring context, policy, prompt
version, glossary, matching reference notes, the optional production brief,
and the optional image manifest through content-free hashes. If one changes
during the pilot, `next` re-emits
targets whose cached context is stale. Use the fresh packet with `pilot revise`
for rows that already exist and `apply` for targets that do not. A stale packet
or old response must be regenerated, never edited to mimic the new ID. If an
API caller reports `CONFIG_STALE`, reload the project config before requesting
or applying any packet.

At the pilot review boundary only, user-requested corrections to rows already
in cache use `bookstudio pilot revise PROJECT CORRECTED_RESPONSE.json --json`.
This is the sole overwrite path; it does not add untranslated rows and is
unavailable after pilot acceptance.

## Interpret boundaries correctly

- Exit code 2 from `start` means decisions remain.
- Exit code 2 with `PILOT_APPROVAL_REQUIRED` means the user has not approved the
  proposal.
- Exit code 2 with `PILOT_REVIEW_REQUIRED` means the pilot is complete and must
  be reviewed and explicitly accepted.
- Exit code 3 with `NO_WORK_REMAINS` means no eligible untranslated block
  remains in the currently authorized full scope.
- Stale packet/source/policy errors, cache collisions, unknown fields, unsafe
  XHTML, out-of-scope targets, or image failures are evidence to correct the
  response or state; they are never reasons to bypass a gate.

If an `apply` fails, preserve the error receipt, diagnose the named invariant,
request a fresh packet when instructed, and regenerate only the rejected local
response. After the same failure twice, reassess rather than patching around the
validator.

## Apply prepared drafts

When chapters were drafted ahead, do not hand-loop `next`/`apply`. Write one
private drafts file and run:

```bash
bookstudio apply-drafts PROJECT DRAFTS.json --json
```

```json
{
  "schema_version": 1,
  "source_sha256": "<source.sha256 from source-blocks/full-block-map.json>",
  "drafts": [
    {"source_document": "OEBPS/text/chapter.xhtml", "block_index": 4,
     "source_sha256": "<that block's text_sha256>", "translation": "…",
     "translation_xhtml": "optional safe inline markup"}
  ]
}
```

Every row is checked before anything is written (`DRAFTS_SOURCE_MISMATCH`,
`DRAFT_TARGET_UNKNOWN`, `DRAFT_SOURCE_STALE`, `DRAFTS_SCHEMA_INVALID`). The
command then applies packet by packet with the same context binding and safety
gates. It returns `pilot_review_required` when the sample is complete, `complete`
when the full scope is done, or `draft_missing` (exit 2) with the missing blocks.
Drafting ahead never replaces the sample review: draft and review the pilot
first, and apply the rest only after explicit acceptance. Context-only rows are
never drafted.

## Complete the whole book

After the pilot is explicitly accepted, repeat `next` and `apply` (or run
`apply-drafts`) until full scope returns `NO_WORK_REMAINS`. Then run each gate
separately:

```bash
bookstudio status PROJECT --json
bookstudio finish PROJECT --json
bookstudio verify PROJECT --json
```

`status` must report complete, valid coverage. `finish` builds twice with any
declared `edits.json` operations, requires byte-identical output, independently
validates the candidate, and only then promotes `PROJECT/output/final.epub`. `verify` must independently pass against
that final artifact. One aggregate success never hides a failed command.

`finish` already runs the final-EPUB audit and reports it as `audit` in its
payload (advisory: it never blocks the book). Re-run it any time with the CLI
`bookstudio audit-final PROJECT --json` or the MCP tool `audit_final`; the
receipt is written to `PROJECT/reports/final-audit.json`.

Exit code 1 means a hard final-artifact failure, including invisible
translations or collapsed deep-navigation labels. Exit code 2 means unchanged
captions, alt text, titles, table text, metadata, navigation labels, or
substantive text in the bounded opening/front-matter scope needs human
classification. Resolve or explicitly document each review finding;
proper names and quoted product labels may be intentional, but an unreviewed
finding is not a pass. Read [final book quality](final-book-quality.md) for the
complete editorial, structural, image, and rendered receipt.

Create the candidate-bound `reports/editorial-review.json` described in [the
private brief and review-receipt
contract](production-brief-and-visual-receipt.md). Its semantic and target-only
checks are judgment evidence, not deterministic scores. A missing, stale,
failed, or required-unknown editorial receipt blocks a claim of language
quality even when the CLI gates pass.

Validate that evidence with the dependency-free companion script, resolving it
relative to `SKILL.md`:

```bash
python3 EDITORIAL_AUDIT_SCRIPT \
  --candidate PROJECT/output/final.epub \
  --production-brief PROJECT/production-brief.md \
  --receipt PROJECT/reports/editorial-review.json --json
```

The script verifies exact schema, candidate and production-brief SHA-256,
required review coverage, timestamp, independent criterion statuses, and
aggregate consistency. Exit code 1 blocks completion. It cannot decide whether
an editorial judgment is truthful, so retain the sampled notes and label the
actual reviewer kind accurately.

Where local rendering tools are available, inspect representative text-heavy,
image-heavy, and boundary pages in the final EPUB. Keep that receipt separate:
the core proves structural integrity and reproducibility, not typography,
translation quality, accessibility, or legal permission.

Run `bookstudio review PROJECT --json` and point the user to the private
`PROJECT/reports/review.html`. Do not share that page, because it contains book
text.

Report to the user:

- the final local EPUB path and whether its SHA-256 matches `reports/release.json`;
- the number of declared edits;
- target language and output mode actually used;
- pilot acceptance and full coverage status;
- `finish` reproducibility and `verify` integrity evidence;
- final-EPUB audit status and the disposition of every review finding;
- whether visual review occurred and what was sampled;
- any unresolved rights, terminology, image, or reader-app risks.

Do not upload, publish, tag, or release the output without a separate explicit
request and the relevant rights check.
