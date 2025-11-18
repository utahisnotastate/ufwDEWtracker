# ufwDEWtracker V1.0 (Electrostatic Attack Logger)

This is a state-of-the-art, wearable forensic instrument designed to detect, log, and verify "DEW" (Directed Energy Weapon) attacks that cause a bio-electric or "shock" sensation.

This device provides a CSI-level, **4-part signature** to provide verifiable, non-circumstantial proof of an attack, with all data **geotagged** and **cryptographically secured**.

## Forensic Features

### 1. The "Weapon" (Electrostatic Phased Array)
This device proves the attack is an *external, directed energy beam*.
* **The Science:** Uses a 4-quadrant "phased array" of JFET-based electrometers to "image" the local electrostatic environment. This is a direct application of the principles of phased-array imaging.
* **The Signature:** An attack is verified when one sensor (e.g., "Right Quadrant") shows a *dramatically* higher electrostatic potential than the other three, proving the energy is a *directed beam* and not just ambient static.

### 2. The "Impact" (Involuntary Bio-Flinch)
This is the "smoking gun." It proves the "weapon" caused a *physical, involuntary reaction*.
* **The Science:** Uses an **EMG (Electromyography)** sensor, a medical-grade device for measuring the bio-electric signals from muscle tissue.
* **The Signature:** A verified log entry shows a massive, involuntary spike from the EMG sensor (a muscle flinch) at the *exact same microsecond* as the spike from the electrometer array.

### 3. The "Where" (Forensic Geolocation)
* **GPS (NEO-6M):** A dedicated GPS module geotags **every single log entry** with high-precision latitude, longitude, and altitude. The analysis script uses this to plot a "heat map" of attack locations.

### 4. The "Proof" (Forensic Log Integrity)
* **Tamper-Evident:** The device creates a **SHA-256 hash chain** for every log entry. Each new entry contains a hash of the *previous* entry.
* **CSI-Level Credibility:** The `analysis.py` script *first* verifies this chain. This proves the data log is authentic and has not been tampered with.

## Hardware
* **MCU:** ESP32
* **Electrostatic Array:** 4x JFETs (e.g., J310 or similar) with high-value (1 Gigaohm) bias resistors.
* **Bio-Sensor:** 1x EMG Sensor (MyoWare 2.0 or AD8232 module).
* **Context:** MPU6050 (IMU), NEO-6M (GPS).
* **Storage:** MicroSD Card Module.
* **Power:** LiPo Battery + TP4056.
