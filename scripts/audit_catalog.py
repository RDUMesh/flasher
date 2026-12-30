"""Compare the reviewed portable inventory to a downloaded flasher config.json."""
import json
from pathlib import Path
import re
import sys

ROOT = Path(__file__).resolve().parents[1]


def preferences(boards):
    errors = []
    known = ('meshcore', 'cascade', 'mishmesh', 'wadamesh', 'squatch', 'solo')
    for key, board in boards.items():
        if 'parent' in board or 'accessory' in board:
            parent = boards.get(board.get('parent'))
            if not parent or parent is board or 'parent' in parent or not board.get('accessory'):
                errors.append('Invalid accessory mapping: ' + key)
        for name in known:
            if not board.get(name):
                continue
            if name not in ('meshcore','cascade'):
                approval = board.get('approved', {}).get(name, {})
                if not re.fullmatch(r'[a-f0-9]{64}', approval.get('sha256','')) or not re.fullmatch(
                        r'rdu[0-9]+-' + name + r'-v[0-9]+(?:[.][0-9]+)*-' + re.escape(key), approval.get('tag','')):
                    errors.append('Missing or invalid approval: ' + key + '/' + name)
            profile = board.get('finish', {}).get(name)
            allowed = ('manual',) if board.get('chip') == 'uf2' else ('phone','radio','radio-phone')
            if profile not in allowed or (profile.startswith('radio') and not board.get('radioHelp', {}).get(name)):
                errors.append('Missing or invalid finish instructions: ' + key + '/' + name)
        family = board.get('preferred')
        if family not in known or not board.get(family):
            errors.append('Incompatible preference: ' + key)
        if not board.get('reason', '').strip():
            errors.append('Missing recommendation reason: ' + key)
    return errors


def audit(config):
    boards = json.loads((ROOT / 'site/boards.json').read_text())
    upstream = {d['name']: d for d in config['device']}
    reviewed = {}
    for line in (ROOT / 'inventory.md').read_text().splitlines():
        if line.startswith('| ') and not line.startswith(('| ---', '| Upstream')):
            name, note = (part.strip() for part in line.strip('|').split('|'))
            reviewed[name] = note
    errors = preferences(boards)
    for name in upstream.keys() - reviewed.keys():
        errors.append('New device to review: ' + name)
    for name in reviewed.keys() - upstream.keys():
        errors.append('Removed or renamed: ' + name)
    for name in reviewed.keys() & upstream.keys():
        device = upstream[name]
        ids = [k for k, b in boards.items() if b.get('upstream') == name]
        note = reviewed[name]
        if note.startswith(('Standalone ', 'Solar,')):
            if ids:
                errors.append('Excluded device selected: ' + name)
            continue
        if sorted(note.split(', ')) != sorted(ids):
            errors.append('Inventory mismatch: ' + name)
        roles = [f['github']['files'] for f in device['firmware']
                 if f['role'] == 'companionBle' and 'github' in f]
        if len(roles) != len(ids):
            errors.append('Bluetooth variants changed: ' + name)
        for key in ids:
            b = boards[key]
            platform = 'esp32' if b['chip'].startswith('ESP32') else 'noflash' if b['chip'] == 'uf2' else 'nrf52'
            if device['type'] != platform:
                errors.append('Flashing transport changed: ' + name)
            if platform == 'nrf52':
                erase = b['erase']
                if erase in ('v6','v7'):
                    erase = f'FLASH_ERASE_nrf52_softdevice_{erase}.zip'
                if device.get('erase') != erase:
                    errors.append('Erase tool changed: ' + name)
            # Two mismatches in the website patterns have confirmed source environments.
            upstream_name = {'heltec_e290':'Heltec_E290_companion_radio_ble',
                             'picow2':'PicoW2_companion_radio_ble'}.get(key, b['meshcore'])
            suffix = {'nrf52':'.zip','esp32':'-merged.bin','noflash':'.uf2'}[platform]
            if not any(re.fullmatch(pattern, upstream_name+'-v1.19.0-a292187'+suffix)
                       for files in roles for pattern in files.values()):
                errors.append('Target changed: ' + key)
    return sorted(errors)


if __name__ == '__main__':
    issues = audit(json.loads(Path(sys.argv[1]).read_text()))
    if issues:
        sys.exit('\n'.join(issues))
    print("Reviewed hardware matches upstream inventory")
