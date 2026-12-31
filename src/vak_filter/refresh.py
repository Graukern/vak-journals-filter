#!/usr/bin/env python
# -*- coding: utf-8 -*-

"""
Модуль-обертка для парсера журналов.
Используется для запуска парсера из графического интерфейса.
"""

from .paths import DEFAULT_DATABASE, database_path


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
            # Импортируем парсер напрямую вместо запуска через subprocess
            from . import parser

            journals = parser.main(self.output_file)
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
