# Changelog — Signal Hunter

All notable changes to this project are documented here.
Format follows [Keep a Changelog](https://keepachangelog.com/en/1.0.0/).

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
