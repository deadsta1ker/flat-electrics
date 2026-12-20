#!/usr/bin/env python3
"""Однолинейная схема ЩР-1 по ГОСТ: рамка, основная надпись, таблица групп.

Использование:
    python3 scripts/build_panel_gost.py документация/схемы --scale 2

Лист A3 горизонтальный (420×297 мм), 4 px/мм, PNG ×2.
УГО упрощённые: контакт с расцепителем, УЗО с Δ, реле напряжения.
PNG снимается Chrome headless (render_png из build_scheme.py).
"""

from __future__ import annotations

import argparse
import html
import shutil
import tempfile
from pathlib import Path

from build_scheme import render_png

MM = 4  # px на мм
W_MM, H_MM = 420, 297
W, H = W_MM * MM, H_MM * MM

INK = "#000000"
FONT = "Helvetica, Arial, sans-serif"


def px(v: float) -> float:
    return v * MM


def esc(s: str) -> str:
    return html.escape(s)


def line(x1: float, y1: float, x2: float, y2: float, w: float = 0.35,
         color: str = INK, dash: str | None = None) -> str:
    d = f' stroke-dasharray="{dash}"' if dash else ""
    return (f'<line x1="{px(x1)}" y1="{px(y1)}" x2="{px(x2)}" y2="{px(y2)}" '
            f'stroke="{color}" stroke-width="{px(w)}"{d}/>')


def rect(x: float, y: float, w: float, h: float, sw: float = 0.35,
         fill: str = "none", color: str = INK) -> str:
    return (f'<rect x="{px(x)}" y="{px(y)}" width="{px(w)}" height="{px(h)}" '
            f'fill="{fill}" stroke="{color}" stroke-width="{px(sw)}"/>')


def txt(x: float, y: float, s: str, size: float, anchor: str = "start",
        weight: str = "400", color: str = INK) -> str:
    return (f'<text x="{px(x)}" y="{px(y)}" font-family="{FONT}" '
            f'font-size="{px(size)}" font-weight="{weight}" fill="{color}" '
            f'text-anchor="{anchor}">{esc(s)}</text>')


def dot(x: float, y: float, r: float = 0.5) -> str:
    return f'<circle cx="{px(x)}" cy="{px(y)}" r="{px(r)}" fill="{INK}"/>'


def switch(x: float, y1: float, y2: float) -> list[str]:
    """Однолинейный символ коммутационного аппарата между y1 и y2."""
    ym = (y1 + y2) / 2
    parts = [
        line(x, y1, x, ym - 2.2),
        dot(x, ym - 2.2, 0.45),
        line(x, ym + 2.2, x + 3.2, ym - 1.7),
        line(x + 3.2, ym - 1.7, x + 4.0, ym - 2.7),
        line(x, ym + 2.2, x, y2),
    ]
    return parts


def release(x: float, ym: float) -> list[str]:
    """Тепловой расцепитель — малый квадрат слева от контакта с выноской."""
    return [
        rect(x - 4.6, ym - 1.2, 2.2, 2.2, sw=0.3, fill="#FFFFFF"),
        line(x - 2.4, ym, x, ym, w=0.3),
    ]


def device(x: float, y: float, h: float, name: str, params: str,
           kind: str = "qf") -> list[str]:
    """Аппарат на вертикальной линии: контакт + маркер, подпись справа."""
    ym = y + h / 2
    parts = [rect(x - 9, y, 18, h, sw=0.45, fill="#FFFFFF")]
    parts.extend(switch(x, y + 0.8, y + h - 0.8))
    if kind == "qf":
        parts.extend(release(x, ym))
    elif kind == "rcd":
        parts.append(f'<circle cx="{px(x + 4.6)}" cy="{px(ym)}" r="{px(1.7)}" '
                     f'fill="#FFFFFF" stroke="{INK}" stroke-width="{px(0.3)}"/>')
        parts.append(txt(x + 4.6, ym + 0.9, "Δ", 2.1, anchor="middle"))
    elif kind == "relay":
        parts.append(txt(x + 4.6, ym + 0.9, "U", 2.4, anchor="middle"))
    parts.append(txt(x + 17, ym + 1.0, name, 2.8, weight="700"))
    parts.append(txt(x + 17, ym + 4.6, params, 2.5))
    return parts


