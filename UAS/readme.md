# UAS Robotika: Kendali Robot dengan Deteksi Warna HSV dan Surveillance Wajah

Aplikasi *computer vision* berbasis **Python + OpenCV** yang terhubung ke robot beroda ber-**ESP32**. Dengan satu webcam, program menjalankan dua fungsi secara bersamaan dan *real-time*:

1. **Kendali robot:** benda berwarna yang ditunjukkan ke kamera diterjemahkan menjadi perintah gerak (maju, belok kiri, belok kanan, stop).
2. **Surveillance wajah:** wajah yang muncul di depan kamera dideteksi, difoto otomatis, dan dicatat ke file log CSV.

## Pemenuhan Syarat UAS

| Syarat | Implementasi |
| :--- | :--- |
| Metode AI | Haar Cascade Classifier (Viola-Jones, *machine learning* berbasis AdaBoost) |
| Kendali | *Computer vision*: segmentasi warna HSV untuk menggerakkan robot |
| AI untuk Surveillance | Deteksi wajah Haar Cascade, *snapshot* otomatis, dan log CSV |
| Draft Paper, Presentasi dan Demo |**[Folder Google Drive UAS Robotika](https://drive.google.com/drive/folders/1BdJMS9NF66VZUZsOa690LVqzD2OyK77f?usp=sharing)**|

## Cara Kerja Sistem

```mermaid
flowchart TD
    A["Webcam"] --> B["Python + OpenCV"]
    B --> C["Haar Cascade: deteksi wajah"]
    B --> D["Segmentasi warna HSV"]
    C --> E["Snapshot + log CSV"]
    D -->|"USB Serial 115200"| F["ESP32"]
    F --> G["Driver L298N"]
    G --> H["Motor kiri dan kanan"]
```

### Kendali Warna (HSV)

Setiap *frame* diubah ke ruang warna HSV (*Hue, Saturation, Value*), lalu disaring sesuai rentang warna. *Noise* kecil dibersihkan dengan operasi morfologi (*erosion* dan *dilation*), dan hanya objek dengan luas di atas **2000 piksel** yang diproses. Jika ada beberapa warna sekaligus, warna dengan **area terbesar** yang dipakai.

| Warna Objek | Rentang HSV (Lower - Upper) | Perintah | Aksi Robot |
| :--- | :--- | :---: | :--- |
| Hitam | `[0, 0, 0]` - `[180, 255, 50]` | `1` | Maju |
| Biru | `[95, 80, 60]` - `[130, 255, 255]` | `2` | Belok kiri |
| Pink | `[140, 70, 80]` - `[168, 255, 255]` | `3` | Belok kanan |
| Merah | `[0, 120, 70]` - `[10, 255, 255]` | `0` | Stop |
| Tidak ada warna | - | `0` | Stop |

Perintah hanya dikirim ke ESP32 ketika berubah.

### Surveillance Wajah (Haar Cascade)

Program memakai model siap pakai dari OpenCV, `haarcascade_frontalface_default.xml`, untuk mendeteksi wajah yang menghadap depan (`scaleFactor=1.1`, `minNeighbors=5`, ukuran minimal 60×60 piksel).

Selama wajah terdeteksi, program menyimpan *snapshot* ke folder `snapshots/` dengan jeda minimal **3 detik**. Setiap *snapshot* dicatat di `logs/surveillance_<tanggal>_<jam>.csv` dengan kolom:

`timestamp`, `jumlah_wajah`, `warna_kendali`, `perintah`, `aksi`, `snapshot`

## Fitur Utama

- **Mode simulasi:** program tetap berjalan tanpa robot jika `PORT = None` atau port serial gagal dibuka.
- **Cooldown snapshot:** mencegah penyimpanan penuh oleh foto yang hampir sama.
- **Safe stop:** saat keluar dengan tombol `q` atau `Ctrl+C`, perintah stop dikirim 3 kali sebelum port serial ditutup.

## Kebutuhan Sistem

**Perangkat keras**

- DOIT ESP32 DEVKIT V1 (driver USB Silicon Labs CP210x)
- Driver motor L298N
- Sasis robot beroda dengan 2 sisi motor (kiri dan kanan) dan baterai motor
- Kabel USB
- Webcam laptop atau eksternal

**Perangkat lunak**

- Python 3
- Arduino IDE dengan board package **esp32 by Espressif versi 2.0.x**. Versi 3.x tidak bisa mengompilasi `Robot.ino` karena fungsi `ledcSetup` dan `ledcAttachPin` sudah dihapus.
- Library Python: OpenCV **4.x**, NumPy, pySerial

## Sambungan Pin ESP32 ke L298N

| Motor | Pin Arah 1 | Pin Arah 2 | Pin Enable (PWM) |
| :--- | :---: | :---: | :---: |
| Kiri | GPIO 22 | GPIO 23 | GPIO 21 |
| Kanan | GPIO 17 | GPIO 18 | GPIO 16 |

Kecepatan motor diatur dengan PWM 30 kHz, resolusi 8 bit, *duty cycle* 215 dari 255.

Firmware juga menyediakan perintah `4` (mundur) dan `5` (berhenti lalu belok kiri), tetapi keduanya belum dipakai oleh program Python.

## Cara Menjalankan

### 1. Upload firmware ke ESP32

1. Buka `Robot.ino` di Arduino IDE (jika diminta membuat folder `Robot`, klik **OK**).
2. Pilih board **DOIT ESP32 DEVKIT V1** dan port yang sesuai, misalnya `COM5`.
3. Klik **Upload**. Jika tertahan di `Connecting...`, tekan dan tahan tombol **BOOT**.
4. Tutup Serial Monitor atau Arduino IDE agar port tidak terkunci.

### 2. Instal library Python

```bash
pip install -r requirements.txt
```

### 3. Sesuaikan port

Cek nomor port di Device Manager, lalu ubah di `uas_robot.py`:

```python
PORT = "COM5"       # ganti dengan PORT = None untuk mode simulasi
BAUDRATE = 115200
CAMERA_INDEX = 0    # ganti jika memakai webcam eksternal
```

### 4. Jalankan program

```bash
python uas_robot.py
```

Tunjukkan benda berwarna ke kamera. Tekan `q` pada jendela kamera untuk menghentikan robot dan keluar.

## Catatan Penggunaan

- Gunakan pencahayaan yang cukup dan latar belakang terang.
- Rambut, baju gelap, atau bayangan bisa terbaca sebagai **Hitam** sehingga robot maju. Saat uji coba awal, angkat roda robot dari lantai.
- Hentikan program dengan `q` sebelum mencabut kabel USB, karena firmware belum punya *timeout* otomatis.

## Hasil Pengujian

Dokumentasi *snapshot* otomatis saat surveillance wajah dan deteksi warna berjalan bersamaan.

| No | Keterangan | Snapshot |
| :---: | :--- | :---: |
| 1 | Deteksi Merah (STOP) dan wajah | ![Deteksi merah dan wajah](snapshots/wajah_20261218_143007.jpg) |
| 2 | Deteksi Merah/Biru dan wajah | ![Deteksi merah atau biru dan wajah](snapshots/wajah_20261218_143508.jpg) |
| 3 | Surveillance wajah | ![Surveillance wajah](snapshots/wajah_20261218_144141.jpg) |
| 4 | Deteksi Biru (BELOK KIRI) dan wajah | ![Deteksi biru dan wajah](snapshots/wajah_20261218_144150.jpg) |
| 5 | Deteksi Hitam (MAJU) dan wajah | ![Deteksi hitam dan wajah](snapshots/wajah_20261218_144226.jpg) |
| 6 | Deteksi Pink (BELOK KANAN) dan wajah | ![Deteksi pink dan wajah](snapshots/wajah_20261218_144308.jpg) |

## Struktur Folder

```text
uas-robotika-hsv-surveillance/
├── uas_robot.py        # Program utama (kendali warna dan surveillance wajah)
├── Robot.ino           # Firmware ESP32
├── requirements.txt    # Dependensi Python
├── README.md           # Dokumentasi proyek
├── logs/               # Log surveillance (CSV), dibuat otomatis
└── snapshots/          # Foto hasil deteksi wajah, dibuat otomatis
```

## Dokumentasi Proyek

**[Folder Google Drive UAS Robotika](https://drive.google.com/drive/folders/1BdJMS9NF66VZUZsOa690LVqzD2OyK77f?usp=sharing)**

- Video demonstrasi dan pengujian robot
- Slide presentasi (PPT)
- Draft paper
