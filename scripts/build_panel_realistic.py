#!/usr/bin/env python3
"""Реалистичные иллюстрации аппаратов ЩР-1 для инструкции 10.

Создаёт SVG-исходники и PNG без внешних Python-зависимостей.
PNG рендерится штатным Chrome headless через build_scheme.render_png.

Запуск из корня проекта:
    python3 scripts/build_panel_realistic.py
"""

from __future__ import annotations

import html
import math
import random
import tempfile
from pathlib import Path

from build_scheme import render_png

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "документация" / "схемы"
WORK = ROOT / "рабочие"


def esc(value: str) -> str:
    return html.escape(value, quote=True)


def text(x: float, y: float, value: str, size: float = 20,
         fill: str = "#25292d", weight: int = 400, anchor: str = "start",
         extra: str = "") -> str:
    return (f'<text x="{x}" y="{y}" font-family="Arial, Helvetica, sans-serif" '
            f'font-size="{size}" font-weight="{weight}" fill="{fill}" '
            f'text-anchor="{anchor}" {extra}>{esc(value)}</text>')


def defs() -> str:
    return r'''
<defs>
  <linearGradient id="wall" x1="0" y1="0" x2="0.9" y2="1">
    <stop offset="0" stop-color="#e5e7e8"/><stop offset="0.45" stop-color="#cdd1d3"/>
    <stop offset="1" stop-color="#aeb4b8"/>
  </linearGradient>
  <linearGradient id="backplate" x1="0" y1="0" x2="1" y2="1">
    <stop offset="0" stop-color="#f4f5f5"/><stop offset="0.35" stop-color="#d7dbdd"/>
    <stop offset="0.7" stop-color="#f0f1f1"/><stop offset="1" stop-color="#b9bec1"/>
  </linearGradient>
  <linearGradient id="rail" x1="0" y1="0" x2="0" y2="1">
    <stop offset="0" stop-color="#777f85"/><stop offset="0.12" stop-color="#f8fafb"/>
    <stop offset="0.28" stop-color="#c3c9cd"/><stop offset="0.52" stop-color="#8e969c"/>
    <stop offset="0.72" stop-color="#e7eaec"/><stop offset="1" stop-color="#6e767c"/>
  </linearGradient>
  <linearGradient id="plastic" x1="0" y1="0" x2="1" y2="0">
    <stop offset="0" stop-color="#c8ccce"/><stop offset="0.055" stop-color="#f9faf9"/>
    <stop offset="0.24" stop-color="#ffffff"/><stop offset="0.7" stop-color="#f2f3f2"/>
    <stop offset="0.94" stop-color="#e0e3e3"/><stop offset="1" stop-color="#b8bec0"/>
  </linearGradient>
  <linearGradient id="plasticVertical" x1="0" y1="0" x2="0" y2="1">
    <stop offset="0" stop-color="#ffffff"/><stop offset="0.45" stop-color="#f4f5f4"/>
    <stop offset="1" stop-color="#d6dada"/>
  </linearGradient>
  <linearGradient id="faceInset" x1="0" y1="0" x2="1" y2="1">
    <stop offset="0" stop-color="#d6d9d9"/><stop offset="0.08" stop-color="#fafbfa"/>
    <stop offset="0.85" stop-color="#f4f5f4"/><stop offset="1" stop-color="#c8cdce"/>
  </linearGradient>
  <linearGradient id="blackPlastic" x1="0" y1="0" x2="1" y2="1">
    <stop offset="0" stop-color="#4b4e50"/><stop offset="0.18" stop-color="#242729"/>
    <stop offset="0.65" stop-color="#090b0c"/><stop offset="1" stop-color="#3d4143"/>
  </linearGradient>
  <linearGradient id="toggle" x1="0" y1="0" x2="1" y2="0">
    <stop offset="0" stop-color="#111315"/><stop offset="0.28" stop-color="#55595b"/>
    <stop offset="0.5" stop-color="#292c2e"/><stop offset="1" stop-color="#070809"/>
  </linearGradient>
  <linearGradient id="copper" x1="0" y1="0" x2="1" y2="0">
    <stop offset="0" stop-color="#6e3b1f"/><stop offset="0.18" stop-color="#b8733d"/>
    <stop offset="0.44" stop-color="#f1c08b"/><stop offset="0.62" stop-color="#c47b43"/>
    <stop offset="1" stop-color="#754022"/>
  </linearGradient>
  <linearGradient id="steel" x1="0" y1="0" x2="1" y2="1">
    <stop offset="0" stop-color="#70777c"/><stop offset="0.2" stop-color="#f7f9fa"/>
    <stop offset="0.43" stop-color="#aeb5ba"/><stop offset="0.65" stop-color="#f2f4f5"/>
    <stop offset="1" stop-color="#626a70"/>
  </linearGradient>
  <linearGradient id="wireBlack" x1="0" y1="0" x2="0" y2="1">
    <stop offset="0" stop-color="#090a0b"/><stop offset="0.32" stop-color="#55595c"/>
    <stop offset="0.52" stop-color="#242729"/><stop offset="1" stop-color="#050607"/>
  </linearGradient>
  <linearGradient id="wireBlue" x1="0" y1="0" x2="0" y2="1">
    <stop offset="0" stop-color="#073879"/><stop offset="0.3" stop-color="#4e9ee9"/>
    <stop offset="0.55" stop-color="#1764b5"/><stop offset="1" stop-color="#052c5c"/>
  </linearGradient>
  <linearGradient id="wireGreen" x1="0" y1="0" x2="0" y2="1">
    <stop offset="0" stop-color="#165d29"/><stop offset="0.3" stop-color="#5eae55"/>
    <stop offset="0.55" stop-color="#2b8538"/><stop offset="1" stop-color="#124b23"/>
  </linearGradient>
  <linearGradient id="redButton" x1="0" y1="0" x2="0" y2="1">
    <stop offset="0" stop-color="#ff7269"/><stop offset="0.45" stop-color="#d52b25"/>
    <stop offset="1" stop-color="#8f100e"/>
  </linearGradient>
  <linearGradient id="display" x1="0" y1="0" x2="0" y2="1">
    <stop offset="0" stop-color="#111b19"/><stop offset="1" stop-color="#25332f"/>
  </linearGradient>
  <filter id="shadow" x="-35%" y="-30%" width="180%" height="190%">
    <feDropShadow dx="10" dy="16" stdDeviation="13" flood-color="#1d252a" flood-opacity="0.32"/>
  </filter>
  <filter id="smallShadow" x="-40%" y="-40%" width="190%" height="200%">
    <feDropShadow dx="3" dy="5" stdDeviation="4" flood-color="#11181c" flood-opacity="0.38"/>
  </filter>
  <filter id="wireShadow" x="-20%" y="-40%" width="150%" height="190%">
    <feDropShadow dx="3" dy="5" stdDeviation="3" flood-color="#000000" flood-opacity="0.45"/>
  </filter>
  <filter id="grain" x="0" y="0" width="100%" height="100%">
    <feTurbulence type="fractalNoise" baseFrequency="0.7" numOctaves="3" seed="17" result="n"/>
    <feColorMatrix in="n" type="saturate" values="0" result="g"/>
    <feComponentTransfer in="g"><feFuncA type="table" tableValues="0 0.055"/></feComponentTransfer>
  </filter>
  <filter id="soft"><feGaussianBlur stdDeviation="20"/></filter>
  <pattern id="brushed" width="7" height="7" patternUnits="userSpaceOnUse">
    <path d="M0 1H7 M0 5H7" stroke="#ffffff" stroke-opacity="0.12" stroke-width="0.7"/>
  </pattern>
</defs>'''


