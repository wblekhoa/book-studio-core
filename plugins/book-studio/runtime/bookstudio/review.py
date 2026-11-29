"""Read-only, self-contained HTML review page for one private project."""

from __future__ import annotations

import hashlib
import json
import shlex
from html import escape
from pathlib import Path
from typing import Any, Mapping

from .config import ProjectConfig, atomic_write_text
from .errors import BookStudioError
from .icons import STAGE_VIEW, icon
from .pilot import pilot_receipt
from .translation.cache import load_cache
from .translation.coverage import coverage_receipt
from .wave_tokens import WAVE_CSS


REVIEW_RELATIVE_PATH = "reports/review.html"
SAMPLE_BLOCK_LIMIT = 60
STAGES = tuple((key, STAGE_VIEW[key][1]) for key in
               ("intake", "pilot_proposed", "pilot_active", "pilot_review_required", "full_active", "finished"))
STAGE_HINTS = {
    "legacy": "Expert project without a sample gate. Continue translation, then finish.",
    "pilot_proposed": "Check that the proposed sample chapter is representative, then approve it.",
    "pilot_active": "The AI is translating the sample. Apply each packet response.",
    "pilot_review_required": "Read the sample below. Accept it to unlock the full book, or revise it first.",
    "full_active": "Translate the remaining blocks, then run the final gate.",
    "finished": "The final EPUB passed coverage, integrity and reproducibility gates.",
}


def _read_optional_json(path: Path) -> Any:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None


def _canonical_blocks(file: Mapping[str, Any]) -> list[dict[str, Any]]:
    return [
        block
        for block in file.get("blocks", [])
        if isinstance(block, dict)
        and block.get("canonical") is True
        and block.get("watermark") is not True
        and isinstance(block.get("block_index"), int)
    ]


def _cache_rows(cache: Mapping[str, Any]) -> dict[tuple[str, int], dict[str, Any]]:
    rows: dict[tuple[str, int], dict[str, Any]] = {}
    for path, entries in cache.get("files", {}).items():
        for row in entries if isinstance(entries, list) else []:
            if isinstance(row, dict) and isinstance(row.get("block_index"), int):
                rows[(path, row["block_index"])] = row
    return rows


def _stage(status: str, coverage: Mapping[str, Any] | None, release: Any) -> str:
    complete = bool(coverage and coverage.get("remaining") == 0)
    if complete and isinstance(release, dict) and release.get("status") == "pass":
        return "finished"
    return status


def _next_command(stage: str, project: str, coverage: Mapping[str, Any] | None) -> str:
    remaining = coverage.get("remaining") if coverage else None
    if stage == "pilot_proposed":
        return f"bookstudio pilot approve {project}"
    if stage == "pilot_review_required":
        return f"bookstudio pilot accept {project} --confirm"
    if stage == "finished":
        return f"bookstudio verify {project}"
    if stage in {"legacy", "full_active"} and remaining == 0:
        return f"bookstudio finish {project}"
    return f"bookstudio next {project}"


def _sample(
    pilot: Mapping[str, Any],
    block_map: Any,
    rows: Mapping[tuple[str, int], Mapping[str, Any]],
) -> tuple[str | None, list[dict[str, Any]]]:
    files = block_map.get("files", []) if isinstance(block_map, dict) else []
    by_path = {file.get("source_path"): file for file in files if isinstance(file, dict)}
    document = pilot.get("source_document")
    wanted: set[int] | None = None
    if document in by_path:
        wanted = {target["block_index"] for target in pilot.get("targets", [])}
    else:
        translated = [path for path in by_path if any(key[0] == path for key in rows)]
        candidates = translated or [path for path, file in by_path.items() if _canonical_blocks(file)]
        document = candidates[0] if candidates else None
    if document is None:
        return None, []
    pairs = []
    for block in _canonical_blocks(by_path[document]):
        if wanted is not None and block["block_index"] not in wanted:
            continue
        row = rows.get((document, block["block_index"]))
        if row is None:
            state = "missing"
        elif row.get("source_sha256") != block.get("text_sha256"):
            state = "stale"
        else:
            state = "done"
        pairs.append(
            {
                "index": block["block_index"],
                "role": block.get("role") or block.get("tag") or "",
                "source": block.get("text", ""),
                "translation": (row or {}).get("translation", ""),
                "state": state,
            }
        )
    return document, pairs[:SAMPLE_BLOCK_LIMIT]


