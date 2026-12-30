import unittest
from image_site import combine
from retention import plan, identity


def release(tag, number, **fields):
    return dict(tag_name=tag, id=number, draft=False, prerelease=False, assets=[
        dict(id=number*10, name='tdeck.bin' if '-tdeck-' in tag else 'rak_4631.uf2'),
        dict(id=number*10+1, name='manifest.json'),
        dict(id=number*10+2, name='source.tar.gz'),
        dict(id=number*10+3, name='NOTICES.txt'), dict(id=number*10+4, name='sources.zip')], **fields)


class HistoryTest(unittest.TestCase):
    def setUp(self):
        self.window = {'meshcore': [((1,19,0),'companion-v1.19.0'),
                                    ((1,18,0),'companion-v1.18.0')]}
        self.current = release('rdu8-companion-v1.19.0', 20)
        self.older = release('rdu8-companion-v1.18.0', 30)

    def test_same_version_and_nested_history(self):
        older = dict(folder='old', version='v1')
        with self.assertRaises(ValueError):
            combine(dict(folder='new', version='v1'), older)
        with self.assertRaises(ValueError):
            combine(dict(folder='new', version='v2'), dict(older, previous={}))
        current = dict(folder='new', version='v2')
        combine(current, older)
        self.assertEqual(current['previous'], older)

    def test_backfill_and_cleanup_boundaries(self):
        items = [self.current, self.older, release('rdu7-companion-v1.19.0', 19),
                 release('rdu8-companion-v1.17.1', 18), release('rdu9-companion-v1.19.0', 31),
                 release('rdu8-companion-v1.20.0', 32), release('unrelated', 1),
                 dict(release('rdu8-companion-v1.16.0', 2), draft=True),
                 dict(release('rdu8-companion-v1.15.0', 3), prerelease=True)]
        slots, obsolete = plan(items, self.window)
        self.assertEqual(slots, [[self.current],[self.older]])
        self.assertEqual(obsolete, [180,190])

    def test_missing_pair_blocks_deletion(self):
        with self.assertRaises(ValueError):
            plan([self.current, release('rdu7-companion-v1.19.0', 19)], self.window)

    def test_standalone_by_board_and_upstream(self):
        def build(tag, number):
            return release('rdu-auto-checked-'+'a'*16+'-tdeck-'+tag+'-'+'b'*64, number)
        items = [build('beta_116', 2), build('beta_116', 4), build('beta_112', 5)]
        slots, obsolete = plan(items, {'tdeck': [((116,), 'beta_116'), ((112,), 'beta_112')]})
        self.assertEqual(slots, [[items[1]], [items[2]]])
        self.assertEqual(obsolete, [20])
        self.assertEqual(plan(items, {'tdeck': [((116,), 'beta_116')]})[1], [])

    def test_cascade(self):
        tag = 'v1.19.0.1-halo-keymind-cascade-dev-d63a64a0'
        self.assertEqual(identity('rdu3-cascade-'+tag), ('cascade',(1,19,0,1),tag))
