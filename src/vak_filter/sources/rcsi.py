import asyncio
import re

import aiohttp
from bs4 import BeautifulSoup


async def check_rcsi_status(issn, journal_name="", session=None):
    """
    Асинхронно проверяет статус журнала в базе РЦНИ и RSCI по его ISSN или названию.

    Args:
        issn (str): ISSN журнала для проверки
        journal_name (str): Название журнала (используется если поиск по ISSN
                           не дал результатов)
        session (aiohttp.ClientSession): Сессия для выполнения запросов

    Returns:
        dict: словарь с ключами 'white_level' и 'RSCI' и их значениями
    """
    should_close_session = False
    if not session:
        session = aiohttp.ClientSession()
        should_close_session = True

    try:
        if not issn and not journal_name:
            return {
                "white_level": "none",
                "RSCI": False,
                "rcsi_url": "none"
            }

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

        # Статус по умолчанию
        status = {
            "white_level": "none",
            "RSCI": False,
            "rcsi_url": "none"
        }

        # Заголовки для имитации браузера
        headers = {
            'User-Agent': ('Mozilla/5.0 (Windows NT 10.0; Win64; x64) '
                          'AppleWebKit/537.36 (KHTML, like Gecko) '
                          'Chrome/91.0.4472.124 Safari/537.36'),
            'Accept': ('text/html,application/xhtml+xml,application/xml;q=0.9,'
                      'image/webp,*/*;q=0.8'),
            'Accept-Language': 'ru-RU,ru;q=0.8,en-US;q=0.5,en;q=0.3',
            'Connection': 'keep-alive',
            'Upgrade-Insecure-Requests': '1',
            'Cache-Control': 'max-age=0'
        }

        # Сначала пробуем поиск по ISSN, если он есть
        found_by_issn = False
        if cleaned_issn:
            # Проверяем наличие в белом списке по точному URL с очищенным ISSN
            white_list_url = (
                f"https://journalrank.rcsi.science/ru/record-sources/"
                f"?s={cleaned_issn}&adv=true"
            )

            # Добавляем таймаут 15 секунд для запроса
            async with session.get(
                white_list_url, headers=headers, timeout=15
            ) as response:
                response.raise_for_status()
                html_content = await response.text()

                # Парсим страницу с результатами поиска
                soup = BeautifulSoup(html_content, 'html.parser')

                # Проверяем наличие результатов
                no_results_text = soup.find(
                    string=re.compile('Ничего не найдено')
                )

                if not no_results_text:
                    found_by_issn = True
                    links = soup.select('a[href*="/record-sources/details/"]')
                    # Продолжаем обработку найденного журнала...
                else:
                    # Не найден в базе РЦНИ, пробуем альтернативные методы
                    pass

        # Если по ISSN не нашли и есть название журнала, пробуем поиск по названию
        if not found_by_issn and journal_name:
            # Формируем URL для поиска по названию
            search_term = journal_name.replace(' ', '+')
            search_url = (
                f"https://journalrank.rcsi.science/ru/search/"
                f"?s={search_term}&adv=false"
            )

            async with session.get(
                search_url, headers=headers, timeout=15
            ) as search_response:
                search_response.raise_for_status()
                search_html = await search_response.text()

                search_soup = BeautifulSoup(search_html, 'html.parser')
                journal_links = search_soup.select(
                    'a[href*="/record-sources/details/"]'
                )

                if journal_links:
                    # Найдены результаты при поиске по названию журнала
                    links = journal_links
                else:
                    # Журнал не найден ни по ISSN, ни по названию в базе РЦНИ
                    return status
        elif not found_by_issn:
            # Если поиск по ISSN не дал результатов и нет названия
            return status

        # Обработка найденных результатов (по ISSN или названию)
        if links:
            # Переходим на детальную страницу журнала
            journal_detail_link = links[0]['href']

            # Формируем полный URL если это относительная ссылка
            if not journal_detail_link.startswith('http'):
                journal_detail_link = (
                    f"https://journalrank.rcsi.science{journal_detail_link}"
                )

            # Сохраняем ссылку на журнал
            status["rcsi_url"] = journal_detail_link

            # Запрашиваем детальную страницу
            async with session.get(
                journal_detail_link, headers=headers, timeout=15
            ) as detail_response:
                detail_response.raise_for_status()
                detail_html = await detail_response.text()

                # Парсим детальную страницу
                detail_soup = BeautifulSoup(detail_html, 'html.parser')

                # Проверяем уровень белого списка
                level_found = False

                # Ищем уровень журнала
                level_elem = (
                    detail_soup.select_one('.level-circle-value')
                    or detail_soup.select_one('.level-value')
                )
                if level_elem:
                    level_text = level_elem.get_text().strip().split()[0]
                    if level_text.isdigit():
                        white_level = level_text  # Убираем префикс "K"
                        status["white_level"] = white_level
                        level_found = True

                # Если не нашли уровень, проверяем любое упоминание о ВАК
                if not level_found:
                    page_text = detail_soup.get_text().lower()
                    vak_badge = (
                        detail_soup.select_one(
                            'span.badge[title*="Перечень ВАК"]'
                        ) or 'перечень вак' in page_text
                    )

                    if vak_badge:
                        status["white_level"] = "0"  # "0" вместо "K"
                        level_found = True

                # Если журнал найден в белом списке, проверяем RSCI
                if level_found:
                    # Проверяем наличие RSCI на странице
                    page_text = detail_soup.get_text().lower()
                    rsci_badge = detail_soup.select_one(
                        'span.badge[title*="RSCI"]'
                    )
                    if (rsci_badge or "rsci" in page_text
                            or "ядро рниш" in page_text):
                        status["RSCI"] = True
                    else:
                        # Проверяем дополнительно по отдельному запросу с ISSN
                        if cleaned_issn:
                            rsci_url = (
                                "https://journalrank.rcsi.science/ru/record-sources/"
                                f"?s={cleaned_issn}&adv=true&rs=true"
                            )

                            async with session.get(
                                rsci_url, headers=headers, timeout=15
                            ) as rsci_response:
                                rsci_response.raise_for_status()
                                rsci_html = await rsci_response.text()

                                if "Ничего не найдено" not in rsci_html:
                                    status["RSCI"] = True

        return status

    except (aiohttp.ClientError, asyncio.TimeoutError) as exc:
        raise RuntimeError(f"Не удалось проверить журнал в РЦНИ: {issn or journal_name}") from exc
    finally:
        if should_close_session:
            await session.close()


async def check_journals_status(journals_data):
    """Проверяет все журналы перед заменой локальной базы."""
    semaphore = asyncio.Semaphore(5)
    async with aiohttp.ClientSession() as session:
        async def check(journal):
            async with semaphore:
                return await check_rcsi_status(
                    journal.get("issn", ""),
                    journal.get("name_of_publication", ""),
                    session,
                )

        results = await asyncio.gather(*(check(j) for j in journals_data))

    for journal, status in zip(journals_data, results):
        journal.update(status)
    return journals_data
