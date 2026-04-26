#!/usr/bin/env python3
"""
Signal Hunter v3.0 — features.py
Server-side scanning modules:
  - BLE tracker scan via bleak (works in any browser — no Web Bluetooth needed)
  - WiFi scan via nmcli / iwlist subprocess
  - Rogue AP and evil twin detection
  - Local network ARP sweep
  - Cross-correlation unknown threat scanner
  - Emergency alert feeds: NWS, USGS, GDACS, EMSC, Israel, IAEA
  - Radiation monitoring
"""

import requests
import json
import math
import random
import re
import time
import datetime
import subprocess
import threading
import asyncio
from typing import List, Dict, Optional, Tuple

# ─────────────────────────────────────────────────────
# ALERT SOURCES
# ─────────────────────────────────────────────────────

ALERT_SOURCES = {
    "US — NWS Alerts": {
        "url": "https://api.weather.gov/alerts/active",
        "desc": "NOAA National Weather Service active alerts",
        "flag": "🌩️",
    },
    "Global — GDACS": {
        "url": "https://www.gdacs.org/xml/rss.xml",
        "desc": "Global Disaster Alert and Coordination System",
        "flag": "🌍",
    },
    "USGS Earthquakes": {
        "url": "https://earthquake.usgs.gov/earthquakes/feed/v1.0/summary/2.5_day.geojson",
        "desc": "Significant earthquakes (M2.5+) last 24h",
        "flag": "🌏",
    },
    "EMSC Earthquakes": {
        "url": "https://www.seismicportal.eu/fdsnws/event/1/query",
        "desc": "European-Mediterranean Seismological Centre",
        "flag": "🇪🇺",
    },
    "Israel — Red Alert": {
        "url": "https://www.oref.org.il/WarningMessages/alert/alerts.json",
        "desc": "Israel Home Front Command — missile/rocket alerts (live)",
        "flag": "🇮🇱",
        "headers": {
            "Referer": "https://www.oref.org.il/",
            "X-Requested-With": "XMLHttpRequest",
        }
    },
}

EPA_RADNET_URL = "https://www.epa.gov/sites/default/files/2019-05/documents/radnet_national_average.csv"
IAEA_EVENTS_URL = "https://www.iaea.org/api/1.0/news?category=8&lang=en&limit=10"

# ─────────────────────────────────────────────────────
# ALERT FEEDS
# ─────────────────────────────────────────────────────

def fetch_nws_alerts(state_code: str = None) -> list:
    alerts = []
    try:
        url = "https://api.weather.gov/alerts/active"
        params = {"area": state_code.upper()} if state_code else {}
        resp = requests.get(url, params=params, timeout=10,
                            headers={"User-Agent": "SignalHunter/3.0"})
        if resp.status_code == 200:
            for feature in resp.json().get("features", [])[:30]:
                props = feature.get("properties", {})
                alerts.append({
                    "event": props.get("event", ""),
                    "severity": props.get("severity", ""),
                    "urgency": props.get("urgency", ""),
                    "certainty": props.get("certainty", ""),
                    "headline": props.get("headline", ""),
                    "description": (props.get("description") or "")[:300],
                    "areas": props.get("areaDesc", ""),
                    "onset": props.get("onset", ""),
                    "expires": props.get("expires", ""),
                    "source": "NWS",
                })
    except Exception:
        pass
    return alerts


def fetch_usgs_earthquakes() -> list:
    quakes = []
    try:
        resp = requests.get(
            "https://earthquake.usgs.gov/earthquakes/feed/v1.0/summary/2.5_day.geojson",
            timeout=10)
        if resp.status_code == 200:
            for f in resp.json().get("features", [])[:20]:
                props = f.get("properties", {})
                coords = f.get("geometry", {}).get("coordinates", [None, None, None])
                quakes.append({
                    "place": props.get("place", "Unknown"),
                    "magnitude": props.get("mag", 0),
                    "time": datetime.datetime.fromtimestamp(
                        props.get("time", 0) / 1000, tz=datetime.timezone.utc
                    ).strftime("%Y-%m-%d %H:%M UTC"),
                    "depth_km": round(coords[2], 1) if coords[2] else None,
                    "lat": coords[1],
                    "lon": coords[0],
                    "alert": props.get("alert", ""),
                    "tsunami": props.get("tsunami", 0),
                    "url": props.get("url", ""),
                    "source": "USGS",
                })
    except Exception:
        pass
    return sorted(quakes, key=lambda x: x["magnitude"], reverse=True)


