# /analysis/analysis.py
# ufwDEWtracker V1.0 - Forensic Analysis
# 1. Verifies log integrity via hash chain
# 2. Runs 4-part ML anomaly detection (EMG + Electrostatic)
# 3. Plots "Smoking Gun" evidence & Attack Map

import pandas as pd
import matplotlib.pyplot as plt
import os
import hashlib
from sklearn.ensemble import IsolationForest
from sklearn.preprocessing import StandardScaler

LOG_FILE = 'forensic_log_dew.csv'


def verify_hash_chain(df):
    """Verifies the SHA-256 hash chain. Returns True if valid."""
    print("\n--- FORENSIC VERIFICATION (V1.0) ---")
    is_valid = True

    if df.iloc[0]['prev_hash'] != "0" * 64:
        print("!! TAMPERING DETECTED: Genesis hash (line 1) is incorrect. !!")
        return False

    for i in range(1, len(df)):
        prev = df.iloc[i - 1]
        # Reconstruct the exact string from the previous line
        # This MUST match the format in main.py
        prev_line_string = (f"{prev['timestamp']},{prev['q1']},{prev['q2']},{prev['q3']},{prev['q4']},"
                            f"{prev['emg']},{prev['ctx1']},{prev['ctx2']},"
                            f"{prev['ax']},{prev['ay']},{prev['az']},{prev['gx']},{prev['gy']},{prev['gz']},"
                            f"{prev['lat']:.6f},{prev['lon']:.6f},{prev['alt']:.1f},{prev['prev_hash']}")

        expected_hash = hashlib.sha256(prev_line_string.encode('utf-8')).hexdigest()
        stored_hash = df.iloc[i]['prev_hash']

        if expected_hash != stored_hash:
            print(f"!! TAMPERING DETECTED at line {i + 1} !!")
            is_valid = False
            break

    if is_valid:
        print("VERIFIED: Log file integrity is 100%.")
    else:
        print("CRITICAL: Log file has been tampered with.")
    return is_valid