def screw(cx: float, cy: float, r: float = 13) -> str:
    return f'''
<g filter="url(#smallShadow)">
  <circle cx="{cx}" cy="{cy}" r="{r + 3}" fill="#555d62"/>
  <circle cx="{cx}" cy="{cy}" r="{r}" fill="url(#steel)" stroke="#777f84" stroke-width="1"/>
  <path d="M{cx-r*0.65} {cy-r*0.2}H{cx+r*0.65} M{cx} {cy-r*0.65}V{cy+r*0.65}"
        stroke="#52595e" stroke-width="{max(2, r*0.2)}" stroke-linecap="round"/>
  <path d="M{cx-r*0.55} {cy-r*0.45}A{r*0.72} {r*0.72} 0 0 1 {cx+r*0.45} {cy-r*0.55}"
        fill="none" stroke="#ffffff" stroke-opacity="0.65" stroke-width="1.4"/>
</g>'''


def terminal(cx: float, cy: float, width: float = 54) -> str:
    return f'''
<g>
  <rect x="{cx-width/2}" y="{cy-24}" width="{width}" height="48" rx="5"
        fill="#24282a" stroke="#0c0e0f" stroke-width="2"/>
  <rect x="{cx-width/2+7}" y="{cy-16}" width="{width-14}" height="31" rx="3"
        fill="#0b0d0e" stroke="#666c70" stroke-width="1"/>
  {screw(cx, cy+1, min(12, width*0.19))}
</g>'''


def enclosure(width: int, height: int, rail_y: float, rail_x: float, rail_w: float) -> str:
    rng = random.Random(7)
    marks = []
    for _ in range(95):
        x = rng.uniform(35, width - 35)
        y = rng.uniform(35, height - 35)
        length = rng.uniform(8, 45)
        marks.append(f'<path d="M{x:.1f} {y:.1f}l{length:.1f} {-length*0.08:.1f}" '
                     f'stroke="#5f676b" stroke-opacity="0.055" stroke-width="1"/>')
    return f'''
<rect width="{width}" height="{height}" fill="url(#wall)"/>
<rect x="28" y="25" width="{width-56}" height="{height-50}" rx="30"
      fill="#626b70" opacity="0.32" filter="url(#soft)"/>
<rect x="36" y="30" width="{width-72}" height="{height-60}" rx="24"
      fill="url(#backplate)" stroke="#a6adb1" stroke-width="3"/>
<rect x="47" y="41" width="{width-94}" height="{height-82}" rx="18"
      fill="url(#brushed)" stroke="#ffffff" stroke-opacity="0.7"/>
{''.join(marks)}
<path d="M{rail_x} {rail_y-28}H{rail_x+rail_w}l-14 18v40l14 18H{rail_x}l14-18v-40z"
      fill="#535b60" opacity="0.35" transform="translate(5 8)"/>
<path d="M{rail_x} {rail_y-28}H{rail_x+rail_w}l-14 18v40l14 18H{rail_x}l14-18v-40z"
      fill="url(#rail)" stroke="#7d858a" stroke-width="2"/>
<path d="M{rail_x+8} {rail_y-19}H{rail_x+rail_w-8}" stroke="#ffffff" stroke-opacity="0.75" stroke-width="2"/>
'''


