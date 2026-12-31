import asyncio
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import AsyncMock, MagicMock, patch

from vak_filter.refresh import ParserWrapper


class RefreshTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.path = Path(directory.name) / "journals.json"
        self.original = b'[{"id": 1}]'
        self.path.write_bytes(self.original)
        self.wrapper = ParserWrapper(self.path)

    @patch("vak_filter.parser.parse_vak_journals")
    @patch("vak_filter.parser.check_rcsi_status")
    def test_existing_database_is_replaced_with_fresh_results(self, check, fetch):
        fetch.return_value = [{"id": 2, "issn": "1234-5678", "white_level": "1"}]
        check.return_value = {"white_level": "none", "RSCI": False}
        result = self.wrapper.run_parser()
        fetch.assert_awaited_once()
        check.assert_awaited_once()
        self.assertEqual(result["journals_processed"], 1)
        self.assertEqual(result["white_list_journals"], 0)
        self.assertEqual(json.loads(self.path.read_bytes()), [
            {"id": 2, "issn": "1234-5678", "white_level": "none", "RSCI": False}
        ])

    @patch("vak_filter.parser.parse_vak_journals", return_value=[])
    def test_empty_list_preserves_database(self, fetch):
        self.assertIn("error", self.wrapper.run_parser())
        self.assertEqual(self.path.read_bytes(), self.original)

    @patch("vak_filter.parser.parse_vak_journals", return_value=[{"issn": "1234-5678"}])
    @patch("vak_filter.parser.aiohttp.ClientSession.get", side_effect=asyncio.TimeoutError)
    def test_timeout_preserves_database(self, get, fetch):
        self.assertIn("error", self.wrapper.run_parser())
        get.assert_called_once()
        self.assertEqual(self.path.read_bytes(), self.original)

    @patch("vak_filter.parser.aiohttp.ClientSession.get")
    def test_missing_table_on_second_page_aborts_refresh(self, get):
        response = MagicMock()
        response.text = AsyncMock(return_value='<div class="dataTables_info">из 51 записей</div>')
        get.return_value.__aenter__.return_value = response
        from vak_filter import parser
        process_page = parser.process_page

        async def process(page, *args):
            if page == 1:
                return [{"id": 2, "issn": "1234-5678"}], set()
            return await process_page(page, *args)

        with patch("vak_filter.parser.process_page", process):
            result = self.wrapper.run_parser()
        self.assertIn("странице 2", result["error"])
        self.assertEqual(self.path.read_bytes(), self.original)
