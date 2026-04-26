#!/usr/bin/env bash
set -e
echo ""
echo "  📡 Signal Hunter v3.0 — Personal Safety Platform"
echo "  ─────────────────────────────────────────────────"
echo "  Installing dependencies..."
echo ""
pip install -q -r requirements.txt
echo ""
echo "  ✓ Dependencies installed"
echo ""
echo "  Starting Signal Hunter..."
LOCAL_IP=$(hostname -I 2>/dev/null | awk '{print $1}' || echo "YOUR_IP")
echo "  ➜  Desktop:  http://localhost:8501"
echo "  ➜  Phone:    http://${LOCAL_IP}:8501"
echo ""
echo "  Press Ctrl+C to stop"
echo "  ─────────────────────────────────────────────────"
echo ""
streamlit run app.py \
  --server.port 8501 \
  --server.headless true \
  --server.address 0.0.0.0 \
  --browser.gatherUsageStats false