def mcb(x: float, y: float, w: float = 118, h: float = 510,
        rating: str = "C16", model: str = "S201", double: bool = False,
        outgoing: bool = False) -> str:
    modules = 2 if double else 1
    mw = w / modules
    parts = [f'<g filter="url(#shadow)">',
             f'<path d="M{x+10} {y}H{x+w-4}l14 15v{h-25}l-14 15H{x+10}z" fill="#aeb4b6"/>',
             f'<rect x="{x}" y="{y}" width="{w-8}" height="{h}" rx="10" fill="url(#plastic)" stroke="#aeb5b7" stroke-width="1.5"/>']
    for m in range(modules):
        mx = x + m * mw
        parts.append(f'<rect x="{mx+7}" y="{y+9}" width="{mw-18}" height="{h-18}" rx="7" fill="url(#faceInset)" stroke="#ffffff" stroke-width="1"/>')
        parts.append(f'<rect x="{mx+16}" y="{y+22}" width="{mw-36}" height="50" rx="3" fill="#d71920"/>')
        parts.append(text(mx+mw/2-4, y+58, "ABB", 24 if mw > 100 else 20, "#ffffff", 700, "middle"))
        parts.append(text(mx+mw/2-4, y+102, model, 17, "#3c4245", 400, "middle"))
        parts.append(text(mx+mw/2-4, y+151, rating, 32 if mw > 100 else 28, "#171a1c", 700, "middle"))
        parts.append(text(mx+mw/2-4, y+174, "230/400 V~", 10, "#697074", 400, "middle"))
        parts.append(text(mx+mw/2-4, y+190, "Icn 6 kA", 10, "#697074", 400, "middle"))
        parts.append(f'<rect x="{mx+20}" y="{y+216}" width="{mw-48}" height="128" rx="12" fill="#c4c9ca" stroke="#a5abad"/>')
        parts.append(f'<rect x="{mx+24}" y="{y+226}" width="{mw-56}" height="108" rx="10" fill="url(#toggle)" filter="url(#smallShadow)"/>')
        parts.append(f'<path d="M{mx+30} {y+239}H{mx+mw-38}" stroke="#7e8385" stroke-opacity="0.55" stroke-width="4" stroke-linecap="round"/>')
        parts.append(f'<rect x="{mx+31}" y="{y+291}" width="{mw-70}" height="5" rx="2" fill="#777c7e" opacity="0.55"/>')
        parts.append(text(mx+mw/2-4, y+380, "ON", 11, "#666d70", 700, "middle"))
        parts.append(f'<rect x="{mx+22}" y="{y+397}" width="{mw-52}" height="32" rx="2" fill="#fafafa" stroke="#d1d5d6"/>')
        parts.append(text(mx+mw/2-4, y+418, f"{model} {rating}", 10, "#555c60", 400, "middle"))
        parts.append(terminal(mx+mw/2-4, y+13, min(52, mw-35)))
        parts.append(terminal(mx+mw/2-4, y+h-14, min(52, mw-35)))
        if m:
            parts.append(f'<line x1="{mx}" y1="{y+12}" x2="{mx}" y2="{y+h-12}" stroke="#a4abad" stroke-width="2"/>')
    if double:
        parts.append(f'<rect x="{x+mw-20}" y="{y+263}" width="40" height="19" rx="5" fill="url(#steel)" stroke="#646b70"/>')
    parts.append('</g>')
    if outgoing:
        for m in range(modules):
            cx = x + m*mw + mw/2 - 4
            parts.insert(0, f'<path d="M{cx} {y+h-7}C{cx-5} {y+h+90} {cx+22} {y+h+130} {cx+6} {y+h+205}" fill="none" stroke="url(#wireBlack)" stroke-width="17" stroke-linecap="round" filter="url(#wireShadow)"/>')
    return ''.join(parts)


def rcd(x: float, y: float, w: float = 214, h: float = 510,
        current: str = "63 A", leakage: str = "100 mA", model: str = "F202") -> str:
    mw = w / 2
    parts = ['<g filter="url(#shadow)">',
             f'<path d="M{x+10} {y}H{x+w-4}l14 15v{h-25}l-14 15H{x+10}z" fill="#aeb4b6"/>',
             f'<rect x="{x}" y="{y}" width="{w-8}" height="{h}" rx="10" fill="url(#plastic)" stroke="#aeb5b7" stroke-width="1.5"/>',
             f'<rect x="{x+8}" y="{y+9}" width="{w-28}" height="{h-18}" rx="7" fill="url(#faceInset)" stroke="#ffffff"/>',
             f'<rect x="{x+20}" y="{y+25}" width="78" height="47" rx="3" fill="#d71920"/>',
             text(x+59, y+58, "ABB", 24, "#ffffff", 700, "middle"),
             text(x+115, y+57, model, 20, "#343a3d", 700),
             text(x+22, y+110, "F200", 13, "#5e666a"),
             text(x+22, y+151, current, 31, "#171a1c", 700),
             text(x+22, y+184, leakage, 25, "#171a1c", 700),
             text(x+22, y+209, "Type A", 14, "#596166"),
             f'<rect x="{x+27}" y="{y+240}" width="{w-72}" height="112" rx="12" fill="#c3c8c9" stroke="#a4aaac"/>',
             f'<rect x="{x+33}" y="{y+249}" width="{w-84}" height="92" rx="9" fill="url(#toggle)" filter="url(#smallShadow)"/>',
             f'<path d="M{x+42} {y+261}H{x+w-60}" stroke="#7e8385" stroke-opacity="0.55" stroke-width="4" stroke-linecap="round"/>',
             f'<rect x="{x+34}" y="{y+375}" width="58" height="32" rx="6" fill="#e5b928" stroke="#9c7d13" filter="url(#smallShadow)"/>',
             text(x+63, y+397, "TEST", 11, "#382f12", 700, "middle"),
             text(x+111, y+396, "T", 18, "#4f565a", 700),
             f'<line x1="{x+mw}" y1="{y+12}" x2="{x+mw}" y2="{y+h-12}" stroke="#b0b6b8" stroke-width="2"/>',
             text(x+w/2-5, y+446, f"ABB {model} · {leakage}", 11, "#5a6266", 400, "middle")]
    parts.append(terminal(x+mw/2, y+13, 54))
    parts.append(terminal(x+w-mw/2-8, y+13, 54))
    parts.append(terminal(x+mw/2, y+h-14, 54))
    parts.append(terminal(x+w-mw/2-8, y+h-14, 54))
    parts.append('</g>')
    return ''.join(parts)


