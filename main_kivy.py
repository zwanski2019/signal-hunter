#!/usr/bin/env python3
"""
Signal Hunter — Android APK entry point (Kivy WebView wrapper).

Starts Streamlit on localhost:8501 in a background thread,
then opens a native Android WebView pointing to that URL.
Build with: bash build_apk.sh
"""

import threading
import time
import subprocess
import sys
import os


def start_streamlit():
    """Launch Streamlit server in background thread."""
    env = os.environ.copy()
    env["STREAMLIT_SERVER_HEADLESS"] = "true"
    env["STREAMLIT_SERVER_PORT"] = "8501"
    env["STREAMLIT_SERVER_ADDRESS"] = "127.0.0.1"
    env["STREAMLIT_BROWSER_GATHER_USAGE_STATS"] = "false"

    app_dir = os.path.dirname(os.path.abspath(__file__))
    subprocess.Popen(
        [sys.executable, "-m", "streamlit", "run",
         os.path.join(app_dir, "app.py"),
         "--server.headless", "true",
         "--server.port", "8501",
         "--server.address", "127.0.0.1",
         "--browser.gatherUsageStats", "false"],
        env=env,
        cwd=app_dir,
    )


class SignalHunterApp(object):
    """Kivy app shell — wraps a WebView pointed at localhost:8501."""

    def build(self):
        try:
            from kivy.app import App
            from kivy.uix.boxlayout import BoxLayout
            from kivy.clock import Clock

            class _App(App):
                title = "Signal Hunter"

                def build(self):
                    try:
                        from android.permissions import request_permissions, Permission
                        request_permissions([
                            Permission.ACCESS_FINE_LOCATION,
                            Permission.ACCESS_COARSE_LOCATION,
                            Permission.BLUETOOTH,
                            Permission.BLUETOOTH_SCAN,
                            Permission.BLUETOOTH_CONNECT,
                            Permission.ACCESS_WIFI_STATE,
                            Permission.CHANGE_WIFI_STATE,
                        ])
                    except ImportError:
                        pass  # not on Android

                    layout = BoxLayout()
                    try:
                        from android.runnable import run_on_ui_thread
                        from jnius import autoclass

                        WebView       = autoclass("android.webkit.WebView")
                        WebViewClient = autoclass("android.webkit.WebViewClient")
                        activity      = autoclass("org.kivy.android.PythonActivity").mActivity

                        @run_on_ui_thread
                        def create_webview(*args):
                            wv = WebView(activity)
                            wv.getSettings().setJavaScriptEnabled(True)
                            wv.getSettings().setDomStorageEnabled(True)
                            wv.getSettings().setGeolocationEnabled(True)
                            wv.getSettings().setAllowFileAccess(True)
                            wv.setWebViewClient(WebViewClient())
                            activity.setContentView(wv)
                            # Wait for Streamlit to be ready, then load
                            Clock.schedule_once(lambda dt: wv.loadUrl("http://127.0.0.1:8501"), 4)

                        Clock.schedule_once(create_webview, 0.1)
                    except Exception as e:
                        from kivy.uix.label import Label
                        layout.add_widget(Label(
                            text=f"Loading Signal Hunter...\n\nhttp://127.0.0.1:8501\n\n{e}",
                            color=(0.78, 0.82, 0.85, 1),
                        ))
                    return layout

            return _App()
        except ImportError:
            return None


if __name__ == "__main__":
    # Start Streamlit in background
    t = threading.Thread(target=start_streamlit, daemon=True)
    t.start()
    time.sleep(1)  # give it a moment to start

    app = SignalHunterApp()
    built = app.build()
    if built:
        built.run()
    else:
        # Desktop fallback — just open browser
        import webbrowser
        time.sleep(3)
        webbrowser.open("http://127.0.0.1:8501")
        print("Signal Hunter started at http://127.0.0.1:8501")
        # Keep process alive
        try:
            while True:
                time.sleep(10)
        except KeyboardInterrupt:
            pass
