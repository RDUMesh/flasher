import unittest
from image_site import prior


class HistoryTest(unittest.TestCase):
    def test_first_release(self):
        self.assertIsNone(prior(dict(folder='a'), None))

    def test_rebuild_and_rotation(self):
        first = dict(folder='a', files={'file': '1'})
        second = dict(folder='b', files={'file': '2'})
        existing = dict(second, previous=first)
        self.assertEqual(prior(second, existing), first)
        self.assertEqual(prior(dict(folder='c'), existing), second)
        self.assertNotIn('previous', prior(dict(folder='c'), existing))

    def test_reused_folder(self):
        with self.assertRaises(ValueError):
            prior(dict(folder='a', files={'f': '2'}), dict(folder='a', files={'f': '1'}))
