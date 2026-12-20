#!/usr/bin/env python3
"""Цветная схема щита ЩР-1 в стиле монтажной схемы.

Использование:
    python3 scripts/build_panel_scheme.py документация/схемы --scale 2

Результат: ЩР-1_однолинейная.svg и .png.
Цвета проводников — по комплектации: ПуГВнг(А)-LS 1×6
чёрный (L), синий (N), жёлто-зелёный (PE).
PNG снимается Chrome headless (функция из build_scheme.py).
"""

from __future__ import annotations

import argparse
import html
import shutil
import tempfile
import textwrap
from pathlib import Path

from build_scheme import render_png

# --- палитра -------------------------------------------------------------
BLACK = "#1A1A1A"      # L, ПуГВнг чёрный
BLUE = "#1F5FBF"       # N, ПуГВнг синий
PE_GREEN = "#2E8B57"   # PE, основа
PE_YELLOW = "#F2C200"  # PE, маркерная штриховка

GRID = "#E1E6EB"
DEV_FILL = "#F2F5F8"
DEV_STROKE = "#2B2B2B"
PLATE_FILL = "#FFFFFF"
PLATE_STROKE = "#C3CDD8"
NOTES_FILL = "#F8FAFC"
NOTES_STROKE = "#DCE3EA"
MUTED = "#5B6770"
WARN = "#B00020"

# --- геометрия -----------------------------------------------------------
W = 1330
H = 1450
M = 40

BUS_X_END_BLACK = 1260
BUS_X_END_BLUE = 1272
BUS_X_END_PE = 1248
BUS_X_LEFT = 340

QF_W = 64
QF_H = 84
QF_STEP = 108
QF_X0 = 420
COL_N_OFF = 42
COL_PE_OFF = 54
PLATE_W = 100
PLATE_H = 68

# Блок A: шины 620/655/690, автоматы 725, кабель 895, подписи 901
# Блок B: шины 1010/1045/1080, автоматы 1115, кабель 1285, подписи 1291

GROUPS = [
    ("Гр1", "QF1", "10 A", "Освещение кухни", "3×1,5"),
    ("Гр2", "QF2", "10 A", "Освещение комнат", "3×1,5"),
    ("Гр3", "QF3", "10 A", "Освещение с/у", "3×1,5"),
    ("Гр4", "QF4", "6 A", "Над входной дверью", "3×1,5"),
    ("Гр5", "QF5", "16 A", "Розетки кухни", "3×2,5"),
    ("Гр6", "QF6", "16 A", "Варочная панель", "3×4"),
    ("Гр7", "QF7", "16 A", "Духовой шкаф", "3×4"),
    ("Гр8", "QF8", "16 A", "СВЧ", "3×2,5"),
    ("Гр9", "QF9", "16 A", "Холодильник/ПММ", "3×2,5"),
    ("Гр10", "QF10", "16 A", "ТВ, диван", "3×2,5"),
    ("Гр11", "QF11", "16 A", "Спальня", "3×2,5"),
    ("Гр12", "QF12", "16 A", "Стол", "3×2,5"),
    ("Гр13", "QF13", "16 A", "Прихожая, пылесос", "3×2,5"),
    ("Гр14", "QF14", "6 A", "Подсветка шкафов", "3×1,5"),
    ("Гр16", "QF16", "16 A", "Санузел", "3×2,5"),
    ("Гр17", "QF17", "16 A", "Кондиционер", "3×2,5"),
]

NOTES = [
    "Ввод: 1 фаза 230 В, Q1 C40, кабель 3×10, 9,2 кВт, система TN-C-S.",
    "QD1 — противопожарное УЗО 100 мА, тип A-S, селективно к QD2 30 мА.",
    "QD2 — одно УЗО 30 мА, тип A, на все активные группы (16).",
    "QV1 — реле напряжения РН-240Т, 40 А; после QD1, до QD2.",
    "Корпус Ruvinil TUSO 36 (3×12): занято 24 модуля, резерв 12 (33 %).",
    "Сечения: 3×1,5 — 6/10 А; 3×2,5 — 16 А; 3×4 — 16 А (варочная, духовка); ввод 3×10 — 40 А.",
    "Гр15 объединена с Гр16, QF15 не устанавливается.",
    "Трассы и длины кабелей — по факту, требуют замера; потеря напряжения не более 5 %.",
]