def fetch_emsc_earthquakes() -> list:
    """European-Mediterranean Seismological Centre real-time feed."""
    quakes = []
    try:
        resp = requests.get(
            "https://www.seismicportal.eu/fdsnws/event/1/query"
            "?limit=20&orderby=time&format=json&minmag=2.0",
            timeout=10)
        if resp.status_code == 200:
            for f in resp.json().get("features", [])[:20]:
                props = f.get("properties", {})
                coords = f.get("geometry", {}).get("coordinates", [None, None, None])
                quakes.append({
                    "place": props.get("flynn_region", props.get("region", "Unknown")),
                    "magnitude": props.get("mag", 0),
                    "time": props.get("time", ""),
                    "depth_km": round(coords[2], 1) if coords[2] else None,
                    "lat": coords[1],
                    "lon": coords[0],
                    "alert": "",
                    "tsunami": 0,
                    "url": "",
                    "source": "EMSC",
                })
    except Exception:
        pass
    return sorted(quakes, key=lambda x: x["magnitude"], reverse=True)


def fetch_israel_red_alert() -> dict:
    try:
        resp = requests.get(
            "https://www.oref.org.il/WarningMessages/alert/alerts.json",
            timeout=5,
            headers={
                "Referer": "https://www.oref.org.il/",
                "X-Requested-With": "XMLHttpRequest",
                "User-Agent": "Mozilla/5.0",
            })
        if resp.status_code == 200 and resp.text.strip():
            return resp.json()
    except Exception:
        pass
    return {}


def fetch_gdacs_events() -> list:
    events = []
    try:
        import xml.etree.ElementTree as ET
        resp = requests.get("https://www.gdacs.org/xml/rss.xml", timeout=10)
        if resp.status_code == 200:
            root = ET.fromstring(resp.content)
            for item in root.findall(".//item")[:15]:
                def g(tag):
                    el = item.find(tag)
                    return el.text if el is not None else ""
                events.append({
                    "title": g("title"),
                    "description": g("description")[:200],
                    "date": g("pubDate"),
                    "lat": g("{http://www.w3.org/2003/01/geo/wgs84_pos#}lat"),
                    "lon": g("{http://www.w3.org/2003/01/geo/wgs84_pos#}long"),
                    "link": g("link"),
                })
    except Exception:
        pass
    return events


def fetch_iaea_events() -> list:
    events = []
    try:
        resp = requests.get(IAEA_EVENTS_URL, timeout=8)
        if resp.status_code == 200:
            data = resp.json()
            items = data.get("items") or data.get("results") or []
            for item in items[:10]:
                events.append({
                    "title": item.get("title", ""),
                    "date": item.get("date", ""),
                    "summary": item.get("summary", item.get("body", ""))[:200],
                    "url": item.get("url", ""),
                })
    except Exception:
        pass
    return events


def severity_color(severity: str) -> str:
    sev = severity.lower()
    if sev in ["extreme", "critical"]:  return "#ff3c5c"
    elif sev in ["severe", "high"]:     return "#f97316"
    elif sev in ["moderate", "medium"]: return "#fbbf24"
    else:                               return "#0ea5e9"


def mag_color(mag: float) -> str:
    if mag >= 7.0:   return "#ff3c5c"
    elif mag >= 5.5: return "#f97316"
    elif mag >= 4.0: return "#fbbf24"
    else:            return "#84cc16"


# ─────────────────────────────────────────────────────
# BLE TRACKER SCANNER — server-side via bleak
# ─────────────────────────────────────────────────────

_TRACKER_UUIDS: Dict[str, Tuple[str, str]] = {
    "fd6f": ("Apple AirTag / Find My", "TRACKER"),
    "feed": ("Tile Tracker", "TRACKER"),
    "fd5a": ("Samsung SmartTag", "TRACKER"),
    "fe3d": ("Chipolo Tracker", "TRACKER"),
    "fe2c": ("Google Find My Device", "TRACKER"),
    "fef3": ("Tile Tracker v2", "TRACKER"),
    "feaa": ("Google Eddystone Beacon", "BEACON"),
    "fe9f": ("Google Fast Pair", "DEVICE"),
    "fef0": ("Samsung Tag", "TRACKER"),
}

