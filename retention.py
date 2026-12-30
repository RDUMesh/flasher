"""Plan two distinct upstream releases. Prune only superseded firmware assets."""
from hashlib import sha256
import json
import os
import re
import subprocess
import time

import sync
from scripts.next import FAMILIES, pending
from standalone_sync import parse, TARGETS
from watch_candidates import upstream, supported

REPOS = {'meshcore': 'meshcore-dev/MeshCore', 'cascade': 'mikecarper/MeshCore'}
BOARDS = json.loads((sync.site/'boards.json').read_text())


def binaries(key, release):
    if key in FAMILIES:
        names = sync.expected_files(BOARDS, key)
    else:
        suffixes = ('.uf2', '.zip') if TARGETS[key][2] else ('.bin', '-merged.bin')
        names = {key+ext for ext in suffixes}
    return [a['id'] for a in release['assets'] if a['name'] in names]


def identity(tag):
    standalone = parse(tag)
    if standalone:
        return standalone[:3]
    for family, (prefix, pattern) in FAMILIES.items():
        match = re.fullmatch(r'rdu[0-9]+-' + prefix.split('-', 1)[1] + pattern, tag)
        if match:
            return family, tuple(map(int, match[1].split('.'))), tag.split('-', 1)[1].removeprefix('cascade-')


def windows():
    result = {}
    for family, repo in REPOS.items():
        data = json.loads(sync.get('https://api.github.com/repos/'+repo+'/releases?per_page=100'))
        result[family] = pending(family, data, [])
    sources = {}
    for key, (source, _, _) in TARGETS.items():
        if source not in sources:
            sources[source] = sorted(upstream(source), reverse=True)[:2]
        result[key] = [(v, tag) for v, tag in sources[source] if supported(key, tag)]
    return result


def plan(releases, wanted):
    groups = {key: [] for key in wanted}
    for item in releases:
        if item['draft'] or item['prerelease']:
            continue
        ref = identity(item['tag_name'])
        if ref and ref[0] in groups and binaries(ref[0], item):
            groups[ref[0]].append((ref[1], ref[2], item))
    slots = [[], []]
    obsolete = []
    for key, pairs in wanted.items():
        if not pairs or len(pairs) > 2 or (len(pairs) == 2 and pairs[0][0] <= pairs[1][0]):
            raise ValueError(f'Invalid upstream window for {key}: {pairs}')
        selected = {}
        for index, (number, tag) in enumerate(pairs):
            options = [item for v, name, item in groups[key] if v == number and name == tag]
            if key in FAMILIES:
                options = [r for r in options if r['tag_name'] == FAMILIES[key][0]+tag]
            if not options:
                raise ValueError(f'Missing verified release for {key} {tag}')
            choice = max(options, key=lambda r:r['id'])
            slots[index].append(choice)
            selected[tag] = choice['id']
        # Never prune a first release, a newer upload or an unknown version.
        if len(pairs) == 2:
            for v, tag, item in groups[key]:
                if v < pairs[-1][0] or (tag in selected and item['id'] < selected[tag]):
                    obsolete.extend(binaries(key, item))
    return slots, sorted(obsolete)


def snapshot():
    wanted = windows()
    slots, old = plan(sync.releases_list(), wanted)
    state = [[(r['id'], r['tag_name'], sorted(a['id'] for a in r['assets'])) for r in batch]
             for batch in slots]
    digest = sha256(json.dumps([state, old], sort_keys=True).encode()).hexdigest()
    return wanted, slots, old, digest


if __name__ == '__main__':
    _, _, obsolete, digest = snapshot()
    if os.environ.get('VERIFIED_PLAN') != digest or os.environ.get('GITHUB_REF') != 'refs/heads/main':
        raise SystemExit('Release inventory changed or image not verified. No deletion.')
    print('Superseded firmware files:', len(obsolete))
    for asset in obsolete:
        subprocess.run(['gh','api','--method','DELETE',
                        'repos/RDUMesh/flasher/releases/assets/'+str(int(asset))],check=True)
        time.sleep(1)
    if obsolete and snapshot()[2]:
        raise SystemExit('Review remaining superseded assets')
