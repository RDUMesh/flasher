"""No network, radios or production files."""
import hashlib
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
import sync
import sys
sys.path.insert(0,'scripts')
from promote import prepare


class Pairing(unittest.TestCase):
    def test_bundle(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            catalog = {'lite':{'solo':'keys','chip':'nrf52'}}
            tag = 'rdu1-solo-v2.5.2-lite'
            def write(name, payload):
                (folder/name).write_bytes(payload)
                return hashlib.sha256(payload).hexdigest()
            files = {name:write(name,b'test') for name in ['lite.zip','lite.uf2']}
            docs = {name:write(name,b'test') for name in ['source.tar.gz','NOTICES.txt']}
            report = dict(board='lite', target='keys', commit='a'*40, files=files)
            evidence = dict(board='lite', family='solo', record='fixture', physical_pass=False,
                            report_sha256=write('report.json',json.dumps(report).encode()),
                            corresponding_source=docs)
            write('qualification.json',json.dumps(evidence).encode())
            with self.assertRaisesRegex(ValueError,'qualification'):
                prepare(folder,catalog,tag)
            evidence['physical_pass'] = True
            write('qualification.json',json.dumps(evidence).encode())
            with patch('promote.check_board',return_value=['.zip','.uf2']):
                raw, names = prepare(folder,catalog,tag)
                self.assertEqual(json.loads(raw)['files'],files)
                self.assertIn('source.tar.gz',names)
                write('lite.zip',b'changed')
                with self.assertRaisesRegex(ValueError,'changed'):
                    prepare(folder,catalog,tag)

    def test_promote_reject_and_restore(self):
        data = b"simulated UF2"
        tag = "rdu1-solo-v2.5.2-lite_keyshield"
        manifest = dict(version=tag.split('-',1)[1],board='lite_keyshield',family='solo',
                        qualified=True,target='keypad',files={
                            'lite_keyshield'+ext:hashlib.sha256(data).hexdigest() for ext in ['.zip','.uf2']})
        def get(url):
            return json.dumps(manifest).encode() if url.endswith('.json') else data

        def promote(expected=tag):
            approval = dict(tag=expected,sha256=hashlib.sha256(get('manifest.json')).hexdigest())
            sync.sync_pairing('lite_keyshield','solo',approval,{expected})

        with tempfile.TemporaryDirectory() as folder, patch.object(sync, 'site', Path(folder)), patch.object(sync, 'get', get):
            (sync.site/'boards.json').write_text(json.dumps({'lite_keyshield':{'chip':'nrf52','solo':'keypad'}}))
            current = sync.site/'solo-lite_keyshield.json'
            promote()
            saved = current.read_bytes()
            second = tag.replace('rdu1','rdu2')
            data = b'bad'
            with self.assertRaisesRegex(ValueError,'verification'):
                promote(second)
            self.assertEqual(current.read_bytes(),saved)
            data = b"simulated UF2"
            for key,value in [('target','bare'),('qualified',False),('board','other'),('files',{})]:
                with patch.dict(manifest,{key:value}), self.assertRaises(ValueError):
                    promote(second)
                self.assertEqual(current.read_bytes(),saved)
            with self.assertRaisesRegex(ValueError,'Unapproved'):
                sync.sync_pairing('lite_keyshield','solo',dict(tag=second,sha256='0'*64),{second})
            promote(second)
            self.assertNotEqual(current.read_bytes(),saved)
            promote()
            self.assertEqual(current.read_bytes(),saved)


if __name__ == '__main__':
    unittest.main()
