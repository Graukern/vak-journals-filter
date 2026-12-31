import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from openpyxl import load_workbook

from vak_filter.database import JournalDatabase
from vak_filter.paths import DEFAULT_DATABASE, database_path


class DatabaseTests(unittest.TestCase):
    def test_source_database_stays_in_repository_root(self):
        root = Path(__file__).resolve().parents[1]
        self.assertEqual(database_path(), root / DEFAULT_DATABASE)

    @patch("vak_filter.paths.sys.frozen", True, create=True)
    def test_frozen_database_stays_next_to_executable(self):
        executable = Path("dist/VAK_Filter.exe").resolve()
        with patch("vak_filter.paths.sys.executable", str(executable)):
            self.assertEqual(database_path(), executable.parent / DEFAULT_DATABASE)

    def test_export_contains_only_matching_active_journals(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "journals.json"
            journal = {
                "name_of_publication": "Тестовый журнал",
                "issn": "0123-456X",
                "vak_category": "1",
                "white_level": "2",
                "RSCI": True,
            }
            self.assertTrue(
                JournalDatabase(path).save_data(
                    [
                        journal,
                        dict(journal, relevance=False),
                        dict(journal, vak_category="3"),
                        dict(journal, white_level="4"),
                        dict(journal, RSCI=False),
                    ]
                )
            )
            db = JournalDatabase(path)
            matches = db.filter_journals(["1"], ["2"], True)
            self.assertEqual(matches, [journal])
            output = path.with_suffix(".xlsx")
            self.assertTrue(db.export_to_excel(matches, output))
            workbook = load_workbook(output, read_only=True)
            try:
                rows = list(workbook.active.values)
                self.assertEqual(len(rows), 2)
                self.assertEqual(
                    rows[1][:5], ("Тестовый журнал", "0123-456X", "1", "2", "Да")
                )
            finally:
                workbook.close()
