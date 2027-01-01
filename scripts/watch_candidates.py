"""Select the next published upstream release per target for automated publication."""
import base64
import json
import os
import re
import subprocess
import sys
from hashlib import sha256
from pathlib import Path
from candidates import SOURCES, TARGETS

SEMVER = r'(\d+\.\d+\.\d+)'
PATTERNS = {'mishmesh':'mishmesh-v'+SEMVER, 'solo':'v'+SEMVER,
            'wadamesh':r'beta_(\d+)', 'pager':'v'+SEMVER, 'm9':'m9-v'+SEMVER}


def api(path):
    return json.loads(subprocess.check_output(['gh','api',path]))


def version(source, tag):
    match = re.fullmatch(PATTERNS[source], tag)
    if match:
        return tuple(map(int, match[1].split('.')))


def eligible(source, releases, stable=None):
    result = {}
    for item in releases:
        tag = item['tag_name']
        number = version(source, tag)
        if not number or item['draft']:
            continue
        if source == 'm9':
            if tag != stable:
                continue
        elif item['prerelease']:
            continue
        result[number] = tag
    return sorted(result.items())


def upstream(source):
    repo = SOURCES[source][0]
    root = 'repos/' + repo
    if source == 'm9':
        data = api(root+'/contents/tools/m9_stable.txt')
        stable = base64.b64decode(data['content']).decode().strip()
        if not version(source, stable):
            raise ValueError('Invalid M9 stable pointer')
        result = eligible(source, [api(root+'/releases/tags/'+stable)], stable)
        for change in api(root+'/commits?path=tools/m9_stable.txt&per_page=20'):
            prior = api(root+'/contents/tools/m9_stable.txt?ref='+change['sha'])
            tag = base64.b64decode(prior['content']).decode().strip()
            if version(source, tag) and version(source, tag) < version(source, stable):
                return eligible(source, [api(root+'/releases/tags/'+tag)], tag) + result
        return result
    return eligible(source, api(root+'/releases?per_page=100'))


def supported(board, tag):
    # No L2 environment in the last pre-2.0 release.
    return (board, tag) != ('l2_pro', 'mishmesh-v1.7.0')


def matrix(discover, completed, family_filter="all"):
    inputs = ['scripts/ble_prefix.py','scripts/candidates.py','scripts/package.py','.github/workflows/candidates.yml',
              'scripts/stage_standalone.py']
    revision = sha256(b''.join(Path(p).read_bytes() for p in inputs)).hexdigest()[:16]
    include, errors = [], []
    for source, (repo, baseline, pinned) in SOURCES.items():
        family_name = 'squatch' if source in ('pager','m9') else source
        if family_filter not in ('all', family_name):
            continue
        try:
            releases = upstream(source) if discover else [(version(source, baseline), baseline)]
            if not releases:
                raise ValueError('No eligible release')
            commits = {}
            for board, (family, _, _) in TARGETS.items():
                if family != source:
                    continue
                prefix = f'checked-{revision}-{board}-'
                shipped = {record.split('-'+board+'-', 1)[1] for record in completed
                           if '-'+board+'-' in record}
                # Rebuild the two current Squatch releases with Eastern defaults.
                # Leave previous versions and other families on their existing recipes.
                if family_name == 'squatch' and prefix + baseline not in completed:
                    shipped.discard(baseline)
                pending = [tag for _, tag in sorted(releases, reverse=True)[:2]
                           if supported(board, tag) and tag not in shipped]
                if not pending:
                    continue
                tag = pending[0]
                if tag not in commits:
                    sha = api(f'repos/{repo}/commits/{tag}')['sha'] if discover else pinned
                    if not re.fullmatch('[0-9a-f]{40}', sha) or (tag == baseline and sha != pinned):
                        raise ValueError('Review moved or invalid source pin')
                    commits[tag] = sha
                include.append(dict(board=board, tag=tag, sha=commits[tag], record=prefix+tag))
        except Exception as exc:
            print(f'::error::{source} discovery failed: {exc}',file=sys.stderr)
            errors.append(source)
    return include, errors


if __name__ == '__main__':
    discover = os.environ.get('GITHUB_EVENT_NAME') in ('schedule','workflow_dispatch')
    completed = set()
    if discover:
        repo = os.environ['GITHUB_REPOSITORY']
        records = subprocess.check_output(['gh','api','--paginate',f'repos/{repo}/releases?per_page=100',
            '--jq','.[] | select(.draft == false and .prerelease == false) | .tag_name'],text=True)
        completed = {tag.removeprefix('rdu-auto-').rsplit('-',1)[0] for tag in records.splitlines()
                     if re.fullmatch(r'rdu-auto-checked-.+-[a-f0-9]{64}',tag)}
    rows, errors = matrix(discover, completed, os.getenv('WATCH_FAMILY', 'all'))
    if not rows and not errors:
        print('Already up to date', file=sys.stderr)
    print('targets='+json.dumps(rows))
    print('errors='+json.dumps(errors))