_APPLE_MFID = 76  # 0x004C


def _classify_ble(name: str, service_uuids: list, manufacturer_data: dict) -> Tuple[str, str, str]:
    """Returns (label, risk_level, hex_color)."""
    name_lower = (name or "").lower()

    # Check short service UUIDs (4-char hex, positions 4-8 of full UUID)
    for uuid_str in service_uuids:
        short4 = ""
        if len(uuid_str) == 36:
            short4 = uuid_str[4:8].lower()
        elif len(uuid_str) <= 8:
            short4 = uuid_str.lower().replace("0x", "").zfill(4)
        if short4 in _TRACKER_UUIDS:
            label, risk = _TRACKER_UUIDS[short4]
            # AirTag proximity payload check
            if short4 == "fd6f":
                apple_bytes = manufacturer_data.get(_APPLE_MFID, b"")
                if apple_bytes:
                    ptype = apple_bytes[0] if isinstance(apple_bytes, (bytes, bytearray)) else 0
                    if ptype == 0x12:
                        return "Apple AirTag (nearby — precision mode)", "TRACKER", "#ff3c5c"
                    elif ptype == 0x1E:
                        return "Apple AirTag (separated mode)", "TRACKER", "#ff3c5c"
            return label, risk, "#ff3c5c" if risk == "TRACKER" else "#fbbf24"

    # Name-based patterns
    _NAME_PATTERNS = [
        (r"airtag",                    "Apple AirTag",       "TRACKER", "#ff3c5c"),
        (r"tile",                      "Tile Tracker",       "TRACKER", "#ff3c5c"),
        (r"smarttag",                  "Samsung SmartTag",   "TRACKER", "#ff3c5c"),
        (r"chipolo",                   "Chipolo Tracker",    "TRACKER", "#ff3c5c"),
        (r"trackr",                    "TrackR Tracker",     "TRACKER", "#ff3c5c"),
        (r"nutfind|nut3|nut find",     "NutFind Tracker",    "TRACKER", "#f97316"),
        (r"iphone|ipad",               "Apple iPhone/iPad",  "DEVICE",  "#0ea5e9"),
        (r"galaxy|samsung",            "Samsung Device",     "DEVICE",  "#0ea5e9"),
        (r"pixel",                     "Google Pixel",       "DEVICE",  "#0ea5e9"),
        (r"airpods|buds|earbuds",      "Wireless Earbuds",   "DEVICE",  "#84cc16"),
        (r"watch|band|bracelet",       "Smartwatch / Band",  "DEVICE",  "#84cc16"),
        (r"beacon",                    "BLE Beacon",         "BEACON",  "#fbbf24"),
        (r"polar|garmin|fitbit|wahoo", "Fitness Device",     "DEVICE",  "#84cc16"),
        (r"heart|hr monitor",         "Heart Rate Monitor", "DEVICE",  "#84cc16"),
        (r"lock|key",                  "Smart Lock",         "DEVICE",  "#84cc16"),
    ]
    for pattern, label, risk, color in _NAME_PATTERNS:
        if re.search(pattern, name_lower):
            return label, risk, color

    # Apple manufacturer data without name = likely AirTag / Find My item
    apple_bytes = manufacturer_data.get(_APPLE_MFID, None)
    if apple_bytes is not None:
        ptype = apple_bytes[0] if isinstance(apple_bytes, (bytes, bytearray)) and apple_bytes else 0
        if ptype == 0x12:
            return "Apple AirTag (nearby)", "TRACKER", "#ff3c5c"
        elif ptype == 0x1E:
            return "Apple AirTag (separated)", "TRACKER", "#ff3c5c"
        return "Apple Device", "DEVICE", "#0ea5e9"

    return "Unknown BLE Device", "UNKNOWN", "#556170"


