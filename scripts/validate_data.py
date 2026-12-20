#!/usr/bin/env python3
"""Проверка данных проекта ЭМ: схема + ссылочная целостность.

Правила — раздел «Правила целостности» в данные/схема.md.

Запуск:
    python3 scripts/validate_data.py
    python3 scripts/validate_data.py --json

Коды возврата: 0 — ошибок нет (предупреждения допустимы), 1 — есть ошибки,
2 — не удалось прочитать файлы данных.
"""

import argparse
import json
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA_DIR = os.path.join(ROOT, 'данные')
PURCHASE_FILE = os.path.join(ROOT, 'рабочие', 'закупка', 'spec_сравнение.json')

FILES = {
    'points': os.path.join(DATA_DIR, '02_точки.json'),
    'groups': os.path.join(DATA_DIR, '03_группы.json'),
    'lines': os.path.join(DATA_DIR, '06_линии.json'),
    'spec': os.path.join(DATA_DIR, '07_позиции.json'),
}

ID_RE = {
    'room': re.compile(r'^П-\d{2}$'),
    'point': re.compile(r'^(Р|V|L|E|M|Т|ТВ|И)-\d{2}$'),
    'group': re.compile(r'^Гр(?:[1-9]|1[0-7])$'),
    'line': re.compile(r'^Л-\d{2}$'),
    'position': re.compile(r'^СП-\d{2}$'),
    'cable': re.compile(r'^СК-\d{2}$'),
    'material': re.compile(r'^СМ-\d{2}$'),
    'device': re.compile(r'^(Q1|QD\d+|QV\d+|QF\d+)$'),
}

ENUMS = {
    'вид': {'розетка', 'вывод', 'светильник', 'выключатель', 'вентилятор',
            'терморегулятор', 'слаботочка'},
    'статус_точки': {'подтверждена', 'требует_уточнения'},
    'статус_данных': {'по_плану', 'требует_замера', 'уточнить'},
    'привязка_статус': {'по_плану', 'по_факту', 'требует_замера', 'уточнить'},
    'высота_статус': {'по_плану', 'требует_замера', 'уточнить'},
    'статус_группы': {'активна', 'объединена'},
    'тип_узо': {'A', 'AC', 'A-S'},
    'длина_статус': {'замерена', 'требует_замера', 'оценочная'},
    'сечение_статус': {'подтверждено', 'требует_проверки'},
    'тип_позиции': {'автомат', 'узо', 'реле_напряжения', 'корпус', 'шина',
                    'гребёнка', 'клемма', 'маркировка', 'резерв', 'прочее'},
    'тип_ввода': {'автомат', 'узо', 'реле_напряжения'},
}

errors = []
warnings = []


def err(rule, msg):
    errors.append(f'[{rule}] {msg}')


def warn(rule, msg):
    warnings.append(f'[{rule}] {msg}')


def is_num(v):
    return isinstance(v, (int, float)) and not isinstance(v, bool)


def check_fields(rule, obj, kind, spec, where):
    for field, (types, required, enum) in spec.items():
        if field not in obj:
            err(rule, f'{where}: нет поля «{field}»')
            continue
        v = obj[field]
        if v is None:
            if NUL not in types:
                err(rule, f'{where}: поле «{field}» = null, обязательно')
            continue
        if not any(t(v) for t in types if t is not NUL):
            names = '/'.join(TYPE_NAMES.get(id(t), getattr(t, '__name__', '?')) for t in types)
            err(rule, f'{where}: поле «{field}» — неверный тип, ожидался {names}: {v!r}')
            continue
        if enum and v not in ENUMS[enum]:
            err(rule, f'{where}: поле «{field}» = {v!r}, допустимо: {sorted(ENUMS[enum])}')


str_ = lambda v: isinstance(v, str)
int_ = lambda v: isinstance(v, int) and not isinstance(v, bool)
num_ = is_num
bool_ = lambda v: isinstance(v, bool)
list_ = lambda v: isinstance(v, list)
dict_ = lambda v: isinstance(v, dict)
NUL = lambda v: v is None

TYPE_NAMES = {
    id(str_): 'string', id(int_): 'integer', id(num_): 'number',
    id(bool_): 'boolean', id(list_): 'array', id(dict_): 'object', id(NUL): 'null',
}


