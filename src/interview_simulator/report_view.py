"""Safe presentation of saved reports. Charts use validated numbers, never model markup."""

from __future__ import annotations

import html
import math
import re
from typing import Any

import nh3
from markdown_it import MarkdownIt

from .coaching import example_count
from .evaluation import DIMENSIONS
from .questions import CATEGORIES
from .report import DETAILS, NOTES

PARSER = MarkdownIt("js-default").enable("table")
CLEANER = nh3.Cleaner(
    tags={
        "p",
        "br",
        "hr",
        "strong",
        "em",
        "code",
        "pre",
        "blockquote",
        "ul",
        "ol",
        "li",
        "h1",
        "h2",
        "h3",
        "h4",
        "table",
        "thead",
        "tbody",
        "tr",
        "th",
        "td",
        "a",
    },
    attributes={"a": {"href", "title"}},
    url_schemes={"http", "https"},
    url_relative="deny",
    clean_content_tags={"script", "style", "iframe", "object"},
)


def safe_markdown(markdown: str) -> str:
    return CLEANER.clean(PARSER.render(markdown))


def _shift_headings(markup: str, offset: int = 1) -> str:
    """Shift sanitized h1..h4 tags down by offset so embedded reports avoid duplicate h1."""
    if offset <= 0:
        return markup
    return re.sub(
        r"<(/?)h([1-4])>",
        lambda match: f"<{match.group(1)}h{min(int(match.group(2)) + offset, 6)}>",
        markup,
    )


def statistics(run: dict[str, Any]) -> dict:
    evaluations = {int(k): v for k, v in run["evaluations"].items()}
    valid = {}
    for ordinal, evaluation in evaluations.items():
        score = evaluation.get("score")
        if type(score) in {float, int} and math.isfinite(score) and 0 <= score <= 100:
            valid[ordinal] = evaluation
    topics = []
    for category in CATEGORIES:
        ordinals = [i for i, q in enumerate(run["questions"], 1) if q["category"] == category]
        scores = [valid[i]["score"] for i in ordinals if i in valid]
        topics.append(
            {
                "category": category,
                "assessed": len(scores),
                "total": len(ordinals),
                "score": round(sum(scores) / len(scores), 1) if scores else None,
            }
        )
    total_questions = len(run["questions"])
    dimensions = []
    for dimension in DIMENSIONS:
        values = [e.get("scores", {}).get(dimension) for e in valid.values()]
        values = [v for v in values if type(v) is int and 0 <= v <= 4]
        dimensions.append(
            {
                "dimension": dimension,
                "assessed": len(values),
                "total": total_questions,
                "score": round(sum(values) / len(values) * 25, 1) if values else None,
            }
        )
    return {
        "overall": round(sum(e["score"] for e in valid.values()) / len(valid), 1) if valid else None,
        "assessed": len(valid),
        "complete": len(valid) == 10
        and example_count(run) == 10
        and run.get("report_state", "complete") == "complete",
        "examples_ready": example_count(run),
        "topics": topics,
        "dimensions": dimensions,
        "skipped": sum(bool(a["skipped"]) for a in run["answers"]),
    }


