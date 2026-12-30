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
    def test_automated_delivery(self):
        from standalone_sync import collect
        from candidates import TARGETS, SOURCES
        with tempfile.TemporaryDirectory() as tmp, patch('stage_standalone.check_board',return_value=['.zip','.uf2']):
            root = Path(tmp)
            site = root/'site'
            site.mkdir()
            files = {}
            def package(key, number):
                bundle = root/(key+str(number))
                (bundle/'check').mkdir(parents=True)
                def write(path):
                    path.write_bytes(str(number).encode())
                    return hashlib.sha256(path.read_bytes()).hexdigest()
                family,target,_ = TARGETS[key]
                upstream = 'mishmesh-v2.0.'+str(number)
                row = dict(board=key,tag=upstream,sha='a'*40,record='checked-'+'b'*16+'-'+key+'-'+upstream)
                report = dict(board=key,tag=upstream,commit=row['sha'],qualified=False,
                    target=target,repo=SOURCES[family][0],
                    sources={n:write(bundle/n) for n in ('source.tar.gz','regional.patch','NOTICES.txt')},
                    files={key+ext:write(bundle/'check'/(key+ext)) for ext in ('.zip','.uf2')})
                (bundle/'report.json').write_text(json.dumps(report))
                with self.assertRaises(ValueError):
                    prepare(bundle,dict(row,sha='f'*40))
                tag, paths = prepare(bundle,row)
                files.update({'download/'+tag+'/'+p.name:p.read_bytes() for p in paths})
                return dict(tag_name=tag,id=number,prerelease=False,draft=False)

            first = package('l1_pro',1)
            second = package('l1_pro',2)
            sibling = package('l1_eink',1)
            def run(*items):
                return collect(site,items,files.__getitem__,'')
            self.assertFalse(run(first))
            manifest = site/'standalone.json'
            old = json.loads(manifest.read_bytes())['wiotrackerl1']
            path = 'download/'+second['tag_name']+'/'
            for file in ('report.json','source.tar.gz','l1_pro.zip'):
                with patch.dict(files,{path+file:b'bad'}):
                    self.assertTrue(run(second,sibling))
                    current = json.loads(manifest.read_bytes())
                    self.assertEqual(old,current['wiotrackerl1'])
                    self.assertIn('wiotrackerl1eink',current)
            self.assertFalse(run(second))
            saved = manifest.read_bytes()
            self.assertNotEqual(old,json.loads(saved)['wiotrackerl1'])
            with patch.dict(files,{},clear=True):
                self.assertFalse(run(first,second))
                self.assertFalse(run(first))
            self.assertEqual(manifest.read_bytes(),saved)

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