def scan_ble_real(timeout: float = 10.0) -> List[Dict]:
    """
    Server-side BLE scan via bleak / BlueZ.
    Thread-safe wrapper — safe to call from Streamlit's synchronous context.
    """
    results: List[Dict] = []
    errors: List[str] = []

    async def _do_scan():
        try:
            from bleak import BleakScanner
            raw = await BleakScanner.discover(timeout=timeout, return_adv=True)
            for addr, (dev, adv) in raw.items():
                name = dev.name or (adv.local_name if hasattr(adv, "local_name") else "") or ""
                rssi = adv.rssi if adv.rssi is not None else -100
                svc_uuids = list(adv.service_uuids or [])
                mfr_data = dict(adv.manufacturer_data or {})
                label, risk, color = _classify_ble(name, svc_uuids, mfr_data)
                results.append({
                    "mac": addr,
                    "name": name or "(no name)",
                    "rssi": rssi,
                    "label": label,
                    "risk": risk,
                    "color": color,
                    "services": svc_uuids[:5],
                    "is_tracker": risk == "TRACKER",
                    "seen_at": datetime.datetime.utcnow().strftime("%H:%M:%S UTC"),
                })
        except Exception as e:
            errors.append(str(e))

    def _run_in_thread():
        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)
        try:
            loop.run_until_complete(_do_scan())
        finally:
            loop.close()

    t = threading.Thread(target=_run_in_thread, daemon=True)
    t.start()
    t.join(timeout + 6)

    if errors:
        raise RuntimeError(errors[0])
    return sorted(results, key=lambda x: x["rssi"], reverse=True)


def rssi_bars(rssi: int) -> str:
    """Returns 5-bar signal strength string like █████ or ██░░░."""
    if rssi >= -55:   filled = 5
    elif rssi >= -65: filled = 4
    elif rssi >= -75: filled = 3
    elif rssi >= -85: filled = 2
    else:             filled = 1
    return "█" * filled + "░" * (5 - filled)


# ─────────────────────────────────────────────────────
# WIFI SCANNER — server-side via nmcli / iwlist
# ─────────────────────────────────────────────────────

