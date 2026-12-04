from machine import Pin, SPI
from neopixel import NeoPixel
import ST7735
import network
import uasyncio as asyncio
import usocket as socket
import ujson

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
    """Clears TFT screen and prints a single status message."""
    lcd.fill_screen(bg_color)
    lcd.p_string(15, 80, msg)

show_lcd("Initializing...")

# ============================================================================
# 2. NEOPIXEL LED SETUP
# ============================================================================
led_pin = Pin(1, Pin.OUT)
num_leds = 4
leds = NeoPixel(led_pin, num_leds)

loading_color = (255, 255, 255)
custom_sequence = [1, 3, 2, 0]

# ============================================================================
# 3. NETWORK & THINGSPEAK CONFIGURATION
# ============================================================================
WIFI_SSID = "YOUR_WIFI_SSID"      # Target Wi-Fi SSID
WIFI_PASS = "YOUR_WIFI_PASSWORD"  # Target Wi-Fi Password

THINGSPEAK_KEY = ""   # Write API Key
THINGSPEAK_HOST = "api.thingspeak.com"

# ============================================================================
# 4. ASYNCHRONOUS TASKS
# ============================================================================

async def led_cycle():
    """Continuously cycles NeoPixels in background."""
    while True:
        for i in custom_sequence:
            for j in range(num_leds):
                leds[j] = (0, 0, 0)
            
            leds[i] = loading_color
            leds.write()
            await asyncio.sleep_ms(140)

async def connect_wifi(wlan):
    """Ensures Pico W is connected to an AP before HTTP requests are sent."""
    if not wlan.isconnected():
        print(f"Connecting to Wi-Fi network: {WIFI_SSID}...")
        show_lcd("Wi-Fi Joining...")
        wlan.connect(WIFI_SSID, WIFI_PASS)
        
        # Non-blocking poll for connection (up to 10 seconds)
        for _ in range(20):
            if wlan.isconnected():
                break
            await asyncio.sleep_ms(500)
            
    return wlan.isconnected()

'''async def upload_thingspeak(wlan, field1_count, ap_list_str):
    """
    Sends total AP count to Field 1, and a comma-separated SSID list to Field 2 & Status.
    """
    if not await connect_wifi(wlan):
        print("[ThingSpeak Error] Wi-Fi connection failed. Skipping upload.")
        show_lcd("Wi-Fi Error")
        return

    show_lcd("Posting Data...")
    try:
        addr = socket.getaddrinfo(THINGSPEAK_HOST, 80)[0][-1]
        s = socket.socket()
        s.settimeout(5.0)
        s.connect(addr)
        
        # URL-encode spaces in the SSID string
        encoded_list = ap_list_str.replace(" ", "%20")
        
        # Construct path with field1 (count), field2 (SSID list), and status
        path = f"/update?api_key={THINGSPEAK_KEY}&field1={field1_count}&field2={encoded_list}&status={encoded_list}"
        request = f"GET {path} HTTP/1.1\r\nHost: {THINGSPEAK_HOST}\r\nConnection: close\r\n\r\n"
        
        s.send(request.encode())
        response = s.recv(256).decode()
        s.close()
        
        if "HTTP/1.1 200 OK" in response:
            print(f"[ThingSpeak] Uploaded Count: {field1_count} | APs: {ap_list_str}")
            show_lcd(f"TS Sent: {field1_count} APs")
        else:
            print("[ThingSpeak] Server returned non-200 status.")
    except Exception as e:
        print(f"[ThingSpeak Exception] {e}")
        show_lcd("Upload Fail")
        
async def upload_thingspeak(wlan, field1_count, ap_list_str):
    """
    Sends total AP count to Field 1, and a comma-separated SSID list to Field 2 & Status.
    """
    if not await connect_wifi(wlan):
        print("[ThingSpeak Error] Wi-Fi connection failed. Skipping upload.")
        show_lcd("Wi-Fi Error")
        return

    show_lcd("Posting Data...")
    try:
        addr = socket.getaddrinfo(THINGSPEAK_HOST, 80)[0][-1]
        s = socket.socket()
        s.settimeout(5.0)
        s.connect(addr)
        
        # URL-encode spaces in the SSID string
        encoded_list = ap_list_str.replace(" ", "%20")
        
        # Construct path with field1 (count), field2 (SSID list), and status
        path = f"/update?api_key={THINGSPEAK_KEY}&field1={field1_count}&field2={encoded_list}&status={encoded_list}"
        request = f"GET {path} HTTP/1.1\r\nHost: {THINGSPEAK_HOST}\r\nConnection: close\r\n\r\n"
        
        s.send(request.encode())
        response = s.recv(256).decode()
        s.close()
        
        if "HTTP/1.1 200 OK" in response:
            print(f"[ThingSpeak] Uploaded Count: {field1_count} | APs: {ap_list_str}")
            show_lcd(f"TS Sent: {field1_count} APs")
        else:
            print("[ThingSpeak] Server returned non-200 status.")
    except Exception as e:
        print(f"[ThingSpeak Exception] {e}")
        show_lcd("Upload Fail")'''