def _documents(
    block_map: Any,
    contract: Any,
    rows: Mapping[tuple[str, int], Mapping[str, Any]],
    titles: Mapping[str, str],
) -> list[dict[str, Any]]:
    excluded = set(contract.get("excluded_files", [])) if isinstance(contract, dict) else set()
    result = []
    for file in block_map.get("files", []) if isinstance(block_map, dict) else []:
        path = file.get("source_path", "")
        blocks = _canonical_blocks(file)
        done = sum(
            1
            for block in blocks
            if rows.get((path, block["block_index"]), {}).get("source_sha256") == block.get("text_sha256")
        )
        result.append(
            {
                "path": path,
                "title": titles.get(path, ""),
                "blocks": len(blocks),
                "translated": done,
                "excluded": path in excluded,
            }
        )
    return result


def _percent(part: int, whole: int) -> int:
    return round(100 * part / whole) if whole else 0


STYLE = WAVE_CSS + """
*{box-sizing:border-box}body{margin:0;background:var(--surface-page-neutral-subtle);color:var(--text-color-neutral-default);
font:var(--font-weight-scale-regular) var(--text-scale-md)/var(--leading-scale-24) var(--font-family-body)}
main{max-width:1080px;margin:0 auto;padding:var(--spacing-8) var(--spacing-4) var(--spacing-10)}
h1{font-size:var(--text-scale-2xl);line-height:var(--leading-scale-32);font-weight:var(--font-weight-scale-semibold);margin:0 0 var(--spacing-1)}
h2{font-size:var(--text-scale-lg);line-height:var(--leading-scale-28);font-weight:var(--font-weight-scale-semibold);margin:0 0 var(--spacing-3)}
.muted{color:var(--text-color-neutral-secondary)}
section{background:var(--surface-neutral-default);border:var(--border-width-default) solid var(--border-color-neutral-subtle);border-radius:var(--surface-xl);padding:var(--spacing-6);margin-top:var(--spacing-4)}
.steps{display:flex;flex-wrap:wrap;gap:var(--spacing-2);list-style:none;padding:0;margin:0 0 var(--spacing-4)}
.steps li{display:flex;align-items:center;gap:var(--spacing-1-5);padding:var(--spacing-1) var(--spacing-3);border-radius:var(--radius-max);border:var(--border-width-default) solid var(--border-color-neutral-soft);font-size:var(--text-scale-base);color:var(--text-color-neutral-secondary)}
.steps li.done{background:var(--fill-success-subtle);color:var(--text-color-success-default);border-color:transparent}
.steps li.current{background:var(--fill-info-default);color:var(--text-color-on-color);border-color:transparent;font-weight:var(--font-weight-scale-semibold)}
pre{background:var(--surface-neutral-secondary);padding:var(--spacing-3) var(--spacing-4);border-radius:var(--control-sm);overflow-x:auto;margin:var(--spacing-2) 0 0;
font:var(--text-scale-base)/var(--leading-scale-20) var(--font-family-mono);user-select:all}
.bar{height:var(--spacing-2);background:var(--fill-neutral-dim);border-radius:var(--radius-max);overflow:hidden;margin:var(--spacing-3) 0 var(--spacing-2)}
.bar span{display:block;height:100%;background:var(--fill-info-default);border-radius:var(--radius-max)}
table{width:100%;border-collapse:collapse;font-size:var(--text-scale-base)}th,td{text-align:left;padding:var(--spacing-2);
vertical-align:top}th{color:var(--text-color-neutral-secondary);font-weight:var(--font-weight-scale-medium)}
th.num,td.num{text-align:right;font-variant-numeric:tabular-nums;white-space:nowrap;color:var(--text-color-neutral-secondary)}
dl{display:grid;grid-template-columns:max-content minmax(0,1fr);gap:var(--spacing-2) var(--spacing-4);margin:0}dt{color:var(--text-color-neutral-secondary)}dd{margin:0;min-width:0;overflow-wrap:anywhere}
.pair{display:grid;grid-template-columns:1fr 1fr;gap:var(--spacing-6);padding:var(--spacing-3) 0}.pair p{margin:var(--spacing-1) 0 0;white-space:pre-wrap;overflow-wrap:anywhere}.pair .tag{float:left;margin:var(--spacing-1) var(--spacing-2) 0 0}
.tag{font-size:var(--text-scale-sm);color:var(--text-color-neutral-secondary)}.badge{font-size:var(--text-scale-sm);padding:var(--spacing-0-5) var(--spacing-2);border-radius:var(--radius-max);margin-left:var(--spacing-1-5)}
.badge.missing{background:var(--fill-neutral-dim);color:var(--text-color-neutral-secondary)}.badge.stale{background:var(--fill-danger-subtle);color:var(--text-color-danger-default)}
.badge.ok{background:var(--fill-success-subtle);color:var(--text-color-success-default)}.empty{color:var(--text-color-neutral-dim);font-style:italic}
.icon{flex:none;vertical-align:-3px}h2,.brand,.ask,.stale,summary{display:flex;align-items:center;gap:var(--spacing-2)}.badge{display:inline-flex;align-items:center;gap:var(--spacing-1-5)}
.brand{margin:0 0 var(--spacing-1);color:var(--text-color-neutral-secondary);font-size:var(--text-scale-sm);font-weight:var(--font-weight-scale-medium);letter-spacing:.08em}h2 .icon{color:var(--icon-color-neutral-secondary)}
.ask{margin:var(--spacing-4) 0 0;padding:var(--spacing-3) var(--spacing-4);border-radius:var(--control-md);background:var(--fill-info-subtle)}.ask .icon{color:var(--text-color-info-default)}.ask.stale{background:var(--fill-danger-subtle)}.ask.stale .icon{color:var(--text-color-danger-default)}
.count{margin:0;font-variant-numeric:tabular-nums}.stale{color:var(--text-color-danger-default);margin:var(--spacing-2) 0 0}td.state{width:28px;color:var(--icon-color-neutral-secondary)}td.state.ok{color:var(--text-color-success-default)}
.langs{display:grid;grid-template-columns:1fr 1fr;gap:var(--spacing-6);color:var(--text-color-neutral-secondary);font-size:var(--text-scale-sm);letter-spacing:.06em;text-transform:uppercase;padding-bottom:var(--spacing-1);border-bottom:var(--border-width-default) solid var(--border-color-neutral-subtle)}
p.badge{display:inline-flex;margin:0 0 var(--spacing-3);padding:var(--spacing-1) var(--spacing-3) var(--spacing-1) var(--spacing-2);font-size:var(--text-scale-base)}.badge{margin-left:0;padding:var(--spacing-0-5) var(--spacing-1)}
details.terminal,details.choices{margin:var(--spacing-4) 0 var(--spacing-2);padding:var(--spacing-3) var(--spacing-4);border-radius:var(--surface-xl);background:var(--surface-neutral-default);border:var(--border-width-default) solid var(--border-color-neutral-subtle)}
details summary{cursor:pointer;color:var(--text-color-neutral-secondary)}details summary:focus-visible{outline:var(--focus-ring-width-md) solid var(--focus-ring-color);outline-offset:var(--focus-ring-offset)}details.choices dl{margin-top:var(--spacing-3)}
dl.final{grid-template-columns:auto minmax(0,1fr)!important;align-items:center;column-gap:var(--spacing-4);padding:var(--spacing-4);border-radius:var(--control-sm);background:var(--surface-neutral-subtle)}dl.final dd{margin:0}dl.final dt{display:flex;align-items:center;gap:var(--spacing-2)}
@media (max-width:640px){main{padding:var(--spacing-5) var(--spacing-3) var(--spacing-8)}section{padding:var(--spacing-4)}.pair{grid-template-columns:1fr;gap:var(--spacing-1)}.langs{display:flex;gap:var(--spacing-1-5)}.langs span+span::before{content:"→ "}dl{grid-template-columns:minmax(0,1fr);gap:var(--spacing-0-5) 0}dd{margin-bottom:var(--spacing-2)}}
"""