def opt(*types):
    return (types + (NUL,))


def load(name):
    path = FILES[name]
    try:
        with open(path, encoding='utf-8') as f:
            return json.load(f)
    except FileNotFoundError:
        err('V1', f'нет файла {os.path.relpath(path, ROOT)}')
    except json.JSONDecodeError as e:
        err('V1', f'{os.path.relpath(path, ROOT)}: некорректный JSON — {e}')
    except OSError as e:
        err('V1', f'{os.path.relpath(path, ROOT)}: не читается — {e}')
    return None


def check_toplevel(rule, doc, name, keys):
    if not isinstance(doc, dict):
        err(rule, f'{name}: ожидался объект на верхнем уровне')
        return False
    if doc.get('версия') != '1.0':
        err(rule, f'{name}: «версия» = {doc.get("версия")!r}, ожидалось «1.0»')
    if not isinstance(doc.get('источник'), str) or not doc.get('источник'):
        err(rule, f'{name}: нет «источник»')
    ok = True
    for k in keys:
        if k not in doc:
            err(rule, f'{name}: нет раздела «{k}»')
            ok = False
    return ok


ROOM_SPEC = {
    'id': ((str_,), True, None),
    'название': ((str_,), True, None),
    'площадь_м2': (opt(num_), True, None),
    'периметр_м': (opt(num_), True, None),
    'высота_мм': (opt(int_), True, None),
    'статус_данных': ((str_,), True, 'статус_данных'),
    'примечание': ((str_,), True, None),
}

POINT_SPEC = {
    'id': ((str_,), True, None),
    'обозначение': ((str_,), True, None),
    'вид': ((str_,), True, 'вид'),
    'тип': ((str_,), True, None),
    'помещение': (opt(str_), True, None),
    'зона': ((str_,), True, None),
    'привязка': ((str_,), True, None),
    'привязка_статус': ((str_,), True, 'привязка_статус'),
    'высота_мм': (opt(int_), True, None),
    'высота_статус': ((str_,), True, 'высота_статус'),
    'группа': (opt(str_), True, None),
    'линия': (opt(str_), True, None),
    'управление': (opt(str_), True, None),
    'управляет': (opt(str_), True, None),
    'статус': ((str_,), True, 'статус_точки'),
    'в_объёме': ((bool_,), True, None),
    'примечание': ((str_,), True, None),
}

GROUP_SPEC = {
    'id': ((str_,), True, None),
    'назначение': ((str_,), True, None),
    'статус': ((str_,), True, 'статус_группы'),
    'объединена_с': (opt(str_), True, None),
    'линия': (opt(str_), True, None),
    'защита': (opt(dict_), True, None),
    'узо': (opt(dict_), True, None),
    'кабель': (opt(dict_), True, None),
    'нагрузка': (opt(dict_), True, None),
    'точки': ((list_,), True, None),
    'примечание': ((str_,), True, None),
}

LINE_SPEC = {
    'id': ((str_,), True, None),
    'группа': ((str_,), True, None),
    'откуда': ((str_,), True, None),
    'куда': ((str_,), True, None),
    'кабель': ((dict_,), True, None),
    'сечение_статус': ((str_,), True, 'сечение_статус'),
    'способ_прокладки': ((str_,), True, None),
    'длина_м': (opt(num_), True, None),
    'длина_статус': ((str_,), True, 'длина_статус'),
    'оценка_м': (opt(num_), True, None),
    'точки': ((list_,), True, None),
    'примечание': ((str_,), True, None),
}

POSITION_SPEC = {
    'id': ((str_,), True, None),
    'наименование': ((str_,), True, None),
    'параметры': ((str_,), True, None),
    'тип': ((str_,), True, 'тип_позиции'),
    'аппарат': (opt(str_), True, None),
    'модулей': ((int_,), True, None),
    'занято': ((bool_,), True, None),
    'ед': ((str_,), True, None),
    'кол_во': ((num_,), True, None),
    'примечание': ((str_,), True, None),
    'закупка': ((list_,), True, None),
}

