import unittest

from bs4 import BeautifulSoup

from vak_filter.sources.rcsi import find_record, parse_level


class RcsiTests(unittest.TestCase):
    def test_exact_issn_in_multiple_records(self):
        html = """
        <input name="rs" checked>
        <div class="record-source-info"><a href="/ru/record-sources/details/1/">A</a>
        <a class="standard-code">0000-0000</a></div>
        <div class="record-source-info"><a href="/ru/record-sources/details/2/">B</a>
        <a class="standard-code">1111-1111</a><a class="standard-code">1234-567X</a></div>
        """
        self.assertEqual(
            find_record(BeautifulSoup(html, "html.parser"), "1234-567X", rsci=True),
            "https://journalrank.rcsi.science/ru/record-sources/details/2/",
        )

    def test_only_explicit_empty_result_means_absence(self):
        empty = BeautifulSoup("<div>Ничего не найдено</div>", "html.parser")
        self.assertIsNone(find_record(empty, "1234-567X"))
        with self.assertRaises(ValueError):
            find_record(empty, "1234-567X", rsci=True)
        with self.assertRaises(ValueError):
            find_record(BeautifulSoup("Ошибка", "html.parser"), "1234-567X")

    def test_current_level_markup(self):
        page = BeautifulSoup('<span class="rs-level-value">2</span>', "html.parser")
        self.assertEqual(parse_level(page), "2")
        with self.assertRaises(ValueError):
            parse_level(BeautifulSoup("Перечень ВАК", "html.parser"))
