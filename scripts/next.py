"""Select a stable, unpublished release for the daily companion build."""
from pathlib import Path
import json
import re
import sys

FAMILIES = {
    'meshcore': ('rdu7-', r'companion-v(\d+\.\d+\.\d+)', (1, 19, 0)),
    'cascade': ('rdu2-cascade-', r'v(\d+\.\d+\.\d+\.\d+)-halo-keymind-cascade-dev-[a-f0-9]{8,40}', (1, 19, 0, 2)),
}


def pending(family, releases, ours):
    prefix, pattern, baseline = FAMILIES[family]

    def versions(items, namespace):
        for item in items:
            match = re.fullmatch(namespace + pattern, item['tag_name'])
            if match and not item['draft'] and not item['prerelease']:
                yield tuple(map(int, match[1].split('.'))), item['tag_name']

    done = max((v for v, _ in versions(ours, prefix)), default=())
    return sorted((v, tag) for v, tag in versions(releases, '') if v >= baseline and v > done)


if __name__ == '__main__':
    queue = pending(sys.argv[1], json.loads(Path('releases.json').read_text()),
                    json.loads(Path('ours.json').read_text()))
    if queue:
        print(queue[0][1])