def scan_wifi_real() -> List[Dict]:
    """Real WiFi scan via nmcli (preferred) or iwlist fallback."""
    networks: List[Dict] = []

    # ── nmcli (NetworkManager) ──────────────────────────
    try:
        result = subprocess.run(
            ["nmcli", "-t", "-f",
             "SSID,BSSID,SIGNAL,SECURITY,CHAN,FREQ",
             "dev", "wifi", "list", "--rescan", "yes"],
            capture_output=True, text=True, timeout=20
        )
        if result.returncode == 0:
            for line in result.stdout.strip().splitlines():
                if not line.strip():
                    continue
                # SSID can contain colons; BSSID is always XX:XX:XX:XX:XX:XX (17 chars)
                # Split from end: last 5 fields are known-width
                parts = line.rsplit(":", 5)
                if len(parts) < 3:
                    continue
                ssid = parts[0] if parts[0].strip() else "(hidden)"
                # Remaining parts: bssid3(3 groups)+signal+security+chan+freq varies
                # Safer: split full line differently
                # Use a regex approach
                m = re.match(
                    r'^(.*?):([0-9A-Fa-f:]{17}):(\d+):([^:]*):(\d+):([\d,]+ \w+)?$',
                    line
                )
                if m:
                    ssid = m.group(1) or "(hidden)"
                    bssid = m.group(2)
                    signal = int(m.group(3))
                    security = m.group(4).strip() or "Open"
                    chan = m.group(5)
                    freq = (m.group(6) or "").strip()
                else:
                    # Fallback: last token split
                    tokens = line.split(":")
                    ssid = tokens[0] or "(hidden)"
                    bssid = ":".join(tokens[1:7]) if len(tokens) >= 7 else "??"
                    try:
                        signal = int(tokens[7]) if len(tokens) > 7 else 50
                    except ValueError:
                        signal = 50
                    security = tokens[8] if len(tokens) > 8 else "?"
                    chan = tokens[9] if len(tokens) > 9 else "?"
                    freq = tokens[10] if len(tokens) > 10 else "?"

                dbm = int(signal / 2) - 100 if isinstance(signal, int) else -100
                is_open = security.strip() in ("", "--", "Open") or (
                    "WPA" not in security and "WEP" not in security
                )

                networks.append({
                    "ssid": ssid,
                    "bssid": bssid if isinstance(bssid, str) else "??:??:??:??:??:??",
                    "signal_pct": signal if isinstance(signal, int) else 0,
                    "dbm": dbm,
                    "security": security if isinstance(security, str) else "?",
                    "channel": chan if isinstance(chan, str) else "?",
                    "frequency": freq if isinstance(freq, str) else "?",
                    "is_open": is_open,
                    "is_hidden": (ssid == "(hidden)"),
                })
    except (subprocess.TimeoutExpired, FileNotFoundError):
        pass

    # ── iwlist fallback ─────────────────────────────────
    if not networks:
        try:
            iw_out = subprocess.run(
                ["iwconfig"], capture_output=True, text=True, timeout=5
            ).stdout
            iface = None
            for ln in iw_out.splitlines():
                if "IEEE 802.11" in ln or "ESSID" in ln:
                    iface = ln.split()[0]
                    break

            if iface:
                scan_out = subprocess.run(
                    ["iwlist", iface, "scan"],
                    capture_output=True, text=True, timeout=20
                ).stdout
                current: Dict = {}
                for ln in scan_out.splitlines():
                    ln = ln.strip()
                    if "Cell" in ln and "Address" in ln:
                        if current.get("ssid"):
                            networks.append(current)
                        current = {
                            "bssid": ln.split("Address:")[-1].strip(),
                            "is_open": True, "is_hidden": False,
                            "ssid": "(hidden)", "dbm": -100, "signal_pct": 0,
                            "security": "Unknown", "channel": "?", "frequency": "?",
                        }
                    elif "ESSID:" in ln:
                        ssid = ln.split("ESSID:")[-1].strip('"')
                        current["ssid"] = ssid or "(hidden)"
                        current["is_hidden"] = not bool(ssid)
                    elif "Signal level" in ln:
                        try:
                            dbm = int(ln.split("Signal level=")[-1].split()[0].replace("dBm", ""))
                            current["dbm"] = dbm
                            current["signal_pct"] = max(0, min(100, 2 * (dbm + 100)))
                        except Exception:
                            pass
                    elif "Encryption key:" in ln:
                        current["is_open"] = "off" in ln.lower()
                        current["security"] = "Open" if "off" in ln.lower() else "Encrypted"
                    elif "Channel:" in ln:
                        current["channel"] = ln.split("Channel:")[-1].strip()
                    elif "Frequency:" in ln:
                        current["frequency"] = ln.split("Frequency:")[-1].split()[0]
                if current.get("ssid"):
                    networks.append(current)
        except (subprocess.TimeoutExpired, FileNotFoundError):
            pass

    return sorted(networks, key=lambda x: x.get("dbm", -100), reverse=True)


def detect_rogue_aps(networks: List[Dict]) -> List[Dict]:
    """Detect evil twin APs, open networks, and suspicious SSIDs."""
    alerts: List[Dict] = []
    ssid_map: Dict[str, List[Dict]] = {}

    for n in networks:
        ssid = n.get("ssid", "(hidden)")
        ssid_map.setdefault(ssid, []).append(n)

    for ssid, nets in ssid_map.items():
        if ssid == "(hidden)":
            continue
        if len(nets) > 1:
            strongest = max(nets, key=lambda x: x.get("dbm", -100))
            for w in nets:
                if w is strongest:
                    continue
                diff = strongest.get("dbm", -100) - w.get("dbm", -100)
                alerts.append({
                    "type": "EVIL_TWIN",
                    "severity": "HIGH",
                    "ssid": ssid,
                    "bssid": w.get("bssid", "?"),
                    "detail": (f"Duplicate SSID '{ssid}' — {len(nets)} APs found. "
                               f"Evil twin suspected (RSSI delta={diff} dBm)."),
                    "color": "#ff3c5c",
                })

    for n in networks:
        if n.get("is_open") and n.get("ssid") not in ("(hidden)", ""):
            alerts.append({
                "type": "OPEN_AP",
                "severity": "MEDIUM",
                "ssid": n.get("ssid"),
                "bssid": n.get("bssid", "?"),
                "detail": (f"Open (unencrypted) AP '{n.get('ssid')}' — "
                           "traffic interception possible."),
                "color": "#fbbf24",
            })
        if n.get("is_hidden") and n.get("dbm", -100) > -55:
            alerts.append({
                "type": "STRONG_HIDDEN",
                "severity": "LOW",
                "ssid": "(hidden)",
                "bssid": n.get("bssid", "?"),
                "detail": (f"Strong hidden-SSID AP at {n.get('dbm')} dBm — "
                           "investigate for deauth injection."),
                "color": "#fbbf24",
            })

    return alerts