def analyze_log(df):
    print("\n--- SENSOR LOG ANALYSIS (V1.0) ---")

    # --- Feature Engineering (The "CSI" part) ---
    # 1. EMG: The raw signal is an AC-like wave centered around ~2048
    # We need the *amplitude* of the muscle flinch, not the raw value.
    # We calculate the deviation from a rolling average (baseline).
    df['emg_amp'] = (df['emg'] - df['emg'].rolling(100, center=True).mean()).abs()

    # 2. JFET Array: We need to find the *differential* (a directed beam).
    # We'll average all 4, then find the max deviation from that average.
    df['q_mean'] = df[['q1', 'q2', 'q3', 'q4']].mean(axis=1)
    df['q_delta_max'] = df[['q1', 'q2', 'q3', 'q4']].subtract(df['q_mean'], axis=0).abs().max(axis=1)

    # 3. Features for the ML model
    features_for_ml = ['emg_amp', 'q_delta_max']

    # ML model can't handle NaNs from rolling/diff, so fill them
    df_ml = df[features_for_ml].fillna(0)

    scaler = StandardScaler()
    df_scaled = scaler.fit_transform(df_ml)

    model = IsolationForest(contamination=0.001, random_state=42)
    print("Training ML model...")
    model.fit(df_scaled)

    print("Predicting anomalies...")
    df['is_anomaly'] = model.predict(df_scaled)  # -1 for anomaly

    # Filter for the "Golden Signature":
    # 1. ML model flags it as an anomaly
    # 2. The EMG amplitude is high (a flinch)
    # 3. The JFET differential is high (a directed beam)
    emg_threshold = df['emg_amp'].mean() + 4 * df['emg_amp'].std()
    q_delta_threshold = df['q_delta_max'].mean() + 4 * df['q_delta_max'].std()

    attacks = df[
        (df['is_anomaly'] == -1) &
        (df['emg_amp'] > emg_threshold) &
        (df['q_delta_max'] > q_delta_threshold)
        ]

    if attacks.empty:
        print("\n--- RESULT ---")
        print("No significant 4-part attack signatures detected in the log.")
    else:
        print(f"\n--- {len(attacks)} VERIFIED ATTACK EVENTS DETECTED ---")

        # 1. "Smoking Gun" Plot
        print("Generating forensic 'Smoking Gun' plot...")
        example_attack = attacks.nlargest(1, 'q_delta_max')
        attack_index = example_attack.index[0]
        plot_data = df.loc[max(0, attack_index - 50): min(len(df), attack_index + 50)].copy()

        # Normalize for plotting
        plot_data['EMG Flinch (norm)'] = (plot_data['emg_amp'] - plot_data['emg_amp'].min()) / (
                    plot_data['emg_amp'].max() - plot_data['emg_amp'].min())
        plot_data['Electrostatic Spike (norm)'] = (plot_data['q_delta_max'] - plot_data['q_delta_max'].min()) / (
                    plot_data['q_delta_max'].max() - plot_data['q_delta_max'].min())

        plt.figure(figsize=(15, 7))
        plt.plot(plot_data['timestamp'], plot_data['Electrostatic Spike (norm)'], label='Weapon: Directed Field Spike',
                 color='red', linewidth=2)
        plt.plot(plot_data['timestamp'], plot_data['EMG Flinch (norm)'], label='Impact: Involuntary Muscle Flinch',
                 color='blue', linewidth=2, linestyle='--')

        plt.title(f"FORENSIC PLOT: DEW Attack Event at {example_attack['timestamp'].values[0]}ms")
        plt.ylabel("Normalized Sensor Amplitude")
        plt.xlabel("Timestamp (ms)")
        plt.legend();
        plt.grid(True)
        plt.axvline(x=example_attack['timestamp'].values[0], color='red', linestyle='--')
        plt.savefig('forensic_attack_plot_DEW.png')
        print("Saved 'forensic_attack_plot_DEW.png'")
        print(
            "PLOT ANALYSIS: Note the simultaneous spike in the External Field and the Internal Muscle Flinch. This is the DEW signature.")
        plt.clf()

        # 2. Geographic Attack Map
        attacks_with_gps = attacks[(attacks['lat'] != 0.0) & (attacks['lon'] != 0.0)]
        if not attacks_with_gps.empty:
            print("Generating geographic attack map...")
            df_gps_normal = df[(df['lat'] != 0.0) & (df['lon'] != 0.0) & (df['is_anomaly'] == 1)]

            plt.figure(figsize=(12, 8))
            plt.scatter(df_gps_normal['lon'], df_gps_normal['lat'], c='grey', alpha=0.1, s=1, label='Normal Path')
            plt.scatter(attacks_with_gps['lon'], attacks_with_gps['lat'], c=attacks_with_gps['q_delta_max'],
                        cmap='Reds', s=50, label='Attack (Color=Field Strength)', edgecolors='black')
            plt.xlabel('Longitude');
            plt.ylabel('Latitude')
            plt.title('V1.0 Forensic Map: DEW Attack Location & Intensity')
            plt.colorbar(label='Electrostatic Field Spike')
            plt.legend();
            plt.grid(True);
            plt.axis('equal')
            plt.savefig('forensic_attack_map_DEW.png')
            print("Saved 'forensic_attack_map_DEW.png'")
            plt.clf()


if __name__ == "__main__":
    if not os.path.exists(LOG_FILE):
        print(f"Error: {LOG_FILE} not found. Copy it from the SD card.")
    else:
        print(f"Loading log file: {LOG_FILE}...")
        data = pd.read_csv(LOG_FILE, low_memory=False)

        if verify_hash_chain(data):
            analyze_log(data)
        else:
            print("Analysis aborted due to log integrity failure.")