def voltage_relay(x: float, y: float, w: float = 214, h: float = 510) -> str:
    return f'''
<g filter="url(#shadow)">
  <path d="M{x+10} {y}H{x+w-4}l14 15v{h-25}l-14 15H{x+10}z" fill="#aeb4b6"/>
  <rect x="{x}" y="{y}" width="{w-8}" height="{h}" rx="10" fill="url(#plastic)" stroke="#aeb5b7" stroke-width="1.5"/>
  <rect x="{x+8}" y="{y+9}" width="{w-28}" height="{h-18}" rx="7" fill="url(#faceInset)" stroke="#ffffff"/>
  {text(x+w/2-5, y+52, "НОВАТЕК", 21, "#21578c", 700, "middle")}
  {text(x+w/2-5, y+82, "РН-240Т", 20, "#273f55", 700, "middle")}
  <rect x="{x+24}" y="{y+112}" width="{w-60}" height="94" rx="8" fill="#080d0c" stroke="#7f8985" stroke-width="3"/>
  <rect x="{x+31}" y="{y+119}" width="{w-74}" height="80" rx="4" fill="url(#display)"/>
  {text(x+w/2-5, y+181, "230", 57, "#e35c47", 700, "middle", 'style="letter-spacing:5px"')}
  {text(x+w/2-5, y+232, "РЕЛЕ НАПРЯЖЕНИЯ", 11, "#596166", 700, "middle")}
  <circle cx="{x+52}" cy="{y+279}" r="17" fill="url(#blackPlastic)" stroke="#8c9497"/>
  <circle cx="{x+w/2-5}" cy="{y+279}" r="17" fill="url(#blackPlastic)" stroke="#8c9497"/>
  <circle cx="{x+w-60}" cy="{y+279}" r="17" fill="url(#blackPlastic)" stroke="#8c9497"/>
  {text(x+52, y+320, "−", 23, "#4d5559", 700, "middle")}
  {text(x+w/2-5, y+320, "SET", 11, "#4d5559", 700, "middle")}
  {text(x+w-60, y+320, "+", 22, "#4d5559", 700, "middle")}
  <rect x="{x+31}" y="{y+348}" width="{w-74}" height="66" rx="5" fill="#f8f9f8" stroke="#c7cdce"/>
  {text(x+w/2-5, y+375, "40 A · 230 V", 15, "#343b3f", 700, "middle")}
  {text(x+w/2-5, y+400, "50 Hz · 2M", 12, "#626a6e", 400, "middle")}
  {terminal(x+54, y+13, 52)}
  {terminal(x+w-61, y+13, 52)}
  {terminal(x+54, y+h-14, 52)}
  {terminal(x+w-61, y+h-14, 52)}
</g>'''


def comb(x: float, y: float, teeth: list[float], label: bool = True) -> str:
    x2 = max(teeth) + 55
    parts = ['<g filter="url(#smallShadow)">',
             f'<rect x="{x}" y="{y}" width="{x2-x}" height="57" rx="10" fill="url(#blackPlastic)" stroke="#050607" stroke-width="2"/>',
             f'<path d="M{x+13} {y+10}H{x2-13}" stroke="#777c7f" stroke-opacity="0.55" stroke-width="3" stroke-linecap="round"/>']
    for tx in teeth:
        parts.append(f'<path d="M{tx-11} {y+46}H{tx+11}V{y+113}l-7 16H{tx-4}l-7-16z" fill="url(#copper)" stroke="#74401f" stroke-width="1.2"/>')
        parts.append(f'<path d="M{tx-4} {y+55}V{y+111}" stroke="#ffe0b5" stroke-opacity="0.65" stroke-width="2"/>')
    if label:
        parts.append(text((x+x2)/2, y+36, "ABB  PS1/4", 16, "#d7dadd", 700, "middle"))
    parts.append('</g>')
    return ''.join(parts)


def ferrule(x: float, y: float, color: str = "#1b1e20") -> str:
    return f'''
<g transform="translate({x} {y})" filter="url(#smallShadow)">
  <rect x="-36" y="-17" width="42" height="34" rx="5" fill="{color}" stroke="#090a0b"/>
  <path d="M-29 -11H0" stroke="#ffffff" stroke-opacity="0.18" stroke-width="3"/>
  <rect x="3" y="-10" width="54" height="20" rx="2" fill="url(#steel)" stroke="#666e73"/>
  <path d="M12 -6H49" stroke="#ffffff" stroke-opacity="0.65" stroke-width="2"/>
</g>'''


def input_clamp(x: float, y: float) -> str:
    """Вводная клемма с изогнутым контактом на PIN-шину."""
    return f'''
<g filter="url(#smallShadow)">
  <rect x="{x}" y="{y-31}" width="82" height="62" rx="9" fill="url(#blackPlastic)" stroke="#3b4145" stroke-width="2"/>
  <circle cx="{x+23}" cy="{y}" r="12" fill="url(#steel)" stroke="#5a6266"/>
  <circle cx="{x+23}" cy="{y}" r="4" fill="#3b4145"/>
  <rect x="{x+40}" y="{y-9}" width="50" height="18" rx="3" fill="url(#copper)" stroke="#74401f" stroke-width="1.2"/>
</g>'''