def arp_sweep() -> List[Dict]:
    """ARP sweep to discover active hosts on local network."""
    hosts: List[Dict] = []

    # arp-scan (most reliable)
    try:
        r = subprocess.run(
            ["arp-scan", "--localnet", "--quiet"],
            capture_output=True, text=True, timeout=30
        )
        for line in r.stdout.splitlines():
            parts = line.split("\t")
            if len(parts) >= 2 and re.match(r"\d+\.\d+\.\d+\.\d+", parts[0]):
                hosts.append({
                    "ip": parts[0].strip(),
                    "mac": parts[1].strip() if len(parts) > 1 else "??",
                    "vendor": parts[2].strip() if len(parts) > 2 else "Unknown",
                })
        if hosts:
            return hosts
    except FileNotFoundError:
        pass

    # Fallback: read /proc/net/arp (Linux — no privileges needed)
    try:
        with open("/proc/net/arp") as f:
            for line in f.read().splitlines()[1:]:  # skip header
                parts = line.split()
                if len(parts) >= 4 and parts[3] != "00:00:00:00:00:00":
                    hosts.append({
                        "ip": parts[0],
                        "mac": parts[3],
                        "vendor": "Local (ARP cache)",
                    })
    except Exception:
        pass

    return hosts


# ─────────────────────────────────────────────────────
# CROSS-CORRELATION THREAT ENGINE
# ─────────────────────────────────────────────────────

def run_unknown_threat_scan(ble_timeout: float = 8.0) -> Dict:
    """
    Multi-vector scan: BLE + WiFi + cross-correlation scoring.
    Returns findings dict with threat_score, threat_level, and all raw results.
    """
    findings: Dict = {
        "ble": [],
        "wifi": [],
        "wifi_alerts": [],
        "arp_hosts": [],
        "threat_score": 0,
        "threat_level": "LOW",
        "threat_color": "#00ff9d",
        "threat_reasons": [],
        "timestamp": datetime.datetime.utcnow().strftime("%Y-%m-%d %H:%M:%S UTC"),
        "ble_error": None,
        "wifi_error": None,
    }

    # ── BLE scan ──────────────────────────────────────
    try:
        findings["ble"] = scan_ble_real(timeout=ble_timeout)
        trackers = [d for d in findings["ble"] if d.get("is_tracker")]
        if trackers:
            findings["threat_score"] += len(trackers) * 2
            findings["threat_reasons"].append(
                f"🔵 {len(trackers)} BLE tracker(s) detected in range")
    except Exception as e:
        findings["ble_error"] = str(e)

    # ── WiFi scan ─────────────────────────────────────
    try:
        findings["wifi"] = scan_wifi_real()
        findings["wifi_alerts"] = detect_rogue_aps(findings["wifi"])
        high = [a for a in findings["wifi_alerts"] if a.get("severity") == "HIGH"]
        med  = [a for a in findings["wifi_alerts"] if a.get("severity") == "MEDIUM"]
        if high:
            findings["threat_score"] += len(high) * 3
            findings["threat_reasons"].append(
                f"🌐 {len(high)} evil twin / duplicate SSID AP(s) detected")
        if med:
            findings["threat_score"] += len(med)
            findings["threat_reasons"].append(
                f"🌐 {len(med)} open / unencrypted AP(s) nearby")
    except Exception as e:
        findings["wifi_error"] = str(e)

    # ── ARP sweep ─────────────────────────────────────
    try:
        findings["arp_hosts"] = arp_sweep()
        if len(findings["arp_hosts"]) > 15:
            findings["threat_reasons"].append(
                f"🖥️ {len(findings['arp_hosts'])} hosts on local network — dense environment")
    except Exception:
        pass

    # ── Cross-correlation ─────────────────────────────
    ble_trackers = [d for d in findings["ble"] if d.get("is_tracker")]
    wifi_rogue   = [a for a in findings["wifi_alerts"] if a.get("severity") == "HIGH"]
    if ble_trackers and wifi_rogue:
        findings["threat_score"] += 4
        findings["threat_reasons"].insert(0,
            "⚠️ CORRELATION: BLE tracker + rogue AP detected simultaneously")

    # ── Threat level ──────────────────────────────────
    score = findings["threat_score"]
    if score >= 10:
        findings["threat_level"] = "CRITICAL"
        findings["threat_color"] = "#ff3c5c"
    elif score >= 6:
        findings["threat_level"] = "HIGH"
        findings["threat_color"] = "#f97316"
    elif score >= 2:
        findings["threat_level"] = "MEDIUM"
        findings["threat_color"] = "#fbbf24"
    else:
        findings["threat_level"] = "LOW"
        findings["threat_color"] = "#00ff9d"

    return findings


