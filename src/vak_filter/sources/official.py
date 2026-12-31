"""Таблицы ФИС ГНА. Координаты колонок в пунктах PDF, начало в левом верхнем углу."""

import re
from collections import defaultdict
from datetime import datetime
from urllib.parse import urlencode

import pymupdf

SPECIALTY = "2.3.4"
DATE = r"\d{2}\.\d{2}\.\d{4}"


def as_date(text):
    return datetime.strptime(text, "%d.%m.%Y").date()


def rows(doc, boundary, number_pattern):
    # Строка может продолжаться на следующей странице без повторения номера.
    number = 0
    cells = []
    for page in doc:
        for x, y, _, _, text, *_ in page.get_text("words"):
            if x < boundary and re.fullmatch(number_pattern, text):
                if int(text.rstrip(".")) != number + 1:
                    raise ValueError(
                        f"Нарушена нумерация ВАК на стр. {page.number + 1}"
                    )
                if number:
                    yield number, cells
                number += 1
                cells = []
            elif number:
                cells.append((page.number + 1, x, y, text))
    if not number:
        raise ValueError("Нет нумерованных строк ВАК")
    yield number, cells


def active_period(cells, point, edition):
    dates = [(page, y, t) for page, x, y, t in cells if x >= 504]
    starts = [i for i, (_, _, t) in enumerate(dates) if t.lower() in ("с", "c")]
    eligible = [i for i in starts if dates[i][:2] <= (point[0], point[1] + 2)]
    if not eligible:
        raise ValueError(f"Не найден период включения на стр. {point[0]}")
    start = eligible[-1]
    end = next((i for i in starts if i > start), len(dates))
    text = " ".join(t for _, _, t in dates[start + 1 : end])
    match = re.fullmatch(rf"({DATE})(?: (?:по|до) ({DATE}))?", text)
    if not match:
        raise ValueError(f"Не распознан период на стр. {point[0]}: {text}")
    first, last = match.groups()
    if as_date(first) <= edition and (not last or edition <= as_date(last)):
        return "с " + text
    return None


def read_list(doc):
    header = doc[0].get_text()
    match = re.search(rf"по состоянию на\s+({DATE})", header)
    if not match or "ISSN" not in header:
        raise ValueError("Не распознан заголовок перечня ВАК")
    edition = as_date(match[1])
    journals = []
    for number, cells in rows(doc, 70, r"\d+\."):
        if any(
            t.rstrip(".") == SPECIALTY and not 301 <= x < 504 for _, x, _, t in cells
        ):
            raise ValueError(f"Изменилась разметка специальностей ВАК № {number}")
        points = [
            (page, y)
            for page, x, y, t in cells
            if 301 <= x < 504 and t.rstrip(".") == SPECIALTY
        ]
        periods = [(pt[0], active_period(cells, pt, edition)) for pt in points]
        valid = [(page, date) for page, date in periods if date]
        if not valid:
            continue
        name = " ".join(t for _, x, _, t in cells if 70 <= x < 235)
        codes = [t.upper().replace("Х", "X") for _, x, _, t in cells if 235 <= x < 301]
        if (
            not name
            or not codes
            or any(not re.fullmatch(r"\d{4}-\d{3}[\dX]", c) for c in codes)
        ):
            raise ValueError(f"Проверьте название и ISSN записи ВАК № {number}")
        query = urlencode(
            {"rubriccode": "", "sortorder": 4, "titlename": codes[0], "order": 1}
        )
        journals.append(
            {
                "id": str(number),
                "name_of_publication": name,
                "issn": ", ".join(codes),
                "specialties": [
                    {"scientific_specialty": SPECIALTY, "date": date}
                    for _, date in valid
                ],
                "relevance": True,
                "vak_edition": match[1],
                "vak_page": valid[0][0],
                "elibrary_url": f"https://elibrary.ru/titles.asp?{query}",
            }
        )
    if not journals:
        raise ValueError(f"ВАК не содержит записей {SPECIALTY}")
    return journals


def normalize(name):
    return re.sub(r"[^а-яa-z0-9]", "", name.casefold().replace("ё", "е"))


def read_categories(doc, edition):
    if "категорирования" not in doc[0].get_text():
        raise ValueError("Не распознан заголовок категорий ВАК")
    index = defaultdict(list)
    for number, cells in rows(doc, 94, r"\d+"):
        name = " ".join(t for _, x, _, t in cells if 94 <= x < 820)
        categories = [
            t[1] for _, x, _, t in cells if x >= 820 and re.fullmatch("[КK][123]", t)
        ]
        dates = [t for _, x, _, t in cells if x >= 900 and re.fullmatch(DATE, t)]
        if not name or not categories or not dates:
            raise ValueError(f"Не распознана строка категорий № {number}")
        # В истории изменения категории есть даты начала и окончания.
        if as_date(dates[-1]) <= edition:
            index[normalize(name)].append(
                (categories[-1], dates[-1], cells[0][0], name)
            )
    return index


# Варианты названий из распределения ВАК. Категорию всегда читаем из PDF.
ALIASES = {
    "2409-031X": "Cloud of Science",
    "2313-223X": "Computational Nanotechnology",
    "2782-3210": "Russian Technological Journal",
    "2782-6333": "Sustainable Development and Engineering Economics",
    "2414-9187": "Вестник Российского нового университета. Серия: Сложные системы: модели. анализ и управление",
    "0236-2988": "Аудит и финансовый анализ",
    "1998-0663": "Бизнес-информатика",
    "2587-6325": "Математическая физика и компьютерное моделирование",
    "2310-6018": "Моделирование, оптимизация и информационные технологии",
    "1729-6552": "Оборонный комплекс - научно-техническому прогрессу России",
    "1819-3161": "Проблемы управления",
    "3033-7402": "Ресурсы (до 21.07.2026 наименование в Перечне «Интернет-журнал «Отходы и ресурсы»)",
    "2658-6223": "Современные проблемы гражданской защиты",
    "2071-7342": "Технологии техносферной безопасности",
    "1819-2467": "Управление большими системами: сборник трудов",
    "2687-0932": "Экономика. Информатика",
}


def assign_category(journal, index):
    matches = index.get(normalize(journal["name_of_publication"]), [])
    method = "Название"
    if not matches and journal["issn"] in ALIASES:
        matches = index.get(normalize(ALIASES[journal["issn"]]), [])
        method = "Вариант названия"
    if len(matches) != 1:
        journal.update(vak_category="none", category_match="Требует проверки")
        return
    category, date, page, name = matches[0]
    journal.update(
        vak_category=category,
        category_date=date,
        category_page=page,
        category_match=method,
        category_name=name,
    )


def parse_documents(list_path, category_path):
    with pymupdf.open(list_path) as doc:
        journals = read_list(doc)
    with pymupdf.open(category_path) as doc:
        index = read_categories(doc, as_date(journals[0]["vak_edition"]))
    for journal in journals:
        assign_category(journal, index)
    if all(j["vak_category"] == "none" for j in journals):
        raise ValueError("Не удалось сопоставить ни одной категории ВАК")
    return journals