WARNING = "Стояк C65 на 4 электрические квартиры недостаточен — зона УК."


def esc(text: str) -> str:
    return html.escape(text)


def points_attr(points: list[tuple[float, float]]) -> str:
    return " ".join(f"{x},{y}" for x, y in points)


def polyline(points: list[tuple[float, float]], color: str, width: float = 2.8) -> str:
    return (f'<polyline points="{points_attr(points)}" fill="none" stroke="{color}" '
            f'stroke-width="{width}" stroke-linejoin="round" stroke-linecap="round"/>')


def pe_line(points: list[tuple[float, float]], width: float = 3.2) -> list[str]:
    """PE: зелёная жила с жёлтой штриховкой."""
    return [
        polyline(points, PE_GREEN, width),
        f'<polyline points="{points_attr(points)}" fill="none" stroke="{PE_YELLOW}" '
        f'stroke-width="{width}" stroke-dasharray="7 7" stroke-linejoin="round" '
        f'stroke-linecap="round"/>',
    ]


def dot(x: float, y: float, color: str) -> str:
    return f'<circle cx="{x}" cy="{y}" r="4.6" fill="{color}"/>'


def block(x: float, y: float, w: float, h: float, lines: list[str]) -> str:
    cx = x + w / 2
    parts = [
        f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="7" '
        f'fill="{DEV_FILL}" stroke="{DEV_STROKE}" stroke-width="1.8"/>'
    ]
    sizes = [15.5] + [12] * (len(lines) - 1)
    total = sum(sizes) + 4 * (len(lines) - 1)
    ty = y + h / 2 - total / 2 + sizes[0] * 0.8
    for i, (txt, fs) in enumerate(zip(lines, sizes)):
        weight = "700" if i == 0 else "400"
        parts.append(
            f'<text x="{cx}" y="{ty}" font-family="Helvetica, Arial, sans-serif" '
            f'font-size="{fs}" font-weight="{weight}" fill="#1F2A37" '
            f'text-anchor="middle">{esc(txt)}</text>'
        )
        ty += fs + 4
    return "\n".join(parts)


def terminal(x: float, y: float) -> str:
    return (f'<circle cx="{x}" cy="{y}" r="3.4" fill="#FFFFFF" '
            f'stroke="{DEV_STROKE}" stroke-width="1.4"/>')


def plate(x: float, y: float, group: str, name: str, spec: str) -> str:
    cx = x + PLATE_W / 2
    parts = [
        f'<rect x="{x}" y="{y}" width="{PLATE_W}" height="{PLATE_H}" rx="6" '
        f'fill="{PLATE_FILL}" stroke="{PLATE_STROKE}" stroke-width="1.3"/>',
        f'<text x="{cx}" y="{y + 19}" font-family="Helvetica, Arial, sans-serif" '
        f'font-size="13" font-weight="700" fill="#1F2A37" text-anchor="middle">{esc(group)}</text>',
        f'<text x="{cx}" y="{y + 36}" font-family="Helvetica, Arial, sans-serif" '
        f'font-size="10" fill="#2B3B4A" text-anchor="middle">{esc(name)}</text>',
        f'<text x="{cx}" y="{y + 54}" font-family="Helvetica, Arial, sans-serif" '
        f'font-size="10.5" font-weight="600" fill="{MUTED}" text-anchor="middle">{esc(spec)}</text>',
    ]
    return "\n".join(parts)


