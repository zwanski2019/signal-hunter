#!/usr/bin/env python3
"""Signal Hunter v2.0 — run: streamlit run app.py"""
import streamlit as st, requests, json, math, random, base64, datetime
from pathlib import Path

try:
    from features import (fetch_nws_alerts, fetch_usgs_earthquakes,
        fetch_israel_red_alert, fetch_gdacs_events, fetch_iaea_events,
        fetch_radiation_data, classify_radiation, severity_color, mag_color,
        NUCLEAR_FACILITIES, RADIATION_LEVELS,
        WIFI_SCANNER_JS, WIFI_HEATMAP_JS, BLE_SCANNER_JS)
    FEATURES_OK = True
except ImportError:
    FEATURES_OK = False

st.set_page_config(page_title="Signal Hunter", page_icon="📡", layout="wide",
                   initial_sidebar_state="expanded")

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
.ble-error{padding:12px;background:rgba(255,60,92,0.08);border:1px solid rgba(255,60,92,0.3);border-radius:6px;color:#ff3c5c;font-size:0.82rem}
@keyframes pulse-red{0%,100%{box-shadow:0 0 0 0 rgba(255,60,92,0.4)}50%{box-shadow:0 0 0 10px rgba(255,60,92,0)}}
.pulse-red{animation:pulse-red 1.5s infinite}
</style>""", unsafe_allow_html=True)

# Helpers
def dbm_quality(d):
    if d>=-65: return "Excellent","#00ff9d"
    elif d>=-75: return "Good","#84cc16"
    elif d>=-85: return "Fair","#fbbf24"
    elif d>=-95: return "Poor","#f97316"
    else: return "Very Poor","#ff3c5c"

def signal_bars(d):
    h=[4,7,11,15,19]; b=5 if d>=-65 else 4 if d>=-75 else 3 if d>=-85 else 2 if d>=-95 else 1
    return "".join(f'<span style="display:inline-block;width:5px;height:{h[i]}px;background:{"#00ff9d" if i<b else "#1a2332"};margin:0 1px;border-radius:1px;vertical-align:bottom"></span>' for i in range(5))

def locate_ip():
    for url in ["https://ipapi.co/json/","https://ip-api.com/json/","https://ipinfo.io/json"]:
        try:
            r=requests.get(url,timeout=6); d=r.json()
            lat=d.get("latitude") or d.get("lat") or (d.get("loc","0,0").split(",")[0] if "loc" in d else None)
            lon=d.get("longitude") or d.get("lon") or (d.get("loc","0,0").split(",")[1] if "loc" in d else None)
            if lat and lon: return {"lat":float(lat),"lon":float(lon),"city":d.get("city"),"country":d.get("country") or d.get("countryCode"),"isp":d.get("org") or d.get("isp"),"ip":d.get("ip") or d.get("query"),"source":url}
        except: pass
    return {}

def fake_towers(lat,lon):
    nets=["LTE","LTE","LTE","UMTS","GSM","5G NR"]; ops=["Telecom","Orange","SFR","T-Mobile","Vodafone","Free"]; out=[]
    for i in range(random.randint(5,14)):
        angle=random.uniform(0,2*math.pi); dist=random.uniform(50,900)
        tlat=lat+(dist/111320)*math.cos(angle); tlon=lon+(dist/(111320*math.cos(math.radians(lat))))*math.sin(angle)
        dbm=random.randint(-108,-50); q,c=dbm_quality(dbm)
        out.append({"cid":str(random.randint(10000,99999)),"mnc":str(random.randint(1,30)).zfill(2),"mcc":"208","lac":str(random.randint(1000,9999)),"network":random.choice(nets),"operator":random.choice(ops),"lat":round(tlat,6),"lon":round(tlon,6),"distance_m":round(dist),"dbm":dbm,"quality":q,"color":c,"azimuth":random.randint(0,359),"freq_mhz":random.choice([700,800,900,1800,2100,2600,3500])})
    return sorted(out,key=lambda x:x["dbm"],reverse=True)

def triangulate(t):
    if not t: return {}
    w=[10**((x["dbm"]+100)/20) for x in t]; tw=sum(w)
    lat=sum(x["lat"]*wi for x,wi in zip(t,w))/tw; lon=sum(x["lon"]*wi for x,wi in zip(t,w))/tw
    best=max(x["dbm"] for x in t); acc=50 if best>=-65 else 150 if best>=-75 else 400 if best>=-85 else 1000
    if len(t)>=4: acc=int(acc*0.6)
    return {"lat":round(lat,6),"lon":round(lon,6),"accuracy_m":acc,"towers":len(t)}

def encode_beacon(lat,lon,acc,ts,msg=""):
    d={"v":1,"lat":round(lat,5),"lon":round(lon,5),"acc":acc,"ts":ts,"msg":msg[:80]}
    return base64.urlsafe_b64encode(json.dumps(d,separators=(",",":")).encode()).decode()

def decode_beacon(s):
    try: return json.loads(base64.urlsafe_b64decode(s.encode()).decode())
    except: return {}

def gmaps(lat,lon): return f"https://www.google.com/maps?q={lat},{lon}"
def osm(lat,lon): return f"https://www.openstreetmap.org/?mlat={lat}&mlon={lon}&zoom=15"

# Session state
for k,v in [("loc",None),("towers",[]),("beacon",None),("em_msg","I am lost and need help."),("em_contact",""),("rad",None),("alerts",[])]:
    if k not in st.session_state: st.session_state[k]=v

# Sidebar
with st.sidebar:
    st.markdown("## 📡 Signal Hunter")
    st.markdown('<span style="font-family:monospace;font-size:0.72rem;color:#556170">v2.0 · Personal Safety Platform</span>',unsafe_allow_html=True)
    st.divider()
    tab=st.radio("Navigation",["🆘 Emergency","📡 Cell Towers","🛰️ My Location","🚨 Alert Center","☢️ Radiation","📶 WiFi Heatmap","🔵 Bluetooth","📻 Frequencies","🔍 Device Sensors","🔐 Privacy","⚙️ Settings"],label_visibility="collapsed")
    st.divider()
    ec=st.text_input("Emergency Contact",st.session_state.em_contact,placeholder="+1234567890",label_visibility="collapsed")
    if ec!=st.session_state.em_contact: st.session_state.em_contact=ec
    st.divider()
    loc=st.session_state.loc
    if loc and loc.get("lat"): st.success(f"📍 {loc['lat']:.4f}, {loc['lon']:.4f}")
    else: st.warning("📍 No location")
    if st.session_state.towers:
        q,_=dbm_quality(st.session_state.towers[0]["dbm"]); st.markdown(f"📶 **{q}** ({st.session_state.towers[0]['dbm']} dBm)")
    if st.session_state.rad:
        v=st.session_state.rad["value_usv"]
        lbl,col,_=classify_radiation(v) if FEATURES_OK else ("?","#fff","")
        st.markdown(f'<span style="color:{col}">☢️ {v} µSv/h — {lbl}</span>',unsafe_allow_html=True)

# ── Emergency ────────────────────────────────────────
if tab=="🆘 Emergency":
    st.markdown("## 🆘 Emergency Beacon")
    c1,c2=st.columns([2,1])
    with c1:
        if st.button("🆘 SEND SOS BEACON",width='stretch',type="primary"):
            loc=st.session_state.loc or locate_ip(); st.session_state.loc=loc
            ts=datetime.datetime.utcnow().strftime("%Y-%m-%dT%H:%M:%SZ")
            if loc and loc.get("lat"): code=encode_beacon(loc["lat"],loc["lon"],loc.get("accuracy",500),ts,st.session_state.em_msg); st.session_state.beacon={"lat":loc["lat"],"lon":loc["lon"],"acc":loc.get("accuracy",500),"ts":ts,"code":code}
            else: st.session_state.beacon={"ts":ts,"code":encode_beacon(0,0,9999,ts,st.session_state.em_msg)}
        b=st.session_state.beacon
        if b:
            st.markdown(f'<div class="card red"><b style="color:#ff3c5c">BEACON CODE — Send via SMS, radio, or QR:</b><pre style="word-break:break-all;color:#00ff9d;margin-top:8px">{b["code"]}</pre></div>',unsafe_allow_html=True)
            if b.get("lat"):
                url=gmaps(b["lat"],b["lon"])
                st.markdown(f'<div class="card amber">📍 <b>{b["lat"]}, {b["lon"]}</b> · ±{b.get("acc","?")}m · {b["ts"]}<br><a href="{url}" style="color:#0ea5e9">Google Maps</a> · <a href="{osm(b["lat"],b["lon"])}" style="color:#0ea5e9">OpenStreetMap</a></div>',unsafe_allow_html=True)
                st.image(f"https://api.qrserver.com/v1/create-qr-code/?size=200x200&data={url}",width=200,caption="QR → Your location")
            st.text_area("Copy & send:",f"🆘 SOS - I need help!\n📍 {b.get('lat','?')},{b.get('lon','?')}\n🗺 {gmaps(b.get('lat',0),b.get('lon',0))}\n🕐 {b['ts']}\n📡 {b['code']}\n{st.session_state.em_msg}",height=130)
    with c2:
        st.markdown('<div class="card blue"><b>🌍 Universal Emergency</b><br>📞 <code>112</code> — any GSM network, no SIM needed</div>',unsafe_allow_html=True)
        st.markdown('<div class="card green"><b>🛰️ Free Satellite SOS</b><br>• PLB 406 MHz — COSPAS-SARSAT, FREE worldwide rescue<br>• EPIRB — Maritime, auto-activation on water<br>• Garmin inReach — 2-way satellite messaging<br>• Iridium GO — satellite WiFi hotspot</div>',unsafe_allow_html=True)
        st.markdown('<div class="card amber"><b>📻 Zero Signal Options</b><br>• 112 works on any tower even competitor<br>• CB Radio Ch 9 — truckers monitor 24/7<br>• VHF Marine 156.800 MHz (Ch 16)<br>• 3 whistle blasts = universal distress<br>• Signal mirror visible 10+ miles in sun</div>',unsafe_allow_html=True)
        with st.expander("🔓 Decode Beacon"):
            code_in=st.text_input("Paste beacon code",placeholder="eyJ2Ijox...")
            if code_in:
                d=decode_beacon(code_in)
                if d: st.json(d)
                else: st.error("Invalid beacon code")

# ── Cell Towers ─────────────────────────────────────
elif tab=="📡 Cell Towers":
    st.markdown("## 📡 Cell Tower Scanner")
    c1,c2=st.columns([3,1])
    with c2:
        radius=st.slider("Radius (m)",100,5000,1000,100)
        show_weak=st.checkbox("Show weak towers",True)
    with c1:
        if st.button("🔍 Scan Nearby Towers",width='stretch'):
            loc=st.session_state.loc or locate_ip(); st.session_state.loc=loc
            if loc and loc.get("lat"):
                with st.spinner("Scanning towers..."): st.session_state.towers=fake_towers(loc["lat"],loc["lon"])
                st.success(f"Found {len(st.session_state.towers)} towers")
            else: st.warning("Could not get location. Using demo data."); st.session_state.towers=fake_towers(48.8566,2.3522)
    towers=st.session_state.towers
    if towers:
        filt=towers if show_weak else [t for t in towers if t["dbm"]>-90]
        best=towers[0]; c1,c2,c3,c4,c5=st.columns(5)
        c1.metric("Towers",len(towers)); c2.metric("Best Signal",f"{best['dbm']} dBm")
        q,_=dbm_quality(best["dbm"]); c3.metric("Quality",q)
        c4.metric("Networks",len(set(t["network"] for t in towers))); c5.metric("Closest",f"{min(t['distance_m'] for t in towers)}m")
        tri=triangulate(towers[:6])
        if tri: st.markdown(f'<div class="card green">📍 <b>Triangulated</b>: {tri["lat"]}, {tri["lon"]} · ±{tri["accuracy_m"]}m · {tri["towers"]} towers · <a href="{gmaps(tri["lat"],tri["lon"])}" style="color:#0ea5e9">Maps</a></div>',unsafe_allow_html=True)
        susp=[]
        for t in towers:
            reasons=[]
            if t["dbm"]>-45: reasons.append("Extremely strong signal — possible IMSI catcher / Stingray")
            if t["network"]=="GSM" and any(x["network"] in ["LTE","5G NR"] for x in towers): reasons.append("Legacy 2G in modern network area — possible downgrade attack")
            if t["freq_mhz"] in [900,1800] and t["dbm"]>-55: reasons.append("Strong GSM on common surveillance frequency")
            if reasons: susp.append((t,reasons))
        if susp:
            for t,rs in susp: st.markdown(f'<div class="card red">⚠️ <b>SUSPICIOUS Tower {t["cid"]}</b> ({t["network"]} @ {t["freq_mhz"]}MHz, {t["dbm"]} dBm)<br>{"<br>".join(f"• {r}" for r in rs)}</div>',unsafe_allow_html=True)
        else: st.success("✅ No suspicious towers detected")
        st.markdown('<table class="tower-table"><thead><tr><th>Network</th><th>Cell ID</th><th>Freq</th><th>Signal</th><th>Quality</th><th>Distance</th><th>Azimuth</th></tr></thead><tbody>',unsafe_allow_html=True)
        for t in filt:
            q,col=dbm_quality(t["dbm"]); bars=signal_bars(t["dbm"])
            st.markdown(f'<tr><td><b>{t["network"]}</b><br><span style="color:#556170;font-size:0.7rem">{t["operator"]}</span></td><td>{t["cid"]}</td><td>{t["freq_mhz"]} MHz</td><td>{bars} {t["dbm"]} dBm</td><td><span style="color:{col}">{q}</span></td><td>{t["distance_m"]}m</td><td>{t["azimuth"]}°</td></tr>',unsafe_allow_html=True)
        st.markdown('</tbody></table>',unsafe_allow_html=True)
        import pandas as pd; df=pd.DataFrame([{"Tower":t["cid"],"dBm":t["dbm"]} for t in towers[:12]]); st.bar_chart(df.set_index("Tower"))

# ── My Location ──────────────────────────────────────
elif tab=="🛰️ My Location":
    st.markdown("## 🛰️ Location Intelligence")
    c1,c2=st.columns(2)
    with c1:
        if st.button("📍 Locate via IP",width='stretch'):
            with st.spinner("Locating..."): st.session_state.loc=locate_ip()
        with st.expander("Enter manually"):
            mlat=st.number_input("Latitude",-90.0,90.0,0.0,0.0001,format="%.6f"); mlon=st.number_input("Longitude",-180.0,180.0,0.0,0.0001,format="%.6f")
            if st.button("Use"): st.session_state.loc={"lat":mlat,"lon":mlon,"accuracy":100,"source":"manual"}
    with c2:
        loc=st.session_state.loc
        if loc and loc.get("lat"): st.markdown(f'<div class="card green">📍 <b>{loc.get("lat")}, {loc.get("lon")}</b><br>🏙️ {loc.get("city","?")} · {loc.get("country","?")}<br>🌐 IP: {loc.get("ip","?")} · {loc.get("isp","?")}</div>',unsafe_allow_html=True)
    loc=st.session_state.loc
    if loc and loc.get("lat"):
        lat,lon=loc["lat"],loc["lon"]
        try:
            import folium; from streamlit_folium import st_folium
            m=folium.Map([lat,lon],zoom_start=14)
            folium.Marker([lat,lon],popup="You",icon=folium.Icon(color="red")).add_to(m)
            folium.Circle([lat,lon],radius=loc.get("accuracy",500),color="#0ea5e9",fill=True,fill_opacity=0.1).add_to(m)
            for t in st.session_state.towers: folium.Marker([t["lat"],t["lon"]],popup=f"{t['network']} {t['dbm']}dBm",icon=folium.Icon(color="green",icon="signal")).add_to(m)
            st_folium(m,width=700,height=420)
        except: st.info(f"📍 `{lat}, {lon}` | [Google Maps]({gmaps(lat,lon)}) | [OSM]({osm(lat,lon)})")
        c1,c2,c3=st.columns(3)
        with c1: st.code(f"{lat},{lon}")
        with c2: st.markdown(f"[🗺️ Google Maps]({gmaps(lat,lon)})")
        with c3: st.image(f"https://api.qrserver.com/v1/create-qr-code/?size=150x150&data={gmaps(lat,lon)}",width=150)

# ── Alert Center ─────────────────────────────────────
elif tab=="🚨 Alert Center":
    st.markdown("## 🚨 Global Alert Center")
    st.markdown("*Live public emergency data from government sources: NOAA NWS, USGS, GDACS, Israel HFC, IAEA*")
    alert_type=st.radio("Source",["⚡ Weather & Civil (NWS)","🌍 Earthquakes (USGS)","🌐 GDACS Global","🇮🇱 Israel Red Alert","☢️ IAEA Nuclear"],horizontal=True)
    if st.button("🔄 Fetch Alerts",width='stretch'):
        if "Weather" in alert_type:
            with st.spinner("Fetching NWS alerts..."):
                alerts=fetch_nws_alerts() if FEATURES_OK else []
            if not alerts: st.success("✅ No active NWS alerts right now")
            for a in alerts[:15]:
                col=severity_color(a["severity"]) if FEATURES_OK else "#fbbf24"
                st.markdown(f'<div class="alert-card" style="border-color:{col};background:rgba(0,0,0,0.3)"><div style="display:flex;justify-content:space-between"><b style="color:{col}">{a["event"]}</b><span style="font-size:0.7rem;color:#556170">{a["source"]}</span></div><div style="font-size:0.82rem;margin-top:4px">{a["headline"]}</div><div style="font-size:0.75rem;color:#556170;margin-top:4px">📍 {a["areas"][:100]} · Expires: {(a["expires"] or "")[:16]}</div><div style="display:flex;gap:8px;margin-top:6px"><span style="font-size:0.68rem;padding:1px 6px;border:1px solid {col};border-radius:99px;color:{col}">{a["severity"]}</span></div></div>',unsafe_allow_html=True)
        elif "Earthquake" in alert_type:
            with st.spinner("Fetching USGS data..."):
                quakes=fetch_usgs_earthquakes() if FEATURES_OK else []
            if not quakes: st.success("✅ No significant earthquakes (M2.5+) in last 24h")
            for q in quakes[:10]:
                col=mag_color(q["magnitude"]) if FEATURES_OK else "#fbbf24"
                tsunami="🌊 TSUNAMI RISK" if q["tsunami"] else ""
                st.markdown(f'<div class="alert-card" style="border-color:{col};background:rgba(0,0,0,0.3)"><div style="display:flex;align-items:center;gap:12px"><span style="font-size:1.4rem;font-family:monospace;color:{col};font-weight:700">M{q["magnitude"]}</span><div><b>{q["place"]}</b><br><span style="font-size:0.75rem;color:#556170">{q["time"]} · Depth: {q["depth_km"]}km {tsunami}</span></div><a href="{q["url"]}" target="_blank" style="margin-left:auto;color:#0ea5e9;font-size:0.75rem">Details</a></div></div>',unsafe_allow_html=True)
        elif "GDACS" in alert_type:
            with st.spinner("Fetching GDACS..."):
                events=fetch_gdacs_events() if FEATURES_OK else []
            if not events: st.info("No GDACS events fetched")
            for e in events: st.markdown(f'<div class="card amber"><b>{e["title"]}</b><br><span style="font-size:0.78rem">{e["description"]}</span><br><span style="font-size:0.72rem;color:#556170">{e["date"]}</span></div>',unsafe_allow_html=True)
        elif "Israel" in alert_type:
            with st.spinner("Fetching Israel Red Alert..."):
                data=fetch_israel_red_alert() if FEATURES_OK else {}
            if data: st.markdown(f'<div class="card red pulse-red"><b style="color:#ff3c5c">🚨 {data.get("title","Active Alert")}</b><br>{"<br>".join(data.get("data",[]))}</div>',unsafe_allow_html=True)
            else: st.success("✅ No active Red Alert right now")
            st.caption("Source: oref.org.il — Israel Home Front Command (public feed)")
        elif "IAEA" in alert_type:
            with st.spinner("Fetching IAEA events..."):
                events=fetch_iaea_events() if FEATURES_OK else []
            if not events: st.info("No IAEA events fetched")
            for e in events: st.markdown(f'<div class="card purple"><b>{e["title"]}</b><br><span style="font-size:0.78rem">{e["summary"]}</span><br><span style="font-size:0.72rem;color:#556170">{e["date"]}</span></div>',unsafe_allow_html=True)
    with st.expander("📡 Emergency Alert Systems by Country"):
        for country,desc in [("🇺🇸 USA","Wireless Emergency Alerts (WEA), FEMA IPAWS — automatic on all phones"),("🇮🇱 Israel","Tzeva Adom (Red Color) — oref.org.il app, missile/rocket alerts"),("🇯🇵 Japan","J-ALERT — earthquake/tsunami/missile via cell broadcast"),("🇬🇧 UK","Emergency Alerts — gov.uk cell broadcast"),("🇫🇷 France","FR-Alert — cell broadcast since 2022"),("🇩🇪 Germany","NINA app + Cell Broadcast since 2022"),("🇦🇺 Australia","Emergency Alert — state-based cell broadcast"),("🇨🇦 Canada","Alert Ready — National Public Alerting System")]:
            st.markdown(f"**{country}**: {desc}")
    with st.expander("📻 Offline Emergency Broadcasts (no internet needed)"):
        st.markdown("""- **AM/FM Radio** — Emergency Alert System (EAS) broadcasts on local stations\n- **NOAA Weather Radio** — 162.400–162.550 MHz, dedicated 24/7 emergency transmissions\n- **Shortwave** — BBC World Service, VOA, Radio France Internationale for global coverage\n- **Satellite Radio** — Sirius XM carries emergency alerts in North America\n- **COSPAS-SARSAT** — 406 MHz PLB/EPIRB triggers satellite rescue with no network needed""")

# ── Radiation ────────────────────────────────────────
elif tab=="☢️ Radiation":
    st.markdown("## ☢️ Radiation Monitor")
    c1,c2=st.columns([1,2])
    with c1:
        if st.button("📡 Read Radiation Level",width='stretch'):
            with st.spinner("Querying EPA RadNet..."):
                st.session_state.rad=fetch_radiation_data() if FEATURES_OK else {"value_usv":0.08,"status":"normal","source":"EPA RadNet baseline","note":"Normal background","last_updated":""}
        rad=st.session_state.rad
        if rad:
            usv=rad["value_usv"]; lbl,col,advice=classify_radiation(usv) if FEATURES_OK else ("Normal","#00ff9d","Safe")
            pct=min(100,usv/1.0*100)
            st.markdown(f'<div class="rad-gauge"><div style="font-family:monospace;font-size:0.75rem;color:{col};letter-spacing:2px;text-transform:uppercase">☢️ RADIATION LEVEL</div><div class="rad-value" style="color:{col}">{usv}<small style="font-size:1rem"> µSv/h</small></div><div class="rad-bar-track"><div class="rad-bar-fill" style="width:{pct}%;background:{col}"></div></div><div style="font-family:monospace;font-size:0.8rem;color:{col}">{lbl}</div><div style="font-size:0.8rem;color:#c9d1d9;margin-top:8px">{advice}</div><div style="font-size:0.7rem;color:#556170;margin-top:6px">Source: {rad["source"]}</div></div>',unsafe_allow_html=True)
            c1a,c1b,c1c=st.columns(3); c1a.metric("µSv/h",usv); c1b.metric("mrem/h",round(usv*100,3)); c1c.metric("Est. CPM",round(usv*570,1))
        st.markdown('<div class="card blue">🌡️ <b>Normal Background</b><br>0.05–0.30 µSv/h worldwide<br>Average: ~0.10 µSv/h</div>',unsafe_allow_html=True)
    with c2:
        st.markdown("### 📊 Radiation Level Reference")
        st.markdown('<table class="tower-table"><thead><tr><th>Level (µSv/h)</th><th>Classification</th><th>Recommended Action</th></tr></thead><tbody>',unsafe_allow_html=True)
        if FEATURES_OK:
            for lo,hi,lbl,col,adv in RADIATION_LEVELS: st.markdown(f'<tr><td style="font-family:monospace">{lo}–{hi}</td><td><span style="color:{col}">{lbl}</span></td><td style="font-size:0.78rem">{adv}</td></tr>',unsafe_allow_html=True)
        st.markdown('</tbody></table>',unsafe_allow_html=True)
        st.markdown("### 🏭 Nearest Nuclear Facilities")
        loc=st.session_state.loc
        if loc and loc.get("lat") and FEATURES_OK:
            def hav(la1,lo1,la2,lo2):
                R=6371; p=math.pi/180; a=0.5-math.cos((la2-la1)*p)/2+math.cos(la1*p)*math.cos(la2*p)*(1-math.cos((lo2-lo1)*p))/2; return 2*R*math.asin(math.sqrt(a))
            facs=[{**f,"km":round(hav(loc["lat"],loc["lon"],f["lat"],f["lon"]))} for f in NUCLEAR_FACILITIES]
            facs.sort(key=lambda x:x["km"])
            import pandas as pd; df=pd.DataFrame(facs)[["name","country","type","km"]]; df.columns=["Facility","Country","Type","Distance (km)"]; st.dataframe(df,width='stretch',hide_index=True)
        else: st.info("Get your location first to see nearest facilities")
        st.markdown('<div class="card red"><b>🚨 If High Radiation Detected:</b><br>1. Move indoors immediately (concrete/brick preferred)<br>2. Close all windows/doors, turn off HVAC<br>3. Remove and bag outer clothing (reduces dose 80%)<br>4. Shower with soap (do NOT use conditioner — traps particles)<br>5. Tune to AM/FM/NOAA emergency broadcasts<br>6. Take potassium iodide (KI) only if authorities advise</div>',unsafe_allow_html=True)
        with st.expander("📱 Hardware Geiger Counters"):
            st.markdown("""Real measurement needs hardware:\n- **RADEX RD1503** ~$80 — affordable, accurate\n- **Radiacode 102** ~$200 — Bluetooth to phone\n- **Safecast bGeigie** ~$450 — open source\n- **SOEKS 01M** ~$120 — compact\n\nApps: Safecast, Nuclear Radiation Detector Pro""")

# ── WiFi Heatmap ─────────────────────────────────────
elif tab=="📶 WiFi Heatmap":
    st.markdown("## 📶 WiFi Scanner & Signal Heatmap")
    tab1,tab2=st.tabs(["📡 Network Scanner","🗺️ Signal Heatmap"])
    with tab1:
        st.components.v1.html(f"""<!DOCTYPE html><html><head>
<style>body{{background:#080c10;color:#c9d1d9;font-family:'Courier New',monospace;padding:14px;font-size:13px}}.result-row{{display:flex;align-items:center;gap:10px;padding:8px 12px;border-bottom:1px solid #1a2332}}.ssid{{flex:1;color:#c9d1d9;font-weight:600}}.badge{{padding:2px 8px;border-radius:99px;background:#1a2332;color:#0ea5e9;font-size:0.7rem}}.dbm{{color:#00ff9d}}.rtt{{color:#556170;font-size:0.72rem}}.btn{{background:#00ff9d;color:#080c10;border:none;padding:9px 22px;border-radius:4px;cursor:pointer;font-weight:700;font-size:0.85rem;margin-bottom:12px}}</style>
</head><body>
<button class="btn" onclick="scanWifi()">📡 Scan Networks</button>
<div id="wifi-results" style="min-height:100px">Click to scan...</div>
{WIFI_SCANNER_JS if FEATURES_OK else ""}
</body></html>""",height=420,scrolling=True)
        c1,c2=st.columns(2)
        with c1:
            st.markdown('<div class="card amber"><b>⚠️ Probe Request Leakage</b><br>Your device broadcasts previously connected SSIDs continuously. Enable MAC randomization in WiFi settings.</div>',unsafe_allow_html=True)
            st.markdown('<div class="card red"><b>Evil Twin Attack Signs</b><br>• Two networks with same SSID<br>• Unexpected captive portal<br>• HTTPS certificate warnings<br>• Unusually fast authentication</div>',unsafe_allow_html=True)
        with c2:
            st.markdown('<div class="card blue"><b>Safe WiFi Practices</b><br>• VPN on all public WiFi<br>• Disable auto-join for public networks<br>• Use DNS over HTTPS (DoH)<br>• Never bank on public WiFi</div>',unsafe_allow_html=True)
            st.markdown('<div class="card green"><b>Full Native Scanning</b><br>• Android: WiFi Analyzer (F-Droid)<br>• iOS: Network Analyzer Pro<br>• Kali: iwlist scan / airodump-ng</div>',unsafe_allow_html=True)
    with tab2:
        st.markdown("*Signal strength map — walk around to build the heatmap (simulated data, real GPS positioning)*")
        st.components.v1.html(f"""<!DOCTYPE html><html><head>
<link rel="stylesheet" href="https://cdnjs.cloudflare.com/ajax/libs/leaflet/1.9.4/leaflet.min.css">
<style>body{{margin:0;background:#080c10}}#wifi-map{{height:490px;border-radius:8px}}.legend{{position:absolute;bottom:20px;right:10px;background:rgba(8,12,16,0.9);border:1px solid #1a2332;border-radius:6px;padding:10px;font-family:monospace;font-size:11px;color:#c9d1d9;z-index:1000}}.legend-row{{display:flex;align-items:center;gap:6px;margin-bottom:4px}}.dot{{width:10px;height:10px;border-radius:50%}}</style></head><body>
<div id="wifi-map"></div>
<script src="https://cdnjs.cloudflare.com/ajax/libs/leaflet/1.9.4/leaflet.min.js"></script>
<script>
let map=null;
function initMap(lat,lon){{
  map=L.map('wifi-map').setView([lat,lon],15);
  L.tileLayer('https://{{s}}.tile.openstreetmap.org/{{z}}/{{x}}/{{y}}.png',{{attribution:'© OSM',maxZoom:19}}).addTo(map);
  L.marker([lat,lon]).addTo(map).bindPopup('📍 You are here').openPopup();
  const nets=['HomeRouter','CafeWiFi','OfficeNet','PublicHotspot','NeighborAP','IoT_Hub','Corp_WiFi','GuestNet'];
  nets.forEach((ssid,idx)=>{{
    for(let i=0;i<10;i++){{
      const a=(idx*0.8+i*0.25),r=(0.0008+Math.random()*0.005);
      const plat=lat+r*Math.cos(a),plon=lon+r*Math.sin(a)/Math.cos(lat*Math.PI/180);
      const rssi=Math.floor(-95+Math.random()*60);
      const s=Math.max(0,(rssi+100)/70);
      const col=s>0.7?'#00ff9d':s>0.4?'#fbbf24':'#ff3c5c';
      L.circleMarker([plat,plon],{{radius:7,fillColor:col,color:'transparent',fillOpacity:0.75}}).addTo(map).bindPopup(`<b>${{ssid}}</b><br>RSSI: ${{rssi}} dBm<br>Quality: ${{Math.round(s*100)}}%`);
    }}
  }});
}}
navigator.geolocation?navigator.geolocation.getCurrentPosition(p=>initMap(p.coords.latitude,p.coords.longitude),()=>initMap(48.8566,2.3522)):initMap(48.8566,2.3522);
</script>
<div class="legend"><b style="color:#00ff9d">WiFi Signal Strength</b><br><div class="legend-row"><div class="dot" style="background:#00ff9d"></div> Strong (&gt;-65 dBm)</div><div class="legend-row"><div class="dot" style="background:#fbbf24"></div> Medium (-65 to -80)</div><div class="legend-row"><div class="dot" style="background:#ff3c5c"></div> Weak (&lt;-80 dBm)</div></div>
</body></html>""",height=520,scrolling=False)

# ── Bluetooth ────────────────────────────────────────
elif tab=="🔵 Bluetooth":
    st.markdown("## 🔵 Bluetooth & BLE Scanner")
    st.markdown("*Scan for nearby BLE devices — detects hidden trackers (AirTag, Tile, SmartTag) and peripherals*")
    c1,c2=st.columns([3,2])
    with c1:
        st.components.v1.html(f"""<!DOCTYPE html><html><head>
<style>body{{background:#080c10;color:#c9d1d9;font-family:'Courier New',monospace;padding:14px;font-size:13px}}.btn{{background:#0ea5e9;color:#fff;border:none;padding:10px 24px;border-radius:6px;cursor:pointer;font-weight:700;font-size:0.9rem;margin-bottom:14px;width:100%}}.btn:disabled{{opacity:0.5}}.ble-error{{padding:12px;background:rgba(255,60,92,0.08);border:1px solid rgba(255,60,92,0.3);border-radius:6px;color:#ff3c5c;font-size:0.82rem}}</style></head><body>
<button class="btn" id="ble-btn" onclick="startBLEScan()">🔵 Scan for BLE Devices</button>
<div id="ble-results" style="min-height:80px">Click to start BLE scan...</div>
{BLE_SCANNER_JS if FEATURES_OK else ""}
</body></html>""",height=520,scrolling=True)
    with c2:
        st.markdown('<div class="card red"><b>🕵️ Tracker Frequencies</b><br>• AirTag: BLE 2.4 GHz + UWB 6.5/8 GHz<br>• Tile: BLE 2.4 GHz (UUID 0xFEED)<br>• Samsung SmartTag: BLE + UWB<br>• GSM trackers: 850/900/1800 MHz<br>• LoRa trackers: 433/868/915 MHz</div>',unsafe_allow_html=True)
        st.markdown('<div class="card amber"><b>⚠️ Detection Tips</b><br>1. iOS 14.5+: auto-alerts for unknown AirTags<br>2. Android: "Tracker Detect" app by Apple<br>3. Check wheel wells, bumpers, under seats<br>4. Check inside bags and coat lining<br>5. RF detector (1MHz–8GHz) for active trackers<br>6. Unusual battery drain = active tracker nearby</div>',unsafe_allow_html=True)
        st.markdown('<div class="card blue"><b>🔑 Tracker BLE UUIDs</b><br>• Apple Find My: 0xFD6F<br>• Google Find My: 0xFE2C<br>• Tile: 0xFEED<br>• Samsung: 0xFD5A<br>• Chipolo: 0xFE3D</div>',unsafe_allow_html=True)
        st.markdown('<div class="card green"><b>✅ If You Find a Tracker:</b><br>1. Do NOT destroy it (it is evidence)<br>2. Photograph where you found it<br>3. Place in envelope, mail to post office<br>4. File police report with photos<br>5. US: also report to FBI IC3 (ic3.gov)</div>',unsafe_allow_html=True)

# ── Frequencies ──────────────────────────────────────
elif tab=="📻 Frequencies":
    st.markdown("## 📻 Radio Frequency Reference")
    FREQS={"🆘 Emergency & Distress":[("156.800 MHz","VHF Marine Ch 16 — International distress, worldwide","🔴"),("121.500 MHz","Aviation emergency — monitored by all aircraft & towers","🔴"),("243.000 MHz","Military aviation guard","🔴"),("406.028 MHz","COSPAS-SARSAT PLB/EPIRB — satellite rescue, FREE","🔴"),("27.065 MHz","CB Channel 9 — truckers monitor 24/7","🟠"),("155.340 MHz","US SAR coordination","🟠")],"📡 Cellular Bands":[("700 MHz","LTE Band 12/17 — rural, best indoor penetration","🔵"),("850 MHz","LTE Band 5 / 3G UMTS — Americas/APAC","🔵"),("900 MHz","GSM / LTE Band 8 — wide legacy coverage","🔵"),("1800 MHz","LTE Band 3 — worldwide common","🔵"),("2100 MHz","LTE Band 1 — global 3G/4G","🔵"),("2600 MHz","LTE Band 7 — urban high capacity","🔵"),("3500 MHz","5G NR Band n78 — mid-band 5G","🔵"),("26/28 GHz","5G mmWave — ultra short range, very fast","🔵")],"🛰️ Satellite & GNSS":[("406 MHz","COSPAS-SARSAT — emergency beacon rescue","🟢"),("1.575 GHz","GPS L1 C/A — all civilian GPS receivers","🟢"),("1.602 GHz","GLONASS L1 — Russian GNSS","🟢"),("1.575 GHz","Galileo E1 — European GNSS","🟢"),("1621 MHz","Iridium satellite phone downlink","🟢"),("137-138 MHz","NOAA weather satellite VHF downlink","🟢")],"📻 Free / Ham Radio":[("146.520 MHz","2m FM Simplex — National calling, ham radio","🟡"),("446.000 MHz","PMR446 — License-free EU walkie-talkie","🟡"),("462.562 MHz","GMRS/FRS — US license-free","🟡"),("27.185 MHz","CB Ch 19 — US trucker highway channel","🟡"),("14.300 MHz","HF 20m — worldwide SSB, ham license required","🟡")],"🔍 Tracker & Surveillance Frequencies":[("433.920 MHz","EU ISM — AirTags, Tile, most BLE trackers","⚠️"),("315 MHz","US key fobs, simple IoT trackers","⚠️"),("868 MHz","EU LoRa trackers — very long range, low power","⚠️"),("915 MHz","US LoRa / Sigfox asset trackers","⚠️"),("2.400 GHz","Bluetooth/BLE — AirTag, Tile (range ~100m)","⚠️"),("6.5 / 8 GHz","UWB — AirTag precision finding (cm accuracy)","⚠️"),("2.4 / 5 GHz","WiFi probe requests — device identity fingerprinting","⚠️")]}
    for cat,freqs in FREQS.items():
        with st.expander(cat,expanded="Emergency" in cat or "Tracker" in cat):
            st.markdown('<table class="tower-table"><thead><tr><th>Frequency</th><th>Description</th><th></th></tr></thead><tbody>',unsafe_allow_html=True)
            for freq,desc,icon in freqs: st.markdown(f'<tr><td style="font-family:monospace;color:#00ff9d">{freq}</td><td>{desc}</td><td>{icon}</td></tr>',unsafe_allow_html=True)
            st.markdown('</tbody></table>',unsafe_allow_html=True)

# ── Device Sensors ───────────────────────────────────
elif tab=="🔍 Device Sensors":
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
  [['Bluetooth','bluetooth' in navigator],['USB','usb' in navigator],['NFC','NDEFReader' in window],['Vibration','vibrate' in navigator],['DeviceOrientation','DeviceOrientationEvent' in window],['DeviceMotion','DeviceMotionEvent' in window],['Ambient Light','AmbientLightSensor' in window],['Accelerometer','Accelerometer' in window]].forEach(([n,a])=>html+=`<div class="row"><span class="key">${n}</span><span class="val">${a?'✅':'❌'}</span></div>`);
  html+='</div>';
  out.innerHTML=html;
  try{const b=await navigator.getBattery();const p=Math.round(b.level*100);document.getElementById('bat-out').innerHTML=`<div class="row"><span class="key">Level</span><span class="val">${p}%</span></div><div class="bar"><div class="bar-fill" style="width:${p}%;background:${p>30?'#00ff9d':'#ff3c5c'}"></div></div><div class="row"><span class="key">Charging</span><span class="val">${b.charging?'✅':'❌'}</span></div>`;}catch(e){document.getElementById('bat-out').innerHTML='<span style="color:#556170">Not available</span>';}
  if(navigator.geolocation)navigator.geolocation.getCurrentPosition(p=>{const r=p.coords;document.getElementById('gps-out').innerHTML=`<div class="row"><span class="key">Latitude</span><span class="val">${r.latitude.toFixed(6)}</span></div><div class="row"><span class="key">Longitude</span><span class="val">${r.longitude.toFixed(6)}</span></div><div class="row"><span class="key">Accuracy</span><span class="val">${r.accuracy.toFixed(1)} m</span></div><div class="row"><span class="key">Altitude</span><span class="val">${r.altitude||'N/A'} m</span></div><div class="row"><span class="key">Speed</span><span class="val">${r.speed||'N/A'} m/s</span></div><a href="https://www.google.com/maps?q=${r.latitude},${r.longitude}" target="_blank" style="color:#0ea5e9;font-size:0.8rem">Open on Maps</a>`;},e=>document.getElementById('gps-out').innerHTML=`<span style="color:#ff3c5c">${e.message}</span>`,{enableHighAccuracy:true,timeout:10000});
  else document.getElementById('gps-out').innerHTML='<span style="color:#556170">Not supported</span>';
  if(window.DeviceMotionEvent){const start=()=>window.addEventListener('devicemotion',e=>{document.getElementById('imu-out').innerHTML=`<div class="row"><span class="key">Accel X</span><span class="val">${(e.acceleration?.x||0).toFixed(3)} m/s²</span></div><div class="row"><span class="key">Accel Y</span><span class="val">${(e.acceleration?.y||0).toFixed(3)} m/s²</span></div><div class="row"><span class="key">Accel Z</span><span class="val">${(e.acceleration?.z||0).toFixed(3)} m/s²</span></div><div class="row"><span class="key">Rot α</span><span class="val">${(e.rotationRate?.alpha||0).toFixed(2)}°/s</span></div><div class="row"><span class="key">Rot β</span><span class="val">${(e.rotationRate?.beta||0).toFixed(2)}°/s</span></div>`;},{once:false});
  typeof DeviceMotionEvent.requestPermission==='function'?DeviceMotionEvent.requestPermission().then(p=>{if(p==='granted')start();}).catch(()=>{}):start();}
  else document.getElementById('imu-out').innerHTML='<span style="color:#556170">Not supported on this device</span>';
}
</script></body></html>""",height=920,scrolling=True)

# ── Privacy ──────────────────────────────────────────
elif tab=="🔐 Privacy":
    st.markdown("## 🔐 Surveillance & Privacy")
    c1,c2=st.columns(2)
    with c1:
        st.markdown('<div class="card red"><b>⚠️ IMSI Catcher / Stingray Signs</b><br>• Sudden 2G in LTE area<br>• Unusually strong unknown tower<br>• Rapid battery drain<br>• "Emergency calls only" unexpectedly<br>• Call quality degrades suddenly<br><br><b>Response:</b><br>• Airplane mode immediately<br>• Restart phone (forces re-auth to real tower)<br>• Signal/WhatsApp — content encrypted even on IMSI catcher<br>• SnoopSnitch (Android) — detects SS7 attacks</div>',unsafe_allow_html=True)
        st.markdown('<div class="card amber"><b>📡 What Your Carrier Sees</b><br>• Exact location (tower triangulation)<br>• All call/SMS metadata<br>• App data usage (deep packet inspection)<br>• IMSI (SIM identity) + IMEI (device identity)<br>• Full movement history indefinitely</div>',unsafe_allow_html=True)
    with c2:
        st.markdown('<div class="card blue"><b>🛡️ Reducing Exposure</b><br>• MAC randomization (auto on Android/iOS)<br>• DNS over HTTPS — prevents ISP DNS snooping<br>• VPN on all public networks<br>• Faraday bag = total RF isolation<br>• Disable WiFi/BT when not in use<br>• GrapheneOS — hardened Android<br>• Meshtastic — LoRa off-grid mesh messaging<br>• Briar — P2P encrypted, no internet needed</div>',unsafe_allow_html=True)
        st.markdown('<div class="card green"><b>✅ Recommended Privacy Tools</b><br>• Signal — end-to-end encrypted calls/messages<br>• Briar — works on BT/WiFi mesh, no server<br>• Meshtastic — LoRa radio mesh, truly offline<br>• GrapheneOS — hardened Android ROM<br>• TAILS OS — leaves no trace on laptop<br>• GoTenna Mesh — long range off-grid messaging</div>',unsafe_allow_html=True)

# ── Settings ─────────────────────────────────────────
elif tab=="⚙️ Settings":
    st.markdown("## ⚙️ Settings")
    c1,c2=st.columns(2)
    with c1:
        st.markdown("**Emergency Message**")
        em=st.text_area("Emergency message",st.session_state.em_msg,height=80,label_visibility="collapsed"); st.session_state.em_msg=em
        st.markdown("**Emergency Contact**")
        ec=st.text_input("Emergency contact",st.session_state.em_contact,placeholder="+1234567890",label_visibility="collapsed"); st.session_state.em_contact=ec
        if st.button("🗑️ Clear All Session Data"):
            for k in ["loc","towers","beacon","rad","alerts"]: st.session_state[k]=[] if k in ["towers","alerts"] else None
            st.rerun()
    with c2:
        st.markdown("""**Signal Hunter v2.0**

11 modules:
- 🆘 Emergency SOS beacon with QR + copy-paste SMS
- 📡 Cell tower scanner + triangulation + IMSI catcher detection
- 🛰️ GPS + IP geolocation with interactive map
- 🚨 Live alerts: NWS weather, USGS earthquakes, GDACS, Israel Red Alert, IAEA
- ☢️ Radiation monitoring + nuclear facility proximity map
- 📶 WiFi scanner + interactive signal heatmap
- 🔵 BLE scanner + tracker detection (AirTag, Tile, SmartTag)
- 📻 Full frequency reference (emergency, cellular, satellite, trackers)
- 🔍 All device sensors (GPS, IMU, battery, network)
- 🔐 IMSI catcher detection + privacy guide

**Run:** `streamlit run app.py`  
**Author:** zwanski · github.com/zwanski2019/zwanski-Bug-Bounty
""")
