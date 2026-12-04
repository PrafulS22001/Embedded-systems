from machine import Pin, SPI
from utime import sleep_ms
from neopixel import NeoPixel
import ST7735
import time
import network



# 1. Turn on TFT backlight (GP2)
backlight = Pin(2, Pin.OUT)
backlight.high()

# 2. Setup SPI0 (Joy-IT Explorer Pinout)
spi = SPI(
    0, 
    baudrate=8000000, 
    polarity=0, 
    phase=0, 
    sck=Pin(18), 
    mosi=Pin(19), 
    miso=Pin(16)
)

# 3. Initialize LCD driver (CS=GP17, DC=GP3, RES=GP6)
lcd = ST7735.ST7735(spi, rst=6, ce=17, dc=3)
lcd.reset()
lcd.begin()

# 4. Fill screen (Black = RGB 0, 0, 0)
bg_color = lcd.rgb_to_565(0, 0, 0)
lcd.fill_screen(bg_color)

# 5. Print text using your driver's p_string method
lcd.p_string(15, 80, "beginning scan...")



# GP1 is connected to the 4 onboard RGB LEDs
led_pin = Pin(1, Pin.OUT)
num_leds = 4
leds = NeoPixel(led_pin, num_leds)

# Remember: Joy-IT LEDs use (Green, Red, Blue) color order.
# This creates a bright cyan/blue loading color.
loading_color = (255, 255, 255)

print("Network scan started... Press Stop to cancel.")
# Define your custom order for LEDs here
custom_sequence = [1, 3, 2, 0]

# 1. Initialize the Wi-Fi interface in Station mode (STA_IF)
wlan = network.WLAN(network.STA_IF)
wlan.active(True)

scan_count = 1
print("Scanning for available Wi-Fi networks...")

try:
    while True:
        print(f"\n ===== Scan #{scan_count} =====")
        
        # 2. Perform an active 802.11 beacon scan
        # wlan.scan() returns a list of tuples:
        # (ssid, bssid, channel, rssi, authmode, hidden)
        networks = wlan.scan()

        print(f"\nDiscovered {len(networks)} networks:\n")
        print(f"{'SSID':<22} | {'MAC Address (BSSID)':<17} | {'Channel':<7} | {'RSSI (dBm)':<8}")
        print("-" * 62)

        # 3. Parse and display each network payload
        for net in networks:
            ssid_raw, bssid_raw, channel, rssi, authmode, hidden = net
            
            # Decode SSID bytes to string (handle hidden networks with blank SSIDs)
            ssid = ssid_raw.decode('utf-8', 'ignore') if ssid_raw else "<Hidden Network>"
            
            # Convert raw 6-byte BSSID into standard MAC hex string (e.g. AA:BB:CC:DD:EE:FF)
            mac_address = ":".join(f"{b:02x}" for b in bssid_raw)
            
            # Print formatted row to serial terminal
            print(f"{ssid:<22} | {mac_address:<17} | {channel:<7} | {rssi:<8}")
            
        scan_count += 1
        print("\n Next scan in 5 seconds...(CTRL + C to stop)")
        time.sleep(5)
        
        
except KeyboardInterrupt:
    print("\n Scanner stopped")
    

while True:
    for i in custom_sequence:
        # Turn all LEDs off
        for j in range(num_leds):
            leds[j] = (0, 0, 0)
        
        # Light up the LED specified by the current step in your list
        leds[i] = loading_color
        leds.write()
        
        sleep_ms(140)
