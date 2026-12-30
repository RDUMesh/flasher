"""Hardware supported by each upstream tag and reviewed regional patch set."""
import json
import sys
from pathlib import Path

EXCLUDED = {
    'companion-v1.18.0': {'picow2', 'pocket_ranger'},
    'cascade-v1.19.0.1-halo-keymind-cascade-dev-d63a64a0': {'pocket_ranger'},
}


def targets(boards, version):
    family = 'meshcore' if version.startswith('companion-') else 'cascade'
    return {k:b for k,b in boards.items() if b.get(family) and k not in EXCLUDED.get(version, ())}


if __name__ == '__main__':
    path = Path('site/boards.json')
    rows = targets(json.loads(path.read_text()), sys.argv[1])
    if '--filter' in sys.argv:
        path.write_text(json.dumps(rows))
    print(json.dumps(sorted(rows)))
