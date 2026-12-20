#!/usr/bin/env python3
"""Сборка линейных схем в SVG и PNG по JSON-описанию.

Использование:
    python3 scripts/build_scheme.py схема.json документация/схемы
    python3 scripts/build_scheme.py схема.json документация/схемы --scale 2

Формат JSON:
{
  "diagrams": [
    {
      "name": "Гр5_кухня_розетки",
      "title": "Гр5 — Кухня, рабочая зона",
      "subtitle": "QF5 16A · QD2 30 мА · 3×2,5 · 8 розеток",
      "nodes": [
        {"id": "QF5", "label": "QF5\n16A", "kind": "qf"},
        {"id": "K5", "label": "К5\nкоробка", "kind": "box"}
      ],
      "edges": [["QF5", "K5"]]
    }
  ]
}

Типы узлов: qf, rcd, box, block, point, note.
SVG пишется напрямую, PNG снимается Chrome headless в масштабе --scale.
"""

from __future__ import annotations

import argparse
import html
import json
import shutil
import subprocess
import tempfile
import textwrap
from pathlib import Path

CHROME = "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"

NODE_W = 210
NODE_H = 64
LINE_H = 20
GAP_Y = 28
GAP_X = 80
MARGIN = 40
TOP = 100
BOTTOM = 50

STYLES = {
    "qf":    ("#E8F0FE", "#1F4E79", "#1F4E79", 2.0),
    "rcd":   ("#E6F4EA", "#1E7B34", "#14532D", 2.0),
    "box":   ("#FFF4E5", "#B26A00", "#7A4A00", 2.0),
    "block": ("#FFF8E1", "#C9A227", "#6B4F00", 2.6),
    "point": ("#F5F5F5", "#7A828A", "#222222", 2.0),
    "note":  ("#FDECEA", "#B00020", "#7A0016", 2.0),
}


def split_label(label: str) -> list[str]:
    return [part.strip() for part in label.replace("<br/>", "\n").replace("<br>", "\n").split("\n")]


def node_height(label: str) -> int:
    return NODE_H + LINE_H * (len(split_label(label)) - 1)


def layout(nodes: list[dict], edges: list[list[str]]) -> tuple[dict, dict, int, int, int]:
    order = [n["id"] for n in nodes]
    by_id = {n["id"]: n for n in nodes}
    adj: dict[str, list[str]] = {nid: [] for nid in order}
    indeg: dict[str, int] = {nid: 0 for nid in order}
    for src, dst in edges:
        if src not in by_id or dst not in by_id:
            raise SystemExit(f"Ребро ссылается на неизвестный узел: {src} -> {dst}")
        adj[src].append(dst)
        indeg[dst] += 1

    # Топологическая сортировка + самая длинная цепочка = слой.
    from collections import deque
    q = deque(nid for nid in order if indeg[nid] == 0)
    depth = {nid: 0 for nid in order}
    seen = 0
    while q:
        u = q.popleft()
        seen += 1
        for v in adj[u]:
            depth[v] = max(depth[v], depth[u] + 1)
            indeg[v] -= 1
            if indeg[v] == 0:
                q.append(v)
    if seen != len(order):
        raise SystemExit("В графе есть цикл — схема должна быть направленным ациклическим графом")

    layers: dict[int, list[str]] = {}
    for nid in order:
        layers.setdefault(depth[nid], []).append(nid)

    max_depth = max(layers)
    layer_heights = {
        d: sum(node_height(by_id[nid]["label"]) for nid in ids) + GAP_Y * (len(ids) - 1)
        for d, ids in layers.items()
    }
    max_layer_h = max(layer_heights.values())

    width = MARGIN * 2 + NODE_W + max_depth * (NODE_W + GAP_X)
    height = TOP + max_layer_h + BOTTOM

    pos: dict[str, tuple[int, int, int]] = {}
    for d, ids in layers.items():
        y = TOP + (max_layer_h - layer_heights[d]) // 2
        for nid in ids:
            h = node_height(by_id[nid]["label"])
            x = MARGIN + d * (NODE_W + GAP_X)
            pos[nid] = (x, y, h)
            y += h + GAP_Y
    return by_id, pos, width, height, max_depth


