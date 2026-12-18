# WxPi & WxDash — Pico 2 W edition

An indoor environmental station for a Raspberry Pi Pico 2 W **with presoldered headers** and a 3.3 V-compatible, I²C BME680 breakout with presoldered headers.

## Before you start

- Use a USB *data* cable, four female-to-female 2.54 mm jumper wires, a computer, and a private 2.4 GHz Wi-Fi network.
- Download the stable Pico 2 W MicroPython UF2: https://micropython.org/download/RPI_PICO2_W/
- Install Thonny: https://thonny.org/
- Separately download **bme680.py** (floating-point MicroPython driver) from Robert Hammelrath's repository: https://github.com/robert-hh/BME680-Micropython/blob/master/bme680.py . Use the Download raw file button. The third-party driver is not bundled. Do not install an Adafruit CircuitPython or CPython driver instead.
- Disconnect power before connecting wires. Check your breakout's labels and manufacturer's voltage specifications.

| Pico signal | Physical pin (USB connector uppermost, component side up) | BME680 breakout |
|---|---:|---|
| GP0 / I2C0 SDA | 1 | SDA / SDI |
| GP1 / I2C0 SCL | 2 | SCL / SCK |
| GND | 3 | GND |
| 3V3 OUT | 36 | 3.3 V-compatible supply input, often VCC/VIN/3V3 |

Pin 36 is fifth down on the right. Pin 1 is top left, pin 2 second left, pin 3 third left. Do not connect the breakout to VBUS (5 V). If your breakout exposes CS/SDO, follow its I²C-mode configuration instructions.

## Install

1. With USB disconnected, hold BOOTSEL while plugging the Pico into your computer. Release once the RP2350 drive appears.
2. Copy the Pico 2 W UF2 file to that drive. It will disappear when the board reboots.
3. In Thonny, choose **MicroPython (Raspberry Pi Pico)** and its USB port under Run → Configure interpreter (or the interpreter selector).
4. Verify the Shell displays `>>>`. Use View → Files to access **Raspberry Pi Pico**. That filesystem, not the BOOTSEL drive, is where program files belong.
5. Upload the downloaded `bme680.py` to the Pico root. Open `sensor_test.py` on your computer in Thonny and run it (F5). Expect 0x76 or 0x77 and five sets of readings. Do not copy the test script as main.py.
6. Edit `config.py` on your computer. Set your Wi-Fi name, password and station name, preserving quotation marks. Use a private 2.4 GHz network. If your password contains a backslash or quote, escape it appropriately in Python.
7. Upload `config.py`, `wxcore.py`, and `index.html` to the root of the Pico. Upload `main.py` **last**. The five required files on the device are now bme680.py, config.py, wxcore.py, index.html and main.py.
8. Unplug/replug USB (or use Thonny Stop/Restart and Ctrl+D in the Shell). Watch the Shell for the station's actual URL, e.g. http://192.168.1.42 . Open that HTTP address in a browser on the same private network.
9. Allow five minutes for the gas sensor warm-up exclusion. An NTP sync enables archival; if it fails, live readings continue. After the next five-minute UTC boundary, download the archive CSV. The experimental score needs at least 288 qualifying five-minute gas averages (about 24 hours of observations, potentially longer).
10. For ongoing use, the Pico can run from USB wall power. Keep it and the sensor dry, ventilated and away from sources of heat. Do not put it outdoors without engineering an appropriate enclosure. Reserve the board's IP address in your router if desired.

## Files and operation

- `config.py`: private Wi-Fi and settings.
- `sensor_test.py`: manual one-off test (not needed for normal operation).
- `wxcore.py`: preallocated six-hour buffer and aggregate statistics.
- `main.py`: I²C sampling, Wi-Fi reconnect, NTP, local server, archive rotation.
- `index.html`: fully local HTML/CSS/JavaScript dashboard. Open on a computer directly to see an explicitly labeled simulated demo; when served by the Pico it uses actual data.
- `bme680.py`: separate upstream driver.
- `wxday_<UTC-day-number>.csv`: created automatically, not needed for setup.

Endpoints: `/` (dashboard), `/api/status` (JSON), `/api/live.csv` (age-based readings), `/archive.csv` (download all retained five-minute rows with header). The archive stores UTC epoch seconds and sample counts, averages, minima and maxima per physical metric. The browser converts timestamps to its local clock. Live timestamps are approximate, reconstructed from sample ages and browser time.

The default configuration records every 15 seconds, six hours in RAM (around 35 KB of raw numeric history), and up to seven UTC calendar days on flash if the clock is synchronized. Data older than the seven-day calendar window is deleted when a new archive bucket is saved. Download archives regularly for a longer record; adjacent downloads overlap, so deduplicate by unix_utc. The latest incomplete bucket and live history may disappear on power loss. The archive is not a backup; an unexpected shutdown may damage the newest row. Internet is not needed for dashboard pages but the default clock synchronization requires access to NTP. Flash writes are limited to completed five-minute intervals, not every observation.

The score is a heuristic based on gas resistance relative to the recent 95th percentile of qualifying five-minute means (75% weight) and RH proximity to 40% (25%). No reference means no score. It is not Bosch BSEC, a regulatory AQI, a gas concentration, an alarm or a health assessment. Higher raw resistance often accompanies lower levels of reducing gases, but sensor response also depends on humidity and other factors. The internal Pico temperature is approximate, not ambient. Derived archive values use averaged inputs, so they are not necessarily averages of calculated values.

## Troubleshooting and maintenance

- No drive: use a data cable and hold BOOTSEL while plugging in.
- No REPL: select MicroPython (Raspberry Pi Pico) and the correct serial port in Thonny.
- No I²C device: unplug first; recheck pins, 3.3 V compatibility, wiring, I²C mode, and address. Test again.
- No URL: check spelling/credentials, 2.4 GHz Wi-Fi and WPA2-compatible settings. Guest/client isolation can prevent access. Do not expose port 80 to the internet or use port forwarding. The local HTTP server has no authentication or encryption.
- No archive: inspect the clock-sync status; NTP may be blocked, or the first five-minute period has not completed. Live plots do not need NTP.
- No gas or relative score: five-minute warm-up and baseline collection are intentional. The score may take longer than one day if readings are missing.
- For editing, interrupt main.py with Ctrl+C or the red Stop button in Thonny. Restart after changes. Back up archives before re-flashing or deleting files.

## Validation status

Project logic was checked off-device with syntax and simulated input tests. A physical Pico 2 W/BME680 test is still required before publication; use sensor_test.py, verify live values and archive persistence across reset, and check the dashboard with the actual hardware.
