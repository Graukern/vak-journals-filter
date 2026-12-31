import asyncio
import datetime
import re

import aiohttp
from bs4 import BeautifulSoup


def get_total_pages(soup):
    """
    Определяет общее количество страниц по информации в пагинаторе
    """
    try:
        # Ищем текст с информацией о количестве записей
        pagination_info = soup.select_one('div.dataTables_info')
        if pagination_info:
            info_text = pagination_info.text.strip()

            # Ищем общее количество записей в тексте
            match = re.search(r'из (\d+) записей', info_text)
            if match:
                total_records = int(match.group(1))
                records_per_page = 50  # На странице показывается 50 записей
                total_pages = (
                    (total_records + records_per_page - 1) // records_per_page
                )
                return total_pages

        # Если не нашли информацию о записях, пробуем найти ссылки пагинации
        pagination = soup.select_one('div.dataTables_paginate')
        if pagination:
            page_links = pagination.select('a')
            if page_links:
                # Ищем все номера страниц
                page_numbers = []
                for link in page_links:
                    try:
                        num = int(link.text.strip())
                        page_numbers.append(num)
                    except ValueError:
                        continue

                if page_numbers:
                    max_page = max(page_numbers)
                    return max_page

        # Если ничего не нашли, возвращаем 2 страницы по умолчанию
        return 2
    except Exception:
        # Если произошла ошибка, возвращаем 2 страницы по умолчанию
        return 2


async def parse_vak_journals(base_url):
    """
    Асинхронно парсит данные о журналах ВАК с указанного URL
    и возвращает список словарей с данными.
    """
    # Целевая специализация
    target_specialty = "2.3.4"

    # Заголовки для имитации браузера
    headers = {
        'User-Agent': ('Mozilla/5.0 (Windows NT 10.0; Win64; x64) '
                      'AppleWebKit/537.36 (KHTML, like Gecko) '
                      'Chrome/91.0.4472.124 Safari/537.36')
    }

    all_journals = []
    # Множество для отслеживания уже обработанных журналов
    processed_journals = set()

    try:
        async with aiohttp.ClientSession() as session:
            # Получаем первую страницу для определения общего количества

            # Добавляем таймаут 20 секунд для запроса
            async with session.get(
                base_url, headers=headers, timeout=20
            ) as response:
                response.raise_for_status()
                html_content = await response.text()
                soup = BeautifulSoup(html_content, 'html.parser')

                # Определяем общее количество страниц
                total_pages = get_total_pages(soup)

                # Создаем задачи для обработки страниц
                page_tasks = []
                for page in range(1, total_pages + 1):
                    # Формируем URL для текущей страницы
                    page_url = (
                        f"{base_url.split('?')[0]}?page={page}&records_per_page=50"
                        f"&q=&issn=&scientific_specialties=2.3.4&category="
                    )
                    page_tasks.append(
                        process_page(
                            page, page_url, headers, session, target_specialty
                        )
                    )

                # Ждем завершения всех задач и собираем результаты
                page_results = await asyncio.gather(*page_tasks)

                # Обрабатываем результаты и удаляем дубликаты
                for journals, journal_keys in page_results:
                    for journal in journals:
                        journal_key = f"{journal['id']}_{journal['issn']}"
                        if journal_key not in processed_journals:
                            all_journals.append(journal)
                            processed_journals.add(journal_key)

        print(f"Найдено {len(all_journals)} журналов со специальностью {target_specialty}")
        return all_journals

    except (aiohttp.ClientError, asyncio.TimeoutError) as exc:
        raise RuntimeError("Не удалось загрузить перечень ВАК") from exc


