"""Build the complete website from two independently verified upstream releases."""
import json
import os

import sync
import sync_repeaters
from retention import snapshot
from stage_standalone import DEVICES

site = sync.site


def catalogs(batch, repeater_tag, previous):
    sync.sync(batch)
    sync_repeaters.fetch(repeater_tag, rooms=True, previous=previous)
    output = {}
    for key in ('manifest', 'cascade', 'standalone', 'repeater', 'room-server'):
        path = site / (key+'.json')
        output[key] = json.loads(path.read_bytes())
        path.unlink()
    return output


def combine(current, previous):
    if current['version'] == previous['version'] or current['folder'] == previous['folder']:
        raise ValueError('Regional rebuild cannot be a downgrade')
    if 'previous' in previous or 'previous' in current:
        raise ValueError('Unexpected nested history')
    current['previous'] = previous


def build():
    wanted, batches, obsolete, digest = snapshot()
    print('Upstream releases', wanted)
    print('Superseded binaries after publication', len(obsolete))
    current, older = [catalogs(batch, wanted['cascade'][i][1], i == 1) for i, batch in enumerate(batches)]
    for index, data in enumerate((current, older)):
        expected = {card or key for key,(card,*_) in DEVICES.items() if len(wanted[key]) > index}
        if set(data['standalone']) != expected:
            raise ValueError('Incomplete standalone catalog')
    for key in ('manifest','cascade','repeater', 'room-server'):
        combine(current[key], older[key])
    for key, entry in older['standalone'].items():
        combine(current['standalone'][key]['release'], entry['release'])
    folders = set()
    packages = [current[k] for k in ('manifest','cascade','repeater', 'room-server')]
    packages.extend(e['release'] for e in current['standalone'].values())
    for item in packages:
        folders.add(item['folder'])
        if 'previous' in item:
            folders.add(item['previous']['folder'])
    if folders != {p.name for p in (site/'firmware').iterdir()}:
        raise ValueError('Unexpected firmware folders')
    for key, data in current.items():
        (site/(key+'.json')).write_text(json.dumps(data, sort_keys=True))
    if 'GITHUB_OUTPUT' in os.environ:
        with open(os.environ['GITHUB_OUTPUT'], 'a') as output:
            print('plan='+digest, file=output)


if __name__ == '__main__':
    build()
