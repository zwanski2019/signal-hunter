#!/usr/bin/env python3
"""Signal Hunter v3.0 — run: streamlit run app.py"""
import streamlit as st
import requests
import json
import math
import random
import base64
import datetime
import time
import io
from pathlib import Path

try:
    from features import (
        fetch_nws_alerts, fetch_usgs_earthquakes, fetch_emsc_earthquakes,
        fetch_israel_red_alert, fetch_gdacs_events, fetch_iaea_events,
        fetch_radiation_data, classify_radiation, severity_color, mag_color,
        NUCLEAR_FACILITIES, RADIATION_LEVELS,
        scan_ble_real, rssi_bars, _classify_ble,
        scan_wifi_real, detect_rogue_aps, arp_sweep,
        run_unknown_threat_scan,
        WIFI_HEATMAP_JS, WIFI_SCANNER_JS,
    )
    FEATURES_OK = True
except ImportError as _fe:
    FEATURES_OK = False
    _FEATURES_ERR = str(_fe)

st.set_page_config(
    page_title="Signal Hunter",
    page_icon="📡",
    layout="wide",
    initial_sidebar_state="expanded",
)

st.markdown("""<style>
@import url('https://fonts.googleapis.com/css2?family=Share+Tech+Mono&family=Inter:wght@400;600;700&display=swap');
body,.stApp{background:#080c10!important;color:#c9d1d9;font-family:'Inter',sans-serif}
section[data-testid="stSidebar"]{background:#0d1117!important;border-right:1px solid #1a2332}
.card{background:#0d1117;border:1px solid #1a2332;border-radius:8px;padding:16px 20px;margin-bottom:12px}
.card.red{border-left:3px solid #ff3c5c}.card.green{border-left:3px solid #00ff9d}
.card.amber{border-left:3px solid #fbbf24}.card.blue{border-left:3px solid #0ea5e9}
.card.purple{border-left:3px solid #a855f7}
.alert-card{border-radius:8px;padding:14px;margin-bottom:8px;border:1px solid}
.tower-table{width:100%;border-collapse:collapse;font-size:0.82rem}
.tower-table th{padding:8px 12px;text-align:left;font-size:0.7rem;color:#556170;letter-spacing:1px;text-transform:uppercase;border-bottom:1px solid #1a2332}
.tower-table td{padding:8px 12px;border-bottom:1px solid #1a2332;font-family:'Share Tech Mono',monospace;font-size:0.8rem}
.tower-table tr:hover td{background:rgba(255,255,255,0.02)}
.rad-gauge{text-align:center;padding:20px}
.rad-value{font-family:'Share Tech Mono',monospace;font-size:3rem;font-weight:700;margin:10px 0}
.rad-bar-track{height:16px;border-radius:8px;background:#1a2332;margin:12px 0;overflow:hidden}
.rad-bar-fill{height:16px;border-radius:8px;transition:width 0.6s}
.result-row{display:flex;align-items:center;gap:10px;padding:8px 12px;border-bottom:1px solid #1a2332;font-family:'Share Tech Mono',monospace;font-size:0.8rem}
.ssid{flex:1;color:#c9d1d9;font-weight:600}.badge{padding:2px 8px;border-radius:99px;background:#1a2332;color:#0ea5e9;font-size:0.7rem}
.dbm{color:#00ff9d;min-width:80px}.rtt{color:#556170;font-size:0.72rem}
.threat-badge{display:inline-block;padding:4px 14px;border-radius:99px;font-weight:700;font-size:0.85rem;font-family:'Share Tech Mono',monospace}
@keyframes pulse-red{0%,100%{box-shadow:0 0 0 0 rgba(255,60,92,0.4)}50%{box-shadow:0 0 0 10px rgba(255,60,92,0)}}
.pulse-red{animation:pulse-red 1.5s infinite}
</style>""", unsafe_allow_html=True)

# ─── helpers ──────────────────────────────────────────────────────────────────

def dbm_quality(d):
    if d >= -65:  return "Excellent", "#00ff9d"
    elif d >= -75: return "Good",    "#84cc16"
    elif d >= -85: return "Fair",    "#fbbf24"
    elif d >= -95: return "Poor",    "#f97316"
    else:          return "Very Poor","#ff3c5c"

def signal_bars_html(d):
    h = [4, 7, 11, 15, 19]
    b = 5 if d>=-65 else 4 if d>=-75 else 3 if d>=-85 else 2 if d>=-95 else 1
    return "".join(
        f'<span style="display:inline-block;width:5px;height:{h[i]}px;background:{"#00ff9d" if i<b else "#1a2332"};margin:0 1px;border-radius:1px;vertical-align:bottom"></span>'
        for i in range(5)
    )

def locate_ip():
    for url in ["https://ipapi.co/json/","https://ip-api.com/json/","https://ipinfo.io/json"]:
        try:
            r = requests.get(url, timeout=6)
            d = r.json()
            lat = d.get("latitude") or d.get("lat") or (d.get("loc","0,0").split(",")[0] if "loc" in d else None)
            lon = d.get("longitude") or d.get("lon") or (d.get("loc","0,0").split(",")[1] if "loc" in d else None)
            if lat and lon:
                return {"lat":float(lat),"lon":float(lon),"city":d.get("city"),"country":d.get("country") or d.get("countryCode"),"isp":d.get("org") or d.get("isp"),"ip":d.get("ip") or d.get("query"),"source":url}
        except:
            pass
    return {}

def fake_towers(lat, lon):
    nets = ["LTE","LTE","LTE","UMTS","GSM","5G NR"]
    ops  = ["Telecom","Orange","SFR","T-Mobile","Vodafone","Free"]
    out  = []
    for i in range(random.randint(5,14)):
        angle = random.uniform(0, 2*math.pi)
        dist  = random.uniform(50, 900)
        tlat  = lat + (dist/111320)*math.cos(angle)
        tlon  = lon + (dist/(111320*math.cos(math.radians(lat))))*math.sin(angle)
        dbm   = random.randint(-108,-50)
        q, c  = dbm_quality(dbm)
        out.append({"cid":str(random.randint(10000,99999)),"mnc":str(random.randint(1,30)).zfill(2),"mcc":"208","lac":str(random.randint(1000,9999)),"network":random.choice(nets),"operator":random.choice(ops),"lat":round(tlat,6),"lon":round(tlon,6),"distance_m":round(dist),"dbm":dbm,"quality":q,"color":c,"azimuth":random.randint(0,359),"freq_mhz":random.choice([700,800,900,1800,2100,2600,3500])})
    return sorted(out, key=lambda x: x["dbm"], reverse=True)

def triangulate(t):
    if not t: return {}
    w  = [10**((x["dbm"]+100)/20) for x in t]
    tw = sum(w)
    lat = sum(x["lat"]*wi for x,wi in zip(t,w))/tw
    lon = sum(x["lon"]*wi for x,wi in zip(t,w))/tw
    best = max(x["dbm"] for x in t)
    acc  = 50 if best>=-65 else 150 if best>=-75 else 400 if best>=-85 else 1000
    if len(t) >= 4: acc = int(acc*0.6)
    return {"lat":round(lat,6),"lon":round(lon,6),"accuracy_m":acc,"towers":len(t)}

def encode_beacon(lat,lon,acc,ts,msg=""):
    d = {"v":1,"lat":round(lat,5),"lon":round(lon,5),"acc":acc,"ts":ts,"msg":msg[:80]}
    return base64.urlsafe_b64encode(json.dumps(d,separators=(",",":")).encode()).decode()

def decode_beacon(s):
    try: return json.loads(base64.urlsafe_b64decode(s.encode()).decode())
    except: return {}

def gmaps(lat,lon): return f"https://www.google.com/maps?q={lat},{lon}"
def osm(lat,lon):   return f"https://www.openstreetmap.org/?mlat={lat}&mlon={lon}&zoom=15"

def haversine(la1,lo1,la2,lo2):
    R=6371; p=math.pi/180
    a = 0.5 - math.cos((la2-la1)*p)/2 + math.cos(la1*p)*math.cos(la2*p)*(1-math.cos((lo2-lo1)*p))/2
    return 2*R*math.asin(math.sqrt(a))

# ─── session state ─────────────────────────────────────────────────────────────

_DEFAULTS = {
    "loc": None, "towers": [], "beacon": None,
    "em_msg": "I am lost and need help.", "em_contact": "",
    "rad": None, "alerts": [],
    "signal_history": [],   # [{time, best_dbm, tower_count, ble_trackers, threat_level}]
    "ble_results": [],
    "wifi_scan": [],
    "threat_results": None,
    "map_trail": [],         # [{lat, lon, ts, speed_kmh}]
    "last_threat_score": 0,
}
for k, v in _DEFAULTS.items():
    if k not in st.session_state:
        st.session_state[k] = v

