"""Apply RDU settings to a disposable Cascade checkout."""
import sys
from pathlib import Path
from hashlib import sha256
from base64 import b64encode


def edit(file, old, new):
    path = Path(file)
    source = path.read_text()
    if source.count(old) != 1:
        raise ValueError(f"Review {file}: {old}")
    path.write_text(source.replace(old, new))


edit("build_legacy.sh", "local rxps_default=1", "local rxps_default=0")
edit("platformio.ini", "  -D LORA_FREQ=869.618", "  -D LORA_FREQ=910.525")
edit("platformio.ini", "  -D LORA_SF=8", """  -D LORA_SF=7
  -D LORA_CR=5
  -D DEFAULT_FLOOD_SCOPE_NAME='"us-nc"'""")
mesh = "examples/companion_radio/MyMesh.cpp"
sys.path.insert(0, str(Path("scripts").resolve()))
import stm32_companion_packed_cli as pack

# Verify upstream first, then apply the same two edits to the reviewed outputs.
original = Path(mesh).read_text()
packed = [pack.patched_source(mesh, original, nrf52=n) for n in (False, True)]
channels = []
for name in ("#test", "#rdumesh"):
    key = b64encode(sha256(name.encode()).digest()[:16]).decode()
    channels.append(f'    addChannel("{name}", "{key}");')
testing = '    addChannel("#testing", TESTING_GROUP_PSK);'
anchor = "      _store->loadPrefs(_prefs, sensors.node_lat, sensors.node_lon);"
regional = anchor + """
  static_assert(LORA_FREQ == 910.525 && LORA_BW == 62.5 && LORA_SF == 7 && LORA_CR == 5);
  static_assert(DEFAULT_COMPANION_PATH_HASH_MODE == 1 && RXPS_FIXED_ENABLED == 0);
  _prefs.freq = LORA_FREQ;
  _prefs.bw = LORA_BW;
  _prefs.sf = LORA_SF;
  _prefs.cr = LORA_CR;
  _prefs.path_hash_mode = 1;
  strcpy(_prefs.default_scope_name, DEFAULT_FLOOD_SCOPE_NAME);
  {
    TransportKeyStore rdu_store;
    TransportKey rdu_key;
    rdu_store.getAutoKeyFor(0, "#" DEFAULT_FLOOD_SCOPE_NAME, rdu_key);
    memcpy(_prefs.default_scope_key, rdu_key.key, sizeof(rdu_key.key));
  }"""


def customize(source):
    if source.count(anchor) != 1 or source.count(testing) != 1:
        raise ValueError("Review Cascade preference or channel initialization")
    return source.replace(anchor, regional).replace(testing, "\n".join(channels))


manifest = "scripts/stm32_companion_packed_cli.json"
for before in [original, *packed]:
    edit(manifest, pack.digest(before), pack.digest(customize(before)))
Path(mesh).write_text(customize(original))