async def process_page(page, page_url, headers, session, target_specialty):
    """
    Асинхронно обрабатывает одну страницу с журналами ВАК.
    """
    try:
        async with session.get(
            page_url, headers=headers, timeout=20
        ) as response:
            response.raise_for_status()
            html_content = await response.text()
            soup = BeautifulSoup(html_content, 'html.parser')

            # Находим таблицу с данными
            table = soup.find('table')

            if not table:
                raise ValueError(f"На странице {page} нет таблицы ВАК")

            # Получаем все строки таблицы
            rows = table.find_all('tr')

            # Словарь для хранения текущего журнала
            current_journal = None
            prev_number = None
            has_target_specialty = False
            journal_relevance = True  # По умолчанию журнал считается актуальным

            journals = []
            journal_keys = set()

            # Пропускаем заголовок таблицы
            for row in rows[1:]:
                # Получаем все ячейки текущей строки
                cells = row.find_all('td')

                if not cells:
                    continue

                # Проверяем, есть ли номер журнала (новая запись)
                number_cell = cells[0].text.strip()

                # Если ячейка с номером не пуста - это новый журнал
                if number_cell and number_cell != prev_number:
                    # Сохраняем предыдущий журнал с нужной специальностью
                    if current_journal and has_target_specialty:
                        journal_key = f"{current_journal['id']}_{current_journal['issn']}"
                        if journal_key not in journal_keys:
                            # Добавим журнал без проверки РЦНИ
                            journals.append(current_journal)
                            journal_keys.add(journal_key)

                    # Извлекаем данные о журнале
                    journal_name = cells[1].text.strip() if len(cells) > 1 else ""
                    issn = cells[2].text.strip() if len(cells) > 2 else ""

                    # Очищаем ISSN от возможных лишних символов
                    cleaned_issn = ""
                    if issn:
                        # Удаляем все символы, кроме цифр, X и x
                        cleaned_issn = ''.join(
                            c for c in issn if c.isdigit() or c.upper() == 'X'
                        )
                        # Если длина больше 8, возможно склеены два ISSN - берем первый
                        if len(cleaned_issn) > 8:
                            cleaned_issn = cleaned_issn[:8]
                        # Форматируем ISSN с дефисом
                        if len(cleaned_issn) == 8:
                            cleaned_issn = f"{cleaned_issn[:4]}-{cleaned_issn[4:]}"

                    # Формируем ссылку на elibrary
                    elibrary_url = "none"
                    if cleaned_issn:
                        elibrary_url = (
                            f"https://elibrary.ru/titles.asp?rubriccode=&sortorder=4"
                            f"&titlename={cleaned_issn}&order=1"
                        )
                    elif journal_name:
                        # Если нет ISSN, используем название журнала
                        search_term = journal_name.replace(' ', '+')
                        elibrary_url = (
                            f"https://elibrary.ru/titles.asp?rubriccode=&sortorder=4"
                            f"&titlename={search_term}&order=1"
                        )

                    # Определяем категорию ВАК, или "none" если не указана
                    vak_category = ""
                    if len(cells) > 5:
                        vak_category = cells[5].text.strip()

                    # Если категория пустая, устанавливаем "none"
                    if not vak_category:
                        vak_category = "none"
                    # Если начинается с "К" и далее цифра, удаляем "К"
                    elif (vak_category.startswith('К')
                          and vak_category[1:].isdigit()):
                        vak_category = vak_category[1:]

                    # Создаем новый журнал
                    current_journal = {
                        "id": number_cell,
                        "name_of_publication": journal_name,
                        "issn": issn,
                        # Массив объектов {scientific_specialty, date}
                        "specialties": [],
                        "vak_category": vak_category,
                        "white_level": "none",
                        "RSCI": False,
                        "rcsi_url": "none",
                        "elibrary_url": elibrary_url,
                        "relevance": True  # По умолчанию журнал актуален
                    }

                    prev_number = number_cell
                    # Сбрасываем флаг для нового журнала
                    has_target_specialty = False
                    journal_relevance = True  # Сбрасываем статус актуальности для нового журнала

                # Извлекаем научную специальность и дату включения
                if len(cells) > 3 and current_journal:
                    specialty = cells[3].text.strip()
                    # Проверяем, содержит ли специальность нашу целевую (2.3.4)
                    if specialty and target_specialty in specialty:
                        has_target_specialty = True

                        # Получаем дату
                        date = cells[4].text.strip() if len(cells) > 4 else ""

                        # Проверка актуальности журнала по дате
                        if date and "по " in date:
                            # Формат даты: "с DD.MM.YYYY по DD.MM.YYYY"
                            match = re.search(r'по (\d{2})\.(\d{2})\.(\d{4})', date)
                            if match:
                                day, month, year = map(int, match.groups())
                                end_date = datetime.date(year, month, day)
                                today = datetime.date.today()

                                # Если срок истёк, отмечаем журнал как неактуальный
                                if end_date < today:
                                    journal_relevance = False
                                    current_journal["relevance"] = False

                        # Проверяем, что мы еще не добавили эту специальность
                        specialty_exists = False
                        for spec in current_journal["specialties"]:
                            if spec["scientific_specialty"] == specialty:
                                specialty_exists = True
                                break

                        if not specialty_exists and date:
                            # Добавляем специальность и дату как объект
                            current_journal["specialties"].append({
                                "scientific_specialty": specialty,
                                "date": date
                            })

            # Добавляем последний журнал на странице с нужной специальностью
            if current_journal and has_target_specialty:
                journal_key = f"{current_journal['id']}_{current_journal['issn']}"
                if journal_key not in journal_keys:
                    journals.append(current_journal)
                    journal_keys.add(journal_key)

            if not journals:
                raise ValueError(f"На странице {page} не найдены журналы по специальности {target_specialty}")
            return journals, journal_keys
    except (aiohttp.ClientError, asyncio.TimeoutError) as exc:
        raise RuntimeError(f"Не удалось загрузить страницу ВАК {page}") from exc
