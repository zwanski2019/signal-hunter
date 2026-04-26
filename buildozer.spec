[app]
title = Signal Hunter
package.name = signalhunter
package.domain = org.zwanski

source.dir = .
source.include_exts = py,png,jpg,kv,atlas,json,txt,md
source.exclude_dirs = __pycache__, .git, docs, venv, .venv

version = 3.0.0
requirements = python3,kivy==2.3.0,requests,streamlit,pandas,bleak,folium,jnius

# Orientation: portrait or landscape
orientation = portrait

# Android
android.permissions = INTERNET, ACCESS_NETWORK_STATE, ACCESS_WIFI_STATE, CHANGE_WIFI_STATE, ACCESS_FINE_LOCATION, ACCESS_COARSE_LOCATION, BLUETOOTH, BLUETOOTH_ADMIN, BLUETOOTH_SCAN, BLUETOOTH_CONNECT

android.minapi = 26
android.ndk = 25b
android.sdk = 33
android.accept_sdk_license = True
android.archs = arm64-v8a, armeabi-v7a

android.allow_backup = True

# App icon (place a 512x512 PNG at assets/icon.png to use it)
# icon.filename = assets/icon.png

# Presplash (optional loading screen)
# presplash.filename = assets/presplash.png
presplash_color = #080c10

# Entry point
entrypoint = main_kivy.py

[buildozer]
log_level = 2
warn_on_root = 1
