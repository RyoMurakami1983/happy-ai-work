import unittest

from shipping import label


class LabelTests(unittest.TestCase):
    def test_number(self):
        self.assertEqual(label("紙", 12), "紙 / 12")

    def test_unassigned(self):
        self.assertEqual(label("紙", None), "紙 / 未設定")
