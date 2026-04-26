#!/usr/bin/env bash
set -e

echo ""
echo "  📡 Signal Hunter v3.0 — Android APK Builder"
echo "  ─────────────────────────────────────────────────"
echo ""

# Check Python
if ! command -v python3 &>/dev/null; then
  echo "  ✗ Python 3 not found. Install it first."
  exit 1
fi

# Install buildozer if missing
if ! command -v buildozer &>/dev/null; then
  echo "  Installing buildozer..."
  pip install buildozer --break-system-packages 2>/dev/null || pip install buildozer
fi

# Install system dependencies (Ubuntu/Debian)
if command -v apt-get &>/dev/null; then
  echo "  Installing system dependencies..."
  sudo apt-get install -y \
    git zip unzip openjdk-17-jdk \
    autoconf libtool pkg-config \
    zlib1g-dev libncurses5-dev libncursesw5-dev \
    libtinfo5 cmake libffi-dev libssl-dev \
    2>/dev/null || true
fi

echo ""
echo "  Building APK (this takes 15-30 minutes on first run)..."
echo "  ─────────────────────────────────────────────────"
echo ""

buildozer android debug

echo ""
echo "  ─────────────────────────────────────────────────"
echo "  ✅ APK built!"
APK_PATH=$(find bin/ -name "*.apk" 2>/dev/null | head -1)
if [ -n "$APK_PATH" ]; then
  echo "  📦 APK: $APK_PATH"
  cp "$APK_PATH" signal_hunter.apk
  echo "  📦 Copied to: signal_hunter.apk"
  echo ""
  echo "  Install on Android:"
  echo "    adb install signal_hunter.apk"
  echo "  Or copy signal_hunter.apk to your phone and open it."
fi
echo "  ─────────────────────────────────────────────────"
echo ""
