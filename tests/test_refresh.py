import asyncio
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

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

    @patch(
        "vak_filter.refresh.parse_vak_journals", return_value=VakResult([{"id": 2}], 3)
    )
    def test_partial_results_never_replace_database(self, fetch):
        self.assertIn("error", self.wrapper.run_parser())
        self.assertEqual(self.path.read_bytes(), self.original)
