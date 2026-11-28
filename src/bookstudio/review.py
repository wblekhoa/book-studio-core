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
from .pilot import pilot_receipt
from .translation.cache import load_cache
from .translation.coverage import coverage_receipt


REVIEW_RELATIVE_PATH = "reports/review.html"
SAMPLE_BLOCK_LIMIT = 60
STAGES = (
    ("intake", "Choices"),
    ("pilot_proposed", "Sample proposed"),
    ("pilot_active", "Sample in translation"),
    ("pilot_review_required", "Sample review"),
    ("full_active", "Full book"),
    ("finished", "Finished"),
)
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


STYLE = """
:root{--bg:#f7f6f2;--surface:#fff;--text:#1d1d1b;--muted:#6b6a64;--line:#e3e1d9;--accent:#2f6b4f;
--accent-soft:#e3efe8;--warn:#9a5b00;--warn-soft:#fbefd9;--bad:#a12b2b;--bad-soft:#f8e1e1;--code:#f0eee7}
@media (prefers-color-scheme:dark){:root{--bg:#141413;--surface:#1e1e1c;--text:#ecebe6;--muted:#a4a29a;
--line:#34332f;--accent:#7cc39c;--accent-soft:#1f3329;--warn:#e7b25c;--warn-soft:#3a2d16;--bad:#f08a8a;
--bad-soft:#3d1f1f;--code:#2a2a27}}
*{box-sizing:border-box}body{margin:0;background:var(--bg);color:var(--text);
font:15px/1.55 -apple-system,BlinkMacSystemFont,"Segoe UI",Roboto,sans-serif}
main{max-width:1080px;margin:0 auto;padding:32px 16px 64px}h1{font-size:26px;margin:0 0 4px}
h2{font-size:17px;margin:0 0 12px}.muted{color:var(--muted)}section{background:var(--surface);
border:1px solid var(--line);border-radius:12px;padding:20px;margin-top:16px}
.steps{display:flex;flex-wrap:wrap;gap:6px;list-style:none;padding:0;margin:0 0 14px}
.steps li{padding:4px 10px;border-radius:999px;border:1px solid var(--line);font-size:13px;color:var(--muted)}
.steps li.done{background:var(--accent-soft);color:var(--accent);border-color:transparent}
.steps li.current{background:var(--accent);color:var(--surface);border-color:transparent;font-weight:600}
pre{background:var(--code);padding:10px 12px;border-radius:8px;overflow-x:auto;margin:8px 0 0;
font:13px/1.4 ui-monospace,SFMono-Regular,Menlo,monospace;user-select:all}
.bar{height:10px;background:var(--line);border-radius:999px;overflow:hidden;margin:8px 0}
.bar span{display:block;height:100%;background:var(--accent)}
table{width:100%;border-collapse:collapse;font-size:14px}th,td{text-align:left;padding:7px 8px;
border-bottom:1px solid var(--line);vertical-align:top}th{color:var(--muted);font-weight:500}
th.num,td.num{text-align:right;font-variant-numeric:tabular-nums;white-space:nowrap}
dl{display:grid;grid-template-columns:max-content minmax(0,1fr);gap:6px 16px;margin:0}dt{color:var(--muted)}dd{margin:0;min-width:0;overflow-wrap:anywhere}
.pair{display:grid;grid-template-columns:1fr 1fr;gap:16px;padding:12px 0;border-bottom:1px solid var(--line)}
.pair:last-child{border-bottom:0}.pair p{margin:4px 0 0;white-space:pre-wrap;overflow-wrap:anywhere}
.tag{font-size:12px;color:var(--muted)}.badge{font-size:12px;padding:1px 8px;border-radius:999px;margin-left:6px}
.badge.missing{background:var(--warn-soft);color:var(--warn)}.badge.stale{background:var(--bad-soft);color:var(--bad)}
.badge.ok{background:var(--accent-soft);color:var(--accent)}.empty{color:var(--muted);font-style:italic}
.next{font-weight:600}details.terminal{margin:16px 0 8px}details.terminal summary{cursor:pointer;color:var(--muted)}
@media (max-width:640px){.pair{grid-template-columns:1fr}dl{grid-template-columns:minmax(0,1fr);gap:2px 0}dd{margin-bottom:8px}}
"""


