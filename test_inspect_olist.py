import tempfile
import unittest
from pathlib import Path
from inspect_olist import inspect


class InspectTests(unittest.TestCase):
    def test_missing_and_duplicate_keys(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "test.csv"
            path.write_text("id,value\na,1\na,2\n,3\n", encoding="utf-8")
            result = inspect(path, ("id",))
            self.assertEqual((result["rows"], result["missing_key_rows"], result["duplicate_key_rows"]), (3, 1, 1))


if __name__ == "__main__":
    unittest.main()
