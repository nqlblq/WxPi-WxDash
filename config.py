# Edit on your computer before copying to your Pico.
# Keep this file private after adding your real password.
WIFI_SSID = "YOUR_2_4_GHZ_WIFI_NAME"
WIFI_PASSWORD = "YOUR_WIFI_PASSWORD"
STATION_NAME = "My WxPi"
SDA_PIN = 0
SCL_PIN = 1
# None automatically finds 0x76 or 0x77; change if both are present.
BME_ADDRESS = None
SAMPLE_SECONDS = 15
GAS_WARMUP_SECONDS = 300
# Up to seven UTC calendar days; download CSV regularly for a longer record.
ARCHIVE_DAYS = 7
# Internet access is only needed for initial NTP clock synchronization.
NTP_HOST = "pool.ntp.org"