def render_svg(spec: dict) -> tuple[str, int, int]:
    by_id, pos, width, height, _ = layout(spec["nodes"], spec["edges"])
    title = html.escape(spec.get("title", ""))
    subtitle = html.escape(spec.get("subtitle", ""))

    caption = spec.get(
        "caption",
        "Схема электрическая. Трассы и длины — по факту, требуют замера.",
    )
    max_chars = max(24, int((width - 2 * MARGIN) / 6.2))
    caption_lines = textwrap.wrap(caption, width=max_chars) or [caption]
    base_y = height - 18
    height += (len(caption_lines) - 1) * 16

    parts: list[str] = []
    parts.append(
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" '
        f'viewBox="0 0 {width} {height}">'
    )
    parts.append('<defs>'
                 '<marker id="arrow" markerWidth="10" markerHeight="8" refX="9" refY="4" '
                 'orient="auto" markerUnits="strokeWidth">'
                 '<path d="M0,0 L10,4 L0,8 z" fill="#44546A"/></marker>'
                 '</defs>')
    parts.append(f'<rect width="{width}" height="{height}" fill="#FFFFFF"/>')
    parts.append(f'<text x="{MARGIN}" y="36" font-family="Helvetica, Arial, sans-serif" '
                 f'font-size="24" font-weight="700" fill="#1F2A37">{title}</text>')
    parts.append(f'<text x="{MARGIN}" y="62" font-family="Helvetica, Arial, sans-serif" '
                 f'font-size="15" fill="#5B6770">{subtitle}</text>')
    parts.append(f'<line x1="{MARGIN}" y1="78" x2="{width - MARGIN}" y2="78" '
                 f'stroke="#E1E4E8" stroke-width="1"/>')

    # Сначала рёбра — под узлами.
    for src, dst in spec["edges"]:
        sx, sy0, sh = pos[src]
        tx, ty0, th = pos[dst]
        sx += NODE_W
        sy = sy0 + sh // 2
        ty = ty0 + th // 2
        mid = sx + 42
        if sy == ty:
            points = f"{sx},{sy} {tx},{ty}"
        else:
            points = f"{sx},{sy} {mid},{sy} {mid},{ty} {tx},{ty}"
        parts.append(f'<polyline points="{points}" fill="none" stroke="#44546A" '
                     f'stroke-width="1.6" marker-end="url(#arrow)"/>')

    for node in spec["nodes"]:
        nid = node["id"]
        x, y, h = pos[nid]
        fill, stroke, color, sw = STYLES.get(node.get("kind", "point"), STYLES["point"])
        parts.append(f'<rect x="{x}" y="{y}" width="{NODE_W}" height="{h}" rx="10" '
                     f'fill="{fill}" stroke="{stroke}" stroke-width="{sw}"/>')
        lines = split_label(node["label"])
        font_weight = "600" if node.get("kind") in ("qf", "rcd") else "400"
        cx = x + NODE_W // 2
        start_y = y + h // 2 - (len(lines) - 1) * LINE_H // 2 + 5
        parts.append(f'<text x="{cx}" y="{start_y}" font-family="Helvetica, Arial, sans-serif" '
                     f'font-size="16" font-weight="{font_weight}" fill="{color}" '
                     f'text-anchor="middle">')
        for i, line in enumerate(lines):
            dy = 0 if i == 0 else LINE_H
            parts.append(f'<tspan x="{cx}" dy="{dy}">{html.escape(line)}</tspan>')
        parts.append('</text>')

    for i, line in enumerate(caption_lines):
        parts.append(f'<text x="{MARGIN}" y="{base_y + i * 16}" '
                     f'font-family="Helvetica, Arial, sans-serif" font-size="12" fill="#7A828A">'
                     f'{html.escape(line)}</text>')
    parts.append('</svg>')
    return "\n".join(parts), width, height


def render_png(svg_path: Path, png_path: Path, width: int, height: int, scale: int, profile: Path) -> None:
    if not Path(CHROME).exists():
        raise SystemExit(f"Chrome не найден: {CHROME}")
    cmd = [
        CHROME,
        "--headless=new",
        "--disable-gpu",
        "--hide-scrollbars",
        "--no-first-run",
        "--disable-extensions",
        f"--user-data-dir={profile}",
        f"--force-device-scale-factor={scale}",
        f"--screenshot={png_path}",
        f"--window-size={width},{height}",
        svg_path.resolve().as_uri(),
    ]
    subprocess.run(cmd, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=90)
    if not png_path.exists() or png_path.stat().st_size < 1000:
        raise SystemExit(f"PNG не создан: {png_path}")


def main() -> None:
    parser = argparse.ArgumentParser(description="Схемы в SVG и PNG по JSON")
    parser.add_argument("spec", type=Path, help="JSON с диаграммами")
    parser.add_argument("out", type=Path, help="папка для SVG/PNG")
    parser.add_argument("--scale", type=int, default=2, help="масштаб PNG (по умолчанию 2)")
    args = parser.parse_args()

    data = json.loads(args.spec.read_text(encoding="utf-8"))
    diagrams = data.get("diagrams")
    if not diagrams:
        raise SystemExit("В JSON нет ключа diagrams")

    args.out.mkdir(parents=True, exist_ok=True)
    profile = Path(tempfile.mkdtemp(prefix="scheme-chrome-"))
    try:
        for spec in diagrams:
            name = spec.get("name") or "схема"
            svg, width, height = render_svg(spec)
            svg_path = args.out / f"{name}.svg"
            png_path = args.out / f"{name}.png"
            svg_path.write_text(svg, encoding="utf-8")
            render_png(svg_path, png_path, width, height, args.scale, profile)
            print(f"{name}: {width}×{height}, SVG + PNG {width * args.scale}×{height * args.scale}")
    finally:
        shutil.rmtree(profile, ignore_errors=True)


if __name__ == "__main__":
    main()
