import uasyncio as asyncio
import network
import time
from machine import Pin, I2C, SPI
import ST7735  # Ensure ST7735.py is saved in the Pico W root directory

# ============================================================================
# 1. NETWORK & SCAN CONFIGURATION
# ============================================================================
WIFI_SSID = "YOUR_WIFI_SSID"      # Target Wi-Fi SSID
WIFI_PASS = "YOUR_WIFI_PASSWORD"  # Target Wi-Fi Password

START_IP = 1                      # Subnet sweep range start host (.1)
END_IP = 30                       # Subnet sweep range end host (.30)

# Target ports to audit per discovered device
TARGET_PORTS = [22, 80, 443, 1883, 8080]
PROBE_TIMEOUT = 0.25              # Socket connection timeout in seconds

# ============================================================================
# 2. JOY-IT EXPLORER BOARD HARDWARE INITIALIZATION
# ============================================================================
# Joy-IT Onboard I2C Header: SDA = GP4, SCL = GP5
i2c = I2C(0, scl=Pin(5), sda=Pin(4))
oled = ST7735.ST7735(128, 64, i2c)

# Joy-IT Onboard Pushbutton (Bottom button = GP14)
# Note: Joy-IT buttons use active-HIGH or active-LOW depending on jumper configuration.
# Standard Pin.PULL_DOWN with active-HIGH check handles standard button setups.
btn_action = Pin(10, Pin.IN, Pin.PULL_DOWN)

# Scanning Indicator LED (External LED on breadboard GP18 or onboard indicator pin)
led_scan = Pin(18, Pin.OUT)

# Global execution latch to allow non-blocking cancellation
is_scanning = False

# ============================================================================
# 3. OLED DISPLAY HELPER RENDERER
# ============================================================================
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
lcd.p_string(15, 80, "beginning scan...")                                # Flush frame buffer to OLED screen

# ============================================================================
# 4. WI-FI INITIALIZATION
# ============================================================================
async def connect_wifi():
    """Connects the Pico W to local Wi-Fi and returns assigned local IP."""
    wlan = network.WLAN(network.STA_IF)
    wlan.active(True)
    
    if not wlan.isconnected():
        display_status("WI-FI CONNECT", "Connecting...", WIFI_SSID)
        wlan.connect(WIFI_SSID, WIFI_PASS)
        
        # Poll connection with a 15-second timeout
        for _ in range(30):
            if wlan.isconnected():
                break
            await asyncio.sleep_ms(500)
            
    if wlan.isconnected():
        local_ip = wlan.ifconfig()[0]  # Extract assigned IP (e.g., '192.168.1.50')
        display_status("JOY-IT READY", f"IP:{local_ip}", "Press BTN14 Scan")
        return local_ip
    else:
        display_status("WI-FI ERROR", "Connect Failed", "Check Wi-Fi Config")
        return None

# ============================================================================
# 5. NETWORK & PORT SWEEP ENGINE
# ============================================================================
async def probe_port(ip, port, timeout_sec=PROBE_TIMEOUT):
    """Attempts an async TCP handshake to verify if a port is open."""
    try:
        _, writer = await asyncio.wait_for(
            asyncio.open_connection(ip, port), 
            timeout=timeout_sec
        )
        writer.close()
        await writer.wait_closed()
        return True
    except:
        return False

async def run_network_audit(subnet_prefix):
    """
    Executes a 2-stage sweep across the local subnet and probes defined service ports.
    Flashes indicator LED during operation and updates OLED status.
    """
    global is_scanning
    is_scanning = True
    led_scan.value(1)  # Turn ON scanning indicator LED
    
    total_hosts_found = 0
    total_ports_found = 0
    
    display_status("AUDIT STARTED", f"Sub: {subnet_prefix}.x", "Sweeping net...")
    await asyncio.sleep(1)
    
    for host_num in range(START_IP, END_IP + 1):
        if not is_scanning:
            break  # Abort sweep if button pressed again
            
        ip = f"{subnet_prefix}.{host_num}"
        display_status("SWEEPING...", f"Target: .{host_num}", f"Hosts Found: {total_hosts_found}")
        
        open_ports = []
        for port in TARGET_PORTS:
            if not is_scanning:
                break
                
            if await probe_port(ip, port):
                open_ports.append(port)
                
            await asyncio.sleep_ms(5)  # Yield execution back to event loop
            
        # Log and display device hit if any port answered
        if open_ports:
            total_hosts_found += 1
            total_ports_found += len(open_ports)
            ports_str = ",".join(str(p) for p in open_ports)
            
            # Print structured serial log over