"""Publish only the expected, verified files from this main workflow run."""
from hashlib import sha256
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile

from stage_standalone import stage
from candidates import TARGETS
from watch_candidates import version


def prepare(bundle, row):
    board = row['board']
    source = TARGETS[board][0]
    raw = (bundle/'report.json').read_bytes()
    report = json.loads(raw)
    if (report['board'], report['tag'], report['commit']) != (board,row['tag'],row['sha']):
        raise ValueError('Unexpected board, version or commit')
    if not version(source, row['tag']):
        raise ValueError('Wrong release series')
    with tempfile.TemporaryDirectory() as tmp:
        stage(bundle,Path(tmp))
    files = [bundle/'report.json', *(bundle/n for n in report['sources']),
             *(bundle/'check'/n for n in report['files'])]
    return 'rdu-auto-'+row['record']+'-'+sha256(raw).hexdigest(), files


def publish():
    if os.environ['GITHUB_REF'] != 'refs/heads/main' or os.environ['GITHUB_EVENT_NAME'] not in ('schedule','workflow_dispatch'):
        raise SystemExit('Only scheduled or manually dispatched main builds publish')
    errors = []
    for row in json.loads(os.environ['EXPECTED']):
        try:
            tag, files = prepare(Path('artifacts')/row['record'], row)
            subprocess.run(['gh','release','create',tag,*files,'--target',os.environ['GITHUB_SHA'],
                            '--latest=false','--title',f"RDUMesh · {row['board']} · {row['tag']}",
                            '--notes','Automated build and package checks passed. See report.json for upstream revision and checksums. Back up before changing firmware.'],check=True)
        except Exception as exc:
            errors.append(f"{row['board']}: {exc}")
    if errors:
        sys.exit('\n'.join(errors))


if __name__ == '__main__':
    publish()
