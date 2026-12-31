"""Проверка внешних источников без записи в базу приложения."""

import argparse
import asyncio

from vak_filter.sources.rcsi import check_journals_status
from vak_filter.sources.vak import parse_vak_journals


async def check(limit: int) -> None:
    result = await parse_vak_journals()
    print(f"ВАК предоставил {len(result.journals)} из {result.total} журналов")
    journals = result.journals[:limit]
    await check_journals_status(journals)
    for journal in journals:
        print(
            journal["issn"],
            journal["name_of_publication"],
            f"ВАК {journal['vak_category']}",
            f"БС {journal['white_level']}",
            "RSCI да" if journal["RSCI"] else "RSCI нет",
            journal["rcsi_url"],
            sep=" | ",
        )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--limit", type=int, default=3, help="Сколько журналов проверить в РЦНИ"
    )
    args = parser.parse_args()
    if args.limit < 1:
        parser.error("--limit должен быть положительным")
    try:
        asyncio.run(check(args.limit))
    except RuntimeError as exc:
        parser.exit(1, f"{exc}\n")