# Icon-first, English page (spec 2026-11-29-icon-first-views): stage, counts and badges are icons plus numbers; a
# sentence appears only where the reader must reply in chat. STAGE_HINTS and next_command stay for the AI.
ASKS = {
    "pilot_proposed": "Reply in chat to start the sample.",
    "pilot_review_required": "Reply in chat: approve the sample or ask for changes.",
}


def _render(context: Mapping[str, Any]) -> str:
    e = lambda value: escape(str(value), quote=True)  # noqa: E731
    stage = context["stage"]
    order = [key for key, _ in STAGES]
    position = order.index(stage) if stage in order else -1
    steps = []
    for index, (key, label) in enumerate(STAGES):
        css = "current" if index == position else "done" if index < position else ""
        word = f"<span>{e(label)}</span>" if index == position else ""
        steps.append(f'<li class="{css}">{icon(STAGE_VIEW[key][0], label)}{word}</li>')
    if context["release"] and not context["release"]["current"] and stage in order:
        # A finished book whose final file changed: the chip says so instead of "Translating".
        steps[position] = f'<li class="current">{icon("warning", "Changed")}<span>Changed</span></li>'
    if stage == "legacy":
        steps = [f'<li class="current">{icon(*STAGE_VIEW["legacy"])}<span>{STAGE_VIEW["legacy"][1]}</span></li>']
    ask = ASKS.get(stage)
    ask_html = f'<p class="ask">{icon("chat", "Reply in chat")}<span>{e(ask)}</span></p>' if ask else ""
    if context["release"] and not context["release"]["current"]:
        ask_html = (f'<p class="ask stale">{icon("warning", "Final book changed")}'
                    f"<span>Final book changed · ask the AI in chat to finish again</span></p>")

    coverage = context["coverage"]
    if coverage:
        translated, eligible = coverage.get("translated", 0), coverage.get("eligible", 0)
        percent = _percent(translated, eligible)
        progress = (
            f'<div class="bar" role="img" aria-label="{percent}% translated"><span style="width:{percent}%"></span></div>'
            f'<p class="count" title="{e(translated)} of {e(eligible)} passages translated">'
            f"<strong>{e(translated)} / {e(eligible)}</strong> <span class=\"muted\">{percent}%</span></p>"
        )
        if coverage.get("source_hash_mismatches"):
            count = coverage["source_hash_mismatches"]
            progress += f'<p class="stale">{icon("warning", "Source changed")}<span>{e(count)}</span></p>'
    else:
        progress = f'<p class="ask">{icon("chat", "Reply in chat")}<span>Ask the AI in chat to prepare the book.</span></p>'

    def doc_state(doc: Mapping[str, Any]) -> str:
        if doc["excluded"]:
            return icon("excluded", "Skipped")
        if doc["blocks"] and doc["translated"] >= doc["blocks"]:
            return icon("check", "Translated")
        return icon("partial", "In progress") if doc["translated"] else icon("empty", "Not started")

    rows = "".join(
        f'<tr><td class="state{" ok" if doc["blocks"] and not doc["excluded"] and doc["translated"] >= doc["blocks"] else ""}">{doc_state(doc)}</td>'
        f"<td title=\"{e(doc['path'])}\">{e(doc['title'] or doc['path'])}</td>"
        f"<td class=\"num\">{'—' if doc['excluded'] or not doc['blocks'] else str(doc['translated']) + ' / ' + str(doc['blocks'])}</td></tr>"
        for doc in context["documents"]
    )
    documents = f"<table><tbody>{rows}</tbody></table>" if rows else '<p class="empty">—</p>'

    states = {"missing": ("empty", "Not translated yet", "missing"), "stale": ("warning", "Source changed", "stale"),
              "done": None}
    pairs = []
    for number, pair in enumerate(context["pairs"], 1):
        mark = states[pair["state"]]  # a mark only for a missing or stale pair; a translated pair needs none
        badge = "" if mark is None else f'<span class="badge {mark[2]}">{icon(mark[0], mark[1])}</span>'
        translation = f"<p>{e(pair['translation'])}</p>" if pair["translation"] else '<p class="empty">—</p>'
        pairs.append(
            f'<div class="pair"><div><span class="tag">#{number}</span>'
            f'<p lang="{e(context["source_language"])}">{e(pair["source"])}</p></div>'
            f'<div>{badge}'
            f'<div lang="{e(context["target_language"])}">{translation}</div></div></div>'
        )
    langs = (f'<div class="langs" aria-hidden="true" title="{e(context["sample_document"])}"><span>{e(context["source_language"])}</span>'
             f'<span>{e(context["target_language"])}</span></div>')
    first = f" · {SAMPLE_BLOCK_LIMIT}" if len(context["pairs"]) >= SAMPLE_BLOCK_LIMIT else ""
    sample = (
        langs + "".join(pairs)
        if pairs
        else '<p class="empty">—</p>'
    )

    choices = "".join(f"<dt>{e(key.replace('_', ' '))}</dt><dd>{e(value)}</dd>" for key, value in context["choices"])

    yes_no = lambda flag, what: icon("check", f"{what}: yes") if flag else icon("cross", f"{what}: no")  # noqa: E731
    release = context["release"]
    if release:
        state = (
            f'<p class="badge ok">{icon("done", "Matches the final check")}<span>Matches the final check</span></p>'
            if release["current"]
            else f'<p class="badge stale">{icon("warning", "Changed")}<span>Changed since the final check</span></p>'
        )
        final = (
            f"{state}<dl class=\"final\"><dt>{icon('file', 'Output')}<span>Output</span></dt><dd>{e(release['output'])}</dd>"
            f"<dt>{icon('refresh', 'Reproducible')}<span>Reproducible</span></dt><dd>{yes_no(release['reproducible'] is True, 'Reproducible')}</dd>"
            f"<dt>{icon('shield', 'Integrity')}<span>Integrity</span></dt><dd>{yes_no(release['integrity'] == 'pass', 'Integrity')}</dd>"
            f"<dt>{icon('edits', 'Declared edits')}<span>Declared edits</span></dt><dd>{e(release['edits'])}</dd>"
            f"<dt>SHA-256</dt><dd><code>{e(release['sha256'])}</code></dd></dl>"
        )
    else:
        final = ""

    head = lambda name, label: f'<h2>{icon(name, label)}<span>{e(label)}</span></h2>'  # noqa: E731
    return f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'unsafe-inline'; img-src data:">
