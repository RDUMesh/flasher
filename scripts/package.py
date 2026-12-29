import hashlib, json, sys, zipfile
from pathlib import Path

out = Path("out")
boards = json.loads(Path("site/boards.json").read_text())
manifest = dict(version=sys.argv[1], upstream=sys.argv[2], files={})
for board in boards:
    if board == "heltec_v4":
        app = (out / (board + ".bin")).read_bytes()
        merged = (out / (board + "-merged.bin")).read_bytes()
        if len(app) < 65536 or app[0] != 0xe9 or merged[0] != 0xe9 or merged[0x10000:0x10000+len(app)] != app:
            raise ValueError("Unexpected ESP32-S3 merged image layout")
        manifest["files"][board+".bin"] = hashlib.sha256(app).hexdigest()
        manifest["files"][board+"-merged.bin"] = hashlib.sha256(merged).hexdigest()
        continue
    with zipfile.ZipFile(out / (board + ".zip")) as z:
        app = json.loads(z.read("manifest.json"))["manifest"]
        if set(app) - {"dfu_version"} != {"application"}:
            raise ValueError("Expected application only")
        image = app["application"]
        payload = z.read(image["bin_file"])
        assert len(payload) > 65536 and z.read(image["dat_file"])
        if board == "pocket_ranger":
            if image["init_packet_data"]["softdevice_req"] != [182] or b"Pocket-Ranger" not in payload or b"$PAIR650,0" not in payload:
                raise ValueError("Expected Ranger S140 v6 firmware with LC76G support")
    for suffix in (".zip", ".uf2"):
        name = board + suffix
        data = (out / name).read_bytes()
        if suffix == ".uf2":
            assert data[:8] == b"UF2\nWQ]\x9e" and len(data) % 512 == 0
        manifest["files"][name] = hashlib.sha256(data).hexdigest()
(out / "manifest.json").write_text(json.dumps(manifest, indent=2))
