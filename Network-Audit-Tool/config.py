# Network & Backend
WIFI_SSID = "YOUR_WIFI_SSID"      # Target Wi-Fi SSID
WIFI_PASS = "YOUR_WIFI_PASSWORD"  # Target Wi-Fi Password
SERVER_IP = "10.63.13.140"         # Laptop LAN IPv4 address
SERVER_PORT = 3000
DEVICE_ID = "PicoW_JoyIT_Scanner"

# LCD & SPI0 Pins
SPI_ID = 0
SPI_BAUD = 8000000
SPI_SCK = 18
SPI_MOSI = 19
SPI_MISO = 16
LCD_BL = 2
LCD_RST = 6
LCD_CE = 17
LCD_DC = 3

# NeoPixel LEDs
LED_PIN = 1
NUM_LEDS = 4
LED_SEQUENCE = [1, 3, 2, 0]

# ESP32 UART Bridge (Update to 12/13 after rewiring)
UART_ID = 0
UART_BAUD = 115200
UART_TX = 12
UART_RX = 13
UART_RXBUF = 2048

# Passive Sniffer Limits
MAX_SNIFFED_APS = 80
MAX_CLIENTS = 100

# MicroPython Authmode Lookup
AUTH_MODES = {
    0: "OPEN",
    1: "WEP",
    2: "WPA-PSK",
    3: "WPA2-PSK",
    4: "WPA/WPA2-PSK",
    5: "WPA2-ENT",
}