def tap(x: float, y_from: float, y_to: float, crossings: list[float]) -> str:
    """Вертикальный отвод с обходами (дугами) горизонтальных шин."""
    r = 1.6
    d = [f"M {px(x)},{px(y_from)}"]
    for yc in sorted(crossings):
        d.append(f"L {px(x)},{px(yc - r)}")
        d.append(f"A {px(r)} {px(r)} 0 0 1 {px(x)},{px(yc + r)}")
    d.append(f"L {px(x)},{px(y_to)}")
    return (f'<path d="{" ".join(d)}" fill="none" stroke="{INK}" '
            f'stroke-width="{px(0.35)}"/>')


GROUPS = [
    ("Гр1", "Освещение кухни", "QF1", "C10", "3×1,5", "L1–L6, E1, E2; V2, V4"),
    ("Гр2", "Освещение гостиной, спальни, прихожей", "QF2", "C10", "3×1,5", "L7–L24, E5; V1, V5–V8"),
    ("Гр3", "Освещение санузла", "QF3", "C10", "3×1,5", "L25–L29, E6, M1; V3"),
    ("Гр4", "Освещение над входной дверью", "QF4", "C6", "3×1,5", "E7; управление из щита"),
    ("Гр5", "Розетки рабочей зоны кухни", "QF5", "C16", "3×2,5", "Р1–Р3, Р6, Р10"),
    ("Гр6", "Варочная панель AEG HRB32310CB", "QF6", "C16", "3×4", "Р4 (клеммник)"),
    ("Гр7", "Духовой шкаф", "QF7", "C16", "3×4", "Р5"),
    ("Гр8", "СВЧ", "QF8", "C16", "3×2,5", "Р9"),
    ("Гр9", "Холодильник, посудомоечная машина", "QF9", "C16", "3×2,5", "Р11, Р12"),
    ("Гр10", "Розетки зоны ТВ, блок над диваном", "QF10", "C16", "3×2,5", "Р7–Р8, Р13–Р14"),
    ("Гр11", "Розетки спальной зоны", "QF11", "C16", "3×2,5", "Р15–Р16"),
    ("Гр12", "Розетки рабочего места", "QF12", "C16", "3×2,5", "Р17–Р20, E4"),
    ("Гр13", "Розетки прихожей, пылесос", "QF13", "C16", "3×2,5", "Р21–Р25, Р29"),
    ("Гр14", "Подсветка шкафов", "QF14", "C6", "3×1,5", "E3, E8"),
    ("Гр16", "Санузел: стиральная, розетки, тёплый пол", "QF16", "C16", "3×2,5", "Р26–Р28, T1"),
    ("Гр17", "Кондиционер", "QF17", "C16", "3×2,5", "вывод по месту"),
]


