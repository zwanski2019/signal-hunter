<p align="center"><img src="assets/banner.svg" alt="Signal Hunter: find BLE trackers and rogue Wi-Fi near you" width="820"></p>

# 📡 Signal Hunter

**A self-hosted personal-safety dashboard that scans the radios around you for Bluetooth trackers (AirTag, Tile, SmartTag, Chipolo, Google Find My) and rogue Wi-Fi access points, scores the combined risk, and pulls public emergency alerts into one screen.** Runs as a Streamlit web app on Linux, or as an Android APK.

[![Live app](https://img.shields.io/badge/live_app-streamlit-FF4B4B?logo=streamlit&logoColor=white)](https://signal-hunter-zwanski.streamlit.app/)
[![License: MIT](https://img.shields.io/badge/license-MIT-blue.svg)](LICENSE)
[![Python 3.10+](https://img.shields.io/badge/python-3.10%2B-blue.svg)](requirements.txt)
[![CI](https://github.com/zwanski2019/signal-hunter/actions/workflows/ci.yml/badge.svg)](https://github.com/zwanski2019/signal-hunter/actions/workflows/ci.yml)
[![Last commit](https://img.shields.io/github/last-commit/zwanski2019/signal-hunter)](https://github.com/zwanski2019/signal-hunter/commits/main)
[![Stars](https://img.shields.io/github/stars/zwanski2019/signal-hunter?style=social)](https://github.com/zwanski2019/signal-hunter/stargazers)

[Features](#features) • [Install](#install) • [Usage](#usage) • [How it works](#how-it-works) • [Contributing](#contributing)

**Try it in the browser:** [signal-hunter-zwanski.streamlit.app](https://signal-hunter-zwanski.streamlit.app/). The hosted copy has no Bluetooth or Wi-Fi adapter, so scans only return results when you run it on your own machine.

![Signal Hunter's tracker classifier and rogue-AP rules on sample data](assets/demo.svg)

<sub>Real output of [`examples/offline_demo.py`](examples/offline_demo.py): the app's own tracker classifier and rogue-AP rules run on hand-written sample advertisements and scan rows. No hardware needed.</sub>

## Why

Unwanted trackers and look-alike Wi-Fi networks are invisible unless you go looking. Phone apps only see their own ecosystem: an iPhone warns about AirTags, not about a Tile. Signal Hunter scans from a laptop, Raspberry Pi or Android phone you control, sees every BLE advertisement in range at once, and puts the result next to Wi-Fi anomalies and local emergency feeds.

## Features

| Module | What it does | Data |
|---|---|---|
| 🔬 **Unknown Threats** | One button runs a BLE scan, a Wi-Fi scan and an ARP sweep, then scores them together. A tracker plus an evil-twin AP in the same scan adds a correlation bonus. | live |
| 🔵 **BLE Scanner** | Server-side scan with `bleak` (BlueZ on Linux): every advertisement in range with RSSI, MAC and a tracker/device/beacon label. No browser permission pop-ups. | live |
| 🌐 **Network Recon** | Wi-Fi scan via `nmcli` (falls back to `iwlist`), ARP host discovery via `arp-scan` or `/proc/net/arp`, rogue-AP rules. | live |
| 🚨 **Alert Center** | NOAA NWS, USGS and EMSC earthquakes, GDACS disasters, Israel Home Front Command, IAEA news. | live (internet) |
| 🗺️ **Live Map** | Record waypoints into a movement trail with speed, plotted on a map; trail exports to CSV. Position comes from IP geolocation, so expect city-level accuracy. | live (internet) |
| 🆘 **Emergency** | SOS beacon (Base64 payload + QR code), map links, zero-signal options. | local |
| 📊 **Signal History** | Signal strength and threat events across scans, with CSV export. | session |
| 📶 **WiFi Heatmap** | Signal strength map as you walk. | browser |
| 🔍 **Device Sensors** | GPS, motion, battery and network info from the browser's APIs. | browser |
| 📻 **Frequencies** / 🔐 **Privacy** | Reference: emergency, cellular, tracker and satellite bands; IMSI-catcher signs and RF hygiene. | reference |
| 📡 **Cell Towers** | Tower list, triangulation and suspicious-tower heuristics (strong signal, 2G next to LTE/5G). | **simulated** |
| ☢️ **Radiation** | µSv/h gauge with a 7-level scale and nuclear-facility proximity. | **illustrative** |

**Read the Data column.** The Cell Towers tab generates random towers around your IP-based location: a browser or a Python process can't read your phone modem, so its IMSI-catcher heuristics run on demo data and are a teaching aid. The radiation value is a random number in the normal background range, not a measurement. Everything marked live comes from your hardware or the listed public feeds.

### Tracker fingerprints

| Tracker | How it's recognised |
|---|---|
| Apple AirTag / Find My | Service UUID `0xFD6F`, or Apple manufacturer data (`0x004C`) with payload type `0x12` (nearby) or `0x1E` (separated) |
| Tile | Service UUID `0xFEED` or `0xFEF3`, or the name |
| Samsung SmartTag | Service UUID `0xFD5A` or `0xFEF0`, or the name |
| Chipolo | Service UUID `0xFE3D`, or the name |
| Google Find My Device | Service UUID `0xFE2C` |
| TrackR, NutFind | Name patterns |

Beacons (Eddystone `0xFEAA`), phones, earbuds, watches and fitness devices are labelled too, so you can tell a tracker from your own gear. LoRa trackers (433/868/915 MHz) need an SDR and are not detected.

### Rogue Wi-Fi rules

| Rule | Severity |
|---|---|
| Same SSID from two or more BSSIDs (evil twin suspected) | HIGH |
| Open, unencrypted AP | MEDIUM |
| Hidden SSID stronger than −55 dBm | LOW |

## Install

You need Python 3.10+. Real BLE scans need Linux with BlueZ and a Bluetooth adapter; Wi-Fi scans need NetworkManager (`nmcli`) or `iwlist`. `arp-scan` is optional.

```bash
git clone https://github.com/zwanski2019/signal-hunter
cd signal-hunter
python3 -m venv .venv && . .venv/bin/activate
pip install -r requirements.txt
bash run.sh          # http://localhost:8501, and your LAN IP for a phone
```

`run.sh` binds to `0.0.0.0` so a phone on the same network can open it. To keep it on this machine only:

```bash
streamlit run app.py --server.address 127.0.0.1
```

**Android APK.** `main_kivy.py` starts Streamlit on `127.0.0.1:8501` and opens it in a native WebView. Build it with Buildozer:

```bash
pip install buildozer
bash build_apk.sh
```

Full steps for Linux, macOS and Windows are in [docs/BUILD_APK.md](docs/BUILD_APK.md).

**Dev container.** Open the repo in GitHub Codespaces or VS Code Dev Containers; `.devcontainer/` installs the requirements and starts the app on port 8501.

## Usage

1. Open the app and pick **🔬 Unknown Threats**. Choose a BLE scan length (5–20 s) and press **Run Full Threat Scan**.
2. The result shows the threat level and the reasons behind it, then the BLE devices and Wi-Fi alerts it found. The sidebar badge (CLEAR, MEDIUM, HIGH, CRITICAL) keeps the last score.
3. Move a few metres and scan again. A tracker that keeps showing up with you is worth a closer look; one that appears once usually belongs to someone nearby.
4. Use **🔵 BLE Scanner** or **🌐 Network Recon** for a single-radio view, and export scan results as CSV or JSON.

Try the detection logic without hardware:

```bash
python examples/offline_demo.py
```

## How it works

- **Threat score.** Each BLE tracker adds 2, each evil-twin AP adds 3, each open AP adds 1, and a tracker plus an evil twin in the same scan adds 4. Score ≥ 2 is MEDIUM, ≥ 6 HIGH, ≥ 10 CRITICAL.
- **BLE.** `bleak.BleakScanner.discover(return_adv=True)` runs in its own event loop on a worker thread, so it works inside Streamlit. Each advertisement is classified by service UUID, then Apple manufacturer payload, then name.
- **Wi-Fi.** `nmcli -t` output is parsed into SSID, BSSID, signal, channel and security; `iwlist` is the fallback.
- **Alerts.** `features.py` calls each public feed with a timeout and degrades quietly when one is down.
- **Where scans run.** BLE and Wi-Fi scans run where the Python process runs, not in the visitor's browser. Opening someone else's instance from your phone scans *their* radios, not yours.

## Privacy and safety

- Run it locally when you can. Scan history, location and device observations live in the Streamlit session; review them before you share a screenshot or report, and strip identifiers and locations.
- Location comes from IP geolocation services (ipapi.co, ip-api.com, ipinfo.io) and your browser. The SOS QR image is rendered by api.qrserver.com, which receives the encoded map link.
- An alert is a prompt to check further, not proof of stalking, an IMSI catcher or a radiation hazard. Radio environments are noisy and device addresses rotate.
- Emergency information is supplemental. In an emergency, call your local emergency number.

## Legal

For personal safety, privacy awareness and education. Don't use it to identify, follow or monitor another person. BLE scanning is passive: it only reads broadcast advertisements and never connects to a device.

## Contributing

Issues and pull requests are welcome, especially new tracker fingerprints and test fixtures. See [CONTRIBUTING.md](CONTRIBUTING.md) for the dev setup and [SECURITY.md](SECURITY.md) to report a vulnerability in Signal Hunter itself. Include your OS, adapter model and Python version, and never attach another person's tracker identifiers or location history.

Release history: [CHANGELOG.md](CHANGELOG.md).

## License

[MIT](LICENSE) © Mohamed Zwanski

## More tools by [@zwanski2019](https://github.com/zwanski2019)

- [huntleash](https://github.com/zwanski2019/huntleash): scope firewall for AI hacking agents
- [forkgap](https://github.com/zwanski2019/forkgap): finds every fork, branch and vendored copy a security fix never reached
- [patchsiblings](https://github.com/zwanski2019/patchsiblings): variant analysis from a repository's own security fixes
- [racepwn](https://github.com/zwanski2019/racepwn): HTTP/2 single-packet race condition harness
- [ssrfmap](https://github.com/zwanski2019/ssrfmap): blind SSRF detection with Interactsh callback correlation
- [subtak](https://github.com/zwanski2019/subtak): subdomain takeover verification
- [routez](https://github.com/zwanski2019/routez): API route fuzzer with Claude Code orchestration