<meta name="referrer" content="no-referrer">
<title>{e(context['title'])} · Book Studio</title><style>
{STYLE}</style></head>
<body><main>
<p class="brand">{icon('shield', 'Private, generated on this computer, read-only')}<span>BOOK STUDIO</span></p>
<h1>{e(context['title'])}</h1>
<p class="muted">{e(context['source_name'])} · {e(context['source_language'])} → {e(context['target_language'])} · {e(context['output_mode'])}</p>
<section aria-label="Stage"><ol class="steps">{''.join(steps)}</ol>{progress}{ask_html}</section>
<section>{head('book', 'Chapters')}{documents}</section>
<section>{head('review', 'Sample')}{sample}</section>
<details class="choices"><summary>{icon('choices', 'Choices')}<span>Choices</span></summary>
{'<dl>' + choices + '</dl>' if choices else '<p class="empty">—</p>'}</details>
{f"<section>{head('done', 'Final book')}{final}</section>" if release else ""}
<details class="terminal"><summary>{icon('terminal', 'Terminal')}<span>Terminal</span></summary>
<pre>{e(context['next_command'])}</pre><pre>{e('bookstudio review ' + context['project_arg'])}</pre></details>
</main></body></html>
"""


def _release_state(config: ProjectConfig) -> tuple[Any, dict[str, Any] | None]:
    release_receipt = _read_optional_json(config.paths.reports / "release.json")
    if not (isinstance(release_receipt, dict) and release_receipt.get("status") == "pass"):
        return release_receipt, None
    final = (config.project_root / str(release_receipt.get("output", ""))).resolve()
    inside = config.paths.output.resolve() in final.parents
    current = inside and final.is_file() and hashlib.sha256(final.read_bytes()).hexdigest() == release_receipt.get("output_sha256")
    integrity = release_receipt.get("integrity", {})
    edits = release_receipt.get("edits")
    return release_receipt, {
        "output": release_receipt.get("output"),
        "sha256": release_receipt.get("output_sha256"),
        "reproducible": release_receipt.get("reproducible"),
        "integrity": "pass" if isinstance(integrity, dict) and integrity.get("passed") else "not recorded",
        "current": current,
        "edits": edits.get("applied", 0) if isinstance(edits, dict) else 0,
    }


def project_status(config: ProjectConfig) -> dict[str, Any]:
    """Read-only summary of stage, progress and next command; writes nothing."""
    pilot = pilot_receipt(config)
    has_map = (config.paths.source_blocks / "full-block-map.json").is_file()
    try:
        coverage = coverage_receipt(config, require_complete=False) if has_map else None
    except BookStudioError:
        coverage = None
    release_receipt, release = _release_state(config)
    stage = _stage(pilot["status"], coverage, release_receipt if release and release["current"] else None)
    return {
        "status": "pass",
        "schema_version": 1,
        "project": config.project_root.name,
        "workflow_status": stage,
        "translated": coverage.get("translated", 0) if coverage else 0,
        "eligible": coverage.get("eligible", 0) if coverage else 0,
        "remaining": coverage.get("remaining") if coverage else None,
        "final_matches_gate": bool(release and release["current"]),
        "next_command": _next_command(stage, shlex.quote(config.project_root.name), coverage),
        "hint": STAGE_HINTS.get(stage, ""),
        "message": f"{config.project_root.name}: {stage}.",
    }


def review_snapshot(config: ProjectConfig) -> dict[str, Any]:
    """Read the current project for chat/host views; never writes files."""
    watched = [config.paths.cache / "translations.json", config.paths.pilot,
               config.paths.source_blocks / "full-block-map.json", config.paths.source_blocks / "coverage.json",
               config.paths.reports / "release.json", config.paths.output / "final.epub"]
    def revision():
        result = []
        for path in watched:
            try:
                stat = path.stat()
                result.append((stat.st_ino, stat.st_mtime_ns, stat.st_size))
            except FileNotFoundError:
                result.append(None)
        return result
    for _ in range(3):
        before = revision()
        context = _review_snapshot_once(config)
        if before == revision():
            return context
    raise BookStudioError(code="REVIEW_BUSY", message="The project changed while its progress was being read.",
                          next_action="Wait for the current apply to finish, then request progress again.")


def _review_snapshot_once(config: ProjectConfig) -> dict[str, Any]:
    pilot = pilot_receipt(config)
    rows = _cache_rows(load_cache(config))
    block_map = _read_optional_json(config.paths.source_blocks / "full-block-map.json")
    contract = _read_optional_json(config.paths.source_blocks / "coverage.json")
    coverage = coverage_receipt(config, require_complete=False) if block_map is not None else None
    intake = _read_optional_json(config.paths.intake)
    facts = intake.get("book_facts") if isinstance(intake, dict) else None
    facts = facts if isinstance(facts, dict) else {}
    titles = {
        doc.get("logical_path"): doc.get("title") or ""
        for doc in facts.get("documents", [])
        if isinstance(doc, dict)
    }
    title_values = facts.get("title") or []
    release_receipt, release = _release_state(config)
    stage = _stage(pilot["status"], coverage, release_receipt if release and release["current"] else None)
    project_arg = shlex.quote(config.project_root.name)
    document, pairs = _sample(pilot, block_map, rows)
    answers = intake.get("answers") if isinstance(intake, dict) else None
    answers = answers if isinstance(answers, dict) else {}
    choices = sorted(answers.items()) if answers else sorted(
        {"source_language": config.source_language, "target_language": config.target_language,
         "output_mode": config.output_mode, **dict(config.profile)}.items()
    )
    context = {
        "project": config.project_root.name,
        "title": title_values[0] if isinstance(title_values, list) and title_values else config.slug,
        "source_name": config.source.name,
        "source_language": config.source_language,
        "target_language": config.target_language,
        "output_mode": config.output_mode,
        "stage": stage,
        "next_command": _next_command(stage, project_arg, coverage),
        "project_arg": project_arg,
        "coverage": coverage,
        "documents": _documents(block_map, contract, rows, titles),
        "sample_document": document or "",
        "is_pilot": pilot["status"] != "legacy",
        "pairs": pairs,
        "choices": choices,
        "release": release,
    }
    return context


def write_review(config: ProjectConfig) -> dict[str, Any]:
    """Render the review page from current state; only reports/review.html is written."""
    return write_review_with_snapshot(config)[0]


def write_review_with_snapshot(config: ProjectConfig) -> tuple[dict[str, Any], dict[str, Any]]:
    """Write the review page and return its receipt with the one snapshot it rendered."""
    context = review_snapshot(config)
    coverage = context["coverage"]
    atomic_write_text(config.paths.reports / "review.html", _render(context))
    return {
        "status": "pass",
        "schema_version": 1,
        "workflow_status": context["stage"],
        "translated": coverage.get("translated", 0) if coverage else 0,
        "eligible": coverage.get("eligible", 0) if coverage else 0,
        "remaining": coverage.get("remaining") if coverage else None,
        "sample_blocks": len(context["pairs"]),
        "next_command": context["next_command"],
        "written": REVIEW_RELATIVE_PATH,
        "message": "Review ready. Present the sample and next step in chat; the saved page is optional.",
    }, context