def report_html(markdown: str, run: dict[str, Any] | None = None, *, standalone: bool = False) -> str:
    body = safe_markdown(markdown)
    if not standalone:
        body = _shift_headings(body)
    if run is None:
        return f'<article class="report-document">{body}</article>'
    locale = run["locale"]
    detail = DETAILS[locale]
    labels = {
        "en": (
            "Practice evidence",
            "Topic scores",
            "Rubric dimensions",
            "Provisional",
            "assessed",
            "Strengths to keep",
            "Next practice priorities",
            "Unavailable",
        ),
        "ja": (
            "練習で示した根拠",
            "分野別スコア",
            "評価項目",
            "暫定",
            "評価済み",
            "伸ばせる強み",
            "次の練習課題",
            "未評価",
        ),
        "zh-Hant": (
            "練習表現證據",
            "主題分數",
            "評分面向",
            "暫定",
            "已評估",
            "值得保留的優點",
            "下次練習重點",
            "尚無評估",
        ),
    }[locale]
    columns = {
        "en": ("Item", "Progress", "Score", "Coverage"),
        "ja": ("項目", "進捗", "スコア", "評価数"),
        "zh-Hant": ("項目", "進度", "分數", "評估數"),
    }[locale]
    stats = statistics(run)
    escape = html.escape
    value = f"{stats['overall']:.1f}" if stats["overall"] is not None else "—"
    summary = (
        '<section class="score-overview" aria-labelledby="score-overview-title">'
        f'<p class="score-eyebrow" id="score-overview-title">{escape(labels[0])}</p>'
        f'<div class="score-kpi"><span class="score-number">{value}</span>'
        '<span class="score-scale"> / 100</span></div>'
        f'<p class="score-meta">{stats["assessed"]}/10 {escape(labels[4])}'
        f"{' · ' + escape(labels[3]) if not stats['complete'] else ''}</p>"
        f'<p class="score-note">{escape(NOTES[locale][0])}</p></section>'
    )
    scored = [
        (int(i), e)
        for i, e in run["evaluations"].items()
        if type(e.get("score")) in {int, float}
        and math.isfinite(e["score"])
        and 0 <= e["score"] <= 100
        and not e.get("skipped")
    ]
    findings_blocks = ""
    for heading, reverse, field in [(labels[5], True, "strength"), (labels[6], False, "improvement")]:
        items_html = "".join(
            f"<li><strong>{ordinal}.</strong> {escape(str(evaluation.get(field, '')))}</li>"
            for ordinal, evaluation in sorted(scored, key=lambda pair: pair[1]["score"], reverse=reverse)[:3]
        )
        body_html = f"<ul>{items_html}</ul>" if items_html else f'<p class="muted">{escape(labels[7])}</p>'
        findings_blocks += f'<section class="findings"><h2>{escape(heading)}</h2>{body_html}</section>'
    summary += f'<div class="findings-grid">{findings_blocks}</div>'
    table_headers = "".join(f'<th scope="col">{escape(col)}</th>' for col in columns)
    score_blocks = ""
    for heading, items, field in [
        (labels[1], stats["topics"], "category"),
        (labels[2], stats["dimensions"], "dimension"),
    ]:
        heading_id = f"score-section-{field}"
        names = detail["categories"] if field == "category" else detail["dimension_names"]
        rows = ""
        for item in items:
            name = escape(names.get(item[field], item[field]))
            score = item["score"]
            number = f"{score:.1f}/100" if score is not None else labels[7]
            bar = (
                f'<progress max="100" value="{score}" aria-label="{name}: {escape(number)}"></progress>'
                if score is not None
                else "—"
            )
            coverage = f"{item['assessed']}/{item.get('total', len(run['questions']))}"
            rows += (
                f'<tr><th scope="row">{name}</th><td>{bar}</td>'
                f"<td>{escape(number)}</td><td>{coverage}</td></tr>"
            )
        score_blocks += (
            f'<section class="score-section">'
            f'<h2 id="{heading_id}">{escape(heading)}</h2>'
            f'<div class="table-wrapper" tabindex="0" role="region" aria-labelledby="{heading_id}">'
            f'<table><thead class="visually-hidden"><tr>{table_headers}</tr></thead>'
            f"<tbody>{rows}</tbody></table></div></section>"
        )
    summary += f'<div class="score-grid">{score_blocks}</div>'
    return f'<div class="report-overview">{summary}</div><article class="report-document">{body}</article>'


def standalone_html(markdown: str, run: dict[str, Any], css: str) -> str:
    return (
        f'<!doctype html><html lang="{html.escape(str(run["locale"]), quote=True)}"><head><meta charset="utf-8">'
        '<meta name="viewport" content="width=device-width,initial-scale=1">'
        "<title>Interview practice report</title>"
        f'<style>{css}</style></head><body class="export-body"><main class="export-report">{report_html(markdown, run, standalone=True)}</main></body></html>'
    )
