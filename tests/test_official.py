import unittest

from vak_filter.sources.official import assign_category, read_categories, read_list


class Page:
    def __init__(self, number, words):
        self.number = number
        self.words = words

    def get_text(self, mode="text"):
        if mode == "text":
            return "ISSN по состоянию на 21.12.2026 Дата категорирования"
        return [(x, y, 0, 0, t) for x, y, t in self.words]


class OfficialTests(unittest.TestCase):
    def test_continuation_after_expired_period(self):
        doc = [
            Page(
                0,
                [
                    (40, 50, "1."),
                    (77, 50, "Тест"),
                    (240, 50, "1234-567Х"),
                    (306, 50, "2.3.4."),
                    (510, 50, "с"),
                    (520, 50, "01.01.2020"),
                    (510, 60, "по"),
                    (530, 60, "10.07.2023"),
                    (510, 80, "с"),
                    (520, 80, "11.07.2023"),
                ],
            ),
            Page(1, [(306, 25, "2.3.4."), (40, 80, "2."), (306, 90, "2.3.40.")]),
        ]
        (journal,) = read_list(doc)
        self.assertEqual(journal["issn"], "1234-567X")
        self.assertEqual(journal["vak_page"], 2)
        self.assertEqual(
            journal["specialties"],
            [{"scientific_specialty": "2.3.4", "date": "с 11.07.2023"}],
        )

    def test_numbering_gap(self):
        with self.assertRaisesRegex(ValueError, "нумерация"):
            read_list([Page(0, [(40, 50, "2.")])])

    def test_ambiguous_titles_stay_unknown(self):
        item = {"name_of_publication": "Тест", "issn": "0000-0000"}
        assign_category(item, {"тест": [("1", "", 1, "Тест"), ("2", "", 2, "Тест")]})
        self.assertEqual(item["vak_category"], "none")

    def test_category_from_alias_uses_document_value(self):
        from datetime import date

        doc = [
            Page(
                0,
                [
                    (80, 20, "1"),
                    (96, 20, "Cloud of Science"),
                    (845, 20, "К2"),
                    (940, 20, "01.01.2024"),
                ],
            )
        ]
        index = read_categories(doc, date(2026, 12, 21))
        item = {
            "name_of_publication": "Cloud of Science (перевод)",
            "issn": "2409-031X",
        }
        assign_category(item, index)
        self.assertEqual(item["vak_category"], "2")
        self.assertEqual(item["category_match"], "Вариант названия")
