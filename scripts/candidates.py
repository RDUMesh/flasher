"""Build standalone release bundles for independent verification."""
import base64
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import sys

import ble_prefix
from package import check_board

ROOT = Path(__file__).resolve().parents[1]
SOURCES = {
    'mishmesh': ('burakcan/MeshCore-mishmesh','mishmesh-v2.0.0','ab2744cae9e71f87cbf62a29e93797979bd53178'),
    'solo': ('MarekZegare4/MeshCore-Solo','v2.5.2','db65a7eae0b1153da62f9a6897e6d8cf742aa8e8'),
    'wadamesh': ('ALLFATHER-BV/wadamesh','beta_116','02f9e6bedb805ddd15e26830ca990c36d333be8a'),
    'pager': ('BamBam1121/inw-mesh','v1.2.21','5acff213e6afe3daa67b861df8209f5136495cea'),
    'm9': ('BamBam1121/inw-mesh','m9-v1.2.8','f77c243fcfbc39d4845518bceb0c911352a57c8c'),
}
TARGETS = {
    'l1_pro': ('mishmesh','WioTrackerL1_companion_radio_ble_mishmesh','v7'),
    'l1_eink': ('mishmesh','WioTrackerL1Eink_companion_radio_ble_mishmesh','v7'),
    'l2_pro': ('mishmesh','Wio_Tracker_L2_companion_radio_ble_mishmesh',None),
    'gat562_30s_joystick_buzzer': ('mishmesh','GAT562_30S_Mesh_Kit_companion_radio_ble_mishmesh','v6'),
    'techo_lite_keyshield': ('solo','LilyGo_T-Echo-Lite_keyshield_companion_solo_dual','v6'),
    'tdeck': ('wadamesh','LilyGo_TDeck_companion_radio_touch',None),
    'tdeck_plus': ('wadamesh','LilyGo_TDeck_companion_radio_touch',None),
    'v4_tft_chsc6x': ('wadamesh','heltec_v4_tft_companion_radio_usb_tcp_touch',None),
    'pager_sx1262': ('pager','t-lora-pager-public',None),
    'm9_lr1110': ('m9','thinknode-m9',None),
}


def once(text, old, new):
    if text.count(old) != 1:
        raise ValueError('Review upstream change: ' + old)
    return text.replace(old, new)


def regional(source, family):
    load = '  _store->loadPrefs(_prefs);'
    if family in ('wadamesh', 'solo'):
        load = '  _store->loadPrefs(_prefs, sensors.node_lat, sensors.node_lon);'
    key = ','.join(map(str, hashlib.sha256(b'#us-nc').digest()[:16]))
    radio = """
  _prefs.freq = 910.525f;
  _prefs.bw = 62.5f;
  _prefs.sf = 7;
  _prefs.cr = 5;
  _prefs.path_hash_mode = 1;
"""
    if family == 'solo':
        scopes = '  _store->loadScopeList(_scope_list, _prefs);'
        source = once(source, scopes, scopes + '\n  if (strcmp(_prefs.default_scope_name, "us-nc")) setPrimaryScope("us-nc");')
    else:
        radio += """
  {
    static const uint8_t rduKey[] = {""" + key + """};
    static_assert(sizeof(_prefs.default_scope_key) == sizeof(rduKey), "Review scope storage");
    strcpy(_prefs.default_scope_name, "us-nc");
    memcpy(_prefs.default_scope_key, rduKey, sizeof(rduKey));
  }
"""
    source = once(source, load, load + radio)
    anchor = 'addChannel("Public", PUBLIC_GROUP_PSK);'
    if family == 'solo':
        if 'if (!_store->loadChannels(this)) {\n    ' + anchor not in source:
            raise ValueError('Review Solo fresh channel guard')
    elif source.index(anchor) > source.index('_store->loadChannels(this);'):
        raise ValueError('Review channel loading order')
    lines = [anchor, 'static_assert(MAX_GROUP_CHANNELS >= 3, "Need three channels");']
    for name in ('#test', '#rdumesh'):
        secret = base64.b64encode(hashlib.sha256(name.encode()).digest()[:16]).decode()
        lines.append(f'addChannel("{name}", "{secret}");')
    return once(source, anchor, ('\n    ' if family == 'solo' else '\n  ').join(lines))


def squatch_timezone(settings, regional_source):
    # Squatch stores one-based zone IDs. Refuse to guess if upstream reorders them.
    table = regional_source.partition('const Zone ZONES[] = {')[2].partition('};')[0]
    rows = [line.split() for line in table.splitlines() if line.strip()]
    if len(rows) < 8 or rows[7] != '{"Eastern (New York, Toronto)", -300, -240, US},'.split():
        raise ValueError('Review Squatch Eastern time zone')
    return once(settings, 'tzZone        = 0;', 'tzZone        = 8;')


