"""Обновление локального перечня журналов."""

import asyncio

from .paths import DEFAULT_DATABASE, database_path
from .sources.rcsi import check_journals_status
from .sources.vak import VakResult, parse_vak_journals
from .storage import save_to_json


async def refresh_journals(json_filename=DEFAULT_DATABASE) -> VakResult:
    result = await parse_vak_journals()
    if not result.journals:
        raise RuntimeError("В перечне ВАК не найдены журналы по специальности 2.3.4")
    if len(result.journals) != result.total:
        raise RuntimeError("Неполный перечень ВАК")
    await check_journals_status(result.journals)
    save_to_json(result.journals, json_filename)
    return result


class ParserWrapper:
    def __init__(self, output_file=DEFAULT_DATABASE):
        self.output_file = database_path(output_file)

    def run_parser(self) -> dict:
        try:
            result = asyncio.run(refresh_journals(self.output_file))
            journals = result.journals
            return {
                "edition": journals[0].get("vak_edition", "—"),
                "unconfirmed": sum(j.get("vak_category") == "none" for j in journals),
                "journals_processed": len(journals),
                "white_list_journals": sum(
                    j.get("white_level") not in (None, "", "none") for j in journals
                ),
                "rsci_journals": sum(1 for j in journals if j.get("RSCI")),
            }
        except Exception as exc:
            return {"error": str(exc)}
