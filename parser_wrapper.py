#!/usr/bin/env python
# -*- coding: utf-8 -*-

"""
Модуль-обертка для парсера журналов.
Используется для запуска парсера из графического интерфейса.
"""

import os
import sys


class ParserWrapper:
    """
    Класс для запуска парсера журналов из GUI.
    """
    
    def __init__(self, output_file="vak_journals_2.3.4.json"):
        """
        Инициализация обертки парсера
        
        Args:
            output_file (str): Имя файла для сохранения результатов
        """
        # Определяем директорию приложения (директория, где находится EXE)
        if getattr(sys, 'frozen', False):
            # Если запущено как EXE
            app_dir = os.path.dirname(sys.executable)
        else:
            # Если запущено как скрипт
            app_dir = os.path.dirname(os.path.abspath(__file__))
            
        self.output_file = os.path.join(app_dir, output_file)
    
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
            import parser
            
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
