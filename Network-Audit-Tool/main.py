import network
import uasyncio as asyncio
import usocket as socket
import ujson
import gc
import config
import ui
import esp32_bridge

ui.show_lcd("Initializing...", f"UART0: GP{config.UART_TX}/GP{config.UART_RX}")


async def wifi_connect(wlan):
    if not wlan.isconnected() or wlan.status() != 3:
        print("[Wi-Fi] Connecting...")
        wlan.disconnect()
        await asyncio.sleep_ms(200)
        wlan.connect(config.WIFI_SSID, config.WIFI_PASS)

        for _ in range(20):
            if wlan.isconnected() and wlan.status() == 3:
                print(f"[Wi-Fi] Connected | IP: {wlan.ifconfig()[0]}")
                return True
            await asyncio.sleep_ms(500)

        print(f"[Wi-Fi Error] Status code: {wlan.status()}")
        return False
    return True


def build_combined_payload(wlan):
    raw_nets = wlan.scan()
    network_list = []

    for net in raw_nets:
        ssid_raw, bssid_raw, channel, rssi, authmode, hidden = net
        ssid = ssid_raw.decode("utf-8", "ignore") if ssid_raw else "<Hidden Network>"
        mac = ":".join(f"{b:02x}" for b in bssid_raw)
        security = config.AUTH_MODES.get(authmode, f"MODE_{authmode}")

        network_list.append({
            "ssid": ssid,
            "mac": mac,
            "security": security,
            "channel": channel,
            "rssi": rssi,
            "hidden": bool(hidden),
        })

    esp_ap_list, client_list = esp32_bridge.export_lists()

    payload = {
        "device_id": config.DEVICE_ID,
        "networks": network_list,
        "esp32_sniffed_aps": esp_ap_list,
        "sniffed_clients": client_list,
    }
    return ujson.dumps(payload), len(network_list), len(esp_ap_list), len(client_list)


async def send_to_backend(wlan, json_payload, net_count, client_count):
    if not await wifi_connect(wlan):
        ui.show_lcd("Wi-Fi Error", f"Clients: {client_count}")
        return

    ui.show_lcd("Sending to DB...", f"AP:{net_count} Dev:{client_count}")
    body_bytes = json_payload.encode("utf-8")
    headers = (
        f"POST /api/scan HTTP/1.1\r\n" +
        f"Host: {config.SERVER_IP}:{config.SERVER_PORT}\r\n" +
        f"Content-Type: application/json\r\n" +
        f"Content-Length: {len(body_bytes)}\r\n" +
        f"Connection: close\r\n\r\n"
    ).encode("utf-8")

    for attempt in range(2):
        s = None
        try:
            s = socket.socket()
            s.connect((config.SERVER_IP, config.SERVER_PORT))
            s.settimeout(5.0)
            s.sendall(headers)
            s.sendall(body_bytes)

            resp = s.recv(1024).decode("utf-8", "ignore")
            if "200 OK" in resp and "\r\n\r\n" in resp:
                data = ujson.loads(resp.split("\r\n\r\n", 1)[1])
                scan_id = data.get("scan", {}).get("scan_id", "?")
                print(f"[DB Saved] Scan #{scan_id} | APs: {net_count} | Clients: {client_count}")
                ui.show_lcd(f"DB #{scan_id} Saved", f"AP:{net_count} Dev:{client_count}")

                esp32_bridge.clear_buffers()
                ui.set_color((0, 255, 80))
                return
            else:
                print(f"[Server Error] {resp[:80]}")
                ui.show_lcd("Server Error")
                return
        except Exception as e:
            print(f"[Socket Attempt {attempt + 1} Error] {e}")
            if attempt == 0:
                wlan.disconnect()
                await asyncio.sleep_ms(500)
                await wifi_connect(wlan)
        finally:
            if s:
                s.close()

    ui.show_lcd("Upload Failed")


async def main():
    asyncio.create_task(esp32_bridge.listen_esp32())
    asyncio.create_task(ui.led_cycle())

    wlan = network.WLAN(network.STA_IF)
    wlan.active(True)
    wlan.config(pm=0xa11140)

    await wifi_connect(wlan)
    cycle = 1

    while True:
        print(f"\n--- Scan Cycle #{cycle} ---")
        ui.set_color((255, 255, 255))
        _, sniffed_client_count = esp32_bridge.get_counts()
        ui.show_lcd(f"Scanning #{cycle}", f"Sniffed Dev: {sniffed_client_count}")

        json_payload, net_count, esp_ap_count, client_count = build_combined_payload(wlan)
        print(f"Active APs: {net_count} | Sniffed APs: {esp_ap_count} | Clients: {client_count}")

        await send_to_backend(wlan, json_payload, net_count, client_count)
        gc.collect()
        cycle += 1
        await asyncio.sleep(4)


try:
    asyncio.run(main())
except KeyboardInterrupt:
    ui.clear_leds()
    ui.show_lcd("Stopped")