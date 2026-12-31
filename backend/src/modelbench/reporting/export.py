"""CSV, JSON, Markdown and PDF export helpers for reports."""

from __future__ import annotations

import csv
import io
import json
from typing import Any

RESPONSE_COLUMNS = [
    "Case",
    "Target",
    "Status",
    "Verdict",
    "Prompt",
    "Model Response",
    "Expected",
    "Evaluator Feedback",
    "Latency ms",
    "Tokens",
    "Cost USD",
    "Error",
]


def _feedback_text(entry: dict[str, Any]) -> str:
    return "\n".join(
        f"{item.get('evaluator')}: {item.get('verdict')} "
        f"(score={item.get('score')}, threshold={item.get('threshold')})"
        + (f" — {item.get('rationale')}" if item.get("rationale") else "")
        for item in entry.get("evaluator_feedback") or []
    )


def _response_rows(section: dict[str, Any]) -> list[list[Any]]:
    rows: list[list[Any]] = []
    for entry in section.get("entries") or []:
        rows.append(
            [
                entry.get("case"),
                entry.get("target"),
                entry.get("status"),
                entry.get("verdict"),
                entry.get("prompt"),
                entry.get("response"),
                entry.get("expected"),
                _feedback_text(entry),
                entry.get("latency_ms"),
                entry.get("tokens"),
                entry.get("cost_usd"),
                entry.get("error"),
            ]
        )
    return rows


def _flatten_rows(section: dict[str, Any]) -> list[list[Any]]:
    kind = section.get("kind")
    if kind == "key_value":
        return [[item.get("label"), item.get("value")] for item in section.get("items") or []]
    if kind == "table":
        return [list(section.get("columns") or [])] + [
            list(row) for row in section.get("rows") or []
        ]
    if kind == "responses":
        return [RESPONSE_COLUMNS, *_response_rows(section)]
    if kind == "bullets":
        return [[item] for item in section.get("items") or []]
    return []


def report_as_csv(report: dict[str, Any]) -> str:
    buffer = io.StringIO()
    writer = csv.writer(buffer)
    writer.writerow(["Report", report.get("title")])
    writer.writerow(["Code", report.get("code")])
    writer.writerow(["Type", report.get("report_type")])
    writer.writerow(["Created By", report.get("created_by")])
    writer.writerow([])
    for section in report.get("sections") or []:
        writer.writerow([section.get("title")])
        for row in _flatten_rows(section):
            writer.writerow(["" if value is None else value for value in row])
        writer.writerow([])
    return buffer.getvalue()


def report_as_markdown(report: dict[str, Any]) -> str:
    lines = [
        f"# {report.get('title')}",
        "",
        f"- **Code:** {report.get('code')}",
        f"- **Type:** {report.get('report_type')}",
        f"- **Status:** {report.get('status')}",
        f"- **Created:** {report.get('created_at')}",
        "",
    ]
    for section in report.get("sections") or []:
        lines.append(f"## {section.get('title')}")
        lines.append("")
        kind = section.get("kind")
        if kind == "key_value":
            for item in section.get("items") or []:
                lines.append(f"- **{item.get('label')}:** {item.get('value')}")
        elif kind == "table":
            columns = [str(column) for column in section.get("columns") or []]
            if columns:
                lines.append("| " + " | ".join(columns) + " |")
                lines.append("| " + " | ".join("---" for _ in columns) + " |")
                for row in section.get("rows") or []:
                    lines.append(
                        "| "
                        + " | ".join("" if value is None else str(value) for value in row)
                        + " |"
                    )
        elif kind == "responses":
            entries = section.get("entries") or []
            total = section.get("total")
            if total and total > len(entries):
                lines.append(f"_Showing {len(entries)} of {total} executions._")
                lines.append("")
            for entry in entries:
                heading = f"### {entry.get('case')} — {entry.get('target')}"
                lines.extend([heading, ""])
                lines.append(
                    f"- **Status:** {entry.get('status')} | **Verdict:** {entry.get('verdict')}"
                )
                lines.append(f"- **Prompt:** {entry.get('prompt') or '—'}")
                lines.append(f"- **Expected:** {entry.get('expected') or '—'}")
                response_text = str(entry.get("response") or "No output recorded.")
                fence = "```"
                while fence in response_text:
                    fence += "`"
                lines.append("- **Model response (exact):**")
                lines.extend([fence, response_text, fence])
                feedback = _feedback_text(entry)
                if feedback:
                    lines.append("- **Evaluator feedback:**")
                    for line in feedback.splitlines():
                        lines.append(f"  - {line}")
                metrics = [
                    f"{label}: {entry.get(key)}"
                    for label, key in (
                        ("Latency ms", "latency_ms"),
                        ("Tokens", "tokens"),
                        ("Cost USD", "cost_usd"),
                    )
                    if entry.get(key) is not None
                ]
                if metrics:
                    lines.append("- **Usage:** " + " | ".join(metrics))
                if entry.get("error"):
                    lines.append(f"- **Error:** {entry.get('error')}")
                lines.append("")
        elif kind == "bullets":
            for item in section.get("items") or []:
                lines.append(f"- {item}")
        lines.append("")
    return "\n".join(lines)


