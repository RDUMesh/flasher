import sys
import unittest
from unittest.mock import patch
sys.path.insert(0,'scripts')
import watch_candidates as watch
from candidates import regional


def release(tag, pre=False, draft=False):
    return dict(tag_name=tag, prerelease=pre, draft=draft)


class CandidateTests(unittest.TestCase):
    def test_release_conventions(self):
        self.assertEqual(watch.eligible('wadamesh',[release('beta_117',True), release('beta_116')]),
                         [((116,), 'beta_116')])
        self.assertFalse(watch.eligible('solo',[release('v2.6.0-rc1'), release('v3.0.0',draft=True)]))
        self.assertFalse(watch.eligible('mishmesh',[release('room-v3.0.0')]))
        tags = [release('m9-v1.2.8',True),release('m9-v1.2.9',True),release('tdeck-v2.0.0')]
        self.assertEqual(watch.eligible('m9',tags,'m9-v1.2.8'), [((1,2,8),'m9-v1.2.8')])
        self.assertFalse(watch.eligible('pager',tags))

    def test_family_triggers(self):
        for family, count in [('mishmesh',4),('wadamesh',3),('squatch',2),('solo',1)]:
            rows, errors = watch.matrix(False, set(), family)
            self.assertEqual((len(rows), errors), (count, []))

    def test_incremental(self):
        rows, errors = watch.matrix(False, set())
        self.assertEqual((len(rows), errors),(10,[]))
        done = {row['record'] for row in rows}
        self.assertEqual(watch.matrix(False,done), ([],[]))
        self.assertEqual(watch.matrix(False,done-{rows[0]['record']})[0],rows[:1])
        with patch.object(watch,'upstream',return_value=[((2,1,0),'mishmesh-v2.1.0')]), \
             patch.object(watch,'api',return_value={'sha':'b'*40}):
            with patch.dict(watch.SOURCES,{'mishmesh':watch.SOURCES['mishmesh']},clear=True):
                newer, errors = watch.matrix(True,done)
                self.assertEqual(len(newer),4)
                self.assertTrue(all(row['tag']=='mishmesh-v2.1.0' for row in newer))

    def test_patch_drift(self):
        with self.assertRaises(ValueError):
            regional('changed source','solo')


if __name__ == '__main__':
    unittest.main()
