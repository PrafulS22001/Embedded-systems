from machine import Pin
import utime

led = machine.Pin("LED", machine.Pin.OUT)

while True:
    led.value(True) 	# turn on the LED
    utime.sleep(1) 		# wait for one second
    led.value(False) 	# turn off the LED
    utime.value(1) 		# wait for one second