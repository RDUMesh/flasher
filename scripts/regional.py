"""Run in a clean checkout of the upstream Companion release."""
import re
from pathlib import Path

ini = Path("platformio.ini")
flags = ini.read_text()
for flag, value in {"FREQ":"910.525", "BW":"62.5", "SF":"7", "CR":"5"}.items():
    line = f"  -D LORA_{flag}={value}"
    flags, count = re.subn(rf"(?m)^ +-D LORA_{flag}=[0-9.]+ *$", line, flags)
    if count == 0 and flag == "CR":
        flags = flags.replace("  -D LORA_SF=7\n", "  -D LORA_SF=7\n" + line + "\n")
    elif count != 1:
        raise ValueError(f"Review upstream LORA_{flag} definitions")

prefs = Path("src/helpers/CompanionNodePrefs.h")
if not prefs.exists() and __import__('os').environ.get('TAG') == 'companion-v1.18.0':
    prefs = Path("examples/companion_radio/NodePrefs.h")
source = prefs.read_text()
old = "uint8_t path_hash_mode = 0;"
if source.count(old) != 1 or "DEFAULT_PATH_HASH_MODE" in source:
    raise ValueError("Review upstream path hash defaults before publishing")
prefs.write_text(source.replace(old, "uint8_t path_hash_mode = DEFAULT_PATH_HASH_MODE;"))
scope = """  -D DEFAULT_FLOOD_SCOPE_NAME='"us-nc"'
  -D DEFAULT_PATH_HASH_MODE=1"""
ini.write_text(flags.replace("  -D LORA_SF=7\n", "  -D LORA_SF=7\n" + scope + "\n"))

mesh = Path("examples/companion_radio/MyMesh.cpp")
code = mesh.read_text()
for marker in ("_prefs.freq = LORA_FREQ;", "_prefs.sf = LORA_SF;", "_prefs.bw = LORA_BW;",
               "_prefs.cr = LORA_CR;", "strcpy(_prefs.default_scope_name, DEFAULT_FLOOD_SCOPE_NAME);"):
    if marker not in code:
        raise ValueError("Missing upstream default: " + marker)
# Check the final flags after board-specific includes.
guard = """
static_assert(LORA_FREQ == 910.525 && LORA_BW == 62.5 && LORA_SF == 7 && LORA_CR == 5,
              "Wrong RDUMesh radio preset");
static_assert(DEFAULT_PATH_HASH_MODE == 1, "Expected two-byte hashes");
static_assert(__builtin_strcmp(DEFAULT_FLOOD_SCOPE_NAME, "us-nc") == 0, "Wrong scope");
"""
# Restore the regional fields after preferences load, leaving personal fields alone.
load = "  _store->loadPrefs(_prefs);"
if code.count(load) != 1:
    raise ValueError("Review upstream preference loading")
scope_start = code.index("#ifdef DEFAULT_FLOOD_SCOPE_NAME")
scope_end = code.index("#endif", scope_start) + len("#endif")
radio = """
  _prefs.freq = LORA_FREQ;
  _prefs.bw = LORA_BW;
  _prefs.sf = LORA_SF;
  _prefs.cr = LORA_CR;
  _prefs.path_hash_mode = DEFAULT_PATH_HASH_MODE;
"""
mesh.write_text(code.replace(load, load + radio + code[scope_start:scope_end]) + guard)

# Match MeshCore public hashtag derivation. The upstream loader restores the
# saved table (including cleared slots) after these factory defaults.
import base64, hashlib
anchor = '  addChannel("Public", PUBLIC_GROUP_PSK);'
source = mesh.read_text()
if source.count(anchor) != 1 or source.index(anchor) > source.index('_store->loadChannels(this);'):
    raise ValueError("Review channel initialization order")
defaults = [anchor, '  static_assert(MAX_GROUP_CHANNELS >= 3, "Need three channels");']
for name in ("#test", "#rdumesh"):
    secret = base64.b64encode(hashlib.sha256(name.encode()).digest()[:16]).decode()
    defaults.append(f'  addChannel("{name}", "{secret}");')
mesh.write_text(source.replace(anchor, "\n".join(defaults)))
