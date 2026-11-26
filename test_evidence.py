import unittest
from evidence import timestamp

class TimestampTests(unittest.TestCase):
    def test_powershell_bucket_observation(self):
        self.assertEqual(timestamp("2026-11-26T17:10:22.6961008Z").microsecond,696100)
        self.assertEqual(timestamp("2026-11-26T17:10:22.4+07:00").microsecond,400000)
