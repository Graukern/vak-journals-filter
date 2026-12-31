"""Проверка журналов по точному ISSN в каталоге РЦНИ."""

import asyncio
import re
from urllib.parse import urljoin

import aiohttp
from bs4 import BeautifulSoup

CATALOG = "https://journalrank.rcsi.science/ru/record-sources/"
TIMEOUT = aiohttp.ClientTimeout(total=15)


def find_record(page: BeautifulSoup, query: str, *, rsci: bool = False) -> str | None:
    if rsci and not page.select_one("input[name=rs][checked]"):
        raise ValueError("РЦНИ не подтвердил применение фильтра RSCI")
    cards = page.select(".record-source-info")
    if not cards and page.find(string=re.compile(r"^\s*Ничего не найдено\s*$")):
        return None
    matches = set()
    for card in cards:
        link = card.select_one('a[href*="/record-sources/details/"]')
        if not link:
            continue
        identifiers = [
            tag.get_text(strip=True).upper() for tag in card.select(".standard-code")
        ]
        if (
            query in identifiers
            or link.get_text(strip=True).casefold() == query.casefold()
        ):
            href = str(link["href"])
            if re.fullmatch(r"/ru/record-sources/details/\d+/?", href):
                matches.add(urljoin(CATALOG, href))
    if len(matches) != 1:
        raise ValueError(f"РЦНИ не вернул однозначного совпадения для {query}")
    return matches.pop()


def parse_level(page: BeautifulSoup) -> str:
    level = page.select_one(".rs-level-value, .level-circle-value, .level-value")
    if level and level.get_text(strip=True) in {"1", "2", "3", "4"}:
        return level.get_text(strip=True)
    raise ValueError("Не удалось определить уровень белого списка РЦНИ")


async def get_page(
    session: aiohttp.ClientSession, url: str, **params: str
) -> BeautifulSoup:
    async with session.get(url, params=params, timeout=TIMEOUT) as response:
        response.raise_for_status()
        return BeautifulSoup(await response.text(), "html.parser")


async def check_rcsi_status(
    issn: str, journal_name: str = "", session: aiohttp.ClientSession | None = None
):
    if session is None:
        async with aiohttp.ClientSession() as client:
            return await check_rcsi_status(issn, journal_name, client)

    codes = re.findall(r"(\d{4})-?(\d{3}[\dX])", issn.upper())
    queries = [f"{a}-{b}" for a, b in codes] or [journal_name.strip()]
    if not queries[0]:
        raise ValueError("Для поиска в РЦНИ нужен ISSN или название журнала")
    try:
        for query in queries:
            page = await get_page(session, CATALOG, s=query, adv="true")
            url = find_record(page, query)
            if not url:
                continue
            level = parse_level(await get_page(session, url))
            filtered = await get_page(session, CATALOG, s=query, adv="true", rs="true")
            match = find_record(filtered, query, rsci=True)
            if match and match != url:
                raise ValueError(f"Карточки РЦНИ и RSCI не совпали для {query}")
            return {"white_level": level, "RSCI": bool(match), "rcsi_url": url}
        return {"white_level": "none", "RSCI": False, "rcsi_url": "none"}
    except (aiohttp.ClientError, TimeoutError, ValueError) as exc:
        raise RuntimeError(f"Ошибка РЦНИ для {issn or journal_name}: {exc}") from exc


async def check_journals_status(journals_data):
    semaphore = asyncio.Semaphore(3)
    async with aiohttp.ClientSession() as session:

        async def check(journal):
            async with semaphore:
                return await check_rcsi_status(
                    journal.get("issn", ""),
                    journal.get("name_of_publication", ""),
                    session,
                )

        results = await asyncio.gather(*(check(j) for j in journals_data))

    for journal, status in zip(journals_data, results, strict=True):
        journal.update(status)
    return journals_data
