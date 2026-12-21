"""Offline demo of Signal Hunter's detection logic on sample data.

Runs the same tracker classifier and rogue-AP rules the app uses, without
Bluetooth, Wi-Fi hardware or network access. The inputs below are
hand-written sample advertisements and scan rows, not real captures.

    python examples/offline_demo.py
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from features import _classify_ble, detect_rogue_aps  # noqa: E402

SAMPLE_ADVERTS = [
    # (name, service UUIDs, manufacturer data)
    ("", ["0000fd6f-0000-1000-8000-00805f9b34fb"], {76: bytes([0x12, 0x19])}),
    ("Tile", ["0000feed-0000-1000-8000-00805f9b34fb"], {}),
    ("", ["0000fd5a-0000-1000-8000-00805f9b34fb"], {}),
    ("", [], {76: bytes([0x1E, 0x00])}),
    ("Galaxy Buds2", [], {}),
    ("", [], {}),
]

SAMPLE_WIFI = [
    {"ssid": "CafeWiFi", "bssid": "AA:AA:AA:00:00:01", "dbm": -48, "is_open": False},
    {"ssid": "CafeWiFi", "bssid": "BB:BB:BB:00:00:02", "dbm": -71, "is_open": False},
    {"ssid": "FreeAirport", "bssid": "CC:CC:CC:00:00:03", "dbm": -60, "is_open": True},
    {"ssid": "(hidden)", "bssid": "DD:DD:DD:00:00:04", "dbm": -42, "is_hidden": True},
]

print("BLE tracker classification (sample advertisements)")
for name, uuids, mfr in SAMPLE_ADVERTS:
    label, risk, _ = _classify_ble(name, uuids, mfr)
    shown = name or "(no name)"
    print(f"  {risk:<8} {label:<40} name={shown}")

print()
print("Rogue AP rules (sample Wi-Fi scan)")
for alert in detect_rogue_aps(SAMPLE_WIFI):
    print(f"  {alert['severity']:<6} {alert['type']:<13} {alert['ssid']:<12} {alert['bssid']}")
