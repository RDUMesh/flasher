"""Validate every install path before switching a regional release."""
from base64 import b64encode
from hashlib import sha256
from pathlib import Path
import json
import struct
import sys
import zipfile

ROOT = Path(__file__).resolve().parents[1]
BOARDS = json.loads((ROOT / "site/boards.json").read_text())
ESP_IDS = {"ESP32": 0, "ESP32-C3": 5, "ESP32-S3": 9}
SOFTDEVICE = {
    "v6": 182, "v7": 291,
    "LilyGo_T-Echo_QSPIFlash_Format-v1.2.zip": 182,
    "Nano_G2_Ultra_QSPIFlash_Format-v1.2.zip": 182,
    "ThinkNode_M1_QSPIFlash_Format-v1.2.zip": 182,
    "WioTrackerL1_QSPIFlash_Format-v1.2.zip": 291,
    "Xiao_nrf52_QSPIFlash_Format-v1.2.zip": 291,
}


def require(condition, message):
    if not condition:
        raise ValueError(message)


def check_region(binary):
    require(len(binary) >= 65536 and b'us-nc' in binary, "Missing regional scope")
    for name in (b'#test', b'#rdumesh'):
        key = b64encode(sha256(name).digest()[:16])
        require(name in binary and key in binary, f"Missing channel {name!r}")


def read_uf2(path, family):
    data = path.read_bytes()
    require(data and len(data) % 512 == 0, "Incomplete UF2")
    payload = bytearray()
    for offset in range(0, len(data), 512):
        block = data[offset:offset+512]
        require(block[:8] == b"UF2\nWQ]\x9e" and block[508:] == b"0o\xb1\x0a", "Invalid UF2 block")
        size, number, count, target = struct.unpack_from("<4I", block, 16)
        require(0 < size <= 476, "Invalid UF2 block size")
        if target == family:
            payload.extend(block[32:32+size])
    check_region(payload)
    return payload


def check_board(folder, key, board):
    chip = board['chip']
    if chip in ESP_IDS:
        app = (folder / (key + '.bin')).read_bytes()
        merged = (folder / (key + '-merged.bin')).read_bytes()
        boot = 4096 if chip == "ESP32" else 0
        require(merged[boot] == app[0] == 0xe9 and merged[0x8000:0x8002] == b'\xaaP', "Bad ESP layout")
        require(int.from_bytes(app[12:14], 'little') == ESP_IDS[chip], "Wrong ESP chip")
        require(merged[0x10000:0x10000+len(app)] == app, "Merged app mismatch")
        check_region(app)
        return ('.bin', '-merged.bin'), app
    if chip == 'uf2':
        payload = read_uf2(folder / (key+'.uf2'), int(board['uf2Family'], 16))
        return ('.uf2',), payload
    require(chip == 'nrf52', "Unknown board type")
    with zipfile.ZipFile(folder / (key+'.zip')) as z:
        app = json.loads(z.read("manifest.json"))["manifest"]
        require(set(app) - {"dfu_version"} == {"application"}, "Expected an application-only Nordic ZIP")
        image = app["application"]
        binary = z.read(image["bin_file"])
        check_region(binary)
        require(z.read(image["dat_file"]), "Missing DFU init data")
        require(image['init_packet_data']['softdevice_req'] == [SOFTDEVICE[board['erase']]], "Wrong Nordic SoftDevice")
        if key == 'pocket_ranger':
            require(b'Pocket-Ranger' in binary and b'$PAIR650,0' in binary, "Missing Ranger support")
        uf2 = read_uf2(folder / (key+'.uf2'), 0xADA52840)
        require(binary in uf2, "UF2 and DFU applications differ")
    return ('.zip', '.uf2'), binary


def package(folder, version, commit):
    manifest = dict(version=version, upstream=commit, files={}, profiles={})
    for key, board in BOARDS.items():
        try:
            suffixes, payload = check_board(folder, key, board)
            dual = (version.startswith('cascade-') and
                    (board['cascade'].endswith(('_radio_full', '_radio_full_femon')) or
                     board['cascade'] == 'PicoW_companion_radio') and
                    b'+++MESHCORE-TERM-STOP' in payload)
            manifest['profiles'][key] = 'companion-dual' if dual else 'companion-ble'
            for suffix in suffixes:
                name = key + suffix
                manifest['files'][name] = sha256((folder / name).read_bytes()).hexdigest()
        except Exception as error:
            raise ValueError(f"{key}: {error}") from error
    require(set(p.name for p in folder.iterdir()) - {'manifest.json'} == set(manifest['files']), "Unexpected files")
    (folder/'manifest.json').write_text(json.dumps(manifest, indent=2))


if __name__ == '__main__':
    package(Path('out'), *sys.argv[1:])
