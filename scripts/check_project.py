#!/usr/bin/env python3
"""Автопроверка 12 пунктов чек-листа приёмки по данным/ и документам.

Запуск:
    python3 scripts/check_project.py
    python3 scripts/check_project.py --json
    python3 scripts/check_project.py --data данные --docs документация

Пишет отчёт: рабочие/проверка_приёмки.md.
Коды возврата: 0 — все пункты выполнены; 1 — есть ошибки;
2 — ошибок нет, но есть условные/непроверенные пункты.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / 'данные'
DOCS = ROOT / 'документация'
WORK = ROOT / 'рабочие'

RHO = 0.0175  # Ом·мм²/м, медь
U = 230.0

STATUS_LABEL = {
    'PASS': 'Выполнено',
    'WARN': 'Условно',
    'SKIP': 'Не проверено',
    'FAIL': 'Ошибка',
}


def load_json(path: Path):
    with path.open(encoding='utf-8') as f:
        return json.load(f)


def read_text(path: Path) -> str:
    try:
        return path.read_text(encoding='utf-8')
    except OSError:
        return ''


def norm_key(section):
    if section is None:
        return None
    return f'{float(section):g}'


def fmt(value, digits=2):
    return f'{value:.{digits}f}'.replace('.', ',')


def sec(value):
    return f'{value:g}'.replace('.', ',')


def main() -> int:
    ap = argparse.ArgumentParser(description='Проверка чек-листа приёмки ЭМ')
    ap.add_argument('--data', default=str(DATA))
    ap.add_argument('--docs', default=str(DOCS))
    ap.add_argument('--out', default=str(WORK / 'проверка_приёмки.md'))
    ap.add_argument('--json', action='store_true', help='вывести результат в JSON')
    args = ap.parse_args()

    data_dir = Path(args.data)
    docs_dir = Path(args.docs)
    out_path = Path(args.out)

    points_doc = load_json(data_dir / '02_точки.json')
    groups_doc = load_json(data_dir / '03_группы.json')
    lines_doc = load_json(data_dir / '06_линии.json')
    spec_doc = load_json(data_dir / '07_позиции.json')
    sec_doc = load_json(data_dir / 'справочник_сечений.json')

    points = points_doc['точки']
    groups = groups_doc['группы']
    vvod = groups_doc['ввод']
    shield = groups_doc['щит']
    lines = lines_doc['линии']
    positions = spec_doc['щит']
    cables = spec_doc['кабель']
    materials = spec_doc['материалы']

    points_by_id = {p['id']: p for p in points}
    groups_by_id = {g['id']: g for g in groups}
    lines_by_id = {l['id']: l for l in lines}
    active = [g for g in groups if g.get('статус') == 'активна']
    section_limits = {k: float(v) for k, v in sec_doc['токи_а'].items()}

    docs_text = {
        '03': read_text(docs_dir / '03_план_щита.md'),
        '04': read_text(docs_dir / '04_линейный_план_розеток.md'),
        '05': read_text(docs_dir / '05_линейный_план_освещения.md'),
        '06': read_text(docs_dir / '06_кабельный_журнал.md'),
        '08': read_text(docs_dir / '08_нормоконтроль.md'),
        '09': read_text(docs_dir / '09_пояснительная_записка.md'),
    }
    all_docs = '\n'.join(docs_text.values())

    checks = []

    def add(num, title, status, fact, artifact):
        checks.append({
            'num': num,
            'title': title,
            'status': status,
            'fact': fact,
            'artifact': artifact,
        })

    # 1. Все точки распределены по группам
    in_scope = [p for p in points if p.get('в_объёме')]
    confirmed = [p for p in in_scope if p.get('статус') == 'подтверждена']
    no_group = [p['id'] for p in confirmed if not p.get('группа')]
    unconfirmed = [p['id'] for p in in_scope if p.get('статус') != 'подтверждена']
    if no_group:
        add(1, 'Все точки распределены по группам', 'FAIL',
            f'Без группы: {", ".join(no_group)}', '02_точки.json; 03_группы.json')
    else:
        note = ''
        if unconfirmed:
            note = f'; не идентифицированы: {", ".join(unconfirmed)} (зафиксировано в 08, п. 6)'
        add(1, 'Все точки распределены по группам', 'PASS',
            f'{len(in_scope)} точек в объёме, {len(confirmed)} подтверждены и распределены{note}',
            '02_точки.json; 03_группы.json')

    # 2. Комплект активной группы
    incomplete = []
    for g in active:
        for field in ('линия', 'защита', 'узо', 'кабель', 'нагрузка'):
            if g.get(field) is None:
                incomplete.append(f'{g["id"]}:{field}')
    if incomplete:
        add(2, 'У каждой группы есть QF, УЗО/диф, кабель и расчёт', 'FAIL',
            'Не хватает: ' + ', '.join(incomplete), '03_группы.json')
    else:
        add(2, 'У каждой группы есть QF, УЗО/диф, кабель и расчёт', 'PASS',
            f'{len(active)} активных групп; у всех линия, QF, УЗО, кабель и нагрузка',
            '03_группы.json; 03_план_щита.md')

    # 3. Сечение ↔ номинал по ПУЭ 1.3.4
    section_errors = []
    worst = (0.0, '')
    for g in active:
        z = g.get('защита') or {}
        c = g.get('кабель') or {}
        key = norm_key(c.get('сечение_мм2'))
        nominal = z.get('номинал_А')
        if key not in section_limits:
            section_errors.append(f'{g["id"]}: сечение {c.get("сечение_мм2")} нет в таблице')
            continue
        iz = section_limits[key]
        if not isinstance(nominal, (int, float)):
            section_errors.append(f'{g["id"]}: не задан номинал QF')
            continue
        ratio = nominal / iz
        if ratio > worst[0]:
            worst = (ratio, f'{g["id"]} {nominal:g} А / {iz:g} А')
        if nominal > iz:
            section_errors.append(f'{g["id"]}: QF {nominal:g} А > Iz {iz:g} А')
    # ввод
    q1 = next((v for v in vvod if v.get('id') == 'Q1'), None)
    l0 = next((l for l in lines if l.get('группа') == 'Ввод'), None)
    if q1 and l0:
        key = norm_key(l0['кабель'].get('сечение_мм2'))
        iz = section_limits.get(key)
        if iz is None:
            section_errors.append(f'ввод: сечение {key} нет в таблице')
        elif q1.get('номинал_А', 0) > iz:
            section_errors.append(f'ввод: Q1 {q1["номинал_А"]:g} А > Iz {iz:g} А')
        elif iz:
            ratio = q1['номинал_А'] / iz
            if ratio > worst[0]:
                worst = (ratio, f'ввод {q1["номинал_А"]:g} А / {iz:g} А')
    if section_errors:
        add(3, 'Сечения согласованы с номиналами (ПУЭ-7, табл. 1.3.4)', 'FAIL',
            '; '.join(section_errors), 'справочник_сечений.json; 03_группы.json')
    else:
        add(3, 'Сечения согласованы с номиналами (ПУЭ-7, табл. 1.3.4)', 'PASS',
            f'все {len(active)} групп и ввод; максимум {worst[1]} = {fmt(worst[0])}',
            'справочник_сечений.json; 03_группы.json')

    # 4. УЗО на розетки и влажные зоны
    socket_groups = [g for g in active
                     if ((g.get('кабель') or {}).get('сечение_мм2') or 0) >= 2.5]
    wet_groups = set()
    for p in points:
        if p.get('помещение') == 'П-02' and p.get('группа'):
            wet_groups.add(p['группа'])
    uzo_errors = []
    qd2 = next((v for v in vvod if v.get('id') == 'QD2'), None)
    for g in socket_groups:
        u = g.get('узо') or {}
        if not (10 <= (u.get('уставка_ма') or 0) <= 30):
            uzo_errors.append(f'{g["id"]}: {u.get("уставка_ма")} мА')
        if u.get('тип_узо') not in ('A', 'A-S'):
            uzo_errors.append(f'{g["id"]}: тип {u.get("тип_узо")}')
    for gid in wet_groups:
        g = groups_by_id[gid]
        u = g.get('узо') or {}
        if not (10 <= (u.get('уставка_ма') or 0) <= 30):
            uzo_errors.append(f'{gid} (влажная): {u.get("уставка_ма")} мА')
    if uzo_errors:
        add(4, 'УЗО 30 мА на розетки, 10–30 мА во влажных зонах', 'FAIL',
            '; '.join(sorted(set(uzo_errors))), '03_группы.json; 08_нормоконтроль.md')
    else:
        add(4, 'УЗО 30 мА на розетки, 10–30 мА во влажных зонах', 'PASS',
            f'{len(socket_groups)} силовых групп и влажные зоны ({", ".join(sorted(wet_groups))}) '
            f'на QD2 {qd2.get("уставка_ма") if qd2 else "?"} мА, тип {qd2.get("тип_узо") if qd2 else "?"}',
            '03_группы.json; 08_нормоконтроль.md')

    # 5. Селективность вводного УЗО
    qd1 = next((v for v in vvod if v.get('id') == 'QD1'), None)
    sel_errors = []
    if not qd1 or not qd2:
        sel_errors.append('нет QD1/QD2')
    else:
        if 'S' not in str(qd1.get('тип_узо', '')):
            sel_errors.append('QD1 не тип S')
        if not qd1.get('селективное'):
            sel_errors.append('QD1 не помечен селективным')
        if (qd1.get('уставка_ма') or 0) <= (qd2.get('уставка_ма') or 0):
            sel_errors.append('уставка QD1 не выше QD2')
        if (qd1.get('номинал_А') or 0) < (qd2.get('номинал_А') or 0):
            sel_errors.append('номинал QD1 ниже QD2')
    if sel_errors:
        add(5, 'Селективность вводного УЗО', 'FAIL', '; '.join(sel_errors), '03_группы.json')
    else:
        add(5, 'Селективность вводного УЗО', 'PASS',
            f'QD1 {qd1["уставка_ма"]} мА {qd1["тип_узо"]}, {qd1["номинал_А"]:g} А; '
            f'QD2 {qd2["уставка_ма"]} мА {qd2["тип_узо"]}, {qd2["номинал_А"]:g} А',
            '03_группы.json; 03_план_щита.md')

    # 6. Потеря напряжения
    du_rows = []
    du_unknown = []
    for g in active:
        l = lines_by_id.get(g.get('линия'))
        n = g.get('нагрузка') or {}
        if not l or not n:
            du_unknown.append(g['id'])
            continue
        s = (l.get('кабель') or {}).get('сечение_мм2')
        i = n.get('Iрасч_А')
        length = l.get('длина_м')
        source = 'замер'
        if length is None:
            length = l.get('оценка_м')
            source = 'оценка'
        if not s or not i or length is None:
            du_unknown.append(g['id'])
            continue
        du = 2 * RHO * length * i / s
        du_rows.append((du / U * 100, g['id'], length, i, s, source))
    if du_rows:
        worst_du = max(du_rows)
        measured = all(r[5] == 'замер' for r in du_rows)
        status = 'PASS' if worst_du[0] <= 5 else 'FAIL'
        if worst_du[0] <= 5 and not measured:
            status = 'WARN'
        if status == 'FAIL':
            fact = (f'максимум {worst_du[1]}: {fmt(worst_du[0])} % > 5 % '
                    f'(L={fmt(worst_du[2], 1)} м, I={fmt(worst_du[3], 1)} А, S={sec(worst_du[4])} мм²)')
        else:
            fact = (f'максимум {worst_du[1]}: {fmt(worst_du[0])} % при L={fmt(worst_du[2], 1)} м '
                    f'({"оценка по видео" if not measured else "замер"}); '
                    f'{len(du_rows)} групп проверено')
        add(6, 'Потеря напряжения ≤ 5 %', status, fact, '06_линии.json; 06_кабельный_журнал.md')
    else:
        add(6, 'Потеря напряжения ≤ 5 %', 'SKIP', 'нет длин или расчётных токов', '06_линии.json')

    # 7. Длины в линейных планах = кабельный журнал
    xlsx_path = docs_dir / '06_кабельный_журнал.xlsx'
    xlsx_errors = []
    xlsx_ok = False
    try:
        from openpyxl import load_workbook
        wb = load_workbook(xlsx_path, data_only=True)
        ws = wb['Линии']
        rows = list(ws.iter_rows(values_only=True))[1:]
        xlsx_len = {str(r[1]): r[6] for r in rows if r and r[1]}
        for l in lines:
            exp = 'требует замера' if l.get('длина_м') is None else l['длина_м']
            got = xlsx_len.get(l.get('группа'))
            if got is None:
                xlsx_errors.append(f'{l["id"]}: нет строки в 06')
            elif isinstance(exp, str):
                if str(got).strip() != exp:
                    xlsx_errors.append(f'{l["id"]}: 06 «{got}» ≠ «{exp}»')
            else:
                try:
                    if abs(float(got) - float(exp)) > 0.05:
                        xlsx_errors.append(f'{l["id"]}: 06 {got} ≠ {exp}')
                except (TypeError, ValueError):
                    xlsx_errors.append(f'{l["id"]}: 06 «{got}» не число')
        xlsx_ok = True
    except Exception as e:  # noqa: BLE001
        xlsx_errors.append(f'06 XLSX не прочитан: {e}')
    placeholders = sum(1 for l in lines if l.get('длина_м') is None)
    plan_placeholders = all('требует замера' in docs_text[k] for k in ('04', '05') if docs_text[k])
    if xlsx_ok and not xlsx_errors:
        if placeholders == len(lines) and plan_placeholders:
            add(7, 'Длины в линейных планах = кабельный журнал', 'WARN',
                f'все {len(lines)} линий — единый placeholder «требует замера» в 04, 05, 06; '
                f'числовых длин нет', '04, 05, 06_кабельный_журнал.xlsx')
        else:
            add(7, 'Длины в линейных планах = кабельный журнал', 'PASS',
                f'{len(lines)} линий сверены с 06 XLSX', '06_кабельный_журнал.xlsx; 04; 05')
    else:
        add(7, 'Длины в линейных планах = кабельный журнал', 'FAIL',
            '; '.join(xlsx_errors[:5]), '06_кабельный_журнал.xlsx; 04; 05')

    # 8. Метраж = журнал + 5–10 %
    reserve_bad = [c['id'] for c in cables if not (5 <= (c.get('запас_процент') or 0) <= 10)]
    if all(c.get('длина_по_журналу_м') is None for c in cables):
        # предварительная оценка по данным линий
        by_sec = {}
        for l in lines:
            s = (l.get('кабель') or {}).get('сечение_мм2')
            est = l.get('оценка_м')
            if s and est:
                by_sec[s] = by_sec.get(s, 0) + est
        est_total = sum(v * 1.1 for v in by_sec.values())
        detail = ', '.join(f'{sec(k)} мм² — {fmt(v, 1)} м' for k, v in sorted(by_sec.items()))
        status = 'SKIP' if not reserve_bad else 'FAIL'
        fact = (f'метраж не рассчитан: длины не замерены. Предварительно по видео: '
                f'{detail}; с запасом 10 % — {fmt(est_total, 1)} м')
        if reserve_bad:
            fact += f'; запас вне 5–10 %: {", ".join(reserve_bad)}'
        add(8, 'Метраж = журнал + 5–10 %, запас отдельной строкой', status,
            fact, '07_позиции.json; 06_кабельный_журнал.md')
    else:
        errs = []
        for c in cables:
            j = c.get('длина_по_журналу_м')
            p = c.get('запас_процент')
            t = c.get('итого_м')
            if j is None or t is None:
                errs.append(f'{c["id"]}: нет метража')
            elif abs(t - j * (1 + p / 100)) > 0.1:
                errs.append(f'{c["id"]}: итого {t} ≠ {j} × (1+{p}%)')
        if errs or reserve_bad:
            add(8, 'Метраж = журнал + 5–10 %, запас отдельной строкой', 'FAIL',
                '; '.join(errs + [f'запас вне 5–10 %: {", ".join(reserve_bad)}'] if reserve_bad else errs),
                '07_позиции.json')
        else:
            add(8, 'Метраж = журнал + 5–10 %, запас отдельной строкой', 'PASS',
                'метраж рассчитан по журналу с запасом 10 %', '07_позиции.json')

    # 9. Модули и резерв
    occupied = sum(p['модулей'] for p in positions if p.get('занято') and p.get('модулей', 0) > 0)
    total = shield.get('модулей_всего', 0)
    reserve = total - occupied
    mod_errors = []
    if shield.get('занято_модулей') != occupied:
        mod_errors.append(f'занято {shield.get("занято_модулей")} ≠ {occupied}')
    if shield.get('резерв_модулей') != reserve:
        mod_errors.append(f'резерв {shield.get("резерв_модулей")} ≠ {reserve}')
    if reserve < 2:
        mod_errors.append(f'резерв {reserve} < 2')
    elif total and reserve / total * 100 < 15:
        mod_errors.append(f'резерв {fmt(reserve / total * 100, 1)} % < 15 %')
    if mod_errors:
        add(9, 'Модули = компоновка + резерв ≥ 15 % и ≥ 2', 'FAIL',
            '; '.join(mod_errors), '03_группы.json; 07_позиции.json')
    else:
        add(9, 'Модули = компоновка + резерв ≥ 15 % и ≥ 2', 'PASS',
            f'занято {occupied} + резерв {reserve} = {total}; {fmt(reserve / total * 100, 1)} %',
            '03_группы.json; 07_позиции.json')

    # 10. Спецификация согласована с планами
    spec_errors = []
    qf_positions = {p.get('аппарат'): p for p in positions
                    if p.get('тип') == 'автомат' and str(p.get('аппарат', '')).startswith('QF')}
    for g in active:
        z = g.get('защита') or {}
        pos = next((p for p in positions if p['id'] == z.get('устройство')), None)
        if not pos:
            spec_errors.append(f'{g["id"]}: нет позиции {z.get("устройство")}')
            continue
        m = re.search(r'(\d+)\s*А', pos.get('параметры', ''))
        if not m or int(m.group(1)) != z.get('номинал_А'):
            spec_errors.append(f'{g["id"]}: номинал позиции не совпадает')
    used_qf = {(g.get('защита') or {}).get('аппарат') for g in active}
    orphans = [q for q in qf_positions if q not in used_qf]
    if orphans:
        spec_errors.append(f'QF без группы: {", ".join(orphans)}')
    # кабель: количество линий по сечениям против позиций спецификации
    line_counts = {}
    for l in lines:
        s = (l.get('кабель') or {}).get('сечение_мм2')
        if s:
            line_counts[s] = line_counts.get(s, 0) + 1
    for c in cables:
        s = c.get('сечение_мм2')
        if s and line_counts.get(s, 0) == 0:
            spec_errors.append(f'кабель {c["id"]}: сечение {s} не используется')
    if spec_errors:
        add(10, 'Спецификация согласована с планами', 'FAIL',
            '; '.join(spec_errors[:6]), '03_группы.json; 07_позиции.json')
    else:
        socket_points = sum(1 for p in points if p.get('вид') == 'розетка')
        switch_points = sum(1 for p in points if p.get('вид') == 'выключатель')
        add(10, 'Спецификация согласована с планами', 'PASS',
            f'{len(active)} групп ↔ {len(qf_positions)} QF; кабель: '
            + ', '.join(f'{sec(k)} мм² — {v} лин.' for k, v in sorted(line_counts.items()))
            + f'; точки: {socket_points} розеток, {switch_points} выключателей',
            '03_группы.json; 07_позиции.json')

    # 11. Замечания в 08 имеют ссылку на норму
    norm_rows = []
    in_remarks = False
    for line in docs_text['08'].splitlines():
        if line.startswith('## 2.'):
            in_remarks = True
            continue
        if in_remarks and line.startswith('## '):
            break
        if not in_remarks or not line.strip().startswith('|'):
            continue
        cells = [c.strip() for c in line.strip().strip('|').split('|')]
        if len(cells) >= 6 and cells[0].isdigit():
            norm_rows.append((int(cells[0]), cells[3], cells[2]))
    bad_norm = [(n, norm) for n, norm, _ in norm_rows
                if not norm or norm in ('—', '-')
                or not re.search(r'ПУЭ|СП\s?\d|ГОСТ|паспорт|техдокументац|проектное требование', norm, re.I)]
    if not norm_rows:
        add(11, 'Замечания в 08 имеют ссылку на норму', 'SKIP',
            'таблица замечаний не найдена', '08_нормоконтроль.md')
    elif bad_norm:
        add(11, 'Замечания в 08 имеют ссылку на норму', 'FAIL',
            'без нормы: ' + ', '.join(f'п. {n}' for n, _ in bad_norm), '08_нормоконтроль.md')
    else:
        add(11, 'Замечания в 08 имеют ссылку на норму', 'PASS',
            f'{len(norm_rows)} замечания, у всех указан документ и пункт/раздел',
            '08_нормоконтроль.md')

    # 12. «Требует уточнения» закрыт или обоснован
    gaps = []
    if unconfirmed:
        gaps.append(('неидентифицированные точки', ['V9', 'V-09', '9-й выключатель']))
    empty_groups = [g['id'] for g in active if not g.get('точки')]
    if empty_groups:
        gaps.append((f'группы без точек ({", ".join(empty_groups)})', ['Гр17', 'кондиционер']))
    if placeholders:
        gaps.append(('длины линий не замерены', ['длина', 'длины', 'обмер']))
    unsectioned = [l['id'] for l in lines if l.get('сечение_статус') == 'требует_проверки']
    if unsectioned:
        gaps.append(('сечения не подтверждены', ['сечен', 'обмер']))
    bad_height = [p['id'] for p in points if p.get('статус') == 'подтверждена'
                  and p.get('высота_статус') == 'уточнить']
    if bad_height:
        gaps.append(('высоты не заданы', ['высот', 'уточнить']))
    missing_docs = []
    for title, keys in gaps:
        if not any(k.lower() in all_docs.lower() for k in keys):
            missing_docs.append(title)
    if missing_docs:
        add(12, '«Требует уточнения» закрыт или обоснован', 'FAIL',
            'не отражено в 03/04/06/08/09: ' + ', '.join(missing_docs),
            '08_нормоконтроль.md; 09_пояснительная_записка.md')
    else:
        add(12, '«Требует уточнения» закрыт или обоснован', 'PASS',
            f'{len(gaps)} открытых пунктов, все отражены в 03/04/06/08/09',
            '08_нормоконтроль.md; 09_пояснительная_записка.md')

    # Итог
    counts = {k: sum(1 for c in checks if c['status'] == k) for k in STATUS_LABEL}
    if counts['FAIL']:
        exit_code = 1
    elif counts['WARN'] or counts['SKIP']:
        exit_code = 2
    else:
        exit_code = 0

    # Markdown-отчёт
    lines_out = [
        '# Проверка чек-листа приёмки',
        '',
        'Источник: `scripts/check_project.py`; данные — `данные/*.json`, документы — `документация/`.',
        '',
        f'**Итог:** выполнено {counts["PASS"]}, условно {counts["WARN"]}, '
        f'не проверено {counts["SKIP"]}, ошибок {counts["FAIL"]}.',
        '',
        '| № | Пункт | Статус | Факт / ожидание | Артефакт |',
        '|---|---|---|---|---|',
    ]
    for c in checks:
        fact = c['fact'].replace('|', '\\|')
        lines_out.append(f'| {c["num"]} | {c["title"]} | {STATUS_LABEL[c["status"]]} | {fact} | {c["artifact"]} |')
    lines_out += ['', '## Что блокирует зелёный прогон', '']
    blockers = [c for c in checks if c['status'] in ('FAIL', 'SKIP', 'WARN')]
    if blockers:
        for c in blockers:
            lines_out.append(f'- **{c["num"]}. {c["title"]}** — {STATUS_LABEL[c["status"]]}: {c["fact"]}')
    else:
        lines_out.append('Нет: все 12 пунктов выполнены.')

    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text('\n'.join(lines_out) + '\n', encoding='utf-8')

    if args.json:
        print(json.dumps({
            'ok': exit_code == 0,
            'exit_code': exit_code,
            'counts': counts,
            'checks': checks,
            'report': str(out_path),
        }, ensure_ascii=False, indent=2))
    else:
        print(f'Проверка чек-листа: выполнено {counts["PASS"]}, условно {counts["WARN"]}, '
              f'не проверено {counts["SKIP"]}, ошибок {counts["FAIL"]}')
        for c in checks:
            mark = {'PASS': 'OK', 'WARN': 'УСЛ', 'SKIP': 'Н/П', 'FAIL': 'ОШБ'}[c['status']]
            print(f'  [{mark}] {c["num"]:2}. {c["title"]}')
        print(f'Отчёт: {out_path.relative_to(ROOT) if out_path.is_relative_to(ROOT) else out_path}')
    return exit_code


if __name__ == '__main__':
    sys.exit(main())
