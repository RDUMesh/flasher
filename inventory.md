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

## USB Client after a companion install

| Regional build | Radios | USB Client | Automatic offer after transfer |
| --- | ---: | --- | --- |
| MeshCore v1.19.0 BLE | 55 | No | No |
| Cascade 86ece2b4 full and full_femon, including Pocket Ranger | 52 | Yes | Yes |
| Cascade Pico W | 1 | Yes | No, manual UF2 |
| Cascade Pico 2 W and Wio Tracker L1 EINK | 2 | No | No |

The 53 USB-capable Cascade images include the 52 with automatic handoff.
This is a source and packaged image inventory, not physical testing. Check
the target in site/boards.json and Cascade's UsbAsciiBinarySwitch.h and
companion_radio/MyMesh.cpp when updating the rules. scripts/package.py
requires both a recognized target and the terminal switch marker in the
application payload. A missing marker falls back to phone pairing.
The manifest profiles map identifies each board's post-install behavior.
The original Cascade release has a pinned fallback in site/app.js.

A flashing port alone does not establish USB companion support. The header
opens /usb/ independently for already installed radios. Use the primary data
port after reboot with serial logging off. The client speaks framed companion
commands. Future repeater and room server profiles need a separate CLI
adapter and setup instructions. Never send companion requests automatically
after a flash.

Run python3 test_usb.py https://flasher.brandyapple.com for simulated serial
checks and test_site.py with and without --cascade for the handoff matrix.

### Browser client source

The USB page adapts the [upstream Vue test client](https://github.com/meshcore-dev/meshcore.js/blob/af77cb02e7e089ec0ac9258a069a8fa2457b2255/index.html).
The browser modules in site/usb/meshcore are unmodified files from that
commit (1.15.1, MIT). Vue 3.5.22 is served locally with its license.
Keep the RDUMesh CSS, in-page results, slot selection and editable values
when refreshing the template. Exclude sample payload actions and private
key controls. Run test_usb.py against the preview and deployed page.
