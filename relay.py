from machine import Pin


RELAY_PIN = 22

# Safe state on boot.
relay_pin = Pin(RELAY_PIN, Pin.OUT, value=0)


def relay_on():
    relay_pin.on()


def relay_off():
    relay_pin.off()