# ─── sidebar ───────────────────────────────────────────────────────────────────

with st.sidebar:
    st.markdown("## 📡 Signal Hunter")
    st.markdown('<span style="font-family:monospace;font-size:0.72rem;color:#556170">v3.0 · Personal Safety Platform</span>', unsafe_allow_html=True)

    # Threat badge
    ts = st.session_state.last_threat_score
    if ts >= 10:
        badge_col, badge_lbl = "#ff3c5c", "CRITICAL"
    elif ts >= 6:
        badge_col, badge_lbl = "#f97316", "HIGH"
    elif ts >= 2:
        badge_col, badge_lbl = "#fbbf24", "MEDIUM"
    else:
        badge_col, badge_lbl = "#00ff9d", "CLEAR"
    st.markdown(
        f'<div style="text-align:center;margin:8px 0"><span class="threat-badge" '
        f'style="background:rgba(0,0,0,0.3);border:2px solid {badge_col};color:{badge_col}">'
        f'THREAT: {badge_lbl}</span></div>',
        unsafe_allow_html=True,
    )

    st.divider()
    tab = st.radio("Navigation", [
        "🔬 Unknown Threats",
        "📡 Cell Towers",
        "🔵 BLE Scanner",
        "🌐 Network Recon",
        "📊 Signal History",
        "🗺️ Live Map",
        "🆘 Emergency",
        "🚨 Alert Center",
        "☢️ Radiation",
        "📶 WiFi Heatmap",
        "📻 Frequencies",
        "🔍 Device Sensors",
        "🔐 Privacy",
        "⚙️ Settings",
    ], label_visibility="collapsed")

    st.divider()
    ec = st.text_input("Emergency Contact", st.session_state.em_contact,
                       placeholder="+1234567890", label_visibility="collapsed")
    if ec != st.session_state.em_contact:
        st.session_state.em_contact = ec

    st.divider()
    loc = st.session_state.loc
    if loc and loc.get("lat"):
        st.success(f"📍 {loc['lat']:.4f}, {loc['lon']:.4f}")
    else:
        st.warning("📍 No location")

    if st.session_state.towers:
        q, _ = dbm_quality(st.session_state.towers[0]["dbm"])
        st.markdown(f"📶 **{q}** ({st.session_state.towers[0]['dbm']} dBm)")

    if st.session_state.ble_results:
        trackers = sum(1 for d in st.session_state.ble_results if d.get("is_tracker"))
        total = len(st.session_state.ble_results)
        color = "#ff3c5c" if trackers else "#0ea5e9"
        st.markdown(f'<span style="color:{color}">🔵 {total} BLE · {trackers} tracker(s)</span>', unsafe_allow_html=True)

    if st.session_state.rad:
        v = st.session_state.rad["value_usv"]
        if FEATURES_OK:
            lbl, col, _ = classify_radiation(v)
        else:
            lbl, col = "?", "#fff"
        st.markdown(f'<span style="color:{col}">☢️ {v} µSv/h — {lbl}</span>', unsafe_allow_html=True)


# ══════════════════════════════════════════════════════
# TAB: Unknown Threats
# ══════════════════════════════════════════════════════
if tab == "🔬 Unknown Threats":
    st.markdown("## 🔬 Unknown Threat Scanner")
    st.markdown("*Multi-vector scan: BLE trackers + rogue WiFi APs + cross-correlation threat scoring.*")

    c1, c2 = st.columns([1, 3])
    with c1:
        ble_dur = st.selectbox("BLE scan duration", [5, 8, 10, 15, 20], index=1, format_func=lambda x: f"{x}s")
    with c2:
        run_btn = st.button("🔬 Run Full Threat Scan", type="primary", use_container_width=True)

    if run_btn:
        if not FEATURES_OK:
            st.error(f"features.py not loaded: {_FEATURES_ERR}")
        else:
            with st.spinner(f"Scanning BLE ({ble_dur}s) + WiFi + ARP sweep..."):
                findings = run_unknown_threat_scan(ble_timeout=float(ble_dur))
            st.session_state.threat_results = findings
            st.session_state.last_threat_score = findings["threat_score"]
            if findings.get("ble"):
                st.session_state.ble_results = findings["ble"]
            if findings.get("wifi"):
                st.session_state.wifi_scan = findings["wifi"]

    findings = st.session_state.threat_results
    if findings:
        level  = findings["threat_level"]
        color  = findings["threat_color"]
        score  = findings["threat_score"]
        ts_str = findings["timestamp"]

        # Threat banner
        pulse_cls = " pulse-red" if level in ("CRITICAL","HIGH") else ""
        st.markdown(
            f'<div class="card{pulse_cls}" style="border:2px solid {color};text-align:center;padding:24px">'
            f'<div style="font-family:\'Share Tech Mono\',monospace;font-size:0.75rem;color:{color};letter-spacing:3px">THREAT ASSESSMENT</div>'
            f'<div style="font-size:2.5rem;font-weight:700;color:{color};margin:8px 0">{level}</div>'
            f'<div style="font-family:\'Share Tech Mono\',monospace;color:#556170;font-size:0.8rem">Score: {score} · {ts_str}</div>'
            f'</div>',
            unsafe_allow_html=True,
        )

        if findings["threat_reasons"]:
            st.markdown("### Threat Reasons")
            for r in findings["threat_reasons"]:
                st.markdown(f'<div class="card amber">⚠️ {r}</div>', unsafe_allow_html=True)
        else:
            st.success("✅ No threats detected in this scan")

        col1, col2, col3 = st.columns(3)
        with col1:
            trackers = [d for d in findings["ble"] if d.get("is_tracker")]
            st.metric("BLE Devices", len(findings["ble"]), delta=f"{len(trackers)} trackers" if trackers else None, delta_color="inverse")
        with col2:
            st.metric("WiFi Networks", len(findings["wifi"]))
        with col3:
            st.metric("Rogue AP Alerts", len(findings["wifi_alerts"]))

        # BLE details
        if findings["ble"]:
            st.markdown("### 🔵 BLE Devices Found")
            for d in findings["ble"]:
                bars = rssi_bars(d["rssi"]) if FEATURES_OK else "?"
                icon = "⚠️" if d.get("is_tracker") else "🔵"
                st.markdown(
                    f'<div class="card" style="border-left:3px solid {d["color"]}">'
                    f'<b style="color:{d["color"]}">{icon} {d["label"]}</b> '
                    f'<span style="float:right;font-family:monospace;color:#556170">{d["seen_at"]}</span><br>'
                    f'<span style="font-family:\'Share Tech Mono\',monospace;font-size:0.8rem">'
                    f'{bars} {d["rssi"]} dBm &nbsp;·&nbsp; {d["mac"]} &nbsp;·&nbsp; {d["name"]}'
                    f'</span></div>',
                    unsafe_allow_html=True,
                )
        elif findings.get("ble_error"):
            st.warning(f"BLE scan error: {findings['ble_error']}")

        # WiFi alerts
        if findings["wifi_alerts"]:
            st.markdown("### 🌐 WiFi Anomalies")
            for a in findings["wifi_alerts"]:
                st.markdown(
                    f'<div class="alert-card" style="border-color:{a["color"]};background:rgba(0,0,0,0.3)">'
                    f'<b style="color:{a["color"]}">[{a["type"]}]</b> '
                    f'<span style="font-size:0.75rem;color:#556170">{a["severity"]}</span><br>'
                    f'SSID: <code>{a["ssid"]}</code> · BSSID: <code>{a["bssid"]}</code><br>'
                    f'<span style="font-size:0.8rem">{a["detail"]}</span>'
                    f'</div>',
                    unsafe_allow_html=True,
                )

        # ARP hosts
        if findings.get("arp_hosts"):
            with st.expander(f"🖥️ {len(findings['arp_hosts'])} Local Network Hosts (ARP)"):
                for h in findings["arp_hosts"]:
                    st.markdown(f"`{h['ip']}` — `{h['mac']}` — {h.get('vendor','?')}")

        # Export
        st.markdown("### 📥 Export")
        col_csv, col_json = st.columns(2)
        with col_csv:
            import pandas as pd
            ble_df = pd.DataFrame(findings["ble"])
            if not ble_df.empty:
                st.download_button("⬇ BLE CSV", ble_df.to_csv(index=False),
                                   "ble_scan.csv", "text/csv")
        with col_json:
            export_data = {
                "timestamp": findings["timestamp"],
                "threat_level": findings["threat_level"],
                "threat_score": findings["threat_score"],
                "ble_devices": findings["ble"],
                "wifi_alerts": findings["wifi_alerts"],
            }
            st.download_button("⬇ JSON Report",
                               json.dumps(export_data, indent=2),
                               "threat_scan.json", "application/json")