def frame_and_title_block() -> list[str]:
    parts = [
        # Рамка: слева 20 мм, прочие 5 мм
        rect(20, 5, 395, 287, sw=0.7),
    ]
    # --- основная надпись, форма 1: 185×55 в правом нижнем углу
    x0, y0, w, h = 230, 237, 185, 55
    parts.append(rect(x0, y0, w, h, sw=0.7))
    # левый блок 65 мм
    xs = [230, 237, 247, 270, 285, 295]
    for x in xs[1:]:
        parts.append(line(x, y0, x, y0 + 55, w=0.3))
    for y in (242, 247, 252, 257, 262, 267, 272, 277, 282, 287):
        parts.append(line(230, y, 295, y, w=0.3))
    for x, label in zip((233.5, 242, 258.5, 277.5, 290),
                        ("Изм.", "Лист", "№ докум.", "Подп.", "Дата")):
        parts.append(txt(x, 240.2, label, 1.7, anchor="middle"))
    for i, label in enumerate(("Разраб.", "Пров.", "Т.контр.", "Н.контр.", "Утв.")):
        parts.append(txt(231.5, 245.3 + i * 5, label, 2.1))

    # правый блок 120 мм
    for y in (252, 267, 279, 287):
        parts.append(line(295, y, 415, y, w=0.3))
    for x in (335, 375):
        parts.append(line(x, 267, x, 287, w=0.3))

    parts.append(txt(355, 247.5, "ЭМ-17-01-Э0", 5.2, anchor="middle", weight="700"))
    parts.append(txt(298, 258.5, "ЩР-1. Схема электрическая", 3.4))
    parts.append(txt(298, 264.5, "однолинейная", 3.4))
    for x, label in ((297, "Лит."), (337, "Масса"), (377, "Масштаб")):
        parts.append(txt(x, 270.6, label, 1.7))
    parts.append(txt(297, 276.5, "1", 2.6))
    parts.append(txt(337, 276.5, "—", 2.6))
    parts.append(txt(377, 276.5, "1:1", 2.6))
    parts.append(txt(297, 282.6, "Лист", 1.7))
    parts.append(txt(337, 282.6, "Листов", 1.7))
    parts.append(txt(297, 286.8, "1", 2.6))
    parts.append(txt(337, 286.8, "1", 2.6))
    parts.append(txt(297, 289.9, "Электромонтаж квартиры", 2.2))
    return parts


def scheme() -> list[str]:
    xr_l, xr_n, xr_pe = 45, 51, 58
    bus_pe, bus_n, bus_l = 80, 86, 92
    parts: list[str] = []

    # Ввод
    parts.append(line(xr_l, 12, xr_l, 18))
    parts.append(line(xr_pe, 12, xr_pe, bus_pe))
    parts.append(txt(62, 13.2, "Ввод 1-ф 230 В, 50 Гц · 3×10 · 9,2 кВт", 2.6))

    # Аппараты на стояке
    parts.extend(device(xr_l, 18, 10, "Q1", "C40, 2P, 40 А", "qf"))
    parts.extend(device(xr_l, 32, 12, "QD1", "УЗО 100 мА, тип A-S", "rcd"))
    parts.extend(device(xr_l, 48, 10, "QV1", "РН-240Т, 40 А", "relay"))
    parts.extend(device(xr_l, 62, 12, "QD2", "УЗО 30 мА, тип A", "rcd"))

    # Стояк L и отвод N от QD2
    parts.append(line(xr_l, 28, xr_l, 32, w=0.5))
    parts.append(line(xr_l, 44, xr_l, 48, w=0.5))
    parts.append(line(xr_l, 58, xr_l, 62, w=0.5))
    parts.append(line(xr_l, 74, xr_l, bus_l, w=0.5))
    parts.append(line(xr_n, 74, xr_n, bus_n, w=0.5))

    # Шины
    parts.append(line(xr_pe, bus_pe, 408, bus_pe, w=0.7))
    parts.append(line(xr_n, bus_n, 408, bus_n, w=0.7))
    parts.append(line(xr_l, bus_l, 408, bus_l, w=0.9))
    parts.append(txt(61, 78.6, "PE", 2.4, weight="700"))
    parts.append(txt(54, 84.6, "N", 2.4, weight="700"))
    parts.append(txt(47, 90.6, "L", 2.4, weight="700"))

    # Группы
    x0, step = 63, 22.4
    for i, (group, _name, qf, rating, cable, _pts) in enumerate(GROUPS):
        cx = x0 + i * step
        parts.append(line(cx, bus_l, cx, 100, w=0.5))
        parts.extend(switch(cx, 100, 108))
        parts.extend(release(cx, 104))
        parts.append(line(cx, 108, cx, 128, w=0.5))
        parts.append(tap(cx + 3.5, bus_n, 128, [bus_l]))
        parts.append(tap(cx + 7, bus_pe, 128, [bus_n, bus_l]))
        parts.append(dot(cx, bus_l))
        parts.append(dot(cx + 3.5, bus_n))
        parts.append(dot(cx + 7, bus_pe))
        parts.append(txt(cx - 2.5, 98.6, qf, 2.4, anchor="end", weight="700"))
        parts.append(txt(cx - 2.5, 112.4, rating, 2.4, anchor="end"))
        parts.append(txt(cx, 133, group, 2.5, anchor="middle", weight="700"))
        parts.append(txt(cx, 137.6, cable, 2.4, anchor="middle"))
    return parts