def _pdf_escape(text: str) -> str:
    return (
        text.replace("\\", "\\\\")
        .replace("(", "\\(")
        .replace(")", "\\)")
        .replace("\u2014", "-")
        .replace("\u2013", "-")
    )


def _wrap_text(text: str, max_chars: int = 96) -> list[str]:
    words = str(text).split()
    if not words:
        return [""]
    lines: list[str] = []
    current = ""
    for word in words:
        candidate = f"{current} {word}".strip()
        if len(candidate) <= max_chars:
            current = candidate
        else:
            if current:
                lines.append(current)
            current = word[:max_chars]
    if current:
        lines.append(current)
    return lines


def report_as_pdf(report: dict[str, Any]) -> bytes:
    """Render a minimal, dependency-free PDF from report sections."""

    text_lines: list[tuple[int, str]] = [(18, str(report.get("title") or "Report"))]
    text_lines.append(
        (
            10,
            f"{report.get('code')} | {report.get('report_type')} | {report.get('status')}",
        )
    )
    text_lines.append((10, f"Created: {report.get('created_at')} by {report.get('created_by')}"))
    for section in report.get("sections") or []:
        text_lines.append((13, str(section.get("title") or "")))
        kind = section.get("kind")
        if kind == "key_value":
            for item in section.get("items") or []:
                for index, line in enumerate(
                    _wrap_text(f"{item.get('label')}: {item.get('value')}")
                ):
                    text_lines.append((9, ("  " if index else "") + line))
        elif kind == "table":
            headers = [str(column) for column in section.get("columns") or []]
            if headers:
                text_lines.append((9, "  " + " | ".join(headers)))
            for row in section.get("rows") or []:
                row_text = " | ".join("" if value is None else str(value) for value in row)
                for index, line in enumerate(_wrap_text(row_text)):
                    text_lines.append((9, ("  " if index == 0 else "    ") + line))
        elif kind == "responses":
            for entry in section.get("entries") or []:
                text_lines.append(
                    (11, f"{entry.get('case')} | {entry.get('target')} | {entry.get('verdict')}")
                )
                for label, key in (
                    ("Prompt", "prompt"),
                    ("Model response", "response"),
                    ("Expected", "expected"),
                    ("Evaluator feedback", None),
                    ("Error", "error"),
                ):
                    value = _feedback_text(entry) if key is None else entry.get(key)
                    if not value:
                        continue
                    text_lines.append((9, f"  {label}:"))
                    for line in str(value).splitlines():
                        for index, wrapped in enumerate(_wrap_text(line)):
                            text_lines.append((9, ("    " if index == 0 else "      ") + wrapped))
        elif kind == "bullets":
            for item in section.get("items") or []:
                for index, line in enumerate(_wrap_text(f"- {item}")):
                    text_lines.append((9, ("  " if index else "") + line))
    pages: list[list[tuple[int, str]]] = []
    current_page: list[tuple[int, str]] = []
    used = 0
    max_height = 740
    for size, text in text_lines:
        line_height = size + 5
        if used + line_height > max_height and current_page:
            pages.append(current_page)
            current_page = []
            used = 0
        for wrapped in _wrap_text(text) if len(text) > 110 else [text]:
            if used + line_height > max_height and current_page:
                pages.append(current_page)
                current_page = []
                used = 0
            current_page.append((size, wrapped))
            used += line_height
    if current_page:
        pages.append(current_page)
    if not pages:
        pages = [[(10, "Empty report")]]

    objects: list[bytes] = []

    def add_object(body: bytes) -> int:
        objects.append(body)
        return len(objects)

    catalog_id = add_object(b"")  # placeholder 1
    pages_id = add_object(b"")  # placeholder 2
    font_id = add_object(b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>")
    page_ids: list[int] = []
    for page in pages:
        commands = ["BT"]
        y = 780
        for size, line in page:
            y -= size + 5
            if y < 30:
                break
            escaped = _pdf_escape(line)
            commands.append(f"/F1 {size} Tf 1 0 0 1 42 {y} Tm ({escaped}) Tj")
        commands.append("ET")
        stream = "\n".join(commands).encode("latin-1", errors="replace")
        content_id = add_object(
            b"<< /Length "
            + str(len(stream)).encode("ascii")
            + b" >>\nstream\n"
            + stream
            + b"\nendstream"
        )
        page_id = add_object(
            f"<< /Type /Page /Parent {pages_id} 0 R /MediaBox [0 0 595 842] "
            f"/Resources << /Font << /F1 {font_id} 0 R >> >> "
            f"/Contents {content_id} 0 R >>".encode("ascii")
        )
        page_ids.append(page_id)
    kids = " ".join(f"{page_id} 0 R" for page_id in page_ids)
    objects[pages_id - 1] = f"<< /Type /Pages /Kids [{kids}] /Count {len(page_ids)} >>".encode(
        "ascii"
    )
    objects[catalog_id - 1] = f"<< /Type /Catalog /Pages {pages_id} 0 R >>".encode("ascii")
    output = io.BytesIO()
    output.write(b"%PDF-1.4\n%\xe2\xe3\xcf\xd3\n")
    offsets = [0]
    for index, body in enumerate(objects, start=1):
        offsets.append(output.tell())
        output.write(f"{index} 0 obj\n".encode("ascii"))
        output.write(body)
        output.write(b"\nendobj\n")
    xref_pos = output.tell()
    output.write(f"xref\n0 {len(objects) + 1}\n".encode("ascii"))
    output.write(b"0000000000 65535 f \n")
    for offset in offsets[1:]:
        output.write(f"{offset:010d} 00000 n \n".encode("ascii"))
    output.write(
        f"trailer\n<< /Size {len(objects) + 1} /Root {catalog_id} 0 R >>\n"
        f"startxref\n{xref_pos}\n%%EOF\n".encode("ascii")
    )
    return output.getvalue()


def export_report(report: dict[str, Any], fmt: str) -> tuple[bytes | str, str, str]:
    normalized = fmt.strip().lower()
    stem = str(report.get("code") or "report").lower()
    if normalized == "csv":
        return report_as_csv(report), "text/csv; charset=utf-8", f"{stem}.csv"
    if normalized == "json":
        return (
            json.dumps(report, indent=2, default=str),
            "application/json",
            f"{stem}.json",
        )
    if normalized in {"md", "markdown"}:
        return report_as_markdown(report), "text/markdown; charset=utf-8", f"{stem}.md"
    if normalized == "pdf":
        return report_as_pdf(report), "application/pdf", f"{stem}.pdf"
    raise ValueError(f"Unsupported report export format {fmt!r}.")