# Page words follow the book's target language (vi gets Vietnamese, every other code English). STAGE_HINTS and
# next_command stay English: the AI reads them from status/review receipts.
PAGE_TEXT: dict[str, dict[str, Any]] = {
    "en": {
        "stages": dict(STAGES),
        "expert": "Expert project (no sample gate)",
        "hints": {
            "legacy": "Expert project without a sample gate. Ask the AI in chat to continue the translation, then to finish the book.",
            "pilot_proposed": "Check that the proposed sample chapter is representative. If it is, tell the AI in chat to start the sample.",
            "pilot_active": "The AI is translating the sample. You can ask it in chat to pause.",
            "pilot_review_required": "Read the sample below. If you are happy with it, tell the AI in chat that you approve the sample; otherwise tell it what to change.",
            "full_active": "The AI is translating the rest of the book. Ask it in chat to pause or continue.",
            "finished": "The final EPUB passed coverage, integrity and reproducibility checks.",
        },
        "header": "Book Studio review · private, generated locally, read-only",
        "title_suffix": "Book Studio review",
        "h_stage": "Where the project is", "h_progress": "Progress", "h_choices": "Choices", "h_final": "Final book",
        "sample_pilot": "Sample chapter", "sample_other": "Translation sample",
        "terminal": "Using a terminal?", "terminal_next": "Command for the next step:", "terminal_refresh": "Refresh this page:",
        "read_only": "This page never changes the project.",
        "progress": "{t} of {n} eligible blocks translated ({p}%), {r} remaining.", "aria": "{p}% translated",
        "stale_blocks": "{n} cached blocks no longer match the source.",
        "no_coverage": "Coverage is not available yet. Ask the AI to prepare the book first.",
        "th": ("Document", "Blocks", "Done"), "excluded": "excluded", "no_text": "no text",
        "no_documents": "No prepared documents yet.",
        "states": {"missing": "Not translated yet", "stale": "Source changed", "done": "Translated"},
        "first_blocks": " (first {n} blocks)", "no_sample": "No sample blocks to show yet.",
        "no_choices": "No recorded choices.",
        "final": ("Output", "Reproducible", "Integrity", "Declared edits"), "yes": "yes", "no": "no",
        "integrity": {"pass": "pass", "not recorded": "not recorded"},
        "matches": "Matches the gate receipt", "changed": "Changed since the gate ran: ask the AI to finish the book again",
        "no_final": "The final gate has not run yet.",
    },
    "vi": {
        "stages": {"intake": "Lựa chọn", "pilot_proposed": "Đề xuất dịch thử", "pilot_active": "Đang dịch thử",
                   "pilot_review_required": "Duyệt bản dịch thử", "full_active": "Dịch cả sách", "finished": "Hoàn tất"},
        "expert": "Dự án chuyên gia (không có bước dịch thử)",
        "hints": {
            "legacy": "Dự án chuyên gia, không có bước dịch thử. Nhắn AI trong chat để dịch tiếp, rồi hoàn thiện sách.",
            "pilot_proposed": "Xem chương dịch thử được đề xuất có tiêu biểu cho cuốn sách không. Nếu được, nhắn AI trong chat để bắt đầu dịch thử.",
            "pilot_active": "AI đang dịch thử. Bạn có thể nhắn AI trong chat để tạm dừng.",
            "pilot_review_required": "Đọc bản dịch thử bên dưới. Nếu ưng, hãy nhắn AI trong chat rằng bạn duyệt bản dịch thử; nếu chưa, hãy nói chỗ cần sửa.",
            "full_active": "AI đang dịch phần còn lại của sách. Nhắn AI trong chat nếu muốn tạm dừng hoặc dịch tiếp.",
            "finished": "File EPUB cuối đã qua các bước kiểm: đủ nội dung, nguyên vẹn, và dựng lại cho ra đúng file đó.",
        },
        "header": "Trang xem lại Book Studio · riêng tư, tạo trên máy bạn, chỉ để xem",
        "title_suffix": "Xem lại Book Studio",
        "h_stage": "Dự án đang ở bước nào", "h_progress": "Tiến độ", "h_choices": "Lựa chọn", "h_final": "Sách hoàn chỉnh",
        "sample_pilot": "Chương dịch thử", "sample_other": "Mẫu bản dịch",
        "terminal": "Bạn dùng terminal?", "terminal_next": "Lệnh cho bước tiếp theo:", "terminal_refresh": "Tạo lại trang này:",
        "read_only": "Trang này không bao giờ thay đổi dự án.",
        "progress": "Đã dịch {t}/{n} đoạn ({p}%), còn {r} đoạn.", "aria": "Đã dịch {p}%",
        "stale_blocks": "{n} đoạn đã dịch không còn khớp với bản gốc.",
        "no_coverage": "Chưa có số liệu tiến độ. Hãy nhắn AI chuẩn bị sách trước.",
        "th": ("Chương", "Đoạn", "Xong"), "excluded": "bỏ qua", "no_text": "không có chữ",
        "no_documents": "Chưa có chương nào được chuẩn bị.",
        "states": {"missing": "Chưa dịch", "stale": "Bản gốc đã đổi", "done": "Đã dịch"},
        "first_blocks": " ({n} đoạn đầu)", "no_sample": "Chưa có đoạn mẫu để hiển thị.",
        "no_choices": "Chưa ghi lựa chọn nào.",
        "final": ("File", "Tạo lại vẫn ra đúng file", "Nguyên vẹn", "Chỉnh sửa đã khai báo"), "yes": "có", "no": "không",
        "integrity": {"pass": "đạt", "not recorded": "chưa ghi"},
        "matches": "Khớp với lần kiểm tra cuối", "changed": "Đã đổi sau lần kiểm tra cuối: nhắn AI hoàn thiện sách lại",
        "no_final": "Chưa chạy bước kiểm tra cuối.",
    },
}


