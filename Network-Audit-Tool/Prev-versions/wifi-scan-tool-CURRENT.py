from machine import Pin, SPI
from neopixel import NeoPixel
import ST7735
import network
import uasyncio as asyncio
import usocket as socket
import ujson
import _thread
import utime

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

def show_lcd(msg):
    lcd.fill_screen(bg_color)
    lcd.p_string(15, 80, msg)

show_lcd("Initializing...")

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
# 3. CONFIGURATION (UPDATE THESE THREE VALUES)
# ============================================================================
WIFI_SSID = "YOUR_WIFI_SSID"      # Target Wi-Fi SSID
WIFI_PASS = "YOUR_WIFI_PASSWORD"  # Target Wi-Fi Password

SERVER_IP = ""           # Your laptop's LAN IPv4 address
SERVER_PORT = 3000

AUTH_MODES = {
    0: "OPEN",
    1: "WEP",
    2: "WPA-PSK",
    3: "WPA2-PSK",
    4: "WPA/WPA2-PSK",
    5: "WPA2-ENT"
}

# ============================================================================
# 4. SCAN & UPLOAD PIPELINE (CORE 0)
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

def scan_networks_json(wlan):
    raw_nets = wlan.scan()
    network_list = []

    for net in raw_nets:
        ssid_raw, bssid_raw, channel, rssi, authmode, hidden = net
        ssid = ssid_raw.decode('utf-8', 'ignore') if ssid_raw else "<Hidden Network>"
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

    payload = {
        "device_id": "PicoW_JoyIT_Scanner",
        "networks": network_list
    }
    return ujson.dumps(payload), len(network_list)

async def send_to_backend(wlan, json_payload, net_count):
    if not await wifi_connect(wlan):
        show_lcd("Wi-Fi Error")
        return

    show_lcd("Sending to DB...")
    body_bytes = json_payload.encode('utf-8')
    headers = (
        f"POST /api/scan HTTP/1.1\r\n" +
        f"Host: {SERVER_IP}:{SERVER_PORT}\r\n" +
        f"Content-Type: application/json\r\n" +
        f"Content-Length: {len(body_bytes)}\r\n" +
        f"Connection: close\r\n\r\n"
    ).encode('utf-8')

    for attempt in range(2):
        s = None
        try:
            s = socket.socket()
            s.connect((SERVER_IP, SERVER_PORT))
            s.settimeout(5.0)
            s.sendall(headers)
            s.sendall(body_bytes)

            resp = s.recv(1024).decode('utf-8', 'ignore')
            if "200 OK" in resp and "\r\n\r\n" in resp:
                data = ujson.loads(resp.split("\r\n\r\n", 1)[1])
                scan_id = data.get("scan", {}).get("scan_id", "?")
                print(f"[DB Saved] Scan #{scan_id} ({net_count} networks)")
                show_lcd(f"DB #{scan_id}: {net_count} APs")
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
    wlan = network.WLAN(network.STA_IF)
    wlan.active(True)
    wlan.config(pm=0xa11140)

    await wifi_connect(wlan)
    cycle = 1

    while True:
        print(f"\n--- Scan Cycle #{cycle} ---")
        show_lcd(f"Scanning #{cycle}")

        json_payload, net_count = scan_networks_json(wlan)
        print(f"Found {net_count} networks. Uploading...")

        await send_to_backend(wlan, json_payload, net_count)
        cycle += 1
        await asyncio.sleep(3)

try:
    asyncio.run(main())
except KeyboardInterrupt:
    for j in range(4):
        leds[j] = (0, 0, 0)
    leds.write()
    show_lcd("Stopped")