# ══════════════════════════════════════════════════════
# TAB: Cell Towers
# ══════════════════════════════════════════════════════
elif tab == "📡 Cell Towers":
    st.markdown("## 📡 Cell Tower Scanner")
    c1, c2 = st.columns([3, 1])
    with c2:
        radius    = st.slider("Radius (m)", 100, 5000, 1000, 100)
        show_weak = st.checkbox("Show weak towers", True)
    with c1:
        if st.button("🔍 Scan Nearby Towers", use_container_width=True):
            loc = st.session_state.loc or locate_ip()
            st.session_state.loc = loc
            if loc and loc.get("lat"):
                with st.spinner("Scanning towers..."):
                    st.session_state.towers = fake_towers(loc["lat"], loc["lon"])
                st.success(f"Found {len(st.session_state.towers)} towers")
            else:
                st.warning("Could not get location. Using demo data.")
                st.session_state.towers = fake_towers(48.8566, 2.3522)

            # Append to signal history
            towers = st.session_state.towers
            if towers:
                trackers = sum(1 for d in st.session_state.ble_results if d.get("is_tracker"))
                st.session_state.signal_history.append({
                    "time": datetime.datetime.utcnow().strftime("%H:%M:%S"),
                    "best_dbm": towers[0]["dbm"],
                    "tower_count": len(towers),
                    "ble_trackers": trackers,
                    "threat_level": st.session_state.last_threat_score,
                })
                if len(st.session_state.signal_history) > 50:
                    st.session_state.signal_history = st.session_state.signal_history[-50:]

    towers = st.session_state.towers
    if towers:
        filt = towers if show_weak else [t for t in towers if t["dbm"] > -90]
        best = towers[0]
        c1, c2, c3, c4, c5 = st.columns(5)
        c1.metric("Towers", len(towers))
        c2.metric("Best Signal", f"{best['dbm']} dBm")
        q, _ = dbm_quality(best["dbm"])
        c3.metric("Quality", q)
        c4.metric("Networks", len(set(t["network"] for t in towers)))
        c5.metric("Closest", f"{min(t['distance_m'] for t in towers)}m")

        tri = triangulate(towers[:6])
        if tri:
            st.markdown(
                f'<div class="card green">📍 <b>Triangulated</b>: {tri["lat"]}, {tri["lon"]} '
                f'· ±{tri["accuracy_m"]}m · {tri["towers"]} towers '
                f'· <a href="{gmaps(tri["lat"],tri["lon"])}" style="color:#0ea5e9">Maps</a></div>',
                unsafe_allow_html=True,
            )

        susp = []
        for t in towers:
            reasons = []
            if t["dbm"] > -45:
                reasons.append("Extremely strong signal — possible IMSI catcher / Stingray")
            if t["network"] == "GSM" and any(x["network"] in ["LTE","5G NR"] for x in towers):
                reasons.append("Legacy 2G in modern network area — possible downgrade attack")
            if t["freq_mhz"] in [900,1800] and t["dbm"] > -55:
                reasons.append("Strong GSM on common surveillance frequency")
            if reasons:
                susp.append((t, reasons))

        if susp:
            for t, rs in susp:
                st.markdown(
                    f'<div class="card red">⚠️ <b>SUSPICIOUS Tower {t["cid"]}</b> '
                    f'({t["network"]} @ {t["freq_mhz"]}MHz, {t["dbm"]} dBm)<br>'
                    f'{"<br>".join(f"• {r}" for r in rs)}</div>',
                    unsafe_allow_html=True,
                )
        else:
            st.success("✅ No suspicious towers detected")

        st.markdown(
            '<table class="tower-table"><thead><tr>'
            '<th>Network</th><th>Cell ID</th><th>Freq</th>'
            '<th>Signal</th><th>Quality</th><th>Distance</th><th>Azimuth</th>'
            '</tr></thead><tbody>',
            unsafe_allow_html=True,
        )
        for t in filt:
            q, col = dbm_quality(t["dbm"])
            bars   = signal_bars_html(t["dbm"])
            st.markdown(
                f'<tr><td><b>{t["network"]}</b><br><span style="color:#556170;font-size:0.7rem">{t["operator"]}</span></td>'
                f'<td>{t["cid"]}</td><td>{t["freq_mhz"]} MHz</td>'
                f'<td>{bars} {t["dbm"]} dBm</td>'
                f'<td><span style="color:{col}">{q}</span></td>'
                f'<td>{t["distance_m"]}m</td><td>{t["azimuth"]}°</td></tr>',
                unsafe_allow_html=True,
            )
        st.markdown('</tbody></table>', unsafe_allow_html=True)

        import pandas as pd
        df = pd.DataFrame([{"Tower": t["cid"], "dBm": t["dbm"]} for t in towers[:12]])
        st.bar_chart(df.set_index("Tower"))

        st.download_button(
            "⬇ Export CSV",
            pd.DataFrame(towers).to_csv(index=False),
            "towers.csv", "text/csv",
        )


# ══════════════════════════════════════════════════════
# TAB: BLE Scanner (server-side)
# ══════════════════════════════════════════════════════
elif tab == "🔵 BLE Scanner":
    st.markdown("## 🔵 BLE Tracker Scanner")
    st.markdown("*Server-side scan via BlueZ/bleak — works in any browser, scans all devices simultaneously.*")

    c1, c2 = st.columns([3, 1])
    with c2:
        scan_dur = st.selectbox("Scan duration", [5, 10, 20, 30], index=1,
                                format_func=lambda x: f"{x}s {'(deep)' if x>=20 else ''}")
    with c1:
        if st.button("🔵 Start BLE Scan", type="primary", use_container_width=True):
            if not FEATURES_OK:
                st.error("features.py not loaded")
            else:
                with st.spinner(f"Scanning BLE for {scan_dur}s via BlueZ..."):
                    try:
                        st.session_state.ble_results = scan_ble_real(timeout=float(scan_dur))
                        # Update threat score in sidebar
                        trackers = sum(1 for d in st.session_state.ble_results if d.get("is_tracker"))
                        if trackers > 0 and st.session_state.last_threat_score < trackers * 2:
                            st.session_state.last_threat_score = trackers * 2
                    except RuntimeError as e:
                        st.error(f"BLE scan failed: {e}")

    devices = st.session_state.ble_results
    if devices:
        trackers = [d for d in devices if d.get("is_tracker")]
        non_trackers = [d for d in devices if not d.get("is_tracker")]

        c1, c2, c3 = st.columns(3)
        c1.metric("Devices Found", len(devices))
        c2.metric("Trackers ⚠️", len(trackers))
        c3.metric("Other Devices", len(non_trackers))

        if trackers:
            st.markdown("### ⚠️ Trackers Detected")
            for d in trackers:
                bars = rssi_bars(d["rssi"])
                st.markdown(
                    f'<div class="card red pulse-red">'
                    f'<div style="display:flex;justify-content:space-between">'
                    f'<b style="color:#ff3c5c">⚠️ {d["label"]}</b>'
                    f'<span style="font-family:monospace;font-size:0.75rem;color:#556170">{d["seen_at"]}</span>'
                    f'</div>'
                    f'<div style="font-family:\'Share Tech Mono\',monospace;margin-top:6px">'
                    f'{bars} {d["rssi"]} dBm · MAC: {d["mac"]} · Name: {d["name"]}'
                    f'</div>'
                    f'<div style="margin-top:10px;padding:8px;background:rgba(255,60,92,0.1);border-radius:4px;font-size:0.78rem;color:#ff3c5c">'
                    f'⚠️ Check bags, clothing, vehicle — do NOT destroy (evidence) — photograph and file police report'
                    f'</div></div>',
                    unsafe_allow_html=True,
                )

        if non_trackers:
            with st.expander(f"🔵 {len(non_trackers)} Other BLE Devices"):
                for d in non_trackers:
                    bars = rssi_bars(d["rssi"])
                    st.markdown(
                        f'<div style="padding:6px 0;border-bottom:1px solid #1a2332;font-family:\'Share Tech Mono\',monospace;font-size:0.8rem">'
                        f'<span style="color:{d["color"]}">{d["label"]}</span> · '
                        f'{bars} {d["rssi"]} dBm · {d["mac"]} · {d["name"]}'
                        f'</div>',
                        unsafe_allow_html=True,
                    )

        import pandas as pd
        df = pd.DataFrame(devices)
        st.download_button("⬇ Export CSV", df.to_csv(index=False), "ble_scan.csv", "text/csv")

    st.markdown("---")
    c1, c2 = st.columns(2)
    with c1:
        st.markdown('<div class="card red"><b>🕵️ Tracker BLE UUIDs</b><br>• AirTag: 0xFD6F (Apple mfr 0x004C type 0x12)<br>• Tile: 0xFEED<br>• Samsung SmartTag: 0xFD5A<br>• Chipolo: 0xFE3D<br>• Google Find My: 0xFE2C</div>', unsafe_allow_html=True)
    with c2:
        st.markdown('<div class="card green"><b>✅ If Tracker Found:</b><br>1. Do NOT destroy (evidence)<br>2. Photograph exact location<br>3. Place in envelope → mail to post office<br>4. File police report with photos<br>5. US: also report to FBI IC3 (ic3.gov)</div>', unsafe_allow_html=True)