def _page_language(target_language: str) -> str:
    return "vi" if target_language.lower().split("-")[0] == "vi" else "en"


def _render(context: Mapping[str, Any]) -> str:
    e = lambda value: escape(str(value), quote=True)  # noqa: E731
    lang = _page_language(context["target_language"])
    t = PAGE_TEXT[lang]
    stage = context["stage"]
    order = [key for key, _ in STAGES]
    position = order.index(stage) if stage in order else -1
    steps = []
    for index, key in enumerate(order):
        css = "current" if index == position else "done" if index < position else ""
        steps.append(f'<li class="{css}">{e(t["stages"][key])}</li>')
    if stage == "legacy":
        steps = [f'<li class="current">{e(t["expert"])}</li>']

    coverage = context["coverage"]
    if coverage:
        translated, eligible = coverage.get("translated", 0), coverage.get("eligible", 0)
        percent = _percent(translated, eligible)
        progress = (
            f'<div class="bar" role="img" aria-label="{e(t["aria"].format(p=percent))}">'
            f'<span style="width:{percent}%"></span></div>'
            f"<p>{e(t['progress'].format(t=translated, n=eligible, p=percent, r=coverage.get('remaining', 0)))}</p>"
        )
        if coverage.get("source_hash_mismatches"):
            progress += f'<p class="badge stale">{e(t["stale_blocks"].format(n=coverage["source_hash_mismatches"]))}</p>'
    else:
        progress = f'<p class="empty">{e(t["no_coverage"])}</p>'

    rows = "".join(
        f"<tr><td>{e(doc['title'] or doc['path'])}<div class=\"tag\">{e(doc['path'])}</div></td>"
        f"<td class=\"num\">{e(t['excluded']) if doc['excluded'] else e(t['no_text']) if not doc['blocks'] else str(doc['translated']) + ' / ' + str(doc['blocks'])}</td>"
        f"<td class=\"num\">{'' if doc['excluded'] else '—' if not doc['blocks'] else str(_percent(doc['translated'], doc['blocks'])) + '%'}</td></tr>"
        for doc in context["documents"]
    )
    head = "".join(('<th class="num">' if i else "<th>") + f"{e(label)}</th>" for i, label in enumerate(t["th"]))
    documents = (
        f"<table><thead><tr>{head}</tr></thead><tbody>{rows}</tbody></table>"
        if rows
        else f'<p class="empty">{e(t["no_documents"])}</p>'
    )

    badges = {"missing": "missing", "stale": "stale", "done": "ok"}
    pairs = []
    for pair in context["pairs"]:
        css, label = badges[pair["state"]], t["states"][pair["state"]]
        translation = (
            f"<p>{e(pair['translation'])}</p>" if pair["translation"] else f'<p class="empty">{e(t["states"]["missing"])}</p>'
        )
        pairs.append(
            f'<div class="pair"><div><span class="tag">#{e(pair["index"])} · {e(pair["role"])}</span>'
            f'<p lang="{e(context["source_language"])}">{e(pair["source"])}</p></div>'
            f'<div><span class="tag">{e(context["target_language"])}</span>'
            f'<span class="badge {css}">{e(label)}</span>'
            f'<div lang="{e(context["target_language"])}">{translation}</div></div></div>'
        )
    sample_title = t["sample_pilot"] if context["is_pilot"] else t["sample_other"]
    first = t["first_blocks"].format(n=SAMPLE_BLOCK_LIMIT) if len(context["pairs"]) >= SAMPLE_BLOCK_LIMIT else ""
    sample = (
        f"<p class=\"muted\">{e(context['sample_document'])}{e(first)}</p>" + "".join(pairs)
        if pairs
        else f'<p class="empty">{e(t["no_sample"])}</p>'
    )

    choices = "".join(f"<dt>{e(key.replace('_', ' '))}</dt><dd>{e(value)}</dd>" for key, value in context["choices"])

    release = context["release"]
    if release:
        state = "ok" if release["current"] else "stale"
        text = t["matches"] if release["current"] else t["changed"]
        output, reproducible, integrity, edits = t["final"]
        final = (
            f"<dl><dt>{e(output)}</dt><dd>{e(release['output'])}</dd><dt>{e(reproducible)}</dt><dd>{e(t['yes'] if release['reproducible'] is True else t['no'])}</dd>"
            f"<dt>{e(integrity)}</dt><dd>{e(t['integrity'].get(release['integrity'], release['integrity']))}</dd><dt>{e(edits)}</dt><dd>{e(release['edits'])}</dd><dt>SHA-256</dt><dd><code>{e(release['sha256'])}</code>"
            f'<span class="badge {state}">{e(text)}</span></dd></dl>'
        )
    else:
        final = f'<p class="empty">{e(t["no_final"])}</p>'

    return f"""<!doctype html>
<html lang="{lang}"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'unsafe-inline'; img-src data:">
<meta name="referrer" content="no-referrer">
<title>{e(context['title'])} · {e(t['title_suffix'])}</title><style>{STYLE}</style></head>
<body><main>
<p class="muted">{e(t['header'])}</p>
<h1>{e(context['title'])}</h1>
<p class="muted">{e(context['source_name'])} · {e(context['source_language'])} → {e(context['target_language'])} · {e(context['output_mode'])}</p>
<section aria-labelledby="h-stage"><h2 id="h-stage">{e(t['h_stage'])}</h2>
<ol class="steps">{''.join(steps)}</ol>
<p class="next">{e(t['hints'].get(stage, ''))}</p></section>
<section aria-labelledby="h-progress"><h2 id="h-progress">{e(t['h_progress'])}</h2>{progress}{documents}</section>
<section aria-labelledby="h-sample"><h2 id="h-sample">{e(sample_title)}</h2>{sample}</section>
<section aria-labelledby="h-choices"><h2 id="h-choices">{e(t['h_choices'])}</h2>
{'<dl>' + choices + '</dl>' if choices else '<p class="empty">' + e(t['no_choices']) + '</p>'}</section>
<section aria-labelledby="h-final"><h2 id="h-final">{e(t['h_final'])}</h2>{final}</section>
<details class="terminal"><summary>{e(t['terminal'])}</summary>
<p class="muted">{e(t['terminal_next'])}</p><pre>{e(context['next_command'])}</pre>
<p class="muted">{e(t['terminal_refresh'])} <code>{e('bookstudio review ' + context['project_arg'])}</code></p></details>
<p class="muted">{e(t['read_only'])}</p>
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
