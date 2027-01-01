# Portable companion inventory

Source: [MeshCore flasher catalog](https://flasher.meshcore.io/config.json), 2026-12-29. Use the community Bluetooth role only. The L1 Pro has an ordinary phone companion in addition to Ripple. Exclude standalone interfaces and fixed infrastructure. Include battery-capable DIY builds. Pico W models use manual UF2 installation. LowMesh Pocket-Ranger is a local addition. Exact environment names and erase tools live in site/boards.json.

| Upstream picker entry | Regional target IDs or exclusion |
| --- | --- |
| Heltec v4 + Expansion Kit (Touch) | Standalone device or touchscreen kit |
| Heltec v4 R8 + Expansion Kit (Touch) | Standalone device or touchscreen kit |
| LilyGo T-Deck | Standalone device or touchscreen kit |
| LilyGo T-Deck Max | Standalone device or touchscreen kit |
| LilyGo T-Deck Pro | Standalone device or touchscreen kit |
| LilyGo T-Deck Pro v1.1 | Standalone device or touchscreen kit |
| LilyGo T5 E-Paper S3 Pro (H752-XX) | Standalone device or touchscreen kit |
| LilyGo T-Lora Pager | Standalone device or touchscreen kit |
| LilyGo T-Display Pro | Standalone device or touchscreen kit |
| LilyGo T-Watch S3 Plus | Standalone device or touchscreen kit |
| LilyGo T-Watch Ultra | Standalone device or touchscreen kit |
| Seeed Studio Wio Tracker L1 Pro | wiotrackerl1 |
| Seeed Studio Wio Tracker L2 Pro | Standalone device or touchscreen kit |
| LilyGo T3 S3 (SX126x) | lilygo_t3s3_sx1262 |
| LilyGo T3 S3 (SX127x) | lilygo_t3s3_sx1276 |
| LilyGo T-Beam (SX1262) | tbeam_sx1262 |
| LilyGo T-Beam 1.2 (SX1276) | tbeam_sx1276 |
| LilyGo T-Beam 1W | lilygo_tbeam_1w |
| LilyGo T-Beam Supreme (SX1262) | t_beam_s3_supreme_sx1262 |
| LilyGo T-Echo | lilygo_t_echo |
| LilyGo T-Echo Lite | lilygo_t_echo_lite |
| LilyGo T-Echo Card | lilygo_t_echo_card |
| LilyGo LoRa32 V2.1_1.6 | lilygo_tlora_v2_1_1_6 |
| GAT-IoT GAT562 Tracker | gat562_mesh_tracker_pro |
| GAT-IoT GAT562 30s | gat562_30s_mesh_kit |
| Heltec Vision Master E213 | heltec_e213 |
| Heltec Vision Master E290 | heltec_e290 |
| Heltec v2 | heltec_v2 |
| Heltec v3 | heltec_v3 |
| Heltec v4 | heltec_v4 |
| Heltec v4 R8 | heltec_v4_r8 |
| Heltec Mesh Node T096 | heltec_t096 |
| Heltec Mesh Node T1 | heltec_t1 |
| Heltec T114 | heltec_t114, heltec_t114_without_display |
| Heltec Wireless Tracker v2 | heltec_tracker_v2 |
| Heltec MeshPocket | mesh_pocket |
| Heltec MeshSolar / MeshTower | Solar, tower, booster, station or fixed installation |
| Heltec MeshTower V2 | Solar, tower, booster, station or fixed installation |
| Heltec Wireless Tracker | heltec_wireless_tracker |
| Heltec Heltec Wireless Paper | heltec_wireless_paper |
| Heltec WSL3 | heltec_wsl3 |
| Ikoka Stick | ikoka_stick_nrf_22dbm, ikoka_stick_nrf_30dbm, ikoka_stick_nrf_33dbm |
| Ikoka Nano | ikoka_nano_nrf_22dbm, ikoka_nano_nrf_30dbm, ikoka_nano_nrf_33dbm |
| Keepteen LT1 | keepteenlt1 |
| RAK WisBlock 3112 | rak_3112 |
| RAK WisBlock / WisMesh (RAK 4631) | rak_4631 |
| RAK WisMesh 1W Booster (3401 + 13302) | Solar, tower, booster, station or fixed installation |
| RAK WisMesh Tag | rak_wismesh_tag |
| Seeed Studio SenseCAP Solar Node P1 | Solar, tower, booster, station or fixed installation |
| Seeed Studio SenseCAP T1000-E | sensecap_t1000e |
| Seeed Studio SenseCAP MeshTracker X1 | meshtracker_x1 |
| Seeed Studio MeshPager X2 | Standalone device or touchscreen kit |
| Seeed Studio Wio Tracker L1 EINK | wiotrackerl1eink |
| Seeed Studio Xiao C3 | xiao_c3 |
| Seeed Studio Xiao S3 WIO | xiao_s3_wio |
| Seeed Studio Xiao nRF52 WIO | xiao_nrf52 |
| Elecrow ThinkNode M1 | thinknode_m1 |
| Elecrow ThinkNode M2 | thinknode_m2 |
| Elecrow ThinkNode M3 | thinknode_m3 |
| Elecrow ThinkNode M4 | thinknode_m4 |
| Elecrow ThinkNode M5 | thinknode_m5 |
| Elecrow ThinkNode M6 | Solar, tower, booster, station or fixed installation |
| Elecrow ThinkNode M7 | Solar, tower, booster, station or fixed installation |
| Elecrow ThinkNode M9 | Standalone device or touchscreen kit |
| UnitEng/BQ Voyage Station G3 | Solar, tower, booster, station or fixed installation |
| UnitEng Station G2 | Solar, tower, booster, station or fixed installation |
| UnitEng Nano G2 Ultra | nano_g2_ultra |
| Muzi Works R1 Neo | r1neo |
| ProMicro nrf52 (faketec) | promicro |
| RPI Pico W (rp2040) + WaveShare SX1262 | picow |
| RPI Pico W (rp2350) + WaveShare SX1262 | picow2 |

## How to refresh this inventory

Download [config.json](https://flasher.meshcore.io/config.json) and run `python3 scripts/audit_catalog.py config.json`. Review each new device, its BLE role, radio variant, bootloader, erase filename, and matching environment in both pinned repositories. A listed role does not establish hardware compatibility. Add the appropriate row here and update `site/boards.json` before running both build matrices. Re-run the audit on changes to upstream naming or firmware patterns.

## Classification notes

- [Seeed identifies the Wio Tracker L1 Pro as a Bluetooth companion](https://www.seeedstudio.com/blog/2026/04/22/build-your-first-meshcore-network-using-meshcore-starter-kit/). Its separate Ripple GUI is excluded. Touch expansion kits, the T-Deck family and dedicated pagers stay out even if a BLE image exists.
- [ThinkNode M4](https://www.elecrow.com/download/product/ILM14004D/ThinkNode_M4_User_Manual.pdf) is a portable power bank. [M6](https://www.elecrow.com/thinknode-m6-outdoor-solar-power-for-meshtastic-powered-by-nrf52840-supports-gps.html) is an outdoor solar node. [M7](https://www.elecrow.com/download/product/LMM15507D/Quick_Guide_of_ThinkNode_M7_for_Meshtastic.pdf) is a PoE installation. The [RAK 1W Booster kit](https://store.rakwireless.com/products/meshtastic-1w-lora-booster-kit-rak3401) is grouped with infrastructure.
- The V1.19.0 source uses `Heltec_E290_companion_ble` and `Pico2W_companion_radio_ble` for the E290 and RP2350 Pico. The website uses different filename patterns. Both are built from the actual source environments.
- Cascade T3 S3 and T-Beam Full targets detect SX126x/SX127x at boot. Its T114 target detects the screen. Keep the separate model choices for MeshCore. T096 and Wireless Tracker v2 use Cascade FEM targets. Select the matching power level for Ikoka boards.
- Nordic erasers are matched to the upstream entry, including board-specific QSPI utilities. Pico W and Pico 2 W are download only. ESP32, S3 and C3 binaries have distinct chip identifiers and bootloader offsets.

## Cascade repeaters

The role selector defaults to Companion. Repeater uses its own manifest.
The 1.19.0.2 full-profile inventory comprises 113 offered targets (49 linked
to companion artwork and 64 additional entries) and 23 exclusions. See
repeaters.json and repeater-exclusions.json for exact names and reasons.
These counts describe build targets, including hardware variants.
Only an erase-and-configure install on the two reviewed Standard RAK4631 targets writes the pinned standalone bootloader ZIP. See README.md for the tested sequence and limits. On supported Cascade repeaters and room servers it sends a paired Full application installer. Cascade checks the installed bootloader and handles replacement on the radio. Review each new release against its bootloader-manifest.json, target names, SoftDevice offsets and protected storage boundary in sync_repeaters.py. Unreviewed releases use ordinary applications.

Run sync_repeaters.py daily next to sync.py. It checks stable upstream tags,
matches reviewed targets across four release groups, checks GitHub digests,
chip layouts and Nordic DFU/UF2 consistency, then switches repeater.json.
Keep the previous manifest if a target or release component disappears.
Review new targets before adding them. Cascade publishes the images.
Regional setup runs after USB flashing, before the verified result.
Recheck site/repeater.js against rdumesh.org/src/cascade.ts on policy changes.
The update checkbox checks the radio and forwarding without changing settings.
After successful new setup the flasher requests one zero-hop advert.
New setup sends the computer's epoch seconds over USB and checks UTC to the
minute. Cascade refuses to move a clock backward. GPS remains optional.
The flasher never requests a flood. Forwarding incoming unscoped flood
adverts is independent of that choice. The wildcard except-advert flag and
priority-200 stop rule both have to pass the policy readback.
An update preserving existing settings sends no advert.

Run python3 test_repeater.py https://flasher.brandyapple.com for simulated
USB tests. Physical flashing and RF behavior need separate validation.

The repeater picker groups the 113 targets into 98 cards. Maintain the
hardware groups in site/app.js when adding alternate builds. For RAK4631
and RAK3401 the default is Unified with storage detection. Existing OTA
installations should match their current target under Special hardware.
See [Cascade’s RAK guidance](https://github.com/mikecarper/MeshCore/blob/86ece2b45326f9d4ad4e8ab76c5afd35473b3c37/docs/firmware_picker.md#rak3401-and-rak4631).

For new setup, an empty public name becomes RDU- followed by the first
eight uppercase hex characters of the key read after flashing. This is a
display label. Use the full public key to identify a repeater. An explicit
name overrides the suggestion. Preserve mode never renames a radio.

## Standalone firmware

These ten entries ship automatically after build and package checks. Tests use simulated radios. They do not establish physical behavior, power consumption, saved settings or two-way messaging.

- MishMesh on Wio Tracker L1 Pro and L1 E-Ink uses separate S140 v7 targets. Keep the two display variants separate.
- MishMesh on Wio Tracker L2 uses the upstream L2 Pro ESP32-S3 target only. Do not assume other revisions match.
- MishMesh on GAT562 30S requires the joystick and buzzer. Keep the bare kit separate.
- Wadamesh on T-Deck and T-Deck Plus shares an upstream build environment. Keep each device's keyboard and display acceptance independent.
- Wadamesh on standard Heltec V4 requires the TFT with CHSC6x touch. Exclude the R8 expansion kit and stock OLED.
- Squatch Mesh on the Pager uses one public build without NFC for 915 MHz SX1262 and LR1121 modules. The M9 uses the separate LR1110 target and upstream M9 stable pointer. Do not interchange their partition layouts.
- MeshCore Solo on T-Echo Lite requires KeyShield. Do not offer it for the bare Lite.

The exact target map and pinned source revisions live in scripts/candidates.py. Do not infer pairing, mapping or input support from a successful compile. No additional evaluation devices are in scope.