CABLE_SPEC = {
    'id': ((str_,), True, None),
    'марка': ((str_,), True, None),
    'завод': (opt(str_), True, None),
    'сечение_мм2': ((num_,), True, None),
    'жил': ((int_,), True, None),
    'длина_по_журналу_м': (opt(num_), True, None),
    'запас_процент': ((num_,), True, None),
    'итого_м': (opt(num_), True, None),
    'примечание': ((str_,), True, None),
    'закупка': ((list_,), True, None),
}

MATERIAL_SPEC = {
    'id': ((str_,), True, None),
    'наименование': ((str_,), True, None),
    'параметры': ((str_,), True, None),
    'ед': ((str_,), True, None),
    'кол_во': (opt(num_), True, None),
    'примечание': ((str_,), True, None),
    'закупка': ((list_,), True, None),
}


def unique_ids(rule, records, pattern, label):
    seen = {}
    for r in records:
        rid = r.get('id')
        if not isinstance(rid, str):
            continue
        if not pattern.match(rid):
            err(rule, f'{label}: ID «{rid}» не соответствует шаблону {pattern.pattern}')
        if rid in seen:
            err(rule, f'{label}: ID «{rid}» повторяется')
        seen[rid] = r
    return seen


def load_purchase():
    try:
        with open(PURCHASE_FILE, encoding='utf-8') as f:
            doc = json.load(f)
        rows = doc['sheets'][0]['rows']
        result = set()
        for r in rows:
            m = re.match(r'^(\d+(?:\.\d+)?)', str(r[0]))
            if m and r[1]:
                result.add((m.group(1), str(r[1])))
        return result
    except (OSError, json.JSONDecodeError, KeyError, IndexError):
        return None


