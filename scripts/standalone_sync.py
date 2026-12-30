"""Collect complete standalone packages independently, then switch the catalog."""
from hashlib import sha256
import json
from pathlib import Path
import re
import tempfile
from candidates import TARGETS
from stage_standalone import stage, DEVICES
from watch_candidates import version


def parse(tag):
    match = re.fullmatch(r'rdu-auto-checked-[a-f0-9]{16}-([a-z0-9_]+)-(.+)-([a-f0-9]{64})', tag)
    if match and match[1] in TARGETS:
        number = version(TARGETS[match[1]][0],match[2])
        if number:
            return match[1], number, match[2], match[3]


def collect(site, releases, get, base):
    current = site/'standalone.json'
    catalog = json.loads(current.read_bytes()) if current.exists() else {}
    choices = {}
    for item in releases:
        tag = item['tag_name']
        parts = parse(tag)
        if not parts or item['draft'] or item['prerelease']:
            continue
        key, number, upstream, digest = parts
        rank = (number, item['id'])
        if key not in choices or rank > choices[key][0]:
            choices[key] = (rank, tag, upstream, digest)
    errors = []
    changed = False
    for key, (rank, tag, upstream, digest) in choices.items():
        card = DEVICES[key][0] or key
        previous = catalog.get(card,{}).get('release',{})
        if previous.get('publishedTag') == tag:
            continue
        prior = parse(previous.get('publishedTag',''))
        if prior and (prior[1], previous['releaseId']) >= rank:
            continue
        try:
            prefix = base+'download/'+tag+'/'
            raw = get(prefix+'report.json')
            if sha256(raw).hexdigest() != digest:
                raise ValueError('Report checksum mismatch')
            report = json.loads(raw)
            if report['board'] != key or report['tag'] != upstream:
                raise ValueError('Wrong board or version')
            with tempfile.TemporaryDirectory(dir=site.parent) as tmp:
                root = Path(tmp)
                (root/'report.json').write_bytes(raw)
                (root/'check').mkdir()
                suffixes = ['.uf2','.zip'] if TARGETS[key][2] else ['.bin','-merged.bin']
                for suffix in suffixes:
                    (root/'check'/(key+suffix)).write_bytes(get(prefix+key+suffix))
                for filename in ['source.tar.gz','NOTICES.txt','regional.patch']:
                    (root/filename).write_bytes(get(prefix+filename))
                board, entry = stage(root,site)
                entry['release'].update(publishedTag=tag,releaseId=rank[1])
                catalog[board] = entry
                changed = True
                print('Verified',board,upstream)
        except Exception as exc:
            errors.append(f'{key}: {exc}')
    if changed:
        next_file = current.with_suffix('.next')
        next_file.write_text(json.dumps(catalog,sort_keys=True,indent=2))
        next_file.replace(current)
    return errors
