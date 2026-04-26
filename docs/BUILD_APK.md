# Building the Signal Hunter Android APK

Signal Hunter can be packaged as a native Android APK using **Buildozer** + **Kivy**.
The APK starts a local Streamlit server and wraps it in a native Android WebView —
giving you the full Signal Hunter UI without needing a browser.

## Architecture

```
signal_hunter.apk
├── Starts Streamlit on localhost:8501 (background thread via main_kivy.py)
├── Opens a native Android WebView pointed at http://127.0.0.1:8501
├── Runs fully offline (BLE scan, cell tower scan, radiation data)
└── Alert Center features require internet connectivity
```

## Prerequisites

### Linux (Ubuntu 20.04+ recommended)

```bash
sudo apt-get update
sudo apt-get install -y \
  git zip unzip openjdk-17-jdk \
  autoconf libtool pkg-config \
  zlib1g-dev libncurses5-dev libncursesw5-dev \
  cmake libffi-dev libssl-dev python3 python3-pip

pip install buildozer
```

### macOS

```bash
brew install autoconf libtool pkg-config sdl2 sdl2_image sdl2_ttf
pip install buildozer
```

### Windows

Use WSL2 (Ubuntu) — Buildozer does not support native Windows.

## Quick Build

```bash
# Clone the repo (or cd into it if you already have it)
git clone https://github.com/zwanski2019/signal-hunter
cd signal-hunter

# Build (first run downloads ~2GB of Android SDK/NDK — takes 15-30 min)
bash build_apk.sh

# Install on connected Android device
adb install signal_hunter.apk
```

## Manual Build Steps

```bash
pip install buildozer

# First build (downloads Android SDK + NDK automatically)
buildozer android debug

# Release build (requires signing key)
buildozer android release
```

## Android Permissions Requested

| Permission | Used For |
|-----------|---------|
| `INTERNET` | Alert feeds (USGS, NWS, GDACS) |
| `ACCESS_FINE_LOCATION` | GPS for Live Map |
| `ACCESS_WIFI_STATE` | WiFi scan |
| `BLUETOOTH_SCAN` | BLE tracker detection |
| `BLUETOOTH_CONNECT` | BLE device info |

## Sideloading on Android

1. Enable **Unknown Sources** in Settings → Security → Install Unknown Apps
2. Copy `signal_hunter.apk` to your phone
3. Open a file manager, tap the APK → Install
4. Grant location and Bluetooth permissions when prompted

## Troubleshooting

**Build fails with Java error**
```bash
sudo update-alternatives --config java
# Select Java 17
```

**`buildozer` not found**
```bash
pip install buildozer --break-system-packages
```

**APK installs but blank screen**
- The Streamlit server needs ~4 seconds to start — wait on the loading screen
- Check that port 8501 is not blocked by a firewall rule

**BLE scan returns no results on Android**
- Grant `BLUETOOTH_SCAN` and `ACCESS_FINE_LOCATION` in Settings → App Permissions
- Android 12+: grant "Nearby devices" permission

## File Structure

```
signal-hunter/
├── app.py              # Main Streamlit application
├── features.py         # Scanner modules (BLE, WiFi, alerts)
├── main_kivy.py        # Android APK entry point (Kivy WebView)
├── buildozer.spec      # Buildozer configuration
├── build_apk.sh        # Automated build script
├── requirements.txt    # Python dependencies
├── run.sh              # Desktop quick-start
└── docs/
    └── BUILD_APK.md    # This file
```