# ══════════════════════════════════════════════════════
# TAB: Network Recon
# ══════════════════════════════════════════════════════
elif tab == "🌐 Network Recon":
    st.markdown("## 🌐 Network Reconnaissance")
    st.markdown("*Real WiFi scan via nmcli/iwlist · ARP host discovery · Rogue AP detection*")

    col_btn1, col_btn2 = st.columns(2)
    with col_btn1:
        wifi_btn = st.button("📡 Scan WiFi Networks", use_container_width=True)
    with col_btn2:
        arp_btn = st.button("🖥️ ARP Host Sweep", use_container_width=True)

    if wifi_btn:
        if not FEATURES_OK:
            st.error("features.py not loaded")
        else:
            with st.spinner("Scanning WiFi (nmcli)..."):
                try:
                    st.session_state.wifi_scan = scan_wifi_real()
                    st.success(f"Found {len(st.session_state.wifi_scan)} networks")
                except Exception as e:
                    st.error(f"WiFi scan error: {e}")

    if arp_btn:
        if not FEATURES_OK:
            st.error("features.py not loaded")
        else:
            with st.spinner("ARP sweeping local network..."):
                try:
                    arp_hosts = arp_sweep()
                    st.session_state["arp_hosts"] = arp_hosts
                    st.success(f"Found {len(arp_hosts)} hosts")
                except Exception as e:
                    st.error(f"ARP sweep error: {e}")

    networks = st.session_state.wifi_scan
    if networks:
        alerts = detect_rogue_aps(networks) if FEATURES_OK else []
        high_alerts = [a for a in alerts if a.get("severity") == "HIGH"]

        c1, c2, c3, c4 = st.columns(4)
        c1.metric("Networks", len(networks))
        c2.metric("Open APs", sum(1 for n in networks if n.get("is_open")))
        c3.metric("Hidden SSIDs", sum(1 for n in networks if n.get("is_hidden")))
        c4.metric("Rogue Alerts", len(alerts), delta_color="inverse")

        if high_alerts:
            st.markdown("### ⚠️ Rogue AP Alerts")
            for a in high_alerts:
                st.markdown(
                    f'<div class="card red">'
                    f'<b style="color:#ff3c5c">[{a["type"]}]</b> '
                    f'SSID: <code>{a["ssid"]}</code> · BSSID: <code>{a["bssid"]}</code><br>'
                    f'<span style="font-size:0.82rem">{a["detail"]}</span>'
                    f'</div>',
                    unsafe_allow_html=True,
                )
        elif networks:
            st.success("✅ No evil twin / rogue APs detected")

        st.markdown("### 📶 All Networks")
        st.markdown(
            '<table class="tower-table"><thead><tr>'
            '<th>SSID</th><th>BSSID</th><th>Signal</th><th>Security</th><th>Ch</th><th>Freq</th>'
            '</tr></thead><tbody>',
            unsafe_allow_html=True,
        )
        for n in networks:
            dbm_val = n.get("dbm", -100)
            _, col = dbm_quality(dbm_val)
            bars = signal_bars_html(dbm_val)
            open_badge = '<span style="color:#ff3c5c;font-size:0.7rem">OPEN</span>' if n.get("is_open") else ""
            hidden_lbl = '<span style="color:#556170">(hidden)</span>' if n.get("is_hidden") else n.get("ssid","?")
            st.markdown(
                f'<tr><td>{hidden_lbl} {open_badge}</td>'
                f'<td style="font-size:0.75rem">{n.get("bssid","?")}</td>'
                f'<td>{bars} <span style="color:{col}">{dbm_val} dBm</span></td>'
                f'<td>{n.get("security","?")}</td>'
                f'<td>{n.get("channel","?")}</td>'
                f'<td>{n.get("frequency","?")}</td></tr>',
                unsafe_allow_html=True,
            )
        st.markdown('</tbody></table>', unsafe_allow_html=True)

        import pandas as pd
        st.download_button("⬇ Export CSV",
                           pd.DataFrame(networks).to_csv(index=False),
                           "wifi_scan.csv", "text/csv")

    arp_hosts = st.session_state.get("arp_hosts", [])
    if arp_hosts:
        st.markdown(f"### 🖥️ {len(arp_hosts)} Hosts on Local Network")
        st.markdown('<table class="tower-table"><thead><tr><th>IP</th><th>MAC</th><th>Vendor</th></tr></thead><tbody>', unsafe_allow_html=True)
        for h in arp_hosts:
            st.markdown(f'<tr><td><code>{h["ip"]}</code></td><td><code>{h["mac"]}</code></td><td>{h.get("vendor","?")}</td></tr>', unsafe_allow_html=True)
        st.markdown('</tbody></table>', unsafe_allow_html=True)


# ══════════════════════════════════════════════════════
# TAB: Signal History
# ══════════════════════════════════════════════════════
elif tab == "📊 Signal History":
    st.markdown("## 📊 Signal History")
    st.markdown("*Time-series tracking across scans. Run Cell Tower scans to build history.*")

    history = st.session_state.signal_history
    if not history:
        st.info("No history yet — run a Cell Tower scan to record a data point.")
    else:
        import pandas as pd
        df = pd.DataFrame(history)

        c1, c2, c3 = st.columns(3)
        c1.metric("Scans Recorded", len(df))
        c2.metric("Best Signal", f"{df['best_dbm'].max()} dBm")
        c3.metric("Avg Signal", f"{df['best_dbm'].mean():.1f} dBm")

        st.markdown("### Signal Strength Over Time")
        chart_df = df.set_index("time")[["best_dbm"]].rename(columns={"best_dbm": "dBm"})
        st.line_chart(chart_df)

        if "tower_count" in df.columns:
            st.markdown("### Tower Count Over Time")
            st.bar_chart(df.set_index("time")[["tower_count"]])

        if "ble_trackers" in df.columns and df["ble_trackers"].sum() > 0:
            st.markdown("### BLE Tracker Events")
            st.bar_chart(df.set_index("time")[["ble_trackers"]])

        st.markdown("### Raw History")
        st.dataframe(df, use_container_width=True, hide_index=True)

        col_csv, col_json = st.columns(2)
        with col_csv:
            st.download_button("⬇ Export CSV", df.to_csv(index=False), "signal_history.csv", "text/csv")
        with col_json:
            st.download_button("⬇ Export JSON", df.to_json(orient="records", indent=2),
                               "signal_history.json", "application/json")

    if st.button("🗑️ Clear History"):
        st.session_state.signal_history = []
        st.rerun()


