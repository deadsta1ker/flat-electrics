#!/usr/bin/env python3
"""Рендер страниц PDF в PNG и извлечение текстового слоя.

Использование:
    python3 scripts/pdf_pages.py вход.pdf выходная_папка
    python3 scripts/pdf_pages.py вход.pdf выходная_папка --dpi 300 --pages 1-5
    python3 scripts/pdf_pages.py вход.pdf выходная_папка --text
    python3 scripts/pdf_pages.py вход.pdf выходная_папка --list

Результат:
    <имя>_p001.png, <имя>_p002.png, ...
    с --text: <имя>_p001.txt, ...
"""

from __future__ import annotations

import argparse
from pathlib import Path

import fitz  # PyMuPDF


def fix_cyrillic(text: str) -> str:
    """PDF без ToUnicode отдаёт байты CP1251 как latin-1 — перекодируем обратно."""
    try:
        fixed = text.encode("latin-1").decode("cp1251")
    except (UnicodeEncodeError, UnicodeDecodeError):
        return text
    return fixed if any("А" <= ch <= "я" or ch in "Ёё" for ch in fixed) else text


def parse_pages(spec: str | None, count: int) -> list[int]:
    """'1-5,7' -> [0,1,2,3,4,6]; None/'all' -> все страницы."""
    if not spec or spec == "all":
        return list(range(count))
    pages: set[int] = set()
    for part in spec.split(","):
        part = part.strip()
        if not part:
            continue
        if "-" in part:
            start, end = part.split("-", 1)
            pages.update(range(int(start) - 1, min(int(end), count)))
        else:
            num = int(part)
            if 1 <= num <= count:
                pages.add(num - 1)
    return sorted(p for p in pages if 0 <= p < count)


def main() -> None:
    parser = argparse.ArgumentParser(description="Рендер PDF в PNG и текст")
    parser.add_argument("pdf", type=Path, help="входной PDF")
    parser.add_argument("out", type=Path, help="папка для результата")
    parser.add_argument("--dpi", type=int, default=200, help="разрешение, по умолчанию 200")
    parser.add_argument("--pages", default="all", help="страницы: 1-5,7 (по умолчанию все)")
    parser.add_argument("--text", action="store_true", help="сохранить текстовый слой")
    parser.add_argument("--raw", action="store_true", help="не исправлять кодировку текста")
    parser.add_argument("--list", action="store_true", help="только список страниц")
    args = parser.parse_args()

    if not args.pdf.exists():
        raise SystemExit(f"Файл не найден: {args.pdf}")

    doc = fitz.open(args.pdf)
    pages = parse_pages(args.pages, doc.page_count)
    if not pages:
        raise SystemExit("Не выбрано ни одной страницы")

    print(f"Файл: {args.pdf.name}")
    print(f"Страниц в документе: {doc.page_count}, выбрано: {len(pages)}")

    for idx in pages:
        page = doc[idx]
        width_mm = page.rect.width * 25.4 / 72
        height_mm = page.rect.height * 25.4 / 72
        print(f"  стр. {idx + 1}: {width_mm:.0f}×{height_mm:.0f} мм")
        if args.list:
            continue

        args.out.mkdir(parents=True, exist_ok=True)
        stem = args.pdf.stem
        num = f"{idx + 1:03d}"

        zoom = args.dpi / 72
        pix = page.get_pixmap(matrix=fitz.Matrix(zoom, zoom), alpha=False)
        png_path = args.out / f"{stem}_p{num}.png"
        pix.save(png_path)

        if args.text:
            text = page.get_text("text").strip()
            if not args.raw:
                text = fix_cyrillic(text)
            txt_path = args.out / f"{stem}_p{num}.txt"
            txt_path.write_text(text + "\n", encoding="utf-8")
            print(f"    → {png_path.name}, {txt_path.name} (символов: {len(text)})")
        else:
            print(f"    → {png_path.name}")

    doc.close()


if __name__ == "__main__":
    main()
