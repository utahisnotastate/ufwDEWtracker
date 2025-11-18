# /firmware/main.py
# ufwDEWtracker V1.0 - Forensic Logger with Hash Chain

import machine
import uos
import time
import mpu6050
import micropyGPS
import uhashlib
import ubinascii
from machine import Pin, SoftI2C, SPI, ADC, UART
from sdcard import SDCard

# --- CONFIG ---
# I2C (MPU6050)
I2C_SCL_PIN = 22
I2C_SDA_PIN = 21

# ADC (Note: Use ADC1 pins - G32-39, G36)
# JFET Electrometer Array
JFET_Q1_PIN = 34  # Front-Left
JFET_Q2_PIN = 35  # Front-Right
JFET_Q3_PIN = 32  # Back-Left
JFET_Q4_PIN = 33  # Back-Right

# Bio-Sensor
EMG_PIN = 36  # EMG Sensor (MyoWare or AD8232 OUT)

# Context Sensors (e.g., from a MyoWare 2.0 or for other use)
# These are just examples. We will log them for more data.
CONTEXT_ADC1_PIN = 39
CONTEXT_ADC2_PIN = 25  # ADC2 pin

# UART (GPS)
GPS_UART_NUM = 2
GPS_TX_PIN = 17
GPS_RX_PIN = 16

# SPI (SD Card)
SPI_SCK_PIN = 18
SPI_MOSI_PIN = 23
SPI_MISO_PIN = 19
SPI_CS_PIN = 5
SD_MOUNT_POINT = '/sd'

LOG_FILE = f"{SD_MOUNT_POINT}/forensic_log_dew.csv"
LOG_INTERVAL_MS = 50  # Log 20 times per second for high-res data

# --- Globals ---
i2c, mpu, gps_uart, sd = None, None, None, None
adcs = {}  # Dictionary to hold all our ADC objects
gps_parser = micropyGPS.MicropyGPS()


# --- Initialization ---
def init_all():
    global i2c, mpu, gps_uart, sd, adcs
    print("Initializing components V1.0...")

    try:
        # I2C
        i2c = SoftI2C(scl=Pin(I2C_SCL_PIN), sda=Pin(I2C_SDA_PIN))
        mpu = mpu6050.accel(i2c)
        print("MPU6050 (IMU) OK.")

        # Init ADCs (All 11dB attenuation for full 0-3.6V range)
        adc_pins = {
            "q1": JFET_Q1_PIN, "q2": JFET_Q2_PIN, "q3": JFET_Q3_PIN, "q4": JFET_Q4_PIN,
            "emg": EMG_PIN,
            "ctx1": CONTEXT_ADC1_PIN, "ctx2": CONTEXT_ADC2_PIN
        }
        for name, pin in adc_pins.items():
            try:
                adc = ADC(Pin(pin))
                adc.atten(ADC.ATTN_11DB)
                adcs[name] = adc
            except Exception as e:
                print(f"Failed to init ADC {name} on pin {pin}: {e}")
        print(f"ADC Sensors ({list(adcs.keys())}) OK.")

        # UART (GPS)
        gps_uart = UART(GPS_UART_NUM, 9600, tx=GPS_TX_PIN, rx=GPS_RX_PIN, timeout=10)
        print("GPS OK.")

        # SPI (SD Card)
        spi = SPI(1, 10000000, sck=Pin(SPI_SCK_PIN), mosi=Pin(SPI_MOSI_PIN), miso=Pin(SPI_MISO_PIN))
        sd = SDCard(spi, Pin(SPI_CS_PIN))
        uos.mount(sd, SD_MOUNT_POINT)
        print(f"SD card mounted at {SD_MOUNT_POINT}")

        # Check log file
        try:
            uos.stat(LOG_FILE)
        except OSError:
            with open(LOG_FILE, 'w') as f:
                f.write("timestamp,q1,q2,q3,q4,emg,ctx1,ctx2,"
                        "ax,ay,az,gx,gy,gz,lat,lon,alt,prev_hash\n")

        print("--- Init complete. Starting logger. ---")
        return True

    except Exception as e:
        print(f"Fatal init error: {e}")
        return False


# --- Helper Functions ---
def get_hash(data_string):
    sha = uhashlib.sha256(data_string.encode('utf-8'))
    return ubinascii.hexlify(sha.digest()).decode('utf-8')


def get_last_line(filepath):
    try:
        with open(filepath, 'r') as f:
            lines = f.readlines()
            if len(lines) > 1:
                return lines[-1].strip()
            else:
                return None
    except Exception:
        return None


def update_gps():
    if gps_uart.any():
        try:
            line = gps_uart.readline()
            if line: gps_parser.update(line.decode('utf-8'))
        except Exception:
            pass


def get_timestamp_ms():
    return time.ticks_ms()


# --- Main Loop ---
def run_logger():
    if not init_all(): return

    last_log_time = 0
    last_line = get_last_line(LOG_FILE)
    prev_hash = get_hash(last_line) if last_line else "0" * 64
    print(f"Resuming hash chain from: {prev_hash[:10]}...")

    log_buffer = []

    while True:
        try:
            current_time = time.ticks_ms()
            update_gps()

            if time.ticks_diff(current_time, last_log_time) >= LOG_INTERVAL_MS:
                last_log_time = current_time

                # --- 1. Get Sensor Snapshots ---
                ts = get_timestamp_ms()

                # Read ADC channels
                q1 = adcs.get("q1").read() if "q1" in adcs else 0
                q2 = adcs.get("q2").read() if "q2" in adcs else 0
                q3 = adcs.get("q3").read() if "q3" in adcs else 0
                q4 = adcs.get("q4").read() if "q4" in adcs else 0
                emg_val = adcs.get("emg").read() if "emg" in adcs else 0
                ctx1_val = adcs.get("ctx1").read() if "ctx1" in adcs else 0
                ctx2_val = adcs.get("ctx2").read() if "ctx2" in adcs else 0

                # Read IMU
                imu = mpu.get_values()
                a_x, a_y, a_z = imu["AcX"], imu["AcY"], imu["AcZ"]
                g_x, g_y, g_z = imu["GyX"], imu["GyY"], imu["GyZ"]

                # Get GPS
                lat, lon, alt = 0.0, 0.0, 0.0
                if gps_parser.fix_stat > 0:
                    lat, lon, alt = gps_parser.latitude, gps_parser.longitude, gps_parser.altitude

                # --- 2. Create Log Line & Hash ---
                log_line = (f"{ts},{q1},{q2},{q3},{q4},{emg_val},{ctx1_val},{ctx2_val},"
                            f"{a_x},{a_y},{a_z},{g_x},{g_y},{g_z},"
                            f"{lat:.6f},{lon:.6f},{alt:.1f},{prev_hash}")

                prev_hash = get_hash(log_line)  # Update hash for next loop
                log_buffer.append(log_line + "\n")

                # --- 3. Write to SD Card ---
                if len(log_buffer) >= 20:  # Write every 1 second (20 * 50ms)
                    with open(LOG_FILE, 'a') as f:
                        for line in log_buffer:
                            f.write(line)
                    log_buffer = []
                    print(f"LOG: Q1:{q1} EMG:{emg_val} GPS:{gps_parser.fix_stat}")

        except Exception as e:
            print(f"Main loop error: {e}")
            if log_buffer:
                with open(LOG_FILE, 'a') as f:
                    for line in log_buffer:
                        f.write(line)
            time.sleep(1)


# Run the logger
run_logger()
