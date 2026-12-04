from machine import Pin, SPI
from neopixel import NeoPixel
import ST7735
import uasyncio as asyncio
import config

# LCD Setup
backlight = Pin(config.LCD_BL, Pin.OUT)
backlight.high()

spi = SPI(
    config.SPI_ID,
    baudrate=config.SPI_BAUD,
    polarity=0,
    phase=0,
    sck=Pin(config.SPI_SCK),
    mosi=Pin(config.SPI_MOSI),
    miso=Pin(config.SPI_MISO),
)

lcd = ST7735.ST7735(spi, rst=config.LCD_RST, ce=config.LCD_CE, dc=config.LCD_DC)
lcd.reset()
lcd.begin()

bg_color = lcd.rgb_to_565(0, 0, 0)
lcd.fill_screen(bg_color)

# NeoPixel Setup
leds = NeoPixel(Pin(config.LED_PIN, Pin.OUT), config.NUM_LEDS)
loading_color = (255, 255, 255)


def show_lcd(line1, line2=""):
    lcd.fill_screen(bg_color)
    lcd.p_string(10, 65, line1)
    if line2:
        lcd.p_string(10, 88, line2)


def set_color(rgb):
    global loading_color
    loading_color = rgb


def clear_leds():
    for j in range(config.NUM_LEDS):
        leds[j] = (0, 0, 0)
    leds.write()


async def led_cycle():
    """Continuously cycles NeoPixels in the background."""
    while True:
        for i in config.LED_SEQUENCE:
            for j in range(config.NUM_LEDS):
                leds[j] = (0, 0, 0)
            leds[i] = loading_color
            leds.write()
            await asyncio.sleep_ms(140)