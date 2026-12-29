"""Fetch only complete RDUMesh releases. The manifest is the atomic switch."""
import hashlib, json, re, subprocess, tempfile
from pathlib import Path

site = Path(__file__).resolve().parent / "site"
base = "https://github.com/RDUMesh/flasher/releases/"
def get(url):
    return subprocess.check_output(["curl", "-fsSL", "--max-time", "60", "--retry", "2", url])

raw = get(base + "latest/download/manifest.json")
manifest = json.loads(raw)
version = manifest["version"]
if not re.fullmatch(r"companion-v\d+\.\d+\.\d+", version):
    raise ValueError("Unexpected release version")
current = site / "manifest.json"
if current.exists() and current.read_bytes() == raw:
    raise SystemExit(0)
boards = json.loads((site / "boards.json").read_text())
if set(manifest["files"]) != {b + ext for b in boards for ext in ((".bin", "-merged.bin") if b=="heltec_v4" else (".zip", ".uf2"))}:
    raise ValueError("Missing or unknown hardware target")
folder = site / "firmware" / version
folder.mkdir(parents=True, exist_ok=True)
for name, digest in manifest["files"].items():
    data = get(base + "download/rdu5-" + version + "/" + name)
    if hashlib.sha256(data).hexdigest() != digest:
        raise ValueError("Download failed verification: " + name)
    with tempfile.NamedTemporaryFile(dir=folder, delete=False) as temp:
        temp.write(data)
    path = Path(temp.name)
    path.chmod(0o644)
    path.replace(folder / name)
stage = site / "manifest.next"
stage.write_bytes(raw)
stage.replace(current)
print("Published", version)
