import unittest
from unittest.mock import Mock, patch

from vak_filter.gui import JournalAnalyzerApp


class UpdateNotificationTests(unittest.TestCase):
    @patch("vak_filter.gui.messagebox")
    def test_parser_error_does_not_reload_old_database_as_success(self, dialogs):
        app = JournalAnalyzerApp.__new__(JournalAnalyzerApp)
        app.db = Mock()
        app.status_var = Mock()
        app._update_completed({"error": "Нет связи", "journals_processed": 0})

        app.db.load_data.assert_not_called()
        dialogs.showinfo.assert_not_called()
        dialogs.showerror.assert_called_once()
        self.assertIn("Нет связи", dialogs.showerror.call_args[0][1])
