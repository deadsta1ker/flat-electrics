#!/usr/bin/env python3
"""Сборка XLSX из JSON-описания.

Использование:
    python3 scripts/build_xlsx.py описание.json результат.xlsx

Формат JSON:
{
  "sheets": [
    {
      "name": "Группы",
      "columns": [
        {"header": "№", "width": 8},
        {"header": "Pрасч, Вт", "width": 12, "number_format": "0"}
      ],
      "rows": [["Гр1", 1800]],
      "freeze": "A2",
      "autofilter": true
    }
  ]
}

Пример — шаблоны/пример_xlsx.json.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

from openpyxl import Workbook
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter
from openpyxl.worksheet.properties import PageSetupProperties
from openpyxl.worksheet.worksheet import Worksheet

HEADER_FILL = PatternFill("solid", fgColor="1F4E79")
HEADER_FONT = Font(bold=True, color="FFFFFF", size=11)
BODY_FONT = Font(size=11)
THIN = Side(style="thin", color="BFBFBF")
BORDER = Border(left=THIN, right=THIN, top=THIN, bottom=THIN)
WRAP = Alignment(vertical="top", wrap_text=True)
CENTER = Alignment(horizontal="center", vertical="center", wrap_text=True)


def load_spec(path: Path) -> dict:
    with path.open(encoding="utf-8") as fh:
        data = json.load(fh)
    if not isinstance(data, dict) or not data.get("sheets"):
        raise SystemExit("В JSON нет ключа sheets со списком листов")
    return data


def build_sheet(ws: Worksheet, spec: dict) -> None:
    columns = spec.get("columns") or []
    rows = spec.get("rows") or []
    if not columns:
        raise SystemExit(f"Лист «{spec.get('name')}»: не заданы columns")

    for idx, col in enumerate(columns, start=1):
        cell = ws.cell(row=1, column=idx, value=col.get("header", ""))
        cell.fill = HEADER_FILL
        cell.font = HEADER_FONT
        cell.alignment = CENTER
        cell.border = BORDER
        width = col.get("width")
        if not width and col.get("header"):
            width = min(max(len(str(col["header"])) + 4, 10), 50)
        if width:
            ws.column_dimensions[get_column_letter(idx)].width = width

    for r_idx, row in enumerate(rows, start=2):
        for c_idx, value in enumerate(row, start=1):
            cell = ws.cell(row=r_idx, column=c_idx, value=value)
            cell.font = BODY_FONT
            cell.border = BORDER
            cell.alignment = WRAP
            if c_idx - 1 < len(columns):
                fmt = columns[c_idx - 1].get("number_format")
                if fmt:
                    cell.number_format = fmt

    ws.row_dimensions[1].height = 30
    ws.freeze_panes = spec.get("freeze", "A2")

    last_col = get_column_letter(max(len(columns), 1))
    last_row = len(rows) + 1
    if spec.get("autofilter", True) and rows:
        ws.auto_filter.ref = f"A1:{last_col}{last_row}"

    ws.page_setup.orientation = "landscape"
    ws.page_setup.fitToWidth = 1
    ws.page_setup.fitToHeight = 0
    ws.sheet_properties.pageSetUpPr = PageSetupProperties(fitToPage=True)
    ws.print_title_rows = "1:1"


def main() -> None:
    if len(sys.argv) != 3:
        raise SystemExit("Использование: build_xlsx.py описание.json результат.xlsx")
    src, dst = Path(sys.argv[1]), Path(sys.argv[2])
    data = load_spec(src)

    wb = Workbook()
    wb.remove(wb.active)

    for spec in data["sheets"]:
        name = str(spec.get("name") or "Лист")[:31]
        ws = wb.create_sheet(title=name)
        build_sheet(ws, spec)

    if not wb.sheetnames:
        raise SystemExit("Ни одного листа не создано")

    dst.parent.mkdir(parents=True, exist_ok=True)
    wb.save(dst)
    print(f"Готово: {dst} (листов: {len(wb.sheetnames)})")


if __name__ == "__main__":
    main()