def text(x: float, y: float, s: str, size: float, color: str = "#1F2A37",
         weight: str = "400", anchor: str = "start") -> str:
    return (f'<text x="{x}" y="{y}" font-family="Helvetica, Arial, sans-serif" '
            f'font-size="{size}" font-weight="{weight}" fill="{color}" '
            f'text-anchor="{anchor}">{esc(s)}</text>')


def input_chain() -> list[str]:
    """Ввод, Q1, QD1, QV1, QD2 и шины L/N/PE."""
    xl, xn, xpe = 150, 200, 240
    parts: list[str] = []

    # Ввод 3×10
    parts.append(polyline([(xl, 96), (xl, 140)], BLACK))
    parts.append(polyline([(xn, 96), (xn, 140)], BLUE))
    parts.extend(pe_line([(xpe, 96), (xpe, 120), (62, 120), (62, 620),
                          (BUS_X_END_PE, 620), (BUS_X_END_PE, 1010),
                          (BUS_X_LEFT, 1010)]))
    parts.append(text(268, 112, "Ввод 1-ф 230 В · 3×10", 12.5, weight="600"))
    parts.append(text(268, 130, "C40 · 9,2 кВт · TN-C-S", 11.5, MUTED))

    # Q1
    parts.append(block(100, 140, 150, 90, ["Q1 · ввод", "C40 · 2P", "40 А"]))
    # QD1
    parts.append(polyline([(xl, 230), (xl, 256)], BLACK))
    parts.append(polyline([(xn, 230), (xn, 256)], BLUE))
    parts.append(block(90, 256, 170, 90, ["QD1 · УЗО", "63 А / 100 мА", "тип A-S"]))
    # QV1
    parts.append(polyline([(xl, 346), (xl, 372)], BLACK))
    parts.append(polyline([(xn, 346), (xn, 372)], BLUE))
    parts.append(block(100, 372, 150, 90, ["QV1 · РН-240Т", "реле напряжения", "2M"]))
    # QD2
    parts.append(polyline([(xl, 462), (xl, 488)], BLACK))
    parts.append(polyline([(xn, 462), (xn, 488)], BLUE))
    parts.append(block(90, 488, 170, 90, ["QD2 · УЗО", "40 А / 30 мА", "тип A · все группы"]))

    # QD2 -> шины блока A (и далее одним проводом на блок B)
    parts.append(polyline([(xl, 578), (xl, 655), (BUS_X_END_BLACK, 655),
                           (BUS_X_END_BLACK, 1045), (BUS_X_LEFT, 1045)], BLACK, 4.6))
    parts.append(polyline([(xn, 578), (xn, 690), (BUS_X_END_BLUE, 690),
                           (BUS_X_END_BLUE, 1080), (BUS_X_LEFT, 1080)], BLUE, 4.6))

    # Подписи шин
    parts.append(text(74, 610, "Шина PE", 12, PE_GREEN, weight="700"))
    parts.append(text(274, 646, "Шина L", 12, BLACK, weight="700"))
    parts.append(text(214, 712, "Шина N", 12, BLUE, weight="700"))

    # Клеммы аппаратов
    for x in (xl, xn):
        for y in (140, 230, 256, 346, 372, 462, 488, 578):
            parts.append(terminal(x, y))
    return parts


def group_block(items: list[tuple[str, str, str, str, str]],
                bus_pe: float, bus_l: float, bus_n: float,
                qf_y: float, wire_end: float, plate_y: float) -> list[str]:
    parts: list[str] = []
    for i, (group, qf, amp, name, cable) in enumerate(items):
        cx = QF_X0 + i * QF_STEP
        left = cx - QF_W / 2

        parts.append(polyline([(cx, bus_l), (cx, qf_y)], BLACK))
        parts.append(polyline([(cx, qf_y + QF_H), (cx, wire_end)], BLACK))
        parts.append(polyline([(cx + COL_N_OFF, bus_n), (cx + COL_N_OFF, wire_end)], BLUE))
        parts.extend(pe_line([(cx + COL_PE_OFF, bus_pe), (cx + COL_PE_OFF, wire_end)]))

        parts.append(dot(cx, bus_l, BLACK))
        parts.append(dot(cx + COL_N_OFF, bus_n, BLUE))
        parts.append(dot(cx + COL_PE_OFF, bus_pe, PE_GREEN))

        parts.append(block(left, qf_y, QF_W, QF_H, [qf, amp]))
        parts.append(plate(left - (PLATE_W - QF_W) / 2, plate_y, group, name, cable))
    return parts