def fig2() -> tuple[str, int, int]:
    w, h = 1600, 900
    y, bh, bw = 260, 500, 124
    xs = [500, 630, 760, 890]
    centers = [x + bw/2 - 4 for x in xs]
    parts = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}">', defs()]
    parts.append(enclosure(w, h, 525, 280, 1040))
    # Отходящие фазные жилы — за корпусами автоматов.
    for cx in centers:
        parts.append(f'<path d="M{cx} 742C{cx-6} 795 {cx+34} 824 {cx+12} 905" fill="none" stroke="url(#wireBlack)" stroke-width="18" stroke-linecap="round" filter="url(#wireShadow)"/>')
    # Питающий провод, НШВИ и вводная клемма.
    parts.append('<path d="M65 190C190 186 256 187 390 190" fill="none" stroke="url(#wireBlack)" stroke-width="25" stroke-linecap="round" filter="url(#wireShadow)"/>')
    parts.append('<path d="M75 182C198 179 274 181 374 183" fill="none" stroke="#a4a8aa" stroke-opacity="0.28" stroke-width="4" stroke-linecap="round"/>')
    for x, rating in zip(xs, ["C10", "C10", "C10", "C6"]):
        parts.append(mcb(x, y, bw, bh, rating=rating, model="S201"))
    parts.append(comb(432, 176, centers))
    # Вводная клемма с изогнутым контактом садится на шину.
    parts.append(input_clamp(392, 190))
    parts.append(text(80, 115, "ПуГВнг(А)-LS 1×6", 23, "#333b40", 700))
    parts.append(text(80, 145, "чёрный · НШВИ 6,0-12 · вводная клемма", 18, "#596267"))
    parts.append('<path d="M320 152L374 178" stroke="#68737a" stroke-width="2"/>')
    parts.append(text(1160, 170, "Гребёнка ABB PS1/4", 22, "#30383d", 700))
    parts.append(text(1160, 201, "зубья в клеммах; ввод — вводной клеммой", 17, "#596267"))
    parts.append('<path d="M1140 182L1020 197" stroke="#68737a" stroke-width="2"/>')
    parts.append(text(1160, 730, "ABB S201", 24, "#30383d", 700))
    parts.append(text(1160, 762, "групповые автоматы 1P", 18, "#596267"))
    parts.append('<path d="M1140 715L1000 650" stroke="#68737a" stroke-width="2"/>')
    parts.append('<rect width="1600" height="900" filter="url(#grain)" opacity="0.65" pointer-events="none"/>')
    parts.append('</svg>')
    return ''.join(parts), w, h


def pe_wire(path: str, width: float = 19) -> str:
    return f'''<path d="{path}" fill="none" stroke="url(#wireGreen)" stroke-width="{width}" stroke-linecap="round" filter="url(#wireShadow)"/>
<path d="{path}" fill="none" stroke="#f0cc24" stroke-width="{width*0.43}" stroke-dasharray="22 20" stroke-linecap="butt"/>'''


def bus(x: float, y: float, w: float, label: str, color: str) -> str:
    parts = ['<g filter="url(#smallShadow)">',
             f'<rect x="{x-15}" y="{y-20}" width="{w+30}" height="70" rx="10" fill="#d5d9da" stroke="#929a9e" stroke-width="2"/>',
             f'<rect x="{x}" y="{y}" width="{w}" height="31" rx="4" fill="url(#copper)" stroke="#754322"/>']
    for i in range(10):
        sx = x + 22 + i*(w-44)/9
        parts.append(screw(sx, y+15, 8))
    parts.append(f'<rect x="{x+w-69}" y="{y-48}" width="63" height="30" rx="5" fill="{color}"/>')
    parts.append(text(x+w-37, y-27, label, 17, "#ffffff", 700, "middle"))
    parts.append('</g>')
    return ''.join(parts)


def round_terminal(cx: float, cy: float, r: float = 27) -> str:
    """Круглая клеммная ниша ABB с видимым винтом."""
    return f'''
<g filter="url(#smallShadow)">
  <circle cx="{cx}" cy="{cy}" r="{r+5}" fill="#d5d8d7" stroke="#b7bcbd" stroke-width="1.5"/>
  <circle cx="{cx}" cy="{cy}" r="{r}" fill="#171b1c"/>
  <path d="M{cx-r*0.75} {cy-r*0.15}A{r*0.8} {r*0.8} 0 0 1 {cx+r*0.35} {cy-r*0.72}"
        fill="none" stroke="#656c6d" stroke-width="4" opacity="0.65"/>
  {screw(cx+2, cy+2, r*0.58)}
</g>'''


def abb_shell(x: float, y: float, w: float, h: float, poles: int = 2) -> str:
    """Корпус ABB спереди: углублённые клеммы и приподнятая лицевая часть."""
    pole_w = w / poles
    parts = ['<g filter="url(#shadow)">',
             f'<path d="M{x+9} {y+8}H{x+w-2}l13 14v{h-24}l-13 12H{x+9}z" fill="#abb1b2"/>',
             f'<rect x="{x}" y="{y}" width="{w-7}" height="{h}" rx="8" fill="url(#plastic)" stroke="#aeb5b6" stroke-width="1.4"/>',
             f'<rect x="{x+9}" y="{y+105}" width="{w-25}" height="{h-205}" rx="5" fill="url(#plasticVertical)" stroke="#c1c6c7" filter="url(#smallShadow)"/>']
    for i in range(poles):
        cx = x + pole_w*(i+0.5) - 3
        parts.append(round_terminal(cx, y+48, 26))
        parts.append(round_terminal(cx, y+h-47, 26))
        if i:
            parts.append(f'<line x1="{x+pole_w*i}" y1="{y+5}" x2="{x+pole_w*i}" y2="{y+h-5}" stroke="#b9bec0" stroke-width="1.5"/>')
    parts.append('</g>')
    return ''.join(parts)


