"""WxPi: Wi-Fi weather logger and local HTTP server for Pico 2 W."""
import time
import machine
import network
import socket
import os
import gc
import json
from machine import Pin, I2C, ADC
from bme680 import BME680_I2C
import config as cfg
from wxcore import Ring, Bucket, LIVE_HEADER, ARCHIVE_HEADER, valid

SAMPLE = max(10, int(cfg.SAMPLE_SECONDS))
DAYS = max(1, min(7, int(cfg.ARCHIVE_DAYS)))
ring = Ring(21600 // SAMPLE + 1)
adc = ADC(4)
i2c = I2C(0, sda=Pin(cfg.SDA_PIN), scl=Pin(cfg.SCL_PIN), freq=100000)
sensor = None
sensor_start = 0
last_error = ""
last_sample = None
bucket = None
saved_bucket = None
clock_ok = False
# Keep uptime across ticks_ms wraparound (loop updates frequently).
last_tick = time.ticks_ms()
elapsed_ms = 0
epoch_offset = 946684800 if time.gmtime(0)[0] == 2000 else 0

def uptime():
    global last_tick, elapsed_ms
    tick = time.ticks_ms()
    elapsed_ms += time.ticks_diff(tick, last_tick)
    last_tick = tick
    return elapsed_ms // 1000

def unix_now():
    return int(time.time()) + epoch_offset

def archive_names():
    names = []
    for name in os.listdir():
        if name.startswith("wxday_") and name.endswith(".csv"):
            day = name[6:-4]
            if day.isdigit():
                names.append((int(day), name))
    return sorted(names)

def trim_archive(day):
    for d, name in archive_names():
        if d < day - DAYS + 1:
            os.remove(name)

def load_saved_bucket():
    # Find newest complete row from bounded daily files.
    for _, name in reversed(archive_names()):
        latest = None
        with open(name, "r") as f:
            for line in f:
                fields = line.strip().split(",")
                if len(fields) == len(ARCHIVE_HEADER.strip().split(",")):
                    try:
                        stamp = int(fields[0])
                        if latest is None or stamp > latest:
                            latest = stamp
                    except ValueError:
                        pass
        if latest is not None:
            return latest
    return None

def save_bucket(b):
    global saved_bucket
    if b.samples == 0 or (saved_bucket is not None and b.start <= saved_bucket):
        return
    day = b.start // 86400
    name = "wxday_%d.csv" % day
    # Each daily file contains only data rows; export inserts one header.
    # A newline before every row separates any truncated last line after power loss.
    with open(name, "a") as f:
        f.write("\n" + b.row())
    saved_bucket = b.start
    trim_archive(day)
    print("Archived UTC bucket", b.start, "samples", b.samples)

def ensure_sensor(now):
    global sensor, sensor_start
    if sensor is not None:
        return
    addresses = i2c.scan()
    addr = cfg.BME_ADDRESS
    if addr is None:
        addr = next((a for a in (0x77, 0x76) if a in addresses), None)
    if addr not in (0x76, 0x77) or addr not in addresses:
        raise OSError("BME680 not found at 0x76 or 0x77")
    sensor = BME680_I2C(i2c, address=addr)
    sensor_start = now
    print("BME680 found at", hex(addr))

def collect(now):
    global sensor, last_error, last_sample, bucket
    try:
        ensure_sensor(now)
        t = sensor.temperature
        rh = sensor.humidity
        p = sensor.pressure
        gas = sensor.gas / 1000
        if not (-40 <= t <= 85 and 0 <= rh <= 100 and 300 <= p <= 1100):
            raise ValueError("Unexpected weather sensor reading")
        if now - sensor_start < cfg.GAS_WARMUP_SECONDS or not valid(gas) or gas <= 0:
            gas = None
        # Nominal on-chip ADC relationship; not a calibrated air temperature.
        v = adc.read_u16() * 3.3 / 65535
        die = 27 - (v - 0.706) / 0.001721
        readings = (t, rh, p, gas, die)
        ring.add(now, readings)
        last_sample = now
        last_error = ""
        print("Sample:", readings)
    except Exception as e:
        last_error = str(e)
        sensor = None
        print("Sensor error:", e)
        return

    if clock_ok:
        start = unix_now() // 300 * 300
        try:
            if bucket is None:
                bucket = Bucket(start)
            if start != bucket.start:
                # Backwards clock movement: discard the unfinished bucket.
                if start > bucket.start:
                    save_bucket(bucket)
                bucket = Bucket(start)
            bucket.add(readings)
        except OSError as e:
            last_error = "Archive write: " + str(e)
            print(last_error)

def sync_clock():
    global clock_ok, saved_bucket
    try:
        import ntptime
        ntptime.host = cfg.NTP_HOST
        ntptime.settime()
        if time.gmtime()[0] < 2024:
            raise ValueError("Invalid RTC date")
        clock_ok = True
        trim_archive(unix_now() // 86400)
        saved_bucket = load_saved_bucket()
        print("UTC clock synchronized; archive enabled")
    except Exception as e:
        print("Clock/archive setup:", e)
        clock_ok = False

def headers(client, status, mime, extra=""):
    client.sendall(("HTTP/1.0 %s\r\nContent-Type: %s\r\n"
                    "Cache-Control: no-store\r\nConnection: close\r\n%s\r\n"
                    % (status, mime, extra)).encode())

def send_lines(client, lines):
    # Stream small chunks rather than build a giant JSON array on the Pico.
    chunk = ""
    for line in lines:
        chunk += line
        if len(chunk) >= 1024:
            client.sendall(chunk.encode())
            chunk = ""
    if chunk:
        client.sendall(chunk.encode())

def archived_rows():
    yield ARCHIVE_HEADER
    expected = len(ARCHIVE_HEADER.strip().split(","))
    for _, name in archive_names():
        with open(name, "r") as f:
            for line in f:
                fields = line.strip().split(",")
                if len(fields) == expected and fields[0].isdigit() and fields[1].isdigit():
                    yield line.strip() + "\n"

def serve(client):
    client.settimeout(2)
    request = b""
    while b"\r\n\r\n" not in request and len(request) < 4096:
        data = client.recv(512)
        if not data:
            return
        request += data
    fields = request.split(b"\r\n", 1)[0].split()
    if len(fields) != 3 or fields[0] != b"GET":
        headers(client, "405 Method Not Allowed", "text/plain")
        return
    path = fields[1].split(b"?", 1)[0]
    if path == b"/":
        with open("index.html", "rb") as f:
            headers(client, "200 OK", "text/html; charset=utf-8")
            while True:
                data = f.read(1024)
                if not data:
                    break
                client.sendall(data)
    elif path == b"/api/live.csv":
        headers(client, "200 OK", "text/csv")
        client.sendall(LIVE_HEADER.encode())
        send_lines(client, ring.rows(uptime()))
    elif path == b"/api/status":
        now = uptime()
        headers(client, "200 OK", "application/json")
        client.sendall(json.dumps({
            "station": cfg.STATION_NAME,
            "sample_seconds": SAMPLE,
            "uptime_s": now,
            "clock_synced": clock_ok,
            "archive_days": DAYS,
            "last_sample_age_s": None if last_sample is None else now - last_sample,
            "error": last_error
        }).encode())
    elif path == b"/archive.csv":
        headers(client, "200 OK", "text/csv",
                "Content-Disposition: attachment; filename=wxpi_archive.csv\r\n")
        send_lines(client, archived_rows())
    else:
        headers(client, "404 Not Found", "text/plain")
        client.sendall(b"Not found")

def listener():
    s = socket.socket()
    s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    s.bind(("0.0.0.0", 80))
    s.listen(3)
    s.settimeout(0.2)
    return s

def run():
    global bucket
    wlan = network.WLAN(network.STA_IF)
    wlan.active(True)
    server = None
    last_connect = -60
    last_ntp = -60
    next_sample = 0
    print("WxPi starting. Press Ctrl+C in Thonny to stop.")
    try:
        while True:
            now = uptime()
            if now >= next_sample:
                collect(now)
                next_sample = now + SAMPLE
                gc.collect()
            if not wlan.isconnected():
                if server is not None:
                    server.close()
                    server = None
                if now - last_connect >= 30:
                    last_connect = now
                    print("Connecting to Wi-Fi...")
                    try:
                        wlan.disconnect()
                        wlan.connect(cfg.WIFI_SSID, cfg.WIFI_PASSWORD)
                    except OSError as e:
                        print("Wi-Fi:", e)
                time.sleep_ms(200)
                continue
            if server is None:
                try:
                    server = listener()
                    print("WxDash:", "http://" + wlan.ifconfig()[0])
                except OSError as e:
                    print("Server:", e)
                    time.sleep_ms(500)
                    continue
            if not clock_ok and now - last_ntp >= 60:
                last_ntp = now
                sync_clock()
            try:
                client, address = server.accept()
            except OSError:
                continue
            try:
                serve(client)
            except (OSError, ValueError, MemoryError) as e:
                print("HTTP:", e)
            finally:
                client.close()
    finally:
        if server is not None:
            server.close()
        print("WxPi stopped; incomplete archive bucket is in RAM only.")

if __name__ == "__main__":
    run()
