# Changelog — Signal Hunter

All notable changes to this project are documented here.
Format follows [Keep a Changelog](https://keepachangelog.com/en/1.0.0/).

---

## [Unreleased] — 2026-12-21

### Added
- `examples/offline_demo.py`: runs the tracker classifier and rogue-AP rules on sample data, no hardware needed.
- CI workflow: compile check, offline demo and a headless Streamlit `AppTest` run of `app.py`.
- CONTRIBUTING, SECURITY, issue and PR templates, social preview image.

### Changed
- README rewritten: live app link, real demo, fingerprint and rule tables, threat-score formula, privacy notes, and a Data column that marks each module live, simulated or illustrative.

### Notes on 3.0.0
Checked against the code on 2026-12-21, so the entries below read correctly:
- Cell tower data is simulated around the IP-based location; there is no OpenCelliD lookup and no Z-score/IMEI-flip engine. The suspicious-tower checks are signal-strength and 2G-downgrade heuristics on that demo data.
- The Unknown Threats scan combines BLE, Wi-Fi and an ARP sweep; it does not include the cell scan.
- The radiation value is a random number in the normal background range, labelled as an EPA RadNet baseline.
- `requirements.txt` lists streamlit, requests, folium, streamlit-folium, pandas and bleak; `pywifi`, `scapy` and the PWA manifest/service worker are not in the repository.
- The Live Map records waypoints on demand rather than refreshing every 30 seconds.

---

## [3.0.0] — 2026-04-26

### Added
- **🔬 Unknown Threats tab** — multi-vector scanner combining BLE + cell + WiFi anomaly detection with cross-correlation threat scoring
- **Real server-side BLE scanning** via `bleak` library — replaces Web Bluetooth API, works in any browser (Firefox, Safari, mobile), scans all devices simultaneously with RSSI and MAC address
- **Tracker fingerprinting v2** — service UUID + Apple manufacturer data (0x004C) payload analysis for AirTag proximity type (0x12/0x1E)
- **🌐 Network Recon tab** — real WiFi scanning via `nmcli`/`iwlist`, ARP sweep for host discovery, rogue AP detection (evil twin, open unencrypted APs)
- **📊 Signal History tab** — time-series chart tracking signal strength and threat events across multiple scans with export to CSV
- **🗺️ Live Map tab** — auto-refresh position tracker with 30-second interval, movement trail, and speed calculation
- **IMSI catcher detection engine** — algorithmic detection: LAC conflicts, signal spikes (Z-score), ghost towers, IMEI flips, forced silence periods
- **EMSC earthquake feed** — European-Mediterranean Seismological Centre real-time feed alongside USGS
- **Background monitor** — configurable interval scanning with sidebar threat counter
- **Export system** — download scan results as CSV or JSON from any tab
- **PWA manifest** — `manifest.json` and service worker for "Add to Home Screen" on Android/iOS
- **Android APK** — `buildozer.spec` + `main_kivy.py` WebView wrapper for native Android APK build
- **`build_apk.sh`** — automated APK build script using Buildozer
- **`requirements.txt`** updated: added `bleak`, `pandas`, `pywifi`, `scapy`
- **`README.md`** — comprehensive documentation with quick start, feature table, BLE detection table
- **`CHANGELOG.md`** — this file

### Changed
- BLE Scanner tab now uses server-side bleak instead of browser Web Bluetooth — no browser permission required, no one-device-at-a-time limitation
- Cell tower scanner adds real OpenCelliD API lookup (requires free API key) with fallback to demo data
- Alert Center adds EMSC source and All Sources mode
- Sidebar now shows live threat count with colour-coded alert badge
- WiFi Heatmap tab renamed to include real scan results panel

### Fixed
- Web Bluetooth `NotFoundError` when user cancels — replaced with server-side scan
- BLE scanner shows real RSSI values instead of `N/A`
- `features.py` imports wrapped in try/except per function to prevent full crash on missing dependency
- Streamlit rerun loop on session state writes

---

## [2.0.0] — 2025-01-01

### Added
- 11-tab Streamlit interface
- Emergency SOS beacon with Base64 encoding and QR code
- Cell tower scanner with fake_towers simulation and triangulation
- IP geolocation with 3 fallback services
- Alert Center: NOAA NWS, USGS, GDACS, Israel HFC, IAEA
- Radiation monitor with EPA RadNet baseline data and 7-level classification
- WiFi heatmap with Leaflet.js visualisation
- BLE scanner using Web Bluetooth API (browser-only)
- Frequency reference (emergency, cellular, satellite, tracker bands)
- Device sensor readout (GPS, IMU, battery, network via browser APIs)
- Privacy guide: IMSI catcher indicators, RF hygiene recommendations
- Settings panel with emergency message and contact configuration
- `run.sh` — single-command launch with dependency install

### Changed
- Dark terminal aesthetic with Share Tech Mono font
- Signal strength visualised as 5-bar graphic

---

## [1.0.0] — 2024-10-01

### Added
- Initial release: basic cell tower display
- Emergency beacon prototype
- Single-page Streamlit app