def main():
    ap = argparse.ArgumentParser(description='Проверка данных проекта ЭМ')
    ap.add_argument('--json', action='store_true', help='вывод в JSON')
    ap.add_argument('--data', default=DATA_DIR, help='каталог данных (по умолчанию данные/)')
    args = ap.parse_args()

    global FILES
    FILES = {k: os.path.join(args.data, os.path.basename(v)) for k, v in FILES.items()}

    docs = {k: load(k) for k in FILES}
    if any(v is None for v in docs.values()):
        return finish(args, {})

    points_doc = docs['points']
    groups_doc = docs['groups']
    lines_doc = docs['lines']
    spec_doc = docs['spec']

    ok = True
    ok &= check_toplevel('V1', points_doc, '02_точки.json', ('помещения', 'точки'))
    ok &= check_toplevel('V1', groups_doc, '03_группы.json', ('щит', 'ввод', 'группы'))
    ok &= check_toplevel('V1', lines_doc, '06_линии.json', ('линии',))
    ok &= check_toplevel('V1', spec_doc, '07_позиции.json', ('щит', 'кабель', 'материалы'))
    if not ok:
        return finish(args, {})

    rooms = points_doc['помещения']
    points = points_doc['точки']
    groups = groups_doc['группы']
    vvod = groups_doc['ввод']
    lines = lines_doc['линии']
    positions = spec_doc['щит']
    cables = spec_doc['кабель']
    materials = spec_doc['материалы']

    # V2 — ID
    room_ids = unique_ids('V2', rooms, ID_RE['room'], 'помещения')
    point_ids = unique_ids('V2', points, ID_RE['point'], 'точки')
    group_ids = unique_ids('V2', groups, ID_RE['group'], 'группы')
    line_ids = unique_ids('V2', lines, ID_RE['line'], 'линии')
    pos_ids = unique_ids('V2', positions, ID_RE['position'], 'позиции щита')
    cable_ids = unique_ids('V2', cables, ID_RE['cable'], 'кабель')
    mat_ids = unique_ids('V2', materials, ID_RE['material'], 'материалы')
    vvod_ids = unique_ids('V2', vvod, ID_RE['device'], 'вводные аппараты')

    # V3/V4 — поля, типы, перечисления
    for r in rooms:
        check_fields('V3', r, 'room', ROOM_SPEC, f'помещение {r.get("id")}')
    for p in points:
        check_fields('V3', p, 'point', POINT_SPEC, f'точка {p.get("id")}')
    for g in groups:
        check_fields('V3', g, 'group', GROUP_SPEC, f'группа {g.get("id")}')
    for l in lines:
        check_fields('V3', l, 'line', LINE_SPEC, f'линия {l.get("id")}')
    for p in positions:
        check_fields('V3', p, 'position', POSITION_SPEC, f'позиция {p.get("id")}')
    for c in cables:
        check_fields('V3', c, 'cable', CABLE_SPEC, f'кабель {c.get("id")}')
    for m in materials:
        check_fields('V3', m, 'material', MATERIAL_SPEC, f'материал {m.get("id")}')
    for v in vvod:
        check_fields('V3', v, 'vvod', {
            'id': ((str_,), True, None),
            'устройство': ((str_,), True, None),
            'тип': ((str_,), True, 'тип_ввода'),
            'номинал_А': ((num_,), True, None),
            'характеристика': (opt(str_), True, None),
            'тип_узо': (opt(str_), True, 'тип_узо'),
            'уставка_ма': (opt(int_), True, None),
            'селективное': ((bool_,), True, None),
            'модулей': ((int_,), True, None),
            'примечание': ((str_,), True, None),
        }, f'ввод {v.get("id")}')

    # V5 — помещение
    for p in points:
        if p.get('помещение') and p['помещение'] not in room_ids:
            err('V5', f'{p["id"]}: помещение «{p["помещение"]}» отсутствует в 02')

    # V6/V7 — группа и линия точки
    for p in points:
        if p.get('группа'):
            g = group_ids.get(p['группа'])
            if not g:
                err('V6', f'{p["id"]}: группа «{p["группа"]}» отсутствует в 03')
                continue
            if p.get('линия') != g.get('линия'):
                err('V7', f'{p["id"]}: линия «{p.get("линия")}» не совпадает с линией группы '
                          f'«{g.get("линия")}»')
        elif p.get('линия'):
            err('V6', f'{p["id"]}: указана линия без группы')
        if p.get('линия') and p['линия'] not in line_ids:
            err('V7', f'{p["id"]}: линия «{p["линия"]}» отсутствует в 06')

    # V8 — группа ↔ линия
    for g in groups:
        if g.get('линия'):
            l = line_ids.get(g['линия'])
            if not l:
                err('V8', f'{g["id"]}: линия «{g["линия"]}» отсутствует в 06')
            elif l.get('группа') != g['id']:
                err('V8', f'{g["id"]}: линия «{g["линия"]}» относится к «{l.get("группа")}»')
    for l in lines:
        if l.get('группа') == 'Ввод':
            if l['id'] != 'Л-00':
                err('V8', f'{l["id"]}: ввод должен иметь ID Л-00')
            continue
        if l.get('группа') not in group_ids:
            err('V8', f'{l["id"]}: группа «{l.get("группа")}» отсутствует в 03')

    # V9 — точки группы и линии
    for g in groups:
        own = sorted(p['id'] for p in points if p.get('группа') == g['id'])
        if sorted(g.get('точки') or []) != own:
            err('V9', f'{g["id"]}: список точек в группе {sorted(g.get("точки") or [])} '
                      f'≠ фактическим {own}')
    for l in lines:
        if l.get('группа') == 'Ввод':
            if l.get('точки'):
                err('V9', f'{l["id"]}: у ввода не должно быть точек')
            continue
        own = sorted(p['id'] for p in points if p.get('линия') == l['id'])
        if sorted(l.get('точки') or []) != own:
            err('V9', f'{l["id"]}: список точек в линии {sorted(l.get("точки") or [])} '
                      f'≠ фактическим {own}')

    # V10/V11 — защита и УЗО группы
    for g in groups:
        if g.get('статус') != 'активна':
            continue
        z = g.get('защита')
        if z:
            pos = pos_ids.get(z.get('устройство'))
            if not pos:
                err('V10', f'{g["id"]}: позиция защиты «{z.get("устройство")}» отсутствует')
            else:
                if pos.get('аппарат') != z.get('аппарат'):
                    err('V10', f'{g["id"]}: аппарат «{z.get("аппарат")}» не совпадает с позицией '
                               f'«{pos["id"]}» ({pos.get("аппарат")})')
                if pos.get('тип') != 'автомат':
                    err('V10', f'{g["id"]}: позиция защиты «{pos["id"]}» не автомат')
                m = re.search(r'(\d+)\s*А', pos.get('параметры', ''))
                if not m:
                    err('V11', f'{pos["id"]}: не удалось прочитать номинал из «{pos.get("параметры")}»')
                elif z.get('номинал_А') != int(m.group(1)):
                    err('V11', f'{g["id"]}: номинал защиты {z.get("номинал_А")} А ≠ номиналу '
                               f'позиции {pos["id"]} ({m.group(1)} А)')
        u = g.get('узо')
        if u:
            if u.get('устройство') not in vvod_ids:
                err('V10', f'{g["id"]}: УЗО «{u.get("устройство")}» отсутствует среди вводных аппаратов')
            else:
                ud = vvod_ids[u['устройство']]
                if ud.get('тип') != 'узо':
                    err('V10', f'{g["id"]}: «{u["устройство"]}» не является УЗО')
                if ud.get('уставка_ма') != u.get('уставка_ма'):
                    err('V10', f'{g["id"]}: уставка УЗО {u.get("уставка_ма")} мА ≠ паспорту '
                               f'{ud.get("уставка_ма")} мА')

    # V12 — комплект активной группы
    for g in groups:
        if g.get('статус') != 'активна':
            continue
        for field, label in (('линия', 'линия'), ('защита', 'QF'), ('узо', 'УЗО'),
                             ('кабель', 'кабель'), ('нагрузка', 'расчёт нагрузки')):
            if g.get(field) is None:
                err('V12', f'{g["id"]}: нет «{label}»')

    # V13 — расчёт нагрузки
    for g in groups:
        n = g.get('нагрузка')
        if not n:
            continue
        p_ust, ks = n.get('Pуст_кВт'), n.get('Kс')
        p_calc, i_calc = n.get('Pрасч_кВт'), n.get('Iрасч_А')
        if not all(is_num(x) for x in (p_ust, ks, p_calc, i_calc)):
            err('V13', f'{g["id"]}: в нагрузке не числа')
            continue
        if abs(p_ust * ks - p_calc) > 0.011:
            err('V13', f'{g["id"]}: Pрасч {p_calc} ≠ Pуст×Kс = {round(p_ust * ks, 3)}')
        if abs(p_calc * 1000 / 230 - i_calc) > 0.1:
            err('V13', f'{g["id"]}: Iрасч {i_calc} ≠ Pрасч×1000/230 = {round(p_calc * 1000 / 230, 2)}')

    # V14 — путь точки до позиции спецификации
    for p in points:
        if not p.get('в_объёме') or p.get('статус') != 'подтверждена':
            continue
        g = group_ids.get(p.get('группа'))
        if not g:
            err('V14', f'{p["id"]}: нет группы — путь до спецификации не замкнут')
            continue
        if not g.get('защита') or g['защита'].get('устройство') not in pos_ids:
            err('V14', f'{p["id"]}: у группы {g["id"]} нет позиции защиты')

    # V15/V16 — модули и резерв
    shield = groups_doc.get('щит') or {}
    occupied = sum(p['модулей'] for p in positions if p.get('занято') and p.get('модулей', 0) > 0)
    total = shield.get('модулей_всего')
    reserve = shield.get('резерв_модулей')
    if shield.get('занято_модулей') != occupied:
        err('V15', f'щит: занято {shield.get("занято_модулей")} модулей ≠ сумме позиций {occupied}')
    if is_num(total) and is_num(reserve):
        if reserve != total - occupied:
            err('V15', f'щит: резерв {reserve} ≠ всего {total} − занято {occupied}')
        if total - occupied < 2:
            err('V16', f'щит: резерв {total - occupied} модулей < 2')
        elif (total - occupied) / total * 100 < 15:
            err('V16', f'щит: резерв {round((total - occupied) / total * 100, 1)} % < 15 %')
        if shield.get('рядов') and shield.get('модулей_в_ряду'):
            if shield['рядов'] * shield['модулей_в_ряду'] != total:
                err('V15', 'щит: рядов × модулей в ряду ≠ модулей всего')
    if shield.get('корпус') not in pos_ids:
        err('V10', f'щит: корпус «{shield.get("корпус")}» отсутствует в позициях')

    # V17 — длина
    for l in lines:
        if l.get('длина_м') is not None and l.get('длина_статус') != 'замерена':
            err('V17', f'{l["id"]}: длина задана, но статус «{l.get("длина_статус")}»')
        if l.get('длина_м') is None and l.get('длина_статус') == 'замерена':
            err('V17', f'{l["id"]}: статус «замерена» без длины')

    # V18 — закупка
    purchase = load_purchase()
    if purchase is None:
        warn('V18', 'spec_сравнение.json не найден — ссылки закупки не проверены')
    else:
        for p in positions + cables + materials:
            for item in p.get('закупка') or []:
                if not isinstance(item, dict):
                    err('V18', f'{p["id"]}: элемент закупки не объект')
                    continue
                key = (str(item.get('позиция')), str(item.get('артикул')))
                if key not in purchase:
                    err('V18', f'{p["id"]}: строка закупки {key} отсутствует в spec_сравнение.json')

    # V19 — объединённая группа
    for g in groups:
        if g.get('статус') != 'объединена':
            continue
        for field in ('линия', 'защита', 'узо', 'кабель'):
            if g.get(field) is not None:
                err('V19', f'{g["id"]}: объединённая группа имеет «{field}»')
        if g.get('точки'):
            err('V19', f'{g["id"]}: объединённая группа имеет точки')

    # V20 — точки вне объёма
    for p in points:
        if not p.get('в_объёме') and (p.get('группа') or p.get('линия')):
            err('V20', f'{p["id"]}: точка вне объёма привязана к группе/линии')

    # V21 — подтверждённое сечение
    for l in lines:
        if l.get('сечение_статус') == 'подтверждено':
            c = l.get('кабель') or {}
            if c.get('сечение_мм2') is None or c.get('жил') is None:
                err('V21', f'{l["id"]}: сечение подтверждено, но не задано')

    # Предупреждения
    unknown_h = [p['id'] for p in points
                 if p.get('высота_статус') == 'уточнить' and p.get('статус') == 'подтверждена']
    if unknown_h:
        warn('W1', f'высота не задана у {len(unknown_h)} точек: {", ".join(unknown_h)}')
    unconfirmed = [p['id'] for p in points if p.get('статус') == 'требует_уточнения']
    if unconfirmed:
        warn('W2', f'точки с неопределённым статусом: {", ".join(unconfirmed)} '
                  f'(из них без группы: {", ".join(p for p in unconfirmed if not point_ids[p].get("группа"))})'
             if any(not point_ids[p].get('группа') for p in unconfirmed) else
                  f'точки с неопределённым статусом: {", ".join(unconfirmed)}')
    empty_groups = [g['id'] for g in groups if g.get('статус') == 'активна' and not g.get('точки')]
    if empty_groups:
        warn('W3', f'активные группы без точек в ведомости: {", ".join(empty_groups)} '
                   f'(вывод по месту — требует включения в ведомость)')
    no_len = [l['id'] for l in lines if l.get('длина_м') is None]
    if no_len:
        warn('W4', f'без длины: {len(no_len)} линий — требует замера (оценки по видео в отдельном поле)')

    stats = {
        'помещения': len(rooms),
        'точки': len(points),
        'группы': len(groups),
        'активные группы': sum(1 for g in groups if g.get('статус') == 'активна'),
        'линии': len(lines),
        'позиции щита': len(positions),
        'занято модулей': occupied,
        'резерв модулей': reserve,
    }
    return finish(args, stats)


def finish(args, stats):
    if args.json:
        print(json.dumps({
            'ok': not errors,
            'ошибки': errors,
            'предупреждения': warnings,
            'сводка': stats,
        }, ensure_ascii=False, indent=2))
    else:
        print('Проверка данных проекта ЩР-1')
        print('=' * 60)
        if stats:
            for k, v in stats.items():
                print(f'  {k:<18} {v}')
            print('-' * 60)
        if errors:
            print(f'ОШИБКИ ({len(errors)}):')
            for e in errors:
                print('  ✗', e)
        else:
            print('ОШИБКИ: нет')
        if warnings:
            print(f'ПРЕДУПРЕЖДЕНИЯ ({len(warnings)}):')
            for w in warnings:
                print('  !', w)
        print('-' * 60)
        print(f'ИТОГ: ошибок {len(errors)}, предупреждений {len(warnings)}')
    return 0 if not errors else 1


if __name__ == '__main__':
    sys.exit(main())
