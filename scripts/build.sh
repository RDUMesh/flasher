#!/usr/bin/env bash
# One isolated upstream checkout per board. Input comes from the reviewed catalog.
set -euo pipefail
target=$(jq -er --arg board "$BOARD" --arg family "$FAMILY" '.[$board][$family]' site/boards.json)
chip=$(jq -er --arg board "$BOARD" '.[$board].chip' site/boards.json)
cd upstream
python3 ../scripts/ble_prefix.py "$FAMILY"
if [[ "$FAMILY" == cascade ]]; then
  pip install platformio -r requirements-build.txt
  if [[ "$BOARD" == pocket_ranger ]]; then git apply ../patches/cascade-ranger.patch; fi
  python3 ../scripts/cascade.py
  FIRMWARE_VERSION="${TAG%%-*}-rdu" bash build.sh build-firmware "$target" --radio-preset target --profile cascade
else
  pip install platformio
  if [[ "$BOARD" == pocket_ranger ]]; then
    git apply ../patches/pocket-ranger.patch
    python3 ../scripts/ranger_button.py
  fi
  python3 ../scripts/regional.py
  FIRMWARE_VERSION="${TAG#companion-}-rdu" bash build.sh build-firmware "$target"
fi
mkdir ../packages
case "$chip" in
  ESP32*) extensions=(bin merged.bin) ;;
  nrf52) extensions=(zip uf2) ;;
  uf2) extensions=(uf2) ;;
  *) exit 1 ;;
esac
for ext in "${extensions[@]}"; do
  if [[ "$ext" == merged.bin ]]; then
    cp out/"$target"-*-merged.bin "../packages/$BOARD-merged.bin"
  elif [[ "$ext" == bin ]]; then
    # Full Companion aliases may compile a BLE environment under a different name.
    merged=(out/"$target"-*-merged.bin)
    [[ ${#merged[@]} == 1 ]]
    cp "${merged[0]%-merged.bin}.bin" "../packages/$BOARD.bin"
  else
    cp out/"$target"-*."$ext" "../packages/$BOARD.$ext"
  fi
done