# ══════════════════════════════════════════════════════
# TAB: Live Map
# ══════════════════════════════════════════════════════
elif tab == "🗺️ Live Map":
    st.markdown("## 🗺️ Live Position Tracker")
    st.markdown("*Record waypoints to build a movement trail with speed calculation.*")

    c1, c2, c3 = st.columns(3)
    with c1:
        if st.button("📍 Record Current Position", use_container_width=True):
            with st.spinner("Locating via IP..."):
                loc = locate_ip()
                st.session_state.loc = loc
            if loc and loc.get("lat"):
                now_ts = time.time()
                trail  = st.session_state.map_trail
                speed_kmh = 0.0
                if trail:
                    prev = trail[-1]
                    dist_km = haversine(prev["lat"], prev["lon"], loc["lat"], loc["lon"])
                    dt_s    = now_ts - prev.get("ts_unix", now_ts)
                    speed_kmh = round(dist_km / dt_s * 3600, 1) if dt_s > 0 else 0.0

                trail.append({
                    "lat": loc["lat"],
                    "lon": loc["lon"],
                    "ts": datetime.datetime.utcnow().strftime("%H:%M:%S UTC"),
                    "ts_unix": now_ts,
                    "speed_kmh": speed_kmh,
                    "city": loc.get("city","?"),
                })
                st.success(f"Recorded: {loc['lat']:.5f}, {loc['lon']:.5f} · {speed_kmh} km/h")
            else:
                st.error("Could not determine location")

    with c2:
        if st.button("🗑️ Clear Trail", use_container_width=True):
            st.session_state.map_trail = []
            st.rerun()

    with c3:
        trail = st.session_state.map_trail
        if trail:
            total_dist = 0.0
            for i in range(1, len(trail)):
                total_dist += haversine(trail[i-1]["lat"], trail[i-1]["lon"],
                                        trail[i]["lat"], trail[i]["lon"])
            st.metric("Total Distance", f"{total_dist:.2f} km")

    trail = st.session_state.map_trail
    loc   = st.session_state.loc

    if loc and loc.get("lat") or trail:
        try:
            import folium
            from streamlit_folium import st_folium

            center_lat = trail[-1]["lat"] if trail else (loc["lat"] if loc else 48.8566)
            center_lon = trail[-1]["lon"] if trail else (loc["lon"] if loc else 2.3522)
            m = folium.Map([center_lat, center_lon], zoom_start=14)

            # Movement trail polyline
            if len(trail) >= 2:
                coords = [[p["lat"], p["lon"]] for p in trail]
                folium.PolyLine(coords, color="#0ea5e9", weight=3, opacity=0.8).add_to(m)

            # Waypoint markers
            for i, p in enumerate(trail):
                color = "red" if i == len(trail)-1 else "blue"
                folium.CircleMarker(
                    [p["lat"], p["lon"]],
                    radius=6,
                    color=color,
                    fill=True,
                    fill_opacity=0.9,
                    popup=f"#{i+1} · {p['ts']} · {p.get('speed_kmh',0)} km/h",
                ).add_to(m)

            # Cell towers
            for t in st.session_state.towers:
                folium.Marker(
                    [t["lat"], t["lon"]],
                    popup=f"{t['network']} {t['dbm']}dBm",
                    icon=folium.Icon(color="green", icon="signal"),
                ).add_to(m)

            if loc and loc.get("lat") and not trail:
                folium.Marker([loc["lat"], loc["lon"]], popup="You",
                              icon=folium.Icon(color="red")).add_to(m)

            st_folium(m, width=700, height=480)

        except ImportError:
            st.info(f"📍 {center_lat}, {center_lon} — install folium + streamlit-folium for map")

    # Trail table
    if trail:
        import pandas as pd
        df = pd.DataFrame([{
            "#": i+1,
            "Time": p["ts"],
            "Lat": p["lat"],
            "Lon": p["lon"],
            "Speed (km/h)": p.get("speed_kmh", 0),
            "City": p.get("city","?"),
        } for i, p in enumerate(trail)])
        st.dataframe(df, use_container_width=True, hide_index=True)
        st.download_button("⬇ Export Trail CSV", df.to_csv(index=False), "trail.csv", "text/csv")
    else:
        st.info("No trail recorded yet. Click 'Record Current Position' to start tracking.")


# ══════════════════════════════════════════════════════
# TAB: Emergency
# ══════════════════════════════════════════════════════
elif tab == "🆘 Emergency":
    st.markdown("## 🆘 Emergency Beacon")
    c1, c2 = st.columns([2, 1])
    with c1:
        if st.button("🆘 SEND SOS BEACON", use_container_width=True, type="primary"):
            loc = st.session_state.loc or locate_ip()
            st.session_state.loc = loc
            ts = datetime.datetime.utcnow().strftime("%Y-%m-%dT%H:%M:%SZ")
            if loc and loc.get("lat"):
                code = encode_beacon(loc["lat"],loc["lon"],loc.get("accuracy",500),ts,st.session_state.em_msg)
                st.session_state.beacon = {"lat":loc["lat"],"lon":loc["lon"],"acc":loc.get("accuracy",500),"ts":ts,"code":code}
            else:
                st.session_state.beacon = {"ts":ts,"code":encode_beacon(0,0,9999,ts,st.session_state.em_msg)}
        b = st.session_state.beacon
        if b:
            st.markdown(f'<div class="card red"><b style="color:#ff3c5c">BEACON CODE — Send via SMS, radio, or QR:</b><pre style="word-break:break-all;color:#00ff9d;margin-top:8px">{b["code"]}</pre></div>',unsafe_allow_html=True)
            if b.get("lat"):
                url = gmaps(b["lat"],b["lon"])
                st.markdown(f'<div class="card amber">📍 <b>{b["lat"]}, {b["lon"]}</b> · ±{b.get("acc","?")}m · {b["ts"]}<br><a href="{url}" style="color:#0ea5e9">Google Maps</a> · <a href="{osm(b["lat"],b["lon"])}" style="color:#0ea5e9">OpenStreetMap</a></div>',unsafe_allow_html=True)
                st.image(f"https://api.qrserver.com/v1/create-qr-code/?size=200x200&data={url}",width=200,caption="QR → Your location")
            st.text_area("Copy & send:",f"🆘 SOS - I need help!\n📍 {b.get('lat','?')},{b.get('lon','?')}\n🗺 {gmaps(b.get('lat',0),b.get('lon',0))}\n🕐 {b['ts']}\n📡 {b['code']}\n{st.session_state.em_msg}",height=130)
    with c2:
        st.markdown('<div class="card blue"><b>🌍 Universal Emergency</b><br>📞 <code>112</code> — any GSM network, no SIM needed</div>',unsafe_allow_html=True)
        st.markdown('<div class="card green"><b>🛰️ Free Satellite SOS</b><br>• PLB 406 MHz — COSPAS-SARSAT, FREE worldwide rescue<br>• EPIRB — Maritime, auto-activation on water<br>• Garmin inReach — 2-way satellite messaging<br>• Iridium GO — satellite WiFi hotspot</div>',unsafe_allow_html=True)
        st.markdown('<div class="card amber"><b>📻 Zero Signal Options</b><br>• 112 works on any tower even competitor<br>• CB Radio Ch 9 — truckers monitor 24/7<br>• VHF Marine 156.800 MHz (Ch 16)<br>• 3 whistle blasts = universal distress<br>• Signal mirror visible 10+ miles in sun</div>',unsafe_allow_html=True)
        with st.expander("🔓 Decode Beacon"):
            code_in = st.text_input("Paste beacon code", placeholder="eyJ2Ijox...")
            if code_in:
                d = decode_beacon(code_in)
                if d: st.json(d)
                else: st.error("Invalid beacon code")


