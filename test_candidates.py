import sys
import tempfile
from pathlib import Path
import unittest
from unittest.mock import patch
sys.path.insert(0,'scripts')
import ble_prefix
import watch_candidates as watch
from candidates import regional, squatch_timezone


def release(tag, pre=False, draft=False):
    return dict(tag_name=tag, prerelease=pre, draft=draft)


class CandidateTests(unittest.TestCase):
    def test_squatch_timezone(self):
        settings = 'uint8_t  tzZone        = 0;'
        zones = 'const Zone ZONES[] = {\n' + '{"other", 0, 0, NONE},\n' * 7
        zones += '{"Eastern (New York, Toronto)", -300, -240, US},\n};'
        self.assertEqual(squatch_timezone(settings, zones), settings.replace('0;', '8;'))
        for changed in (zones.replace('US', 'NONE'), zones.replace('{"other", 0, 0, NONE},', '', 1)):
            with self.assertRaises(ValueError):
                squatch_timezone(settings, changed)
        with self.assertRaises(ValueError):
            squatch_timezone(settings.replace('0;', '1;'), zones)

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

    def test_squatch_rebuild(self):
        rows, _ = watch.matrix(False, set())
        old = {row['record'].replace(row['record'].split('-')[1], '596600d8cb635ba5') for row in rows}
        pending, errors = watch.matrix(False, old)
        self.assertEqual(errors, [])
        self.assertEqual({row['board'] for row in pending}, {'pager_sx1262', 'm9_lr1110'})
        self.assertEqual(watch.matrix(False, old | {row['record'] for row in pending}), ([], []))

    def test_default_ble_name(self):
        for family in ('meshcore', 'cascade', 'mishmesh', 'solo', 'wadamesh'):
            with self.subTest(family=family), tempfile.TemporaryDirectory() as tmp:
                root = Path(tmp)
                folder = root / ('src' if family == 'wadamesh' else 'examples/companion_radio')
                folder.mkdir(parents=True)
                header = folder / 'MyMesh.h'
                header.write_text('#define BLE_NAME_PREFIX "MeshCore-"\n#define AP "MeshCore-Setup"\n')
                ble_prefix.apply(root, family)
                self.assertEqual(header.read_text(),
                                 '#define BLE_NAME_PREFIX "RDUMesh-"\n#define AP "MeshCore-Setup"\n')
                with self.assertRaises(ValueError):
                    ble_prefix.apply(root, family)

    def test_squatch_only_changes_selected_environment(self):
        flag = r'    -D BLE_NAME_PREFIX=\"MeshCore-\"'
        with tempfile.TemporaryDirectory() as tmp:
            ini = Path(tmp) / 'platformio.ini'
            for family in ('pager', 'm9'):
                original = f'[env:other]\n{flag}\n[env:selected]\n{flag}\n'
                ini.write_text(original)
                ble_prefix.apply(ini.parent, family, 'selected')
                self.assertEqual(ini.read_text(), original.replace('MeshCore-', 'RDUMesh-')
                                 .replace('RDUMesh-', 'MeshCore-', 1))
                with self.assertRaises(ValueError):
                    ble_prefix.apply(ini.parent, family, 'missing')

    def test_patch_drift(self):
        with self.assertRaises(ValueError):
            regional('changed source','solo')


if __name__ == '__main__':
    unittest.main()