def notes_block() -> list[str]:
    x, y, w, h = 430, 110, 820, 380
    parts = [
        f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="8" '
        f'fill="{NOTES_FILL}" stroke="{NOTES_STROKE}" stroke-width="1.3"/>',
        text(x + 22, y + 32, "Примечания", 16, weight="700"),
    ]
    ty = y + 64
    for i, note in enumerate(NOTES, 1):
        lines = textwrap.wrap(note, width=92) or [note]
        parts.append(text(x + 22, ty, f"{i}.", 13, MUTED, weight="700"))
        for line in lines:
            parts.append(text(x + 44, ty, line, 13))
            ty += 20
        ty += 9
    parts.append(text(x + 22, y + h - 16, WARNING, 13, WARN, weight="700"))
    return parts


def build_svg() -> tuple[str, int, int]:
    parts: list[str] = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" '
        f'viewBox="0 0 {W} {H}">',
        f'<rect width="{W}" height="{H}" fill="#FFFFFF"/>',
        text(M, 36, "ЩР-1 — схема электрическая соединений", 23, weight="700"),
        text(M, 61, "Квартирный щит · Ruvinil TUSO 36 (3×12) · 16 активных групп · "
                    "24 из 36 модулей занято", 13, MUTED),
        f'<line x1="{M}" y1="78" x2="{W - M}" y2="78" stroke="{GRID}" stroke-width="1"/>',
    ]

    parts.extend(notes_block())
    parts.extend(input_chain())
    parts.extend(group_block(GROUPS[:8], 620, 655, 690, 725, 895, 901))
    parts.extend(group_block(GROUPS[8:], 1010, 1045, 1080, 1115, 1285, 1291))

    parts.append(text(M, 1390, "Проводники: L — ПуГВнг(А)-LS чёрный · N — ПуГВнг(А)-LS синий · "
                               "PE — ПуГВнг(А)-LS жёлто-зелёный (зелёный с жёлтой штриховкой).", 11.5, MUTED))
    parts.append(text(M, 1408, "PE — от ввода напрямую, не через УЗО. Все группы — за QD2 30 мА. "
                               "Гр15 объединена с Гр16 (QF15 не устанавливается).", 11.5, MUTED))
    parts.append(text(M, 1426, "Точки — электрическое соединение. Трассы и длины кабелей — "
                               "по факту, требуют замера.", 11.5, MUTED))
    parts.append(text(W - M, 1426, "Лист 1 из 1", 11.5, MUTED, anchor="end"))
    parts.append("</svg>")
    return "\n".join(parts), W, H


def main() -> None:
    parser = argparse.ArgumentParser(description="Цветная схема щита ЩР-1")
    parser.add_argument("out", type=Path, help="папка для SVG/PNG")
    parser.add_argument("--scale", type=int, default=2, help="масштаб PNG")
    args = parser.parse_args()

    args.out.mkdir(parents=True, exist_ok=True)
    svg, width, height = build_svg()
    svg_path = args.out / "ЩР-1_однолинейная.svg"
    png_path = args.out / "ЩР-1_однолинейная.png"
    svg_path.write_text(svg, encoding="utf-8")

    profile = Path(tempfile.mkdtemp(prefix="panel-chrome-"))
    try:
        render_png(svg_path, png_path, width, height, args.scale, profile)
    finally:
        shutil.rmtree(profile, ignore_errors=True)
    print(f"ЩР-1_однолинейная: {width}×{height}, PNG {width * args.scale}×{height * args.scale}")


if __name__ == "__main__":
    main()