def s201_photo(x: float, y: float, w: float, h: float, rating: str) -> str:
    """ABB S201 по фото: красная полоса, правый чёрный рычаг, зелёное окно."""
    parts = [abb_shell(x, y, w, h, 1),
             f'<path d="M{x+10} {y+113}H{x+w-18}V{y+143}H{x+10}z" fill="#d8232a"/>',
             text(x+18, y+136, "ABB", 17, "#ffffff", 700),
             text(x+20, y+169, "S201", 14, "#303638", 700),
             text(x+20, y+195, rating, 18, "#303638", 700),
             text(x+20, y+214, "~230/400 V", 7.5, "#687074"),
             f'<path d="M{x+w-60} {y+232}Q{x+w-18} {y+240} {x+w-20} {y+307}L{x+w-28} {y+340}H{x+w-70}V{y+263}z" fill="#d0d4d4" stroke="#b5bbbc"/>',
             f'<path d="M{x+w-62} {y+245}Q{x+w-31} {y+237} {x+w-27} {y+259}V{y+309}L{x+w-35} {y+328}H{x+w-66}V{y+265}z" fill="url(#toggle)" stroke="#090b0c" filter="url(#smallShadow)"/>',
             f'<path d="M{x+w-64} {y+303}H{x+w-24}V{y+325}H{x+w-66}z" fill="#171a1b"/>',
             f'<path d="M{x+w-56} {y+254}V{y+296}" stroke="#5c6163" stroke-width="3" opacity="0.7"/>',
             f'<rect x="{x+w-59}" y="{y+352}" width="26" height="20" rx="2" fill="#195d38" stroke="#0d3521"/>',
             text(x+w-46, y+366, "I", 11, "#b8d9c4", 700, "middle"),
             text(x+18, y+h-116, f"S201 {rating}", 8.5, "#626a6d")]
    return ''.join(parts)


def s202_photo(x: float, y: float, w: float, h: float) -> str:
    """ABB S202 C40: общая красная полоса, два рычага и механическая связка."""
    parts = [abb_shell(x, y, w, h, 2),
             f'<path d="M{x+10} {y+113}H{x+w-18}V{y+145}H{x+10}z" fill="#d8232a"/>',
             text(x+18, y+137, "ABB", 19, "#ffffff", 700),
             text(x+20, y+174, "S202", 15, "#303638", 700),
             text(x+20, y+204, "C40", 24, "#222729", 700),
             text(x+20, y+224, "~230/400 V", 8.5, "#687074"),
             text(x+w-30, y+178, "1  3", 10, "#60686b", 400, "end"),
             f'<path d="M{x+w-80} {y+162}v42m-12-25 12 12 12-12M{x+w-42} {y+162}v42m-12-25 12 12 12-12" fill="none" stroke="#7b8284" stroke-width="1.2"/>']
    for cx in (x+54, x+w-57):
        parts.append(f'<path d="M{cx-33} {y+243}Q{cx} {y+229} {cx+29} {y+246}V{y+337}Q{cx} {y+353} {cx-33} {y+338}z" fill="#d0d4d4" stroke="#b5bbbc"/>')
        parts.append(f'<path d="M{cx-25} {y+249}Q{cx} {y+238} {cx+22} {y+251}V{y+329}Q{cx} {y+340} {cx-25} {y+330}z" fill="url(#toggle)" stroke="#0b0d0e" filter="url(#smallShadow)"/>')
        parts.append(f'<path d="M{cx-16} {y+260}V{y+316}" stroke="#606567" stroke-width="3" opacity="0.6"/>')
        parts.append(f'<rect x="{cx-16}" y="{y+365}" width="29" height="21" rx="2" fill="#19603a" stroke="#0d3521"/>')
    parts.append(f'<path d="M{x+28} {y+307}Q{x+w/2} {y+321} {x+w-31} {y+307}L{x+w-27} {y+338}Q{x+w/2} {y+354} {x+25} {y+338}z" fill="#111415" stroke="#050607" stroke-width="2" filter="url(#smallShadow)"/>')
    parts.append(f'<path d="M{x+39} {y+316}Q{x+w/2} {y+329} {x+w-42} {y+316}" fill="none" stroke="#5a5f61" stroke-width="3" opacity="0.65"/>')
    parts.append(text(x+20, y+h-112, "2CDS252001R0404", 9, "#5d6568"))
    return ''.join(parts)


