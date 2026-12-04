from machine import Pin, SPI
from neopixel import NeoPixel
import ST7735
import network
import uasyncio as asyncio
import usocket as socket
import ujson

# 1. HARDWARE & DISPLAY SETUP
# Turn on TFT backlight (GP2)
backlight = Pin(2, Pin.OUT)
backlight.high()

# Setup SPI0 (Joy-IT Explorer Pinout)
spi = SPI(
    0, 
    baudrate=8000000, 
    polarity=0, 
    phase=0, 
    sck=Pin(18), 
    mosi=Pin(19), 
    miso=Pin(16)
)

# Initialize LCD driver (CS=GP17, DC=GP3, RES=GP6)
lcd = ST7735.ST7735(spi, rst=6, ce=17, dc=3)
lcd.reset()
lcd.begin()

# Fill screen (Black = RGB 0, 0, 0)
bg_color = lcd.rgb_to_565(255, 255, 255)
lcd.fill_screen(bg_color)

def show_lcd(msg):
    lcd.fill_screen(bg_color)
    lcd.p_string(15,80, msg)
    
show_lcd("Initializing...")

# 2. NEOPIXEL LED SETUP
led_pin = Pin(1, Pin.OUT)
num_leds = 4
leds = NeoPixel(led_pin, num_leds)

# Joy-IT NeoPixel Color: (Green, Red, Blue)
loading_color = (255, 255, 255)
custom_sequence = [1, 3, 2, 0]  # Moved outside comment block

# Thingspeak & Network Initialization ##

WIFI_SSID = "YOUR_WIFI_SSID"      # Target Wi-Fi SSID
WIFI_PASS = "YOUR_WIFI_PASSWORD"  # Target Wi-Fi Password

SERVER_IP = "192.168.1.100"
SERVER_PORT = 3000

# ASYNC TASKS
## Led Cycle Function ##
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


## Wi-fi Connection Initialization ##
async def wifi_connect(wlan):
    if not wlan.isconnected():
        print("Connecting to Wi-Fi Network...")
        show_lcd("Joining Wi-fi...")
        wlan.connect(WIFI_SSID, WIFI_PASS)
        
        for _ in range(20):
            if wlan.isconnected():
                break
            await asyncio.sleep_ms(500)
            
    return wlan.isconnected()
                
        
async def post_to_express(wlan, network_list):
    """Encodes complete telemetry dictionary into JSON and POSTs to Express server."""
    if not await wifi_connect(wlan):
        print("[Backend Error] Wi-Fi connection failed.")
        show_lcd("Wi-Fi Error")
        return
    
    await asyncio.sleep_ms(500)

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

    s = None
    try:
        addr = (SERVER_IP, SERVER_PORT)
        s = socket.socket()
        s.connect(addr)
        s.settimeout(5.0)
        
        # Send headers followed by raw JSON bytes
        s.sendall(headers.encode('utf-8'))
        s.sendall(payload_bytes)
        
        response = s.recv(256).decode('utf-8', 'ignore')
        
        if "200 OK" in response:
            print(f"[Express API] Successfully posted {len(network_list)} AP records.")
            show_lcd(f"API Sent: {len(network_list)} APs")
        else:
            print(f"[Express API Error] Response: {response[:50]}")
            show_lcd("API Rejected")
            
    except Exception as e:
        print(f"[Express API Exception] {e}")
        show_lcd("API Post Fail")
    finally:
        if s:
            s.close()
            
## Wi-fi Scan Function ##
async def wifi_scan():
    wlan = network.WLAN(network.STA_IF)
    wlan.active(True)

    print("Initializing network connection...")
    await wifi_connect(wlan)

    scan_count = 1
    print("Scanning for available Wi-Fi networks...")
    show_lcd(f"Scanning #{scan_count}")

    while True:
        print(f"\n ===== Scan #{scan_count} =====")
            
        # Non-blocking scan call
        networks = wlan.scan()
        network_list = []

        print(f"\nDiscovered {len(networks)} networks:\n")
        print(f"{'SSID':<22} | {'MAC Address (BSSID)':<17} | {'Channel':<7} | {'RSSI (dBm)':<8}")
        print("-" * 62)

        for net in networks:
            ssid_raw, bssid_raw, channel, rssi, authmode, hidden = net
            ssid = ssid_raw.decode('utf-8', 'ignore') if ssid_raw else "<Hidden Network>"
            mac_address = ":".join(f"{b:02x}" for b in bssid_raw)
            print(f"{ssid:<22} | {mac_address:<17} | {channel:<7} | {rssi:<8}")
            
            network_list.append({
                'ssid': ssid,
                'mac': mac_address,
                'channel': channel,
                'rssi': rssi,
                'hidden': bool(hidden)
            })
            
        scan_count += 1
        
        try:
            await post_to_express(wlan, network_list)
        except Exception as err:
            print(f"Skipping upload cycle: {err}")
        
        # Non-blocking 3 second sleep keeps the LED task spinning
        print("\n Waiting for next scan... (3) seconds)")
        await asyncio.sleep(3)


'''async def upload_thingspeak(wlan, field1_val):
    """Sends scan metrics to ThingSpeak via native socket HTTP GET."""
    if not await connect_wifi(wlan):
        print("[ThingSpeak Error] Wi-Fi connection failed. Skipping upload.")
        show_lcd("Wi-Fi Error")
        return

    lcd.p_string("Posting Data...")
    try:
        # Resolve server IP address
        addr = socket.getaddrinfo(THINGSPEAK_HOST, 80)[0][-1]
        s = socket.socket()
        s.settimeout(5.0)
        s.connect(addr)
        
        # Build raw HTTP GET request
        path = f"/update?api_key={THINGSPEAK_KEY}&field1={field1_val}"
        request = f"GET {path} HTTP/1.1\r\nHost: {THINGSPEAK_HOST}\r\nConnection: close\r\n\r\n"
        s.send(request.encode())
        
        # Read response frame
        response = s.recv(256).decode()
        s.close()
        
        if "HTTP/1.1 200 OK" in response:
            print(f"[ThingSpeak] Data posted successfully (Count: {field1_val})")
            show_lcd(f"TS Sent: {field1_val}")
        else:
            print("[ThingSpeak] Server returned non-200 status.")
    except Exception as e:
        print(f"[ThingSpeak Exception] {e}")
        show_lcd("Upload Fail")'''        
    

## Main Function ##
async def main():
    await asyncio.gather(
        led_cycle(),
        wifi_scan()
    )

try:
    asyncio.run(main())
except KeyboardInterrupt:
    # Clear LEDs on exit
    for j in range(num_leds):
        leds[j] = (0, 0, 0)
    leds.write()
    print("\n Scanning stopped safely")
    lcd.p_string(15, 80, "Scanning stopped")