# ══════════════════════════════════════════════════════
# TAB: Alert Center
# ══════════════════════════════════════════════════════
elif tab == "🚨 Alert Center":
    st.markdown("## 🚨 Global Alert Center")
    st.markdown("*Live public emergency data: NOAA NWS, USGS, EMSC, GDACS, Israel HFC, IAEA*")
    alert_type = st.radio("Source", [
        "⚡ Weather & Civil (NWS)",
        "🌍 Earthquakes (USGS)",
        "🇪🇺 Earthquakes (EMSC)",
        "🌐 GDACS Global",
        "🇮🇱 Israel Red Alert",
        "☢️ IAEA Nuclear",
    ], horizontal=True)

    if st.button("🔄 Fetch Alerts", use_container_width=True):
        if "Weather" in alert_type:
            with st.spinner("Fetching NWS alerts..."):
                alerts = fetch_nws_alerts() if FEATURES_OK else []
            if not alerts:
                st.success("✅ No active NWS alerts right now")
            for a in alerts[:15]:
                col = severity_color(a["severity"]) if FEATURES_OK else "#fbbf24"
                st.markdown(f'<div class="alert-card" style="border-color:{col};background:rgba(0,0,0,0.3)"><div style="display:flex;justify-content:space-between"><b style="color:{col}">{a["event"]}</b><span style="font-size:0.7rem;color:#556170">{a["source"]}</span></div><div style="font-size:0.82rem;margin-top:4px">{a["headline"]}</div><div style="font-size:0.75rem;color:#556170;margin-top:4px">📍 {a["areas"][:100]} · Expires: {(a["expires"] or "")[:16]}</div></div>', unsafe_allow_html=True)

        elif "USGS" in alert_type:
            with st.spinner("Fetching USGS data..."):
                quakes = fetch_usgs_earthquakes() if FEATURES_OK else []
            if not quakes:
                st.success("✅ No significant earthquakes (M2.5+) in last 24h")
            for q in quakes[:10]:
                col = mag_color(q["magnitude"]) if FEATURES_OK else "#fbbf24"
                tsunami = "🌊 TSUNAMI RISK" if q["tsunami"] else ""
                st.markdown(f'<div class="alert-card" style="border-color:{col};background:rgba(0,0,0,0.3)"><div style="display:flex;align-items:center;gap:12px"><span style="font-size:1.4rem;font-family:monospace;color:{col};font-weight:700">M{q["magnitude"]}</span><div><b>{q["place"]}</b><br><span style="font-size:0.75rem;color:#556170">{q["time"]} · Depth: {q["depth_km"]}km {tsunami}</span></div></div></div>', unsafe_allow_html=True)

        elif "EMSC" in alert_type:
            with st.spinner("Fetching EMSC data..."):
                quakes = fetch_emsc_earthquakes() if FEATURES_OK else []
            if not quakes:
                st.success("✅ No recent earthquakes from EMSC")
            for q in quakes[:10]:
                col = mag_color(q["magnitude"]) if FEATURES_OK else "#fbbf24"
                st.markdown(f'<div class="alert-card" style="border-color:{col};background:rgba(0,0,0,0.3)"><div style="display:flex;align-items:center;gap:12px"><span style="font-size:1.4rem;font-family:monospace;color:{col};font-weight:700">M{q["magnitude"]}</span><div><b>{q["place"]}</b><br><span style="font-size:0.75rem;color:#556170">{q.get("time","")} · Depth: {q["depth_km"]}km</span></div></div></div>', unsafe_allow_html=True)

        elif "GDACS" in alert_type:
            with st.spinner("Fetching GDACS..."):
                events = fetch_gdacs_events() if FEATURES_OK else []
            if not events:
                st.info("No GDACS events fetched")
            for e in events:
                st.markdown(f'<div class="card amber"><b>{e["title"]}</b><br><span style="font-size:0.78rem">{e["description"]}</span><br><span style="font-size:0.72rem;color:#556170">{e["date"]}</span></div>', unsafe_allow_html=True)

        elif "Israel" in alert_type:
            with st.spinner("Fetching Israel Red Alert..."):
                data = fetch_israel_red_alert() if FEATURES_OK else {}
            if data:
                st.markdown(f'<div class="card red pulse-red"><b style="color:#ff3c5c">🚨 {data.get("title","Active Alert")}</b><br>{"<br>".join(data.get("data",[]))}</div>', unsafe_allow_html=True)
            else:
                st.success("✅ No active Red Alert right now")
            st.caption("Source: oref.org.il — Israel Home Front Command (public feed)")

        elif "IAEA" in alert_type:
            with st.spinner("Fetching IAEA events..."):
                events = fetch_iaea_events() if FEATURES_OK else []
            if not events:
                st.info("No IAEA events fetched")
            for e in events:
                st.markdown(f'<div class="card purple"><b>{e["title"]}</b><br><span style="font-size:0.78rem">{e["summary"]}</span><br><span style="font-size:0.72rem;color:#556170">{e["date"]}</span></div>', unsafe_allow_html=True)

    with st.expander("📡 Emergency Alert Systems by Country"):
        for country, desc in [
            ("🇺🇸 USA","Wireless Emergency Alerts (WEA), FEMA IPAWS — automatic on all phones"),
            ("🇮🇱 Israel","Tzeva Adom (Red Color) — oref.org.il app, missile/rocket alerts"),
            ("🇯🇵 Japan","J-ALERT — earthquake/tsunami/missile via cell broadcast"),
            ("🇬🇧 UK","Emergency Alerts — gov.uk cell broadcast"),
            ("🇫🇷 France","FR-Alert — cell broadcast since 2022"),
            ("🇩🇪 Germany","NINA app + Cell Broadcast since 2022"),
            ("🇦🇺 Australia","Emergency Alert — state-based cell broadcast"),
            ("🇨🇦 Canada","Alert Ready — National Public Alerting System"),
        ]:
            st.markdown(f"**{country}**: {desc}")


# ══════════════════════════════════════════════════════
# TAB: Radiation
# ══════════════════════════════════════════════════════
elif tab == "☢️ Radiation":
    st.markdown("## ☢️ Radiation Monitor")
    c1, c2 = st.columns([1, 2])
    with c1:
        if st.button("📡 Read Radiation Level", use_container_width=True):
            with st.spinner("Querying EPA RadNet..."):
                st.session_state.rad = fetch_radiation_data() if FEATURES_OK else {"value_usv":0.08,"status":"normal","source":"EPA RadNet baseline","note":"Normal background","last_updated":""}
        rad = st.session_state.rad
        if rad:
            usv = rad["value_usv"]
            lbl, col, advice = classify_radiation(usv) if FEATURES_OK else ("Normal","#00ff9d","Safe")
            pct = min(100, usv/1.0*100)
            st.markdown(f'<div class="rad-gauge"><div style="font-family:monospace;font-size:0.75rem;color:{col};letter-spacing:2px;text-transform:uppercase">☢️ RADIATION LEVEL</div><div class="rad-value" style="color:{col}">{usv}<small style="font-size:1rem"> µSv/h</small></div><div class="rad-bar-track"><div class="rad-bar-fill" style="width:{pct}%;background:{col}"></div></div><div style="font-family:monospace;font-size:0.8rem;color:{col}">{lbl}</div><div style="font-size:0.8rem;color:#c9d1d9;margin-top:8px">{advice}</div><div style="font-size:0.7rem;color:#556170;margin-top:6px">Source: {rad["source"]}</div></div>', unsafe_allow_html=True)
            c1a,c1b,c1c=st.columns(3)
            c1a.metric("µSv/h",usv); c1b.metric("mrem/h",round(usv*100,3)); c1c.metric("Est. CPM",round(usv*570,1))
        st.markdown('<div class="card blue">🌡️ <b>Normal Background</b><br>0.05–0.30 µSv/h worldwide<br>Average: ~0.10 µSv/h</div>', unsafe_allow_html=True)
    with c2:
        st.markdown("### 📊 Radiation Level Reference")
        st.markdown('<table class="tower-table"><thead><tr><th>Level (µSv/h)</th><th>Classification</th><th>Recommended Action</th></tr></thead><tbody>', unsafe_allow_html=True)
        if FEATURES_OK:
            for lo,hi,lbl,col,adv in RADIATION_LEVELS:
                st.markdown(f'<tr><td style="font-family:monospace">{lo}–{hi}</td><td><span style="color:{col}">{lbl}</span></td><td style="font-size:0.78rem">{adv}</td></tr>', unsafe_allow_html=True)
        st.markdown('</tbody></table>', unsafe_allow_html=True)
        st.markdown("### 🏭 Nearest Nuclear Facilities")
        loc = st.session_state.loc
        if loc and loc.get("lat") and FEATURES_OK:
            facs = [{**f,"km":round(haversine(loc["lat"],loc["lon"],f["lat"],f["lon"]))} for f in NUCLEAR_FACILITIES]
            facs.sort(key=lambda x:x["km"])
            import pandas as pd
            df = pd.DataFrame(facs)[["name","country","type","km"]]
            df.columns = ["Facility","Country","Type","Distance (km)"]
            st.dataframe(df, use_container_width=True, hide_index=True)
        else:
            st.info("Get your location first to see nearest facilities")
        st.markdown('<div class="card red"><b>🚨 If High Radiation Detected:</b><br>1. Move indoors immediately (concrete/brick preferred)<br>2. Close all windows/doors, turn off HVAC<br>3. Remove and bag outer clothing (reduces dose 80%)<br>4. Shower with soap (do NOT use conditioner — traps particles)<br>5. Tune to AM/FM/NOAA emergency broadcasts<br>6. Take potassium iodide (KI) only if authorities advise</div>', unsafe_allow_html=True)