def f202_photo(x: float, y: float, w: float, h: float,
               current: str, leakage: str, selective: bool = False) -> str:
    """ABB F202: овальный TEST, зелёное окно и синий широкий рычаг справа."""
    type_text = "A-S" if selective else "A"
    parts = [abb_shell(x, y, w, h, 2),
             f'<path d="M{x+10} {y+113}H{x+w-18}V{y+144}H{x+10}z" fill="#d8232a"/>',
             text(x+18, y+136, "ABB", 18, "#ffffff", 700),
             f'<ellipse cx="{x+49}" cy="{y+177}" rx="27" ry="17" fill="url(#steel)" stroke="#888f92" filter="url(#smallShadow)"/>',
             text(x+49, y+182, "T", 15, "#687074", 400, "middle"),
             text(x+83, y+182, "TEST", 12, "#626a6d"),
             f'<rect x="{x+w-65}" y="{y+162}" width="31" height="20" rx="2" fill="#16633b" stroke="#0b3c24"/>',
             text(x+20, y+229, f"F202 {type_text}", 15, "#303638", 700),
             text(x+20, y+258, current, 22, "#252a2c", 700),
             text(x+20, y+284, leakage, 18, "#303638", 700),
             text(x+20, y+305, "Un = 230 V~", 9.5, "#697174"),
             text(x+20, y+326, "Im = IΔm = 1000 A", 8, "#697174"),
             f'<path d="M{x+w-100} {y+270}Q{x+w-54} {y+247} {x+w-28} {y+273}V{y+385}L{x+w-46} {y+410}H{x+w-105}V{y+310}z" fill="#d0d4d4" stroke="#b4babb"/>',
             f'<path d="M{x+w-94} {y+282}Q{x+w-60} {y+263} {x+w-39} {y+284}V{y+364}L{x+w-52} {y+390}H{x+w-101}V{y+315}z" fill="#1674b8" stroke="#0c426b" stroke-width="2" filter="url(#smallShadow)"/>',
             f'<path d="M{x+w-93} {y+353}H{x+w-33}L{x+w-39} {y+390}H{x+w-101}z" fill="#168bd0"/>',
             f'<circle cx="{x+w-67}" cy="{y+315}" r="14" fill="#0c5d99" stroke="#6ab6e4"/>',
             text(x+w-67, y+321, "0", 16, "#b7dff3", 700, "middle"),
             text(x+20, y+367, "1  3  5", 9, "#6e7679"),
             f'<path d="M{x+23} {y+381}h45m-36-12v24m18-24v24M{x+25} {y+409}h44" fill="none" stroke="#7a8285" stroke-width="1.2"/>',
             text(x+20, y+h-113, "2CSF202201R2630" if selective else "2CSF202101R1400", 8.5, "#5d6568")]
    return ''.join(parts)


def rn240t_photo(x: float, y: float, w: float, h: float) -> str:
    """Новатек РН-240Т: дисплей, индикаторы V/A/kW и три регулятора."""
    parts = [abb_shell(x, y, w, h, 2),
             text(x+52, y+102, "L", 16, "#343b3e", 700, "middle"),
             f'<path d="M{x+102} {y+79}v25m-10-10 10 10 10-10" fill="none" stroke="#555e62" stroke-width="2"/>',
             text(x+w-56, y+102, "N", 16, "#343b3e", 700, "middle"),
             f'<rect x="{x+13}" y="{y+113}" width="{w-34}" height="7" fill="#1f79a8"/>',
             f'<path d="M{x+20} {y+132}l10-8 10 8v15l-10 7-10-7z" fill="#e9f2f5" stroke="#287ca4"/>',
             text(x+30, y+145, "NT", 10, "#236f99", 700, "middle"),
             text(x+w-31, y+143, "PH-240t", 16, "#30383c", 700, "end"),
             f'<rect x="{x+23}" y="{y+164}" width="{w-58}" height="113" rx="7" fill="#140b0c" stroke="#5e6768" stroke-width="3"/>',
             f'<rect x="{x+30}" y="{y+171}" width="{w-72}" height="99" rx="3" fill="url(#display)"/>',
             text(x+w/2-10, y+248, "230", 64, "#f04436", 700, "middle", 'style="letter-spacing:4px"'),
             f'<circle cx="{x+w-28}" cy="{y+184}" r="5" fill="#e4d64c"/>',
             f'<circle cx="{x+w-28}" cy="{y+211}" r="5" fill="#3eac63"/>',
             f'<circle cx="{x+w-28}" cy="{y+238}" r="5" fill="#3eac63"/>',
             text(x+w-39, y+188, "V", 9, "#4b5559", 700, "end"),
             text(x+w-39, y+215, "A", 9, "#4b5559", 700, "end"),
             text(x+w-39, y+242, "kW", 8, "#4b5559", 700, "end"),
             f'<circle cx="{x+31}" cy="{y+307}" r="5" fill="#a5bc47"/>',
             text(x+46, y+311, "6s", 11, "#485155"),
             text(x+78, y+311, "10s, Imax", 10, "#485155"),
             f'<circle cx="{x+w-43}" cy="{y+307}" r="16" fill="url(#blackPlastic)" stroke="#848c8f"/>']
    knob_y = y+371
    for i, (cx, label) in enumerate(zip((x+46, x+w/2-4, x+w-51), ("t (s)", "Umin (V)", "Umax (V)"))):
        parts.append(f'<circle cx="{cx}" cy="{knob_y}" r="28" fill="#d7dada" stroke="#a5acae"/>')
        parts.append(f'<circle cx="{cx}" cy="{knob_y}" r="21" fill="url(#blackPlastic)" stroke="#080a0b" filter="url(#smallShadow)"/>')
        parts.append(f'<path d="M{cx} {knob_y-17}l-4 10h8z" fill="#d9ddde"/>')
        for angle in (-130, -90, -50, 50, 90, 130):
            rad = math.radians(angle)
            x1, y1 = cx+32*math.cos(rad), knob_y+32*math.sin(rad)
            x2, y2 = cx+37*math.cos(rad), knob_y+37*math.sin(rad)
            parts.append(f'<line x1="{x1:.1f}" y1="{y1:.1f}" x2="{x2:.1f}" y2="{y2:.1f}" stroke="#626a6e" stroke-width="1"/>')
        parts.append(text(cx, knob_y+52, label, 10, "#3f484c", 700, "middle"))
    parts.append(text(x+52, y+h-98, "L′", 15, "#343b3e", 700, "middle"))
    parts.append(f'<path d="M{x+102} {y+h-119}v25m-10-10 10 10 10-10" fill="none" stroke="#555e62" stroke-width="2"/>')
    parts.append(text(x+w-56, y+h-98, "N′", 15, "#343b3e", 700, "middle"))
    return ''.join(parts)


