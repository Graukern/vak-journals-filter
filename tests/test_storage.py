import json
import tempfile
import unittest
from pathlib import Path

from vak_filter.storage import save_to_json


class StorageTests(unittest.TestCase):
    def test_failed_write_preserves_previous_file(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "journals.json"
            save_to_json([{"id": 1}], path)
            with self.assertRaises(TypeError):
                save_to_json([{"id": 2}, object()], path)
            self.assertEqual(json.loads(path.read_bytes()), [{"id": 1}])
            self.assertEqual(list(path.parent.iterdir()), [path])