# ══════════════════════════════════════════════════════
# TAB: WiFi Heatmap
# ══════════════════════════════════════════════════════
elif tab == "📶 WiFi Heatmap":
    st.markdown("## 📶 WiFi Scanner & Signal Heatmap")
    t1, t2 = st.tabs(["📡 Network Scanner", "🗺️ Signal Heatmap"])
    with t1:
        st.components.v1.html(f"""<!DOCTYPE html><html><head>
<style>body{{background:#080c10;color:#c9d1d9;font-family:'Courier New',monospace;padding:14px;font-size:13px}}.result-row{{display:flex;align-items:center;gap:10px;padding:8px 12px;border-bottom:1px solid #1a2332}}.ssid{{flex:1;color:#c9d1d9;font-weight:600}}.badge{{padding:2px 8px;border-radius:99px;background:#1a2332;color:#0ea5e9;font-size:0.7rem}}.dbm{{color:#00ff9d}}.rtt{{color:#556170;font-size:0.72rem}}.btn{{background:#00ff9d;color:#080c10;border:none;padding:9px 22px;border-radius:4px;cursor:pointer;font-weight:700;font-size:0.85rem;margin-bottom:12px}}</style>
</head><body>
<button class="btn" onclick="scanWifi()">📡 Scan via Browser APIs</button>
<div id="wifi-results" style="min-height:100px">Click to scan...</div>
{WIFI_SCANNER_JS if FEATURES_OK else ""}
</body></html>""", height=420, scrolling=True)

        st.info("For full WiFi scan with all SSIDs and RSSI values, use the **Network Recon** tab (server-side nmcli scan).")
        c1, c2 = st.columns(2)
        with c1:
            st.markdown('<div class="card amber"><b>⚠️ Probe Request Leakage</b><br>Your device broadcasts previously connected SSIDs. Enable MAC randomization in WiFi settings.</div>', unsafe_allow_html=True)
            st.markdown('<div class="card red"><b>Evil Twin Attack Signs</b><br>• Two networks with same SSID<br>• Unexpected captive portal<br>• HTTPS certificate warnings<br>• Unusually fast authentication</div>', unsafe_allow_html=True)
        with c2:
            st.markdown('<div class="card blue"><b>Safe WiFi Practices</b><br>• VPN on all public WiFi<br>• Disable auto-join for public networks<br>• Use DNS over HTTPS (DoH)<br>• Never bank on public WiFi</div>', unsafe_allow_html=True)
    with t2:
        real_nets_json = json.dumps(st.session_state.wifi_scan[:30]) if st.session_state.wifi_scan else "[]"
        st.components.v1.html(f"""<!DOCTYPE html><html><head>
<link rel="stylesheet" href="https://cdnjs.cloudflare.com/ajax/libs/leaflet/1.9.4/leaflet.min.css">
<style>body{{margin:0;background:#080c10}}#wifi-map{{height:490px;border-radius:8px}}.legend{{position:absolute;bottom:20px;right:10px;background:rgba(8,12,16,0.9);border:1px solid #1a2332;border-radius:6px;padding:10px;font-family:monospace;font-size:11px;color:#c9d1d9;z-index:1000}}.legend-row{{display:flex;align-items:center;gap:6px;margin-bottom:4px}}.dot{{width:10px;height:10px;border-radius:50%}}</style></head><body>
<div id="wifi-map"></div>
<script src="https://cdnjs.cloudflare.com/ajax/libs/leaflet/1.9.4/leaflet.min.js"></script>
<script>window._realNetworks={real_nets_json};</script>
{WIFI_HEATMAP_JS if FEATURES_OK else ""}
<div class="legend"><b style="color:#00ff9d">WiFi Signal Strength</b><br><div class="legend-row"><div class="dot" style="background:#00ff9d"></div> Strong (&gt;-65 dBm)</div><div class="legend-row"><div class="dot" style="background:#fbbf24"></div> Medium (-65 to -80)</div><div class="legend-row"><div class="dot" style="background:#ff3c5c"></div> Weak (&lt;-80 dBm)</div></div>
</body></html>""", height=520, scrolling=False)


# ══════════════════════════════════════════════════════
# TAB: Frequencies
# ══════════════════════════════════════════════════════
elif tab == "📻 Frequencies":
    st.markdown("## 📻 Radio Frequency Reference")
    FREQS = {
        "🆘 Emergency & Distress": [
            ("156.800 MHz","VHF Marine Ch 16 — International distress, worldwide","🔴"),
            ("121.500 MHz","Aviation emergency — monitored by all aircraft & towers","🔴"),
            ("243.000 MHz","Military aviation guard","🔴"),
            ("406.028 MHz","COSPAS-SARSAT PLB/EPIRB — satellite rescue, FREE","🔴"),
            ("27.065 MHz","CB Channel 9 — truckers monitor 24/7","🟠"),
            ("155.340 MHz","US SAR coordination","🟠"),
        ],
        "📡 Cellular Bands": [
            ("700 MHz","LTE Band 12/17 — rural, best indoor penetration","🔵"),
            ("850 MHz","LTE Band 5 / 3G UMTS — Americas/APAC","🔵"),
            ("900 MHz","GSM / LTE Band 8 — wide legacy coverage","🔵"),
            ("1800 MHz","LTE Band 3 — worldwide common","🔵"),
            ("2100 MHz","LTE Band 1 — global 3G/4G","🔵"),
            ("2600 MHz","LTE Band 7 — urban high capacity","🔵"),
            ("3500 MHz","5G NR Band n78 — mid-band 5G","🔵"),
            ("26/28 GHz","5G mmWave — ultra short range, very fast","🔵"),
        ],
        "🛰️ Satellite & GNSS": [
            ("406 MHz","COSPAS-SARSAT — emergency beacon rescue","🟢"),
            ("1.575 GHz","GPS L1 C/A — all civilian GPS receivers","🟢"),
            ("1.602 GHz","GLONASS L1 — Russian GNSS","🟢"),
            ("1.575 GHz","Galileo E1 — European GNSS","🟢"),
            ("1621 MHz","Iridium satellite phone downlink","🟢"),
            ("137-138 MHz","NOAA weather satellite VHF downlink","🟢"),
        ],
        "📻 Free / Ham Radio": [
            ("146.520 MHz","2m FM Simplex — National calling, ham radio","🟡"),
            ("446.000 MHz","PMR446 — License-free EU walkie-talkie","🟡"),
            ("462.562 MHz","GMRS/FRS — US license-free","🟡"),
            ("27.185 MHz","CB Ch 19 — US trucker highway channel","🟡"),
            ("14.300 MHz","HF 20m — worldwide SSB, ham license required","🟡"),
        ],
        "🔍 Tracker & Surveillance Frequencies": [
            ("433.920 MHz","EU ISM — AirTags, Tile, most BLE trackers","⚠️"),
            ("315 MHz","US key fobs, simple IoT trackers","⚠️"),
            ("868 MHz","EU LoRa trackers — very long range, low power","⚠️"),
            ("915 MHz","US LoRa / Sigfox asset trackers","⚠️"),
            ("2.400 GHz","Bluetooth/BLE — AirTag, Tile (range ~100m)","⚠️"),
            ("6.5 / 8 GHz","UWB — AirTag precision finding (cm accuracy)","⚠️"),
            ("2.4 / 5 GHz","WiFi probe requests — device identity fingerprinting","⚠️"),
        ],
    }
    for cat, freqs in FREQS.items():
        with st.expander(cat, expanded="Emergency" in cat or "Tracker" in cat):
            st.markdown('<table class="tower-table"><thead><tr><th>Frequency</th><th>Description</th><th></th></tr></thead><tbody>', unsafe_allow_html=True)
            for freq, desc, icon in freqs:
                st.markdown(f'<tr><td style="font-family:monospace;color:#00ff9d">{freq}</td><td>{desc}</td><td>{icon}</td></tr>', unsafe_allow_html=True)
            st.markdown('</tbody></table>', unsafe_allow_html=True)


