"""Validate a previously qualified one-board bundle and prepare a GitHub release.

No publication without --publish. Never execute code from the input archive.
"""
import argparse
import hashlib
import json
from pathlib import Path
import re
import subprocess
from package import check_board


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def prepare(folder, catalog, tag):
    match = re.fullmatch(r'rdu[0-9]+-(mishmesh|solo|squatch|wadamesh)-(v[0-9]+(?:[.][0-9]+)*)-([a-z0-9_]+)', tag)
    if not match:
        raise ValueError('Invalid standalone release tag')
    family, _, key = match.groups()
    board = catalog[key]
    report = json.loads((folder/'report.json').read_text())
    evidence = json.loads((folder/'qualification.json').read_text())
    if (report['board'] != key or report['target'] != board[family]
            or evidence['board'] != key or evidence['family'] != family
            or evidence['report_sha256'] != digest(folder/'report.json')
            or evidence['physical_pass'] is not True
            or not evidence['record'].strip()):
        raise ValueError('No matching physical qualification')
    if not re.fullmatch('[a-f0-9]{40}',report['commit']):
        raise ValueError('Expected pinned source')
    files = {key+ext:digest(folder/(key+ext)) for ext in check_board(folder,key,board)}
    if files != report['files']:
        raise ValueError('Package changed after qualification')
    docs = ['source.tar.gz','NOTICES.txt','report.json','qualification.json']
    if not all((folder/name).is_file() and (folder/name).stat().st_size for name in docs):
        raise ValueError('Missing source or notices')
    for name in docs[:2]:
        if digest(folder/name) != evidence['corresponding_source'][name]:
            raise ValueError('Source or notices changed')
    manifest = dict(version=tag.split('-',1)[1],board=key,family=family,target=board[family],
                    upstream=report['commit'],qualified=True,files=files,
                    provenance={name:digest(folder/name) for name in docs})
    return json.dumps(manifest,indent=2,sort_keys=True).encode(), sorted(files)+docs


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('tag')
    parser.add_argument('folder',type=Path)
    parser.add_argument('--publish',action='store_true')
    args = parser.parse_args()
    catalog = json.loads(Path('site/boards.json').read_text())
    raw, names = prepare(args.folder,catalog,args.tag)
    approval = dict(tag=args.tag,sha256=hashlib.sha256(raw).hexdigest())
    print(json.dumps(approval))
    if args.publish:
        if subprocess.check_output(['git','status','--porcelain']).strip():
            raise SystemExit('Publish from a clean checkout')
        main = subprocess.check_output(['gh','api','repos/RDUMesh/flasher/commits/main','--jq','.sha'],text=True).strip()
        if main != subprocess.check_output(['git','rev-parse','HEAD'],text=True).strip():
            raise SystemExit('Use the merged main revision')
        manifest = json.loads(raw)
        if catalog[manifest['board']]['approved'][manifest['family']] != approval:
            raise SystemExit('Manifest approval differs from main')
        import tempfile
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp)/'manifest.json'
            path.write_bytes(raw)
            subprocess.run(['gh','release','create',args.tag,'--repo','RDUMesh/flasher',
                            '--target',main,'--latest=false','--title',args.tag,
                            '--notes','Exact hardware only. Back up before switching families.',
                            path,*(args.folder/n for n in names)],check=True)