def fig3() -> tuple[str, int, int]:
    w, h = 1800, 1050
    y, bh = 270, 510
    q1x, qd1x, qv1x, qd2x = 125, 350, 575, 800
    dw = 214
    qfx = [1025, 1132, 1239, 1346]
    qfw = 102
    parts = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}">', defs()]
    parts.append(enclosure(w, h, 548, 80, 1450))
    # Вводные жилы.
    parts.append('<path d="M122 45V205Q122 242 174 255" fill="none" stroke="url(#wireBlack)" stroke-width="22" stroke-linecap="round" filter="url(#wireShadow)"/>')
    parts.append('<path d="M250 45V190Q250 225 281 255" fill="none" stroke="url(#wireBlue)" stroke-width="22" stroke-linecap="round" filter="url(#wireShadow)"/>')
    parts.append(pe_wire('M82 45V870Q82 930 150 930H400', 21))
    # Последовательные перемычки L/N между аппаратами. Геометрия иллюстративная.
    wire_pairs = [
        (q1x+dw, qd1x, 0),
        (qd1x+dw, qv1x, 1),
        (qv1x+dw, qd2x, 2),
    ]
    for left, right, idx in wire_pairs:
        # Нижние выходы предыдущего аппарата к верхним входам следующего.
        lx1, lx2 = left-160, left-52
        rx1, rx2 = right+52, right+160
        low = 840 + idx*12
        parts.append(f'<path d="M{lx1} 775C{lx1} {low} {rx1-35} {low-30} {rx1-35} 175Q{rx1-35} 145 {rx1} 145V255" fill="none" stroke="url(#wireBlack)" stroke-width="15" stroke-linecap="round" filter="url(#wireShadow)"/>')
        parts.append(f'<path d="M{lx2} 775C{lx2} {low+34} {rx2+20} {low+10} {rx2+20} 192Q{rx2+20} 166 {rx2} 166V255" fill="none" stroke="url(#wireBlue)" stroke-width="15" stroke-linecap="round" filter="url(#wireShadow)"/>')
    # Выход QD2: L к гребёнке, N к шине.
    parts.append('<path d="M853 775C853 840 1490 830 1490 205Q1490 160 1440 160H1400V205" fill="none" stroke="url(#wireBlack)" stroke-width="17" stroke-linecap="round" filter="url(#wireShadow)"/>')
    parts.append('<path d="M960 775C960 886 1120 884 1240 930" fill="none" stroke="url(#wireBlue)" stroke-width="17" stroke-linecap="round" filter="url(#wireShadow)"/>')
    # Отходящие групповые жилы.
    for i, x in enumerate(qfx):
        cx = x+qfw/2-4
        parts.append(f'<path d="M{cx} 770C{cx} 820 {cx-20+i*12} 854 {cx-5+i*8} 895" fill="none" stroke="url(#wireBlack)" stroke-width="13" stroke-linecap="round" filter="url(#wireShadow)"/>')
    # Аппараты.
    parts.append(s202_photo(q1x, y, dw, bh))
    parts.append(f202_photo(qd1x, y, dw, bh, "63 A", "100 mA", selective=True))
    parts.append(rn240t_photo(qv1x, y, dw, bh))
    parts.append(f202_photo(qd2x, y, dw, bh, "40 A", "30 mA"))
    for x, rating in zip(qfx, ["C10", "C10", "C10", "C6"]):
        parts.append(s201_photo(x, y, qfw, bh, rating))
    parts.append(comb(1005, 205, [x+qfw/2-4 for x in qfx], label=False))
    # Шины в нижней части корпуса.
    parts.append(bus(1070, 918, 350, "N", "#216bb3"))
    parts.append(bus(370, 918, 350, "PE", "#378340"))
    # Позиционные обозначения на монтажной рамке.
    labels = [(q1x+dw/2, "Q1"), (qd1x+dw/2, "QD1"), (qv1x+dw/2, "QV1"), (qd2x+dw/2, "QD2")]
    labels += [(x+qfw/2, f"QF{i+1}") for i, x in enumerate(qfx)]
    for cx, label in labels:
        parts.append(f'<rect x="{cx-38}" y="806" width="76" height="34" rx="5" fill="#f8f9f8" stroke="#aab1b5"/>')
        parts.append(text(cx, 830, label, 18, "#2e363b", 700, "middle"))
    parts.append(text(95, 1000, "Внешний вид аппаратов и пример разводки. Клеммы и трассы проводов показаны условно.", 18, "#4f595f"))
    parts.append('<rect width="1800" height="1050" filter="url(#grain)" opacity="0.58" pointer-events="none"/>')
    parts.append('</svg>')
    return ''.join(parts), w, h


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    WORK.mkdir(parents=True, exist_ok=True)
    profile = Path(tempfile.mkdtemp(prefix="chrome-panel-realistic-", dir=WORK))
    for name, builder in [
        ("10_рис2_автоматы_гребенка", fig2),
        ("10_рис3_ввод_узо_реле", fig3),
    ]:
        svg, width, height = builder()
        svg_path = OUT / f"{name}.svg"
        png_path = OUT / f"{name}.png"
        svg_path.write_text(svg, encoding="utf-8")
        render_png(svg_path, png_path, width, height, 2, profile)
        print(f"{png_path.relative_to(ROOT)} — {width*2}×{height*2}")


if __name__ == "__main__":
    main()
