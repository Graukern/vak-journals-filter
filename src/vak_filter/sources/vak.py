"""Загрузка перечня и распределения журналов с портала ВАК при Минобрнауки."""

import hashlib
import json
import os
import tempfile
from dataclasses import dataclass
from pathlib import Path
from urllib.parse import urlsplit

import aiohttp

from .. import __version__
from .official import parse_documents

INDEX = "https://vak.gisnauka.ru/api/news/news-list"
TITLES = ("перечень рецензируемых научных изданий", "распределение журналов перечня")
MAX_BYTES = 50 * 1024 * 1024


@dataclass
class VakResult:
    journals: list[dict]
    total: int


def links(nodes):
    for node in nodes:
        if not isinstance(node, dict):
            continue
        children = node.get("children", [])
        if node.get("type") == "a":
            yield (
                "".join(t for t in children if isinstance(t, str)).strip().casefold(),
                node["attributes"]["href"],
            )
        else:
            yield from links(children)


async def discover(session):
    found = {}
    page = 1
    while True:
        async with session.get(
            INDEX, params={"type": "19", "page": str(page)}, allow_redirects=False
        ) as response:
            response.raise_for_status()
            data = await response.json()
        for item in data["results"]:
            title_text = item["name"].casefold()
            if not item.get("info") or not (
                title_text.startswith(TITLES[0])
                or "распределение журналов" in title_text
            ):
                continue
            for title, url in links(json.loads(item["info"])):
                for prefix in TITLES:
                    if prefix in found or not title.startswith(prefix):
                        continue
                    parsed = urlsplit(url)
                    if (
                        parsed.scheme != "https"
                        or parsed.netloc != "vak.gisnauka.ru"
                        or not parsed.path.startswith("/s3-files/")
                        or not parsed.path.lower().endswith(".pdf")
                    ):
                        raise ValueError("Неожиданный адрес документа ВАК")
                    found[prefix] = url
        if len(found) == 2:
            return tuple(found[t] for t in TITLES)
        if not data.get("next") or not data["results"] or page >= data["count"]:
            raise ValueError("ВАК не опубликовал обе таблицы в ожидаемом формате")
        page += 1


async def download(session, url, cache):
    key = hashlib.sha256(url.encode()).hexdigest()
    path = cache / f"{key}.pdf"
    digest = path.with_suffix(".sha256")
    if (
        path.exists()
        and digest.exists()
        and hashlib.sha256(path.read_bytes()).hexdigest() == digest.read_text()
    ):
        return path
    async with session.get(url, allow_redirects=False) as response:
        response.raise_for_status()
        if response.status != 200:
            raise ValueError(f"ВАК вернул HTTP {response.status}")
        content = bytearray()
        async for part in response.content.iter_chunked(131072):
            content.extend(part)
            if len(content) > MAX_BYTES:
                raise ValueError("Превышен размер файла ВАК")
    if not content.startswith(b"%PDF-") or b"%%EOF" not in content[-1024:]:
        raise ValueError("Получен неполный PDF ВАК")
    with tempfile.NamedTemporaryFile(dir=cache, delete=False) as tmp:
        tmp.write(content)
    Path(tmp.name).replace(path)
    digest.write_text(hashlib.sha256(content).hexdigest())
    return path


async def parse_vak_journals(cache_dir: Path | None = None) -> VakResult:
    cache = (
        cache_dir
        or Path(os.environ.get("LOCALAPPDATA", Path.home() / ".cache"))
        / "VakFilter"
        / "pdf"
    )
    cache.mkdir(parents=True, exist_ok=True)
    try:
        async with aiohttp.ClientSession(
            headers={"User-Agent": f"VakJournalsFilter/{__version__}"},
            timeout=aiohttp.ClientTimeout(total=90),
        ) as session:
            registry, categories = await discover(session)
            first = await download(session, registry, cache)
            second = await download(session, categories, cache)
        journals = parse_documents(first, second)
        for journal in journals:
            journal.update(vak_url=registry, category_url=categories)
        return VakResult(journals, len(journals))
    except (aiohttp.ClientError, TimeoutError, KeyError, ValueError, TypeError) as exc:
        raise RuntimeError(f"Ошибка загрузки документов ВАК: {exc}") from exc
