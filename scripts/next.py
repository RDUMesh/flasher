"""Select a stable, unpublished release for the daily companion build."""
from pathlib import Path
import json
import re
import sys

FAMILIES = {
    'meshcore': ('rdu8-', r'companion-v(\d+\.\d+\.\d+)'),
    'cascade': ('rdu3-cascade-', r'v(\d+\.\d+\.\d+\.\d+)-halo-keymind-cascade-dev-[a-f0-9]{8,40}'),
}


def pending(family, releases, ours):
    prefix, pattern = FAMILIES[family]

    def versions(items, namespace):
        for item in items:
            match = re.fullmatch(namespace + pattern, item['tag_name'])
            if match and not item['draft'] and not item['prerelease']:
                yield tuple(map(int, match[1].split('.'))), item['tag_name']

    done = {tag[len(prefix):] for _, tag in versions(ours, prefix)}
    unique = {}
    for number, tag in versions(releases, ''):
        unique.setdefault(number, tag)
    latest = sorted(unique.items(), reverse=True)[:2]
    return [(v, tag) for v, tag in latest if tag not in done]


if __name__ == '__main__':
    queue = pending(sys.argv[1], json.loads(Path('releases.json').read_text()),
                    json.loads(Path('ours.json').read_text()))
    if queue:
        print(queue[0][1])
