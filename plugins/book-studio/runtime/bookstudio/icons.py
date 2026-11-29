"""Inline SVG icons shared by the review page and the MCP Apps panel (stroke = currentColor, no external asset)."""

from __future__ import annotations

from html import escape

# 24x24 path data, drawn for this project. Keys name the meaning, not the shape.
ICON_PATHS: dict[str, str] = {
    "choices": '<path d="M4 7h16M4 17h16"/><circle cx="9" cy="7" r="2"/><circle cx="15" cy="17" r="2"/>',
    "proposed": '<circle cx="12" cy="12" r="8" stroke-dasharray="3 3"/>',
    "translating": '<path d="M4 20l4-1L19 8l-3-3L5 16z"/>',
    "review": '<path d="M2 12s4-7 10-7 10 7 10 7-4 7-10 7S2 12 2 12z"/><circle cx="12" cy="12" r="3"/>',
    "book": '<path d="M4 19V5a2 2 0 0 1 2-2h14v14H6a2 2 0 0 0-2 2 2 2 0 0 0 2 2h14"/>',
    "done": '<circle cx="12" cy="12" r="9"/><path d="M8 12l3 3 5-6"/>',
    "check": '<path d="M5 12l5 5L20 7"/>',
    "partial": '<circle cx="12" cy="12" r="8"/><path d="M12 4a8 8 0 0 1 0 16z" fill="currentColor"/>',
    "empty": '<circle cx="12" cy="12" r="8"/>',
    "excluded": '<path d="M6 12h12"/>',
    "warning": '<path d="M12 3l10 18H2z"/><path d="M12 10v4M12 17v.5"/>',
    "chat": '<path d="M4 5h16v11H9l-5 4z"/>',
    "refresh": '<path d="M20 12a8 8 0 1 1-2.3-5.7M20 4v5h-5"/>',
    "file": '<path d="M6 3h8l4 4v14H6z"/><path d="M14 3v4h4"/>',
    "shield": '<path d="M12 3l8 3v6c0 5-4 8-8 9-4-1-8-4-8-9V6z"/>',
    "edits": '<path d="M4 20l4-1L19 8l-3-3L5 16z"/><path d="M14 20h6"/>',
    "cross": '<path d="M6 6l12 12M18 6L6 18"/>',
    "terminal": '<path d="M4 6l5 6-5 6M12 18h8"/>',
}

# One icon and one word per stage, shared by the review page and the panel (the terminal line mirrors the words).
STAGE_VIEW: dict[str, tuple[str, str]] = {
    "intake": ("choices", "Choices"),
    "pilot_proposed": ("proposed", "Sample proposed"),
    "pilot_active": ("translating", "Sample"),
    "pilot_review_required": ("review", "Sample ready"),
    "full_active": ("book", "Translating"),
    "finished": ("done", "Done"),
    "legacy": ("book", "Expert project"),
}


# A chapter's progress as a ring that fills clockwise (track = 0%, full green circle + check = done).
RING = ('<svg class="icon ring" viewBox="0 0 24 24" width="16" height="16" fill="none" stroke-width="3" '
        'stroke-linecap="round" role="img" aria-label="{label}"><title>{label}</title>'
        '<circle cx="12" cy="12" r="8" style="stroke:var(--icon-color-neutral-secondary);opacity:.4"/>'
        '<circle cx="12" cy="12" r="8" pathLength="100" stroke-dasharray="{pct} 100" transform="rotate(-90 12 12)" '
        'style="stroke:var(--fill-info-default)"/></svg>')


def chapter_state(translated: int, blocks: int, excluded: bool) -> str:
    """One icon per chapter row: skipped, done, or a progress ring with its percentage as the accessible name."""
    if excluded:
        return icon("excluded", "Skipped")
    if blocks and translated >= blocks:
        return icon("done", "Translated")
    pct = round(100 * translated / blocks) if blocks else 0
    label = f"{pct}% translated" if translated else "Not started"
    return RING.format(label=label, pct=pct if translated else 0)


def icon(name: str, label: str) -> str:
    """One accessible inline SVG; the English label is its name for screen readers and its hover title."""
    text = escape(label, quote=True)
    return (
        f'<svg class="icon" viewBox="0 0 24 24" width="16" height="16" fill="none" stroke="currentColor" '
        f'stroke-width="2" stroke-linecap="round" stroke-linejoin="round" role="img" aria-label="{text}">'
        f"<title>{text}</title>{ICON_PATHS[name]}</svg>"
    )
