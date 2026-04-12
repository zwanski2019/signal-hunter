#!/usr/bin/env bash
echo ""
echo "  📡 Signal Hunter v2.0 — Personal Safety Platform"
echo "  Installing dependencies..."
echo ""
pip install -q streamlit requests folium streamlit-folium pandas
echo ""
echo "  Starting at http://localhost:8501"
echo "  On phone: open http://YOUR_LOCAL_IP:8501"
echo ""
streamlit run app.py --server.port 8501 --server.headless false --server.address 0.0.0.0
