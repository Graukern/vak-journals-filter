"""Чтение результатов поиска vak.academy по специальности 2.3.4."""

from dataclasses import dataclass
from urllib.parse import urlencode

import aiohttp

from .. import __version__

SPECIALTY = "2.3.4"
SEARCH_URL = "https://vak.academy/api/search"


@dataclass
class VakResult:
    journals: list[dict]
    total: int


def parse_row(row: dict) -> dict:
    name = row["name"].strip()
    codes = row["issn"]
    if not name or not isinstance(codes, list) or row.get("t") or not row["n"]:
        raise ValueError("Неожиданный формат записи ВАК")
    specialties = [
        {"scientific_specialty": f"{code} {title}", "date": f"с {date}"}
        for code, title, date in row["specs"]
        if code == SPECIALTY
    ]
    if not specialties:
        raise ValueError(f"У журнала «{name}» нет специальности {SPECIALTY}")
    category = str(row["k"] or "none")
    if category not in {"1", "2", "3", "none"}:
        raise ValueError(f"Неизвестная категория ВАК: {category}")
    query = urlencode(
        {
            "rubriccode": "",
            "sortorder": 4,
            "titlename": codes[0] if codes else name,
            "order": 1,
        }
    )
    return {
        "id": str(row["n"]),
        "name_of_publication": name,
        "issn": ", ".join(codes),
        "specialties": specialties,
        "vak_category": category,
        "elibrary_url": f"https://elibrary.ru/titles.asp?{query}",
        "relevance": True,
    }


async def parse_vak_journals() -> VakResult:
    journals: list[dict] = []
    ids: set[str] = set()
    page = 1
    total = None
    headers = {"User-Agent": f"VakJournalsFilter/{__version__}"}
    try:
        async with aiohttp.ClientSession(
            headers=headers, timeout=aiohttp.ClientTimeout(total=20)
        ) as session:
            while True:
                params = {"code": SPECIALTY}
                if page > 1:
                    params["page"] = str(page)
                async with session.get(SEARCH_URL, params=params) as response:
                    if response.status in (402, 429):
                        raise RuntimeError(
                            "ВАК ограничил доступ к поиску. Попробуйте позже."
                        )
                    response.raise_for_status()
                    data = await response.json()
                if total is None:
                    total = data["total"]
                if (
                    not isinstance(total, int)
                    or data["total"] != total
                    or data["page"] != page
                    or data.get("fix")
                ):
                    raise ValueError("Изменились параметры выдачи ВАК")
                if not data["rows"]:
                    raise ValueError(f"Нет журналов на странице ВАК {page}")
                for row in data["rows"]:
                    journal = parse_row(row)
                    if journal["id"] in ids:
                        raise ValueError("Повторная запись в выдаче ВАК")
                    ids.add(journal["id"])
                    journals.append(journal)
                locked = data.get("lock")
                hidden = locked["n"] if locked else 0
                if len(journals) + hidden == total:
                    return VakResult(journals, total)
                if locked or len(journals) >= total or len(data["rows"]) != data["per"]:
                    raise ValueError("Количество журналов не совпало с ответом ВАК")
                page += 1
    except (
        aiohttp.ClientError,
        TimeoutError,
        KeyError,
        TypeError,
        ValueError,
        AttributeError,
    ) as exc:
        raise RuntimeError(f"Ошибка загрузки страницы ВАК {page}: {exc}") from exc
