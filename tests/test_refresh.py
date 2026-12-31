import asyncio
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import AsyncMock, MagicMock, patch

from vak_filter.refresh import ParserWrapper
from vak_filter.sources.vak import VakResult


class RefreshTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.path = Path(directory.name) / "journals.json"
        self.original = b'[{"id": 1}]'
        self.path.write_bytes(self.original)
        self.wrapper = ParserWrapper(self.path)

    @patch("vak_filter.refresh.parse_vak_journals")
    @patch("vak_filter.sources.rcsi.check_rcsi_status")
    def test_existing_database_is_replaced_with_fresh_results(self, check, fetch):
        fetch.return_value = VakResult(
            [{"id": 2, "issn": "1234-5678", "white_level": "1"}], 1
        )
        check.return_value = {"white_level": "none", "RSCI": False}
        result = self.wrapper.run_parser()
        fetch.assert_awaited_once()
        check.assert_awaited_once()
        self.assertEqual(result["journals_processed"], 1)
        self.assertEqual(result["white_list_journals"], 0)
        self.assertEqual(
            json.loads(self.path.read_bytes()),
            [{"id": 2, "issn": "1234-5678", "white_level": "none", "RSCI": False}],
        )

    @patch("vak_filter.refresh.parse_vak_journals", return_value=VakResult([], 0))
    def test_empty_list_preserves_database(self, fetch):
        self.assertIn("error", self.wrapper.run_parser())
        self.assertEqual(self.path.read_bytes(), self.original)

    @patch(
        "vak_filter.refresh.parse_vak_journals",
        return_value=VakResult([{"issn": "1234-5678"}], 1),
    )
    @patch("aiohttp.ClientSession.get", side_effect=asyncio.TimeoutError)
    def test_timeout_preserves_database(self, get, fetch):
        self.assertIn("error", self.wrapper.run_parser())
        get.assert_called_once()
        self.assertEqual(self.path.read_bytes(), self.original)

    @staticmethod
    def page(number=1, hidden=0):
        response = MagicMock()
        response.status = 200
        response.json = AsyncMock(
            return_value={
                "page": number,
                "total": 2,
                "per": 1,
                "lock": {"n": hidden} if hidden else None,
                "rows": [
                    {
                        "n": number,
                        "name": "Журнал",
                        "issn": ["1234-567X"],
                        "k": 2,
                        "specs": [["2.3.4", "Управление", "01.01.2020"]],
                    }
                ],
            }
        )
        context = MagicMock()
        context.__aenter__.return_value = response
        return context

    @patch("vak_filter.refresh.check_journals_status")
    @patch("aiohttp.ClientSession.get")
    def test_partial_results_are_preview_only(self, get, check):
        get.return_value = self.page(hidden=1)
        result = self.wrapper.run_parser()
        self.assertEqual(result["total"], 2)
        self.assertEqual(result["preview"][0]["vak_category"], "2")
        self.assertEqual(self.path.read_bytes(), self.original)
        get.assert_called_once()

    @patch("vak_filter.refresh.check_journals_status")
    @patch("aiohttp.ClientSession.get")
    def test_complete_pagination(self, get, check):
        get.side_effect = [self.page(), self.page(2)]
        result = self.wrapper.run_parser()
        self.assertEqual(result["journals_processed"], 2)
        self.assertEqual(len(json.loads(self.path.read_bytes())), 2)

    @patch("aiohttp.ClientSession.get")
    def test_repeated_page_preserves_database(self, get):
        get.side_effect = [self.page(), self.page()]
        self.assertIn("error", self.wrapper.run_parser())
        self.assertEqual(self.path.read_bytes(), self.original)
