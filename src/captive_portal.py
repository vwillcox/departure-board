"""AP-mode captive portal for first-time (or recovery) wifi setup.

Broadcasts an open access point, answers every DNS query with its own
IP (so phones/laptops pop up a "sign in to network" prompt), and serves
a small form for picking a wifi network and entering its password.
Submitting the form saves the credentials and reboots the board, which
will then try to join that network as a normal client.
"""
import json
import machine
import uasyncio
from phew import access_point, dns, server

import config_store
import wifi_manager

AP_SSID = "DepartureBoard-Setup"


def _setup_page():
    return server.serve_file("www/wifi_setup.html")


def run():
    wlan = access_point(AP_SSID)
    ip = wlan.ifconfig()[0]
    dns.run_catchall(ip)

    @server.route("/", methods=["GET"])
    def index(request):
        return _setup_page()

    @server.route("/api/scan", methods=["GET"])
    def scan(request):
        try:
            networks = wifi_manager.scan_networks()
        except OSError:
            networks = []
        return json.dumps(networks), 200, "application/json"

    @server.route("/configure", methods=["POST"])
    def configure(request):
        ssid = (request.form.get("ssid") or "").strip()
        password = request.form.get("password") or ""
        if not ssid:
            return "Missing network name", 400, "text/plain"

        config_store.save_wifi(ssid, password)

        async def _reboot_soon():
            await uasyncio.sleep(2)
            machine.reset()

        uasyncio.get_event_loop().create_task(_reboot_soon())

        body = (
            "<!DOCTYPE html><html><head><meta charset='utf-8'>"
            "<title>Restarting...</title>"
            "<style>body{{font-family:sans-serif;background:#111;color:#eee;"
            "text-align:center;padding-top:3em}}</style></head><body>"
            "<h2>Saved</h2><p>The board is restarting and will try to join "
            "<strong>{ssid}</strong>.</p>"
            "<p>If it can't connect within 20 seconds it will fall back to "
            "this setup network (<strong>{ap_ssid}</strong>) again.</p>"
            "</body></html>"
        ).format(ssid=ssid, ap_ssid=AP_SSID)
        return body, 200, "text/html"

    @server.catchall()
    def catchall(request):
        # Any other path (including the various OS captive-portal probe
        # URLs like /generate_204 or /hotspot-detect.html) is bounced back
        # to the setup page, which is what triggers the "join network" /
        # sign-in prompt on phones and laptops.
        return server.redirect(f"http://{ip}/")

    server.run()