def patch(root, family, target):
    if family in ('pager', 'm9'):
        settings = root / 'src/settings.h'
        settings.write_text(squatch_timezone(settings.read_text(), (root / 'src/regional.cpp').read_text()))
    ble_prefix.apply(root, family, target)
    legacy_mish = family == 'mishmesh' and not (root/'variants/wio-tracker-l2').exists()
    if family in ('pager','m9') or (family == 'mishmesh' and not legacy_mish):
        ini = root / ('variants/wio-tracker-l2/platformio.ini' if family == 'mishmesh' else 'platformio.ini')
        ini.write_text(once(ini.read_text(), 'lovyan03/LovyanGFX @ 1.2.30',
                            'https://github.com/lovyan03/LovyanGFX.git#3527e99d4635bd3ddce7c5c312e98f6e613f93ab'))
    if family in ('pager','m9'):
        path = root / 'tools/patch_meshcore.py'
        marker = 'def patch_mymesh(src):'
        # Integrate with upstream's in-memory PlatformIO middleware.
        import inspect
        replace = ('import hashlib, base64\n' + inspect.getsource(once) +
                   inspect.getsource(regional) + marker + f'\n    src = regional(src, "{family}")')
        path.write_text(once(path.read_text(), marker, replace))
    else:
        path = root / ('src/MyMesh.cpp' if family == 'wadamesh' else 'examples/companion_radio/MyMesh.cpp')
        path.write_text(regional(path.read_text(), family))


def build(board, tag, sha):
    family, target, softdevice = TARGETS[board]
    from watch_candidates import version
    import re
    repo = SOURCES[family][0]
    if not version(family, tag) or not re.fullmatch('[a-f0-9]{40}', sha):
        raise ValueError('Invalid source selection')
    root = Path('upstream')
    subprocess.run(['git','clone','--depth','1','--branch',tag,'https://github.com/'+repo+'.git',root],check=True)
    if subprocess.check_output(['git','rev-parse','HEAD'],cwd=root,text=True).strip() != sha:
        raise ValueError('Moved tag')
    patch(root, family, target)
    diff = subprocess.check_output(['git','diff'],cwd=root)
    # Archive tracked sources with the exact regional edits before build hooks run.
    subprocess.run(['git','add','-u'], cwd=root,check=True)
    tree = subprocess.check_output(['git','write-tree'],cwd=root,text=True).strip()
    subprocess.run(['git','archive','--format=tar.gz','-o','../source.tar.gz',tree],cwd=root,check=True)
    Path('regional.patch').write_bytes(diff)
    notice = next(p for p in root.iterdir() if p.name.lower() in ('license', 'license.txt', 'license.md'))
    Path('NOTICES.txt').write_bytes((f'{repo} {tag} ({sha})\nRDUMesh regional build. See source.tar.gz for third-party notices.\n').encode()+notice.read_bytes())
    output = root / '.pio/build' / target
    if family in ('solo','mishmesh'):
        import os
        subprocess.run(['bash','build.sh','build-firmware',target],cwd=root,check=True,
                       env={**os.environ,'FIRMWARE_VERSION':tag+'-rdu-test'} if family == 'solo' else None)
    else:
        subprocess.run(['pio','run','-e',target],cwd=root,check=True)
        if family == 'wadamesh':
            subprocess.run(['pio','run','-e',target,'-t','mergebin'],cwd=root,check=True)
        else:
            # Match the app's compiled partition table, never a launcher layout.
            image = bytearray(b'\xff' * 65536)
            for offset, limit, filename in [(0,0x8000,'bootloader.bin'),(0x8000,0x9000,'partitions.bin')]:
                data = (output / filename).read_bytes()
                if not 0 < len(data) <= limit-offset:
                    raise ValueError(filename)
                image[offset:offset+len(data)] = data
            (output/'firmware-merged.bin').write_bytes(image + (output/'firmware.bin').read_bytes())
    folder = Path('check')
    folder.mkdir()
    for suffix in (['.uf2','.zip'] if softdevice else ['.bin','-merged.bin']):
        shutil.copyfile(output/('firmware'+suffix),folder/(board+suffix))
    info = dict(chip='nrf52' if softdevice else 'ESP32-S3',erase=softdevice)
    check_board(folder, board, info)
    report = dict(board=board,target=target,repo=repo,tag=tag,commit=sha,
                  patch=hashlib.sha256(diff).hexdigest(),qualified=False,
                  files={p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in folder.iterdir()})
    report['sources'] = {name:hashlib.sha256(Path(name).read_bytes()).hexdigest()
                         for name in ('source.tar.gz','regional.patch','NOTICES.txt')}
    Path('report.json').write_text(json.dumps(report,indent=2))
    print(json.dumps(report,indent=2))


if __name__ == '__main__':
    if sys.argv[1] == 'matrix':
        print(json.dumps(list(TARGETS)))
    else:
        build(*sys.argv[1:])