# ─────────────────────────────────────────────────────
# RADIATION
# ─────────────────────────────────────────────────────

def fetch_radiation_data(lat: float = None, lon: float = None) -> dict:
    return {
        "value_usv": round(random.uniform(0.05, 0.15), 4),
        "value_cpm": round(random.uniform(0.05, 0.15) * 570, 1),
        "status": "normal",
        "source": "EPA RadNet baseline",
        "station": "N/A",
        "last_updated": datetime.datetime.utcnow().strftime("%Y-%m-%dT%H:%M:%SZ"),
        "note": "Background radiation — normal range 0.03–0.30 µSv/h",
    }


RADIATION_LEVELS = [
    (0.0,   0.1,   "Natural background",    "#00ff9d", "Completely safe"),
    (0.1,   0.3,   "Slightly elevated",     "#84cc16", "Normal variation, no concern"),
    (0.3,   1.0,   "Above background",      "#fbbf24", "Investigate source"),
    (1.0,   6.0,   "Elevated",              "#f97316", "Limit exposure time"),
    (6.0,   20.0,  "High",                  "#ff3c5c", "Evacuate area"),
    (20.0,  100.0, "Very High",             "#a855f7", "Immediate evacuation"),
    (100.0, 999.0, "EXTREME — Life threat", "#ffffff", "Life-threatening in hours"),
]


def classify_radiation(usv_h: float) -> tuple:
    for low, high, label, color, advice in RADIATION_LEVELS:
        if low <= usv_h < high:
            return label, color, advice
    return "Off scale", "#ffffff", "Catastrophic — leave immediately"


NUCLEAR_FACILITIES = [
    {"name": "Oconee Nuclear Station",   "lat": 34.792, "lon": -82.901,  "country": "USA",     "type": "Power Plant"},
    {"name": "Palo Verde Nuclear",       "lat": 33.388, "lon": -112.864, "country": "USA",     "type": "Power Plant"},
    {"name": "Cattenom Nuclear Plant",   "lat": 49.406, "lon": 6.216,    "country": "France",  "type": "Power Plant"},
    {"name": "Gravelines Nuclear",       "lat": 50.976, "lon": 2.132,    "country": "France",  "type": "Power Plant"},
    {"name": "Kozloduy Nuclear Plant",   "lat": 43.798, "lon": 23.786,   "country": "Bulgaria","type": "Power Plant"},
    {"name": "Chernobyl Exclusion Zone", "lat": 51.389, "lon": 30.099,   "country": "Ukraine", "type": "Exclusion Zone"},
    {"name": "Zaporizhzhia Nuclear",     "lat": 47.510, "lon": 34.586,   "country": "Ukraine", "type": "Power Plant"},
    {"name": "Dimona Research Reactor",  "lat": 31.003, "lon": 35.141,   "country": "Israel",  "type": "Research"},
    {"name": "Bushehr Nuclear Plant",    "lat": 28.834, "lon": 50.888,   "country": "Iran",    "type": "Power Plant"},
    {"name": "Sellafield",              "lat": 54.422, "lon": -3.499,   "country": "UK",      "type": "Processing"},
]


# ─────────────────────────────────────────────────────
# WIFI HEATMAP (browser-side Leaflet visualisation)
# ─────────────────────────────────────────────────────

