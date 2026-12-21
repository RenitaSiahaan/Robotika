import cv2
import numpy as np
import serial as s
import time
import csv
import os
from datetime import datetime

# ==========================================
# KONFIGURASI
# ==========================================
PORT = "COM5"
BAUDRATE = 115200
CAMERA_INDEX = 0

os.makedirs("logs", exist_ok=True)
os.makedirs("snapshots", exist_ok=True)

# Inisialisasi Serial ESP32
ser = None
if PORT:
    try:
        ser = s.Serial(PORT, BAUDRATE, timeout=1)
        time.sleep(2)
        print(f"[INFO] Terhubung ke robot di {PORT} ({BAUDRATE} baud).")
    except Exception as e:
        print(f"[WARNING] Gagal membuka {PORT}: {e}. Beralih ke mode simulasi.")
        ser = None
else:
    print("[INFO] Mode SIMULASI aktif (tanpa robot). Ubah PORT jika ingin pakai ESP32.")

# ==========================================
# INISIALISASI AI: HAAR CASCADE (SURVEILLANCE)
# ==========================================
face_cascade = cv2.CascadeClassifier(
    cv2.data.haarcascades + "haarcascade_frontalface_default.xml"
)

# ==========================================
# INISIALISASI LOG CSV
# ==========================================
waktu_sesi = datetime.now().strftime("%Y%m%d_%H%M%S")
csv_path = f"logs/surveillance_{waktu_sesi}.csv"
csv_file = open(csv_path, mode="w", newline="")
csv_writer = csv.writer(csv_file)
csv_writer.writerow(["timestamp", "jumlah_wajah", "warna_kendali", "perintah", "aksi", "snapshot"])

# Rentang warna HSV stabil (anti bentrok dengan background putih):
# - HITAM -> MAJU (1)
# - BIRU  -> BELOK KIRI (2)
# - PINK  -> BELOK KANAN (3)
# - MERAH -> STOP (0)
WARNA_HSV = {
    "HITAM": (np.array([0, 0, 0]),      np.array([180, 255, 50]),  b'1', "MAJU",        (50, 50, 50)),
    "BIRU":  (np.array([95, 80, 60]),   np.array([130, 255, 255]), b'2', "BELOK KIRI",  (255, 0, 0)),
    "PINK":  (np.array([140, 70, 80]),  np.array([168, 255, 255]), b'3', "BELOK KANAN", (203, 192, 255)),
    "MERAH": (np.array([0, 120, 70]),   np.array([10, 255, 255]),  b'0', "STOP",        (0, 0, 255)),
}

MIN_LUAS_WARNA = 2000 

cap = cv2.VideoCapture(CAMERA_INDEX)
cap.set(3, 640)
cap.set(4, 480)

perintah_terakhir = None
waktu_snapshot_terakhir = 0
COOLDOWN_SNAPSHOT = 3.0

print("[INFO] Program berjalan!")
print("Tunjukkan benda warna: HITAM (Maju) | BIRU (Kiri) | PINK (Kanan) | MERAH (Stop)")
print("Tekan huruf 'q' pada jendela kamera untuk keluar.")

try:
    while True:
        success, frame = cap.read()
        if not success:
            print("[ERROR] Kamera tidak terbaca!")
            break

        frame = cv2.flip(frame, 1)
        hsv = cv2.cvtColor(frame, cv2.COLOR_BGR2HSV)
        gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)

        # --- 1. SURVEILLANCE: Deteksi Wajah ---
        faces = face_cascade.detectMultiScale(gray, scaleFactor=1.1, minNeighbors=5, minSize=(60, 60))
        jumlah_wajah = len(faces)
        for (x, y, fw, fh) in faces:
            cv2.rectangle(frame, (x, y), (x + fw, y + fh), (0, 255, 0), 2)
            cv2.putText(frame, "WAJAH TERDETEKSI", (x, y - 10),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 255, 0), 2)

        # --- 2. KENDALI: Deteksi Warna HSV ---
        warna_terdeteksi = "TIDAK ADA"
        cmd_byte, aksi = b'0', "STOP"
        luas_terbesar = 0

        for nama_warna, (lower, upper, cmd, label_aksi, bgr_color) in WARNA_HSV.items():
            mask = cv2.inRange(hsv, lower, upper)
            # Bersihkan noise kecil
            mask = cv2.erode(mask, None, iterations=2)
            mask = cv2.dilate(mask, None, iterations=2)

            contours, _ = cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
            for cnt in contours:
                area = cv2.contourArea(cnt)
                if area > MIN_LUAS_WARNA and area > luas_terbesar:
                    luas_terbesar = area
                    x, y, w, h = cv2.boundingRect(cnt)
                    cv2.rectangle(frame, (x, y), (x + w, y + h), bgr_color, 3)
                    cv2.putText(frame, f"{nama_warna} ({label_aksi})", (x, y - 10),
                                cv2.FONT_HERSHEY_SIMPLEX, 0.65, bgr_color, 2)
                    warna_terdeteksi = nama_warna
                    cmd_byte, aksi = cmd, label_aksi

        # Kirim perintah ke ESP32 hanya jika berubah
        if cmd_byte != perintah_terakhir:
            if ser:
                ser.write(cmd_byte)
                ser.flush()
            print(f"[KENDALI] Warna: {warna_terdeteksi} -> Kirim: {cmd_byte.decode()} ({aksi})")
            perintah_terakhir = cmd_byte

        # --- 3. SIMPAN SNAPSHOT & LOG CSV (SURVEILLANCE) ---
        nama_snapshot = ""
        sekarang = time.time()
        if jumlah_wajah > 0 and (sekarang - waktu_snapshot_terakhir) >= COOLDOWN_SNAPSHOT:
            ts_file = datetime.now().strftime("%Y%m%d_%H%M%S")
            nama_snapshot = f"snapshots/wajah_{ts_file}.jpg"
            cv2.imwrite(nama_snapshot, frame)
            waktu_snapshot_terakhir = sekarang
            print(f"[SURVEILLANCE] {jumlah_wajah} wajah terdeteksi! Snapshot: {nama_snapshot}")

            csv_writer.writerow([
                datetime.now().isoformat(timespec="seconds"),
                jumlah_wajah,
                warna_terdeteksi,
                cmd_byte.decode(),
                aksi,
                nama_snapshot
            ])
            csv_file.flush()

        # Tampilkan status di layar
        cv2.rectangle(frame, (0, 0), (640, 70), (0, 0, 0), -1)
        cv2.putText(frame, f"Warna: {warna_terdeteksi} | Aksi: {aksi} ({cmd_byte.decode()})", (10, 30),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.68, (0, 255, 255), 2)
        cv2.putText(frame, f"Surveillance Wajah: {jumlah_wajah}", (10, 58),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.65, (0, 255, 0), 2)

        cv2.imshow("UAS Robotika - Kendali Warna HSV & Surveillance", frame)
        if cv2.waitKey(1) & 0xFF == ord('q'):
            print("[INFO] Menghentikan robot dan keluar...")
            break
finally:
    # Pastikan robot selalu berhenti total saat keluar (baik tekan 'q' maupun Ctrl+C)
    if ser:
        for _ in range(3):
            ser.write(b'0')
            ser.flush()
            time.sleep(0.15)
        ser.close()
    cap.release()
    cv2.destroyAllWindows()
    csv_file.close()
    print(f"[SELESAI] Log surveillance tersimpan di: {csv_path}")