"""Stage verified CI bundles outside the served tree. No device access."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import shutil
from candidates import TARGETS, SOURCES
from package import check_board
from watch_candidates import version

# Existing cards are reused where the physical hardware is unchanged.
DEVICES = {
    'l1_pro': ('wiotrackerl1','Seeed Studio','Wio Tracker L1 Pro',None,'Use the joystick for quick replies.'),
    'l1_eink': ('wiotrackerl1eink','Seeed Studio','Wio Tracker L1 E-Ink',None,'Read on the E-Ink display and reply with the joystick.'),
    'l2_pro': (None,'Seeed Studio','Wio Tracker L2 Pro',None,'Read and reply directly on the L2 Pro.'),
    'gat562_30s_joystick_buzzer': (None,'GAT-IoT','Joystick and buzzer fitted','gat562_30s_mesh_kit','Use the fitted joystick to choose a quick reply.'),
    'techo_lite_keyshield': (None,'LilyGo','KeyShield fitted','lilygo_t_echo_lite','Type replies with the KeyShield keypad.'),
    'tdeck': (None,'LilyGo','T-Deck',None,'Use the built-in keyboard to chat.'),
    'tdeck_plus': (None,'LilyGo','T-Deck Plus',None,'Use the Plus keyboard to chat.'),
    'v4_tft_chsc6x': (None,'Heltec','TFT with CHSC6x touch','heltec_v4','Use the CHSC6x touchscreen to chat.'),
    'pager_sx1262': ('tlora_pager','LilyGo','T-LoRa Pager (SX1262 / LR1121)',None,'Type replies on the Pager keyboard. This build omits NFC.'),
    'm9_lr1110': (None,'Elecrow','ThinkNode M9 (LR1110)',None,'Type replies on the M9 keyboard.'),
}


def stage(path, dest):
    raw = (path/'report.json').read_bytes()
    report = json.loads(raw)
    key = report['board']
    source, target, softdevice = TARGETS[key]
    repo, _, _ = SOURCES[source]
    if (report['repo'] != repo or report['target'] != target or not version(source, report['tag'])
            or report['qualified'] is not False):
        raise ValueError('Unexpected candidate identity')
    family = 'squatch' if source in ('m9','pager') else source
    card, maker, name, parent, reason = DEVICES[key]
    board = card or key
    chip = 'nrf52' if softdevice else 'ESP32-S3'
    info = dict(chip=chip,erase=softdevice)
    suffixes = check_board(path/'check',key,info)
    files = {key+s:sha256((path/'check'/(key+s)).read_bytes()).hexdigest() for s in suffixes}
    if files != report['files']:
        raise ValueError('Firmware digest mismatch')
    notes = ['source.tar.gz','NOTICES.txt','regional.patch']
    if {n:sha256((path/n).read_bytes()).hexdigest() for n in notes} != report['sources']:
        raise ValueError('Source digest mismatch')
    folder = 'standalone-'+board+'-'+sha256(raw).hexdigest()[:20]
    output = dest/'firmware'/folder
    output.mkdir(parents=True,exist_ok=True)
    for n in notes+['report.json']:
        shutil.copyfile(path/n,output/n)
    assets = {}
    for s in suffixes:
        shutil.copyfile(path/'check'/(key+s),output/(board+s))
        assets[board+s] = files[key+s]
    if card not in ('wiotrackerl1','wiotrackerl1eink'):
        info.update(name=name,maker=maker,image='standalone.svg')
    else:
        info = {}
    restrictions = {}
    if board == 'tlora_pager':
        app = (path/'check'/(key+'.bin')).read_bytes()
        if (report['tag'] == 'v1.2.19' and report['commit'] == 'cb073c7a0ca007711196971a575087b381467e57'
                and b'SX1262' in app):
            restrictions['radioOnly'] = 'SX1262'
        elif b'neither SX1262 nor LR1121 answered' not in app:
            raise ValueError('Review Pager detection before staging')
    if parent:
        info.update(parent=parent,accessory=name)
    help_text = reason + ' After restart, open #test and send /test or reply to a local message.'
    return board, dict(hardware=info, family=family, target=target, reason=reason, help=help_text,
                       release=dict(folder=folder,version=family+'-'+report['tag'],files=assets,
                                    board=board,validation="automated",qualified=False,target=target,**restrictions))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('bundles',type=Path)
    parser.add_argument('destination',type=Path)
    args = parser.parse_args()
    entries = {}
    for report in args.bundles.glob('*/report.json'):
        key, entry = stage(report.parent,args.destination)
        if key in entries:
            raise ValueError('Duplicate target '+key)
        entries[key] = entry
    if len(entries) != len(DEVICES):
        raise ValueError('Incomplete set: '+str(sorted(entries)))
    (args.destination/'standalone.json').write_text(json.dumps(entries,indent=2,sort_keys=True))