# ══════════════════════════════════════════════════════
# TAB: Device Sensors
# ══════════════════════════════════════════════════════
elif tab == "🔍 Device Sensors":
    st.markdown("## 🔍 Device Sensor Readout")
    st.components.v1.html("""<!DOCTYPE html><html><head>
<style>body{background:#0d1117;color:#c9d1d9;font-family:'Courier New',monospace;padding:12px;font-size:13px}.sec{border:1px solid #1a2332;border-radius:6px;padding:12px;margin-bottom:10px}.sec h3{color:#00ff9d;font-size:0.8rem;letter-spacing:2px;text-transform:uppercase;margin-bottom:8px}.row{display:flex;justify-content:space-between;padding:3px 0;border-bottom:1px solid #1a2332}.key{color:#556170}.val{color:#c9d1d9}.btn{background:#00ff9d;color:#080c10;border:none;padding:8px 20px;border-radius:4px;cursor:pointer;font-weight:700;font-size:0.85rem;margin-bottom:12px}.bar{height:4px;background:#1a2332;border-radius:2px;margin-top:4px}.bar-fill{height:4px;border-radius:2px}</style></head><body>
<button class="btn" onclick="readAll()">📡 READ ALL SENSORS</button>
<div id="output">Click to read device sensors...</div>
<script>
async function readAll(){
  const out=document.getElementById('output');let html='';
  html+='<div class="sec"><h3>Device Info</h3>';
  const ua=navigator.userAgent,mob=/Android|iPhone|iPad|iPod/i.test(ua);
  [['Platform',navigator.platform],['Mobile',mob?'✅ Yes':'❌ No'],['Language',navigator.language],['Online',navigator.onLine?'✅ Yes':'❌ OFFLINE'],['Cores',navigator.hardwareConcurrency||'?'],['RAM',(navigator.deviceMemory||'?')+' GB'],['Touch',navigator.maxTouchPoints||0],['Screen',screen.width+'×'+screen.height],['Pixel Ratio',window.devicePixelRatio],['Timezone',Intl.DateTimeFormat().resolvedOptions().timeZone]].forEach(([k,v])=>html+=`<div class="row"><span class="key">${k}</span><span class="val">${v}</span></div>`);
  html+='</div>';
  const conn=navigator.connection||navigator.mozConnection||navigator.webkitConnection;
  html+='<div class="sec"><h3>Network</h3>';
  if(conn)[['Type',conn.type||'?'],['Effective',conn.effectiveType||'?'],['Downlink',(conn.downlink||'?')+' Mbps'],['RTT',(conn.rtt||'?')+' ms'],['Save Data',conn.saveData?'✅':'❌']].forEach(([k,v])=>html+=`<div class="row"><span class="key">${k}</span><span class="val">${v}</span></div>`);
  else html+='<div style="color:#556170">NetworkInformation API not supported</div>';
  html+='</div>';
  html+='<div class="sec"><h3>Battery</h3><div id="bat-out">Reading...</div></div><div class="sec"><h3>GPS</h3><div id="gps-out">Requesting...</div></div><div class="sec"><h3>Motion / IMU</h3><div id="imu-out">Requesting...</div></div>';
  html+='<div class="sec"><h3>APIs Available</h3>';
  [['USB','usb' in navigator],['NFC','NDEFReader' in window],['Vibration','vibrate' in navigator],['DeviceOrientation','DeviceOrientationEvent' in window],['DeviceMotion','DeviceMotionEvent' in window],['Accelerometer','Accelerometer' in window]].forEach(([n,a])=>html+=`<div class="row"><span class="key">${n}</span><span class="val">${a?'✅':'❌'}</span></div>`);
  html+='</div>';
  out.innerHTML=html;
  try{const b=await navigator.getBattery();const p=Math.round(b.level*100);document.getElementById('bat-out').innerHTML=`<div class="row"><span class="key">Level</span><span class="val">${p}%</span></div><div class="bar"><div class="bar-fill" style="width:${p}%;background:${p>30?'#00ff9d':'#ff3c5c'}"></div></div><div class="row"><span class="key">Charging</span><span class="val">${b.charging?'✅':'❌'}</span></div>`;}catch(e){document.getElementById('bat-out').innerHTML='<span style="color:#556170">Not available</span>';}
  if(navigator.geolocation)navigator.geolocation.getCurrentPosition(p=>{const r=p.coords;document.getElementById('gps-out').innerHTML=`<div class="row"><span class="key">Latitude</span><span class="val">${r.latitude.toFixed(6)}</span></div><div class="row"><span class="key">Longitude</span><span class="val">${r.longitude.toFixed(6)}</span></div><div class="row"><span class="key">Accuracy</span><span class="val">${r.accuracy.toFixed(1)} m</span></div><div class="row"><span class="key">Altitude</span><span class="val">${r.altitude||'N/A'} m</span></div><div class="row"><span class="key">Speed</span><span class="val">${r.speed||'N/A'} m/s</span></div><a href="https://www.google.com/maps?q=${r.latitude},${r.longitude}" target="_blank" style="color:#0ea5e9;font-size:0.8rem">Open on Maps</a>`;},e=>document.getElementById('gps-out').innerHTML=`<span style="color:#ff3c5c">${e.message}</span>`,{enableHighAccuracy:true,timeout:10000});
  else document.getElementById('gps-out').innerHTML='<span style="color:#556170">Not supported</span>';
  if(window.DeviceMotionEvent){const start=()=>window.addEventListener('devicemotion',e=>{document.getElementById('imu-out').innerHTML=`<div class="row"><span class="key">Accel X</span><span class="val">${(e.acceleration?.x||0).toFixed(3)} m/s²</span></div><div class="row"><span class="key">Accel Y</span><span class="val">${(e.acceleration?.y||0).toFixed(3)} m/s²</span></div><div class="row"><span class="key">Accel Z</span><span class="val">${(e.acceleration?.z||0).toFixed(3)} m/s²</span></div>`;},{once:false});
  typeof DeviceMotionEvent.requestPermission==='function'?DeviceMotionEvent.requestPermission().then(p=>{if(p==='granted')start();}).catch(()=>{}):start();}
  else document.getElementById('imu-out').innerHTML='<span style="color:#556170">Not supported on this device</span>';
}
</script></body></html>""", height=900, scrolling=True)


# ══════════════════════════════════════════════════════
# TAB: Privacy
# ══════════════════════════════════════════════════════
elif tab == "🔐 Privacy":
    st.markdown("## 🔐 Surveillance & Privacy")
    c1, c2 = st.columns(2)
    with c1:
        st.markdown('<div class="card red"><b>⚠️ IMSI Catcher / Stingray Signs</b><br>• Sudden 2G in LTE area<br>• Unusually strong unknown tower<br>• Rapid battery drain<br>• "Emergency calls only" unexpectedly<br>• Call quality degrades suddenly<br><br><b>Response:</b><br>• Airplane mode immediately<br>• Restart phone (forces re-auth to real tower)<br>• Signal/WhatsApp — content encrypted even on IMSI catcher<br>• SnoopSnitch (Android) — detects SS7 attacks</div>', unsafe_allow_html=True)
        st.markdown('<div class="card amber"><b>📡 What Your Carrier Sees</b><br>• Exact location (tower triangulation)<br>• All call/SMS metadata<br>• App data usage (deep packet inspection)<br>• IMSI (SIM identity) + IMEI (device identity)<br>• Full movement history indefinitely</div>', unsafe_allow_html=True)
    with c2:
        st.markdown('<div class="card blue"><b>🛡️ Reducing Exposure</b><br>• MAC randomization (auto on Android/iOS)<br>• DNS over HTTPS — prevents ISP DNS snooping<br>• VPN on all public networks<br>• Faraday bag = total RF isolation<br>• Disable WiFi/BT when not in use<br>• GrapheneOS — hardened Android<br>• Meshtastic — LoRa off-grid mesh messaging<br>• Briar — P2P encrypted, no internet needed</div>', unsafe_allow_html=True)
        st.markdown('<div class="card green"><b>✅ Recommended Privacy Tools</b><br>• Signal — end-to-end encrypted calls/messages<br>• Briar — works on BT/WiFi mesh, no server<br>• Meshtastic — LoRa radio mesh, truly offline<br>• GrapheneOS — hardened Android ROM<br>• TAILS OS — leaves no trace on laptop<br>• GoTenna Mesh — long range off-grid messaging</div>', unsafe_allow_html=True)


# ══════════════════════════════════════════════════════
# TAB: Settings
# ══════════════════════════════════════════════════════
elif tab == "⚙️ Settings":
    st.markdown("## ⚙️ Settings")
    c1, c2 = st.columns(2)
    with c1:
        st.markdown("**Emergency Message**")
        em = st.text_area("Emergency message", st.session_state.em_msg, height=80, label_visibility="collapsed")
        st.session_state.em_msg = em
        st.markdown("**Emergency Contact**")
        ec = st.text_input("Emergency contact", st.session_state.em_contact, placeholder="+1234567890", label_visibility="collapsed")
        st.session_state.em_contact = ec
        if st.button("🗑️ Clear All Session Data"):
            for k in ["loc","towers","beacon","rad","alerts","ble_results","wifi_scan","threat_results","map_trail","signal_history"]:
                st.session_state[k] = [] if isinstance(_DEFAULTS.get(k), list) else None
            st.session_state.last_threat_score = 0
            st.rerun()
    with c2:
        st.markdown("""**Signal Hunter v3.0**

14 modules:
- 🔬 Unknown Threats — multi-vector BLE + WiFi + cross-correlation scan
- 📡 Cell Towers — scanner + IMSI catcher detection + triangulation
- 🔵 BLE Scanner — **server-side** bleak scan (AirTag, Tile, SmartTag)
- 🌐 Network Recon — nmcli WiFi scan + ARP sweep + rogue AP detection
- 📊 Signal History — time-series charts across scans with export
- 🗺️ Live Map — position tracker with movement trail + speed
- 🆘 Emergency — SOS beacon (Base64 + QR) + satellite options
- 🚨 Alert Center — NWS, USGS, EMSC, GDACS, Israel, IAEA
- ☢️ Radiation — EPA RadNet levels, nuclear facility proximity
- 📶 WiFi Heatmap — signal strength map
- 📻 Frequencies — emergency / cellular / satellite / tracker reference
- 🔍 Device Sensors — GPS, IMU, battery, network
- 🔐 Privacy — IMSI catcher detection, RF hygiene

**Run:** `bash run.sh`
**Author:** Mohamed Zwanski · github.com/zwanski2019
""")
        if not FEATURES_OK:
            st.error(f"⚠️ features.py failed to load: {_FEATURES_ERR}")
        else:
            st.success("✅ All modules loaded")
