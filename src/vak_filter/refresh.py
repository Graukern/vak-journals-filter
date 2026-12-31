"""Обновление локального перечня журналов."""

import asyncio

from .paths import DEFAULT_DATABASE, database_path
from .sources.rcsi import check_journals_status
from .sources.vak import parse_vak_journals
from .storage import save_to_json


async def refresh_journals(json_filename=DEFAULT_DATABASE):
    base_url = (
        "https://vak.academy/?q=&issn=&scientific_specialties=2.3.4&category="
        "&records_per_page=50"
    )
    journals = await parse_vak_journals(base_url)
    if not journals:
        raise RuntimeError("В перечне ВАК не найдены журналы по специальности 2.3.4")
    await check_journals_status(journals)
    save_to_json(journals, json_filename)
    return journals


class ParserWrapper:
    """
    Класс для запуска парсера журналов из GUI.
    """

    def __init__(self, output_file=DEFAULT_DATABASE):
        """
        Инициализация обертки парсера

        Args:
            output_file (str): Имя файла для сохранения результатов
        """
        self.output_file = database_path(output_file)

    def run_parser(self):
        """
        Запуск парсера и возврат результатов

        Returns:
            dict: Словарь с результатами парсинга:
                  journals_processed - количество обработанных журналов
                  white_list_journals - количество журналов в белом списке
                  rsci_journals - количество журналов в RSCI
        """
        try:
            journals = asyncio.run(refresh_journals(self.output_file))
            return {
                "journals_processed": len(journals),
                "white_list_journals": sum(
                    j.get("white_level") not in (None, "", "none") for j in journals
                ),
                "rsci_journals": sum(1 for j in journals if j.get("RSCI")),
            }
        except Exception as e:
            # В случае любой ошибки возвращаем нули
            return {
                "journals_processed": 0,
                "white_list_journals": 0,
                "rsci_journals": 0,
                "error": str(e)
            }