def group_table() -> list[str]:
    x0, x1 = 25, 410
    top, head_h, row_h = 145, 8, 4.6
    cols = [x0, 33, 47, 137, 157, 167, 181, 195, x1]
    heads = ["№", "Группа", "Назначение", "Аппарат", "Iном, А", "Кабель", "УЗО",
             "Точки / примечание"]
    bottom = top + head_h + row_h * len(GROUPS)
    parts: list[str] = [
        txt(25, 142.5, "Таблица групп ЩР-1", 3.2, weight="700"),
        rect(x0, top, x1 - x0, bottom - top, sw=0.7),
    ]
    for x in cols[1:-1]:
        parts.append(line(x, top, x, bottom, w=0.3))
    parts.append(line(x0, top + head_h, x1, top + head_h, w=0.5))
    for i, head in enumerate(heads):
        parts.append(txt((cols[i] + cols[i + 1]) / 2, top + 5.4, head, 2.4,
                         anchor="middle", weight="700"))
    for i, (group, name, qf, rating, cable, pts) in enumerate(GROUPS):
        y = top + head_h + i * row_h
        if i:
            parts.append(line(x0, y, x1, y, w=0.3))
        cy = y + 3.1
        parts.append(txt((cols[0] + cols[1]) / 2, cy, str(i + 1), 2.3, anchor="middle"))
        parts.append(txt(cols[1] + 2, cy, group, 2.3, weight="700"))
        parts.append(txt(cols[2] + 2, cy, name, 2.3))
        parts.append(txt(cols[3] + 2, cy, qf, 2.3))
        parts.append(txt((cols[4] + cols[5]) / 2, cy, rating[1:], 2.3, anchor="middle"))
        parts.append(txt(cols[5] + 2, cy, cable, 2.3))
        parts.append(txt(cols[6] + 2, cy, "QD2", 2.3))
        parts.append(txt(cols[7] + 2, cy, pts, 2.3))

    parts.append(txt(25, 231.8,
                     "Примечание. Все групповые линии трёхпроводные: L; N — от шины N после QD2; "
                     "PE — от шины PE, не через УЗО.", 2.3))
    parts.append(txt(25, 235.8,
                     "Гр15 объединена с Гр16, QF15 не устанавливается. Длины кабелей — "
                     "по факту, требуют замера.", 2.3))
    return parts


def build_svg() -> tuple[str, int, int]:
    parts = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" '
        f'viewBox="0 0 {W} {H}">',
        f'<rect width="{W}" height="{H}" fill="#FFFFFF"/>',
    ]
    parts.extend(frame_and_title_block())
    parts.extend(scheme())
    parts.extend(group_table())
    parts.append("</svg>")
    return "\n".join(parts), W, H


def main() -> None:
    parser = argparse.ArgumentParser(description="Однолинейная схема ЩР-1 по ГОСТ")
    parser.add_argument("out", type=Path, help="папка для SVG/PNG")
    parser.add_argument("--scale", type=int, default=2, help="масштаб PNG")
    args = parser.parse_args()

    args.out.mkdir(parents=True, exist_ok=True)
    svg, width, height = build_svg()
    svg_path = args.out / "ЩР-1_однолинейная_ГОСТ.svg"
    png_path = args.out / "ЩР-1_однолинейная_ГОСТ.png"
    svg_path.write_text(svg, encoding="utf-8")

    profile = Path(tempfile.mkdtemp(prefix="panel-gost-"))
    try:
        render_png(svg_path, png_path, width, height, args.scale, profile)
    finally:
        shutil.rmtree(profile, ignore_errors=True)
    print(f"ЩР-1_однолинейная_ГОСТ: {width}×{height}, PNG {width * args.scale}×{height * args.scale}")


if __name__ == "__main__":
    main()
