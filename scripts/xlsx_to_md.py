#!/usr/bin/env python3
"""XLSX -> Markdown для просмотра в Obsidian.

Использование:
    python3 scripts/xlsx_to_md.py файл.xlsx файл.md --title "Заголовок"

Каждый лист XLSX становится разделом ## с Markdown-таблицей.
Таблица генерируется из текущего XLSX; при изменении Excel — пересобрать.
"""

from __future__ import annotations

import argparse
from pathlib import Path

from openpyxl import load_workbook
from openpyxl.cell.cell import Cell


def fmt(cell: Cell) -> str:
    value = cell.value
    if value is None:
        return ""
    if isinstance(value, (int, float)) and not isinstance(value, bool):
        number_format = cell.number_format or ""
        if "0.00" in number_format:
            text = f"{float(value):.2f}"
        elif "0.0" in number_format:
            text = f"{float(value):.1f}"
        elif number_format == "0":
            text = f"{float(value):.0f}"
        elif isinstance(value, float):
            text = f"{value:g}"
        else:
            text = str(value)
        text = text.replace(".", ",")
    else:
        text = str(value)
    return text.replace("|", "\\|").replace("\n", "<br>")


def main() -> None:
    parser = argparse.ArgumentParser(description="XLSX -> Markdown")
    parser.add_argument("xlsx", type=Path)
    parser.add_argument("md", type=Path)
    parser.add_argument("--title", default=None)
    args = parser.parse_args()

    wb = load_workbook(args.xlsx, data_only=True)
    title = args.title or args.xlsx.stem
    lines = [
        f"# {title}",
        "",
        f"Источник: `{args.xlsx.name}`. Таблица сгенерирована; при изменении XLSX пересобрать.",
        "",
    ]

    for ws in wb.worksheets:
        lines.append(f"## {ws.title}")
        lines.append("")
        rows = list(ws.iter_rows())
        if not rows:
            lines.append("*Пустой лист.*")
            lines.append("")
            continue
        columns = max(len(row) for row in rows)
        header = [fmt(cell) for cell in rows[0]] + [""] * (columns - len(rows[0]))
        lines.append("| " + " | ".join(header) + " |")
        lines.append("|" + "|".join(["---"] * columns) + "|")
        for row in rows[1:]:
            values = [fmt(cell) for cell in row] + [""] * (columns - len(row))
            lines.append("| " + " | ".join(values) + " |")
        lines.append("")

    lines += ["---", "[[00_Главная|← Главная]]", ""]
    args.md.parent.mkdir(parents=True, exist_ok=True)
    args.md.write_text("\n".join(lines), encoding="utf-8")
    print(f"Готово: {args.md} (листов: {len(wb.sheetnames)})")


if __name__ == "__main__":
    main()
