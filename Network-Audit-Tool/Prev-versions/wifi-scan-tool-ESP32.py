from machine import Pin, SPI, UART
from neopixel import NeoPixel
import ST7735
import network
import uasyncio as asyncio
import usocket as socket
import ujson
import utime
import gc

# ============================================================================
# 1. HARDWARE & DISPLAY SETUP
# ============================================================================
backlight = Pin(2, Pin.OUT)
backlight.high()

spi = SPI(
    0,
    baudrate=8000000,
    polarity=0,
    phase=0,
    sck=Pin(18),
    mosi=Pin(19),
    miso=Pin(16)
)

lcd = ST7735.ST7735(spi, rst=6, ce=17, dc=3)
lcd.reset()
lcd.begin()

bg_color = lcd.rgb_to_565(0, 0, 0)
lcd.fill_screen(bg_color)

def show_lcd(line1, line2=""):
    lcd.fill_screen(bg_color)
    lcd.p_string(10, 65, line1)
    if line2:
        lcd.p_string(10, 88, line2)

show_lcd("Initializing...", "UART0: GP12/GP13")

# ============================================================================
# 2. NEOPIXEL LED THREAD (CORE 1)
# ============================================================================
leds = NeoPixel(Pin(1, Pin.OUT), 4)
loading_color = (255, 255, 255)
custom_sequence = [1, 3, 2, 0]

async def led_cycle():
    while True:
        for i in custom_sequence:  # Indentation fixed
            # Turn all LEDs off
            for j in range(num_leds):
                leds[j] = (0, 0, 0)
            
            # Light up current active LED in sequence
            leds[i] = loading_color
            leds.write()
            
            # Non-blocking delay (allows Wi-Fi scan to run concurrently)
            await asyncio.sleep_ms(140)

# ============================================================================
# 3. CONFIGURATION & ESP32 UART BRIDGE
# ============================================================================
WIFI_SSID = "YOUR_WIFI_SSID"      # Target Wi-Fi SSID
WIFI_PASS = "YOUR_WIFI_PASSWORD"  # Target Wi-Fi Password
SERVER_IP = "10.63.13.140"          # Your laptop's LAN IPv4 address
SERVER_PORT = 3000

# Wired to GP12 (TX) & GP13 (RX) to avoid collision with ST7735 LCD on GP16/GP17
esp_uart = UART(0, baudrate=115200, tx=Pin(12), rx=Pin(13), rxbuf=2048)

AUTH_MODES = {
    0: "OPEN",
    1: "WEP",
    2: "WPA-PSK",
    3: "WPA2-PSK",
    4: "WPA/WPA2-PSK",
    5: "WPA2-ENT"
}

# Rolling buffers for ESP32 passive captures (capped to protect Pico W RAM)
MAX_SNIFFED_APS = 80
MAX_CLIENTS = 100

sniffed_aps = {}      # bssid -> {"ssid": str, "channel": int, "rssi": int}
sniffed_clients = {}  # src_mac -> {"probes": list, "rssi": int}

# ============================================================================
# 4. ASYNC ESP32 UART LISTENER
# ============================================================================
def handle_esp32_packet(pkt):
    ftype = pkt.get("frame_type", "")
    src = pkt.get("src_mac", "")
    bssid = pkt.get("bssid", "")
    ssid = pkt.get("ssid", "")
    channel = pkt.get("channel", 0)
    rssi = pkt.get("rssi", -100)

    if ftype in ("BEACON", "PROBE_RESP") and bssid:
        if bssid not in sniffed_aps and len(sniffed_aps) >= MAX_SNIFFED_APS:
            sniffed_aps.pop(next(iter(sniffed_aps)))
        prev_ssid = sniffed_aps.get(bssid, {}).get("ssid", "")
        sniffed_aps[bssid] = {
            "ssid": ssid if ssid else (prev_ssid or "<Hidden Network>"),
            "channel": channel,
            "rssi": rssi
        }

    elif ftype == "PROBE_REQ" and src:
        if src not in sniffed_clients and len(sniffed_clients) >= MAX_CLIENTS:
            sniffed_clients.pop(next(iter(sniffed_clients)))
        entry = sniffed_clients.get(src, {"probes": [], "rssi": rssi})
        if ssid and ssid not in entry["probes"] and len(entry["probes"]) < 5:
            entry["probes"].append(ssid)
        entry["rssi"] = rssi
        sniffed_clients[src] = entry