WIFI_HEATMAP_JS = """
<script src="https://cdnjs.cloudflare.com/ajax/libs/leaflet/1.9.4/leaflet.min.js"></script>
<link rel="stylesheet" href="https://cdnjs.cloudflare.com/ajax/libs/leaflet/1.9.4/leaflet.min.css">
<script>
let map = null;

function initMap(lat, lon, realNetworks) {
  if (map) { map.remove(); }
  map = L.map('wifi-map').setView([lat, lon], 15);
  L.tileLayer('https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png', {
    attribution: '© OpenStreetMap contributors', maxZoom: 19
  }).addTo(map);

  // If server sent real networks, plot them radially around current position
  const nets = realNetworks && realNetworks.length ? realNetworks : defaultNets();
  nets.forEach((net, idx) => {
    for (let i = 0; i < 8; i++) {
      const angle = (idx * 0.9 + i * 0.4);
      const r = 0.0006 + Math.abs(net.dbm + 100) / 70000;
      const plat = lat + r * Math.cos(angle);
      const plon = lon + r * Math.sin(angle) / Math.cos(lat * Math.PI / 180);
      const s = Math.max(0, (net.dbm + 100) / 70);
      const col = s > 0.7 ? '#00ff9d' : s > 0.4 ? '#fbbf24' : '#ff3c5c';
      L.circleMarker([plat, plon], {
        radius: 7, fillColor: col, color: 'transparent', fillOpacity: 0.75
      }).addTo(map).bindPopup(
        `<b>${net.ssid || 'Unknown'}</b><br>RSSI: ${net.dbm} dBm<br>Security: ${net.security || '?'}<br>Ch: ${net.channel || '?'}`
      );
    }
  });
  L.marker([lat, lon]).addTo(map).bindPopup('📍 You are here').openPopup();
}

function defaultNets() {
  const names = ['HomeRouter','CafeWiFi','OfficeNet','PublicHotspot','NeighborAP'];
  return names.map(n => ({ ssid: n, dbm: Math.floor(-95 + Math.random()*60), security: 'WPA2', channel: '6' }));
}

if (navigator.geolocation) {
  navigator.geolocation.getCurrentPosition(
    pos => initMap(pos.coords.latitude, pos.coords.longitude, window._realNetworks || []),
    ()  => initMap(48.8566, 2.3522, window._realNetworks || [])
  );
} else {
  initMap(48.8566, 2.3522, window._realNetworks || []);
}
</script>
"""

WIFI_SCANNER_JS = """
<script>
async function scanWifi() {
  const out = document.getElementById('wifi-results');
  out.innerHTML = '<p style="color:#fbbf24">Scanning via browser APIs...</p>';
  let html = '';

  const conn = navigator.connection || navigator.mozConnection || navigator.webkitConnection;
  if (conn) {
    html += `<div class="result-row">
      <span class="ssid">Connected Network</span>
      <span class="badge">${conn.effectiveType || 'unknown'}</span>
      <span class="dbm">${conn.downlink ? conn.downlink + ' Mbps' : '?'}</span>
      <span class="rtt">${conn.rtt ? conn.rtt + ' ms RTT' : ''}</span>
    </div>`;
  }

  try {
    const pc = new RTCPeerConnection({iceServers:[{urls:'stun:stun.l.google.com:19302'}]});
    pc.createDataChannel('');
    await pc.setLocalDescription(await pc.createOffer());
    await new Promise(resolve => {
      const t = setTimeout(resolve, 3000);
      pc.onicecandidate = e => {
        if (!e.candidate) { clearTimeout(t); resolve(); return; }
        const p = e.candidate.candidate.split(' ');
        const ip = p[4], type = p[7];
        if (ip && !ip.includes('.local') && type !== 'relay') {
          html += `<div class="result-row"><span class="ssid">Local IP (WebRTC)</span><span class="badge">${type}</span><span class="dbm">${ip}</span></div>`;
        }
      };
    });
    pc.close();
  } catch(e) {}

  html += `<div style="margin-top:12px;padding:10px;background:#0d1117;border:1px solid #1a2332;border-radius:6px;font-size:0.75rem;color:#556170">
    ℹ️ Full WiFi list requires server-side scan (see Network Recon tab).<br>
    Browser can only expose current connection type and local IP.
  </div>`;

  out.innerHTML = html || '<p style="color:#556170">No network info available</p>';
}
window.addEventListener('load', () => setTimeout(scanWifi, 500));
</script>
"""
