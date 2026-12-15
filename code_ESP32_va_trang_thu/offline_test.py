import time
from machine import Pin


leds = [
    ("red", Pin(18, Pin.OUT, value=0)),
    ("green", Pin(22, Pin.OUT, value=0)),
    ("yellow", Pin(19, Pin.OUT, value=0)),
    ("blue", Pin(23, Pin.OUT, value=0)),
]
print("Offline GPIO test started")

while True:
    for color, led in leds:
        led.value(1)
        print("LED", color, "GPIO", led)
        time.sleep_ms(500)
        led.value(0)

    time.sleep(2)