async def listen_esp32():
    rx_buffer = bytearray()
    while True:
        if esp_uart.any():
            chunk = esp_uart.read()
            if chunk:
                rx_buffer.extend(chunk)
                while b"\n" in rx_buffer:
                    line, _, remainder = rx_buffer.partition(b"\n")
                    rx_buffer = bytearray(remainder)
                    try:
                        text = line.decode("utf-8").strip()
                        if text.startswith("{") and text.endswith("}"):
                            handle_esp32_packet(ujson.loads(text))
                    except (ValueError, UnicodeError):
                        pass
        await asyncio.sleep_ms(10)

# ============================================================================
# 5. SCAN & UPLOAD PIPELINE
# ============================================================================
async def wifi_connect(wlan):
    if not wlan.isconnected() or wlan.status() != 3:
        print("[Wi-Fi] Connecting...")
        wlan.disconnect()
        await asyncio.sleep_ms(200)
        wlan.connect(WIFI_SSID, WIFI_PASS)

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
        security = AUTH_MODES.get(authmode, f"MODE_{authmode}")

        network_list.append({
            "ssid": ssid,
            "mac": mac,
            "security": security,
            "channel": channel,
            "rssi": rssi,
            "hidden": bool(hidden)
        })

    client_list = [
        {"mac": mac, "probed_ssids": info["probes"], "rssi": info["rssi"]}
        for mac, info in sniffed_clients.items()
    ]
    esp_ap_list = [
        {"mac": bssid, "ssid": info["ssid"], "channel": info["channel"], "rssi": info["rssi"]}
        for bssid, info in sniffed_aps.items()
    ]

    payload = {
        "device_id": "PicoW_JoyIT_Scanner",
        "networks": network_list,
        "esp32_sniffed_aps": esp_ap_list,
        "sniffed_clients": client_list
    }
    return ujson.dumps(payload), len(network_list), len(client_list)

async def send_to_backend(wlan, json_payload, net_count, client_count):
    global loading_color

    if not await wifi_connect(wlan):
        show_lcd("Wi-Fi Error", f"Clients: {client_count}")
        return

    show_lcd("Sending to DB...", f"AP:{net_count} Dev:{client_count}")
    body_bytes = json_payload.encode("utf-8")
    headers = (
        f"POST /api/scan HTTP/1.1\r\n" +
        f"Host: {SERVER_IP}:{SERVER_PORT}\r\n" +
        f"Content-Type: application/json\r\n" +
        f"Content-Length: {len(body_bytes)}\r\n" +
        f"Connection: close\r\n\r\n"
    ).encode("utf-8")

    for attempt in range(2):
        s = None
        try:
            s = socket.socket()
            s.connect((SERVER_IP, SERVER_PORT))
            s.settimeout(5.0)
            s.sendall(headers)
            s.sendall(body_bytes)

            resp = s.recv(1024).decode("utf-8", "ignore")
            if "200 OK" in resp and "\r\n\r\n" in resp:
                data = ujson.loads(resp.split("\r\n\r\n", 1)[1])
                scan_id = data.get("scan", {}).get("scan_id", "?")
                print(f"[DB Saved] Scan #{scan_id} | APs: {net_count} | Clients: {client_count}")
                show_lcd(f"DB #{scan_id} Saved", f"AP:{net_count} Dev:{client_count}")

                sniffed_clients.clear()
                sniffed_aps.clear()
                loading_color = (0, 255, 80)
                return
            else:
                print(f"[Server Error] {resp[:80]}")
                show_lcd("Server Error")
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

    show_lcd("Upload Failed")

async def main():
    global loading_color

    asyncio.create_task(listen_esp32())

    wlan = network.WLAN(network.STA_IF)
    wlan.active(True)
    wlan.config(pm=0xa11140)

    await wifi_connect(wlan)
    cycle = 1

    while True:
        print(f"\n--- Scan Cycle #{cycle} ---")
        loading_color = (255, 255, 255)
        show_lcd(f"Scanning #{cycle}", f"Sniffed Dev: {len(sniffed_clients)}")

        json_payload, net_count, client_count = build_combined_payload(wlan)
        print(f"Active APs: {net_count} | Sniffed APs: {len(sniffed_aps)} | Clients: {client_count}")

        await send_to_backend(wlan, json_payload, net_count, client_count)
        gc.collect()
        cycle += 1
        await asyncio.sleep(4)

try:
    asyncio.run(main())
except KeyboardInterrupt:
    for j in range(4):
        leds[j] = (0, 0, 0)
    leds.write()
    show_lcd("Stopped")