async def post_to_express(wlan, network_list):
    """Encodes complete telemetry dictionary into JSON and POSTs to Express server."""
    if not await connect_wifi(wlan):
        print("[Backend Error] Wi-Fi connection failed.")
        show_lcd("Wi-Fi Error")
        return

    show_lcd("Posting to API...")
    
    # 1. Build payload dictionary and serialize to JSON bytes
    payload_dict = {
        "device_id": "PicoW_JoyIT_Scanner",
        "count": len(network_list),
        "networks": network_list
    }
    payload_bytes = ujson.dumps(payload_dict).encode('utf-8')
    content_length = len(payload_bytes)

    # 2. Build HTTP headers using explicit '+' concatenation for MicroPython compatibility
    headers = (
        f"POST /api/scan HTTP/1.1\r\n" +
        f"Host: {SERVER_IP}:{SERVER_PORT}\r\n" +
        f"Content-Type: application/json\r\n" +
        f"Content-Length: {content_length}\r\n" +
        f"Connection: close\r\n\r\n"
    )

    try:
        addr = socket.getaddrinfo(SERVER_IP, SERVER_PORT)[0][-1]
        s = socket.socket()
        s.settimeout(5.0)
        s.connect(addr)
        
        # Send headers followed by raw JSON bytes
        s.send(headers.encode('utf-8') + payload_bytes)
        
        response = s.recv(256).decode('utf-8', 'ignore')
        s.close()
        
        if "200 OK" in response:
            print(f"[Express API] Successfully posted {len(network_list)} AP records.")
            show_lcd(f"API Sent: {len(network_list)} APs")
        else:
            print(f"[Express API Error] Response: {response[:50]}")
            show_lcd("API Rejected")
            
    except Exception as e:
        print(f"[Express API Exception] {e}")
        show_lcd("API Post Fail")

async def wifi_scan():
    """Performs continuous Wi-Fi scans and uploads count + SSID list."""
    wlan = network.WLAN(network.STA_IF)
    wlan.active(True)

    scan_count = 1

    while True:
        print(f"\n ===== Scan #{scan_count} =====")
        show_lcd(f"Scanning #{scan_count}")

        networks = wlan.scan()
        net_count = len(networks)
        
        ssid_list = []

        print(f"\nDiscovered {net_count} networks:\n")
        print(f"{'SSID':<22} | {'MAC Address (BSSID)':<17} | {'Channel':<7} | {'RSSI (dBm)':<8}")
        print("-" * 62)

        for net in networks:
            ssid_raw, bssid_raw, channel, rssi, authmode, hidden = net
            ssid = ssid_raw.decode('utf-8', 'ignore') if ssid_raw else "<Hidden>"
            mac_address = ":".join(f"{b:02x}" for b in bssid_raw)
            
            print(f"{ssid:<22} | {mac_address:<17} | {channel:<7} | {rssi:<8}")
            
            if ssid != "<Hidden>":
                ssid_list.append(ssid)

        # Create a truncated string of AP names (max 200 chars to stay under ThingSpeak limit)
        ap_summary_str = ",".join(ssid_list)[:200]
        
        scan_count += 1
        
        # Upload count + list
        try:
            await upload_thingspeak(wlan, net_count, ap_summary_str)
        except Exception as err:
            print(f"Skipping upload cycle due to error: {err}")
        
        print("\nNext scan in 3 seconds ...")
        await asyncio.sleep(3)

# ============================================================================
# 5. MAIN EVENT LOOP
# ============================================================================
async def main():
    await asyncio.gather(
        led_cycle(),
        wifi_scan()
    )

try:
    asyncio.run(main())
except KeyboardInterrupt:
    for j in range(num_leds):
        leds[j] = (0, 0, 0)
    leds.write()
    print("\nScanning stopped safely")
    show_lcd("Scan Stopped")