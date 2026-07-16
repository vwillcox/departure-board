"""Boot entry point.

If we have saved wifi credentials and can join that network, start the
control panel web server and the departure board render loop together
on one event loop. Otherwise, drop into an AP-mode captive portal so
the network can be configured from a phone or laptop.
"""
import config_store
import display_app
import wifi_manager

WIFI_CONNECT_TIMEOUT = 20


def _run_normal_mode(ip):
    import control_panel
    from phew import server

    hostname_hint = "http://{}.local".format(wifi_manager.HOSTNAME)
    display_app.show_message("READY - " + hostname_hint + "  OR  " + ip, seconds=6)

    control_panel.register_routes()
    display_app.start()
    server.run()


def _run_setup_mode():
    import captive_portal

    display_app.show_message(
        "SETUP MODE - JOIN WIFI '" + captive_portal.AP_SSID + "' THEN VISIT 192.168.4.1",
        seconds=6,
    )
    captive_portal.run()


def main():
    saved = config_store.load_wifi()
    ip = None
    if saved:
        display_app.show_message("CONNECTING TO " + saved["ssid"] + "...", seconds=2)
        ip = wifi_manager.connect(saved["ssid"], saved["password"], WIFI_CONNECT_TIMEOUT)

    if ip:
        _run_normal_mode(ip)
    else:
        _run_setup_mode()


main()
