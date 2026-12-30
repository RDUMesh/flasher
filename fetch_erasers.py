"""Mirror upstream Nordic erase utilities only after verifying pinned digests."""
import hashlib, json, subprocess
from pathlib import Path

site = Path(__file__).resolve().parent / "site"
for version, digest in json.loads((site / "erasers.json").read_text()).items():
    name = version if version.endswith(".zip") else f"FLASH_ERASE_nrf52_softdevice_{version}.zip"
    data = subprocess.check_output(["curl","-fsSL","--max-time","30","https://flasher.meshcore.io/firmware/"+name])
    if hashlib.sha256(data).hexdigest() != digest:
        raise ValueError("Upstream erase tool changed: " + name)
    (site / name).write_bytes(data)
