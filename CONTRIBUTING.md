# Contributing to Signal Hunter

New tracker fingerprints, Wi-Fi rules, alert feeds and fixes are welcome.

## Dev setup

```bash
git clone https://github.com/zwanski2019/signal-hunter
cd signal-hunter
python3 -m venv .venv && . .venv/bin/activate
pip install -r requirements.txt
python -m py_compile app.py features.py main_kivy.py
python examples/offline_demo.py                         # detection logic, no hardware
streamlit run app.py --server.address 127.0.0.1         # full app
```

Headless check that the app script runs end to end (what CI does):

```bash
python -c "from streamlit.testing.v1 import AppTest; at = AppTest.from_file('app.py', default_timeout=60).run(); assert not at.exception"
```

Real BLE and Wi-Fi scans need Linux with BlueZ, a Bluetooth adapter and NetworkManager (`nmcli`) or `iwlist`.

## Where things live

- `app.py`: the Streamlit UI and its tabs
- `features.py`: alert feeds, BLE classifier (`_TRACKER_UUIDS`, `_classify_ble`), Wi-Fi parsing, rogue-AP rules, ARP sweep, threat scoring
- `examples/offline_demo.py`: runs the classifier and rules on sample data
- `main_kivy.py`, `buildozer.spec`, `build_apk.sh`, `docs/BUILD_APK.md`: Android APK

## Adding a tracker fingerprint

1. Add the 16-bit service UUID to `_TRACKER_UUIDS` in `features.py`, or a name pattern to `_NAME_PATTERNS`.
2. Add a sample advertisement for it to `examples/offline_demo.py` and check the label.
3. Cite where the UUID comes from (Bluetooth SIG assigned numbers, vendor docs) in the PR.
4. Update the fingerprint table in `README.md` and `CHANGELOG.md`.

## Pull requests

- One change per PR, with what you changed and how you tested it (OS, adapter).
- Say whether a feature uses live data or simulated data; the README marks each module.
- Never commit API keys, real MAC addresses, tracker IDs or location history, yours or anyone else's.

By contributing you agree your work is released under the MIT license.
