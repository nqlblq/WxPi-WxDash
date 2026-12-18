# Run this in Thonny before copying main.py onto the Pico.
from machine import Pin, I2C
from bme680 import BME680_I2C
import time

i2c = I2C(0, sda=Pin(0), scl=Pin(1), freq=100000)
addresses = i2c.scan()
print("I2C devices:", [hex(a) for a in addresses])
address = next((a for a in (0x77, 0x76) if a in addresses), None)
if address is None:
    raise OSError("BME680 not found; check wiring")
sensor = BME680_I2C(i2c, address=address)
for _ in range(5):
    print("Temperature %.2f F | RH %.2f %% | Pressure %.2f hPa | Gas %.2f kOhm"
          % (sensor.temperature * 1.8 + 32, sensor.humidity, sensor.pressure,
             sensor.gas / 1000))
    time.sleep(3)
