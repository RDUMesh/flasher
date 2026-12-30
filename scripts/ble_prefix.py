"""Change the default Bluetooth name without touching saved overrides or Wi-Fi."""
from pathlib import Path
import re


def apply(root, family, target=None):
    if family in ('pager', 'm9'):
        path = root / 'platformio.ini'
        # Squatch ships several independent environments in one file.
        sections = re.split(r'(?m)(?=^\[)', path.read_text())
        matches = [i for i, section in enumerate(sections)
                   if section.startswith(f'[env:{target}]\n')]
        if len(matches) != 1:
            raise ValueError(f'Review Bluetooth environment for {target}')
        index = matches[0]
        old = r'-D BLE_NAME_PREFIX=\"MeshCore-\"'
    else:
        folder = 'src' if family == 'wadamesh' else 'examples/companion_radio'
        path = root / folder / 'MyMesh.h'
        sections = [path.read_text()]
        index = 0
        old = '#define BLE_NAME_PREFIX "MeshCore-"'

    lines = sections[index].splitlines(keepends=True)
    matches = [i for i, line in enumerate(lines) if line.strip() == old]
    if len(matches) != 1:
        raise ValueError(f'Review BLE_NAME_PREFIX in {path} for {family}')
    line = matches[0]
    lines[line] = lines[line].replace('MeshCore-', 'RDUMesh-')
    sections[index] = ''.join(lines)
    path.write_text(''.join(sections))


if __name__ == '__main__':
    import sys
    apply(Path.cwd(), sys.argv[1])
