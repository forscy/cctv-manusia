Tentu, ini adalah langkah yang sangat bagus untuk membuat aplikasi kita lebih fleksibel. Mengkonfigurasi sumber kamera adalah fitur penting. Kita akan memodifikasi aplikasi agar bisa menerima input dari tiga sumber berbeda, yang bisa Anda pilih melalui file `config.json`:

1. **Webcam Laptop/PC Bawaan** (seperti sekarang).
2. **HP sebagai USB Webcam** (menggunakan aplikasi pihak ketiga seperti DroidCam).
3. **IP Camera** (kamera jaringan atau HP lain yang dijadikan IP Cam).

Logikanya adalah kita akan menambahkan pengaturan kamera di `config.json`, lalu kode Python akan membaca pengaturan tersebut untuk menentukan sumber video mana yang harus dibuka.

---

### Langkah 1: Modifikasi File `config.json`

Pertama, kita tambahkan seksi baru bernama `"camera"` di dalam file `config.json` Anda. Seksi ini akan menentukan tipe dan sumber kamera yang akan digunakan.

Buka `config.json` dan ubah isinya menjadi seperti ini:

**JSON**

```
{
  "camera": {
    "type": "webcam",
    "source": 0
  },
  "zone": [
    100,
    100,
    540,
    380
  ],
  "alarm_file": "alarm.mp3",
  "capture_dir": "captures",
  "model_path": "yolov8n.pt",
  "detection_interval_frames": 5,
  "overlap_threshold_percent": 10,
  "confidence_threshold": 0.5
}
```

**Penjelasan bagian `"camera"`:**

* `"type"`: Ini menentukan jenis kamera. Pilihannya adalah `"webcam"`, `"droidcam"`, atau `"ipcam"`.
* `"source"`: Ini adalah alamat atau nomor indeks kamera.
  * Jika `type` adalah `"webcam"`, `source` adalah angka indeks (biasanya `0` untuk webcam internal).
  * Jika `type` adalah `"droidcam"`, `source` juga angka indeks (biasanya `0` atau `1`).
  * Jika `type` adalah `"ipcam"`, `source` adalah **URL streaming video** dari kamera tersebut.

---

### Langkah 2: Penjelasan & Setup per Tipe Kamera

Sebelum mengubah kode Python, Anda perlu menyiapkan kamera eksternal Anda.

#### Opsi A: HP sebagai USB Webcam (Menggunakan DroidCam)

HP tidak bisa langsung berfungsi sebagai webcam via USB. Anda perlu aplikasi perantara. **DroidCam** adalah yang paling populer dan gratis.

1. **Instal Aplikasi:**

   * Instal **DroidCam** di HP Android Anda dari Play Store.
   * Instal **DroidCam Client** di laptop/PC Windows Anda dari situs web mereka ([dev47apps.com](https://www.dev47apps.com/)).
2. **Aktifkan USB Debugging di HP:**

   * Buka `Settings` > `About phone` > `Software information`.
   * Ketuk **"Build number"** sebanyak 7 kali hingga muncul tulisan "You are now a developer".
   * Kembali ke `Settings`, menu baru **"Developer options"** akan muncul.
   * Masuk ke "Developer options" dan aktifkan  **"USB debugging"** .
3. **Hubungkan:**

   * Sambungkan HP ke laptop via kabel USB.
   * Buka aplikasi DroidCam di HP.
   * Buka DroidCam Client di laptop, pilih  **opsi koneksi USB** , dan klik  **Start** .
   * Jika berhasil, DroidCam akan membuat "kamera virtual" baru di sistem Anda.
4. Konfigurasi di config.json:
   Ubah config.json menjadi seperti ini. source biasanya 0 atau 1. Coba satu per satu jika perlu.
   **JSON**

   ```
   "camera": {
     "type": "droidcam",
     "source": 0
   },
   ```

#### Opsi B: Menggunakan IP Camera

Ini bisa berupa kamera CCTV jaringan atau Anda bisa mengubah HP bekas menjadi IP Camera dengan aplikasi.

1. **Setup IP Camera:**

   * Jika menggunakan HP, instal aplikasi seperti **"IP Webcam"** dari Play Store.
   * Jalankan aplikasinya, dan di bagian paling bawah, klik  **"Start server"** .
   * Aplikasi akan menampilkan alamat IP dan port di layar HP Anda. Contoh: `http://192.168.1.15:8080`.
2. **Temukan URL Stream Video:**

   * Buka alamat IP tersebut di browser laptop Anda.
   * Cari opsi "Video renderer" dan pilih "Browser". Akan muncul video dari kamera HP.
   * URL stream-nya biasanya adalah alamat IP ditambah `/video`. Jadi, contoh di atas menjadi  **`http://192.168.1.15:8080/video`** .
3. Konfigurasi di config.json:
   Ubah config.json dan masukkan URL stream video tersebut sebagai source.
   **JSON**

   ```
   "camera": {
     "type": "ipcam",
     "source": "http://192.168.1.15:8080/video"
   },
   ```

---

### Langkah 3: Modifikasi Kode `gui_app.py`

Sekarang, kita hanya perlu mengubah satu fungsi di `gui_app.py` agar bisa membaca konfigurasi baru ini, yaitu fungsi `init_camera()`.

Ganti fungsi `init_camera()` yang lama dengan versi baru di bawah ini.

**Cari fungsi ini di kode Anda:**

**Python**

```
# VERSI LAMA
def init_camera(self):
    cap = cv2.VideoCapture(0)
    if not cap.isOpened():
        messagebox.showerror("Error Kamera", "Gagal membuka webcam.")
        self.root.quit(); sys.exit()
    return cap
```

**Ganti dengan versi baru ini:**

**Python**

```
# VERSI BARU
def init_camera(self):
    """Membaca konfigurasi kamera dan menginisialisasi sumber video yang sesuai."""
    try:
        cam_config = self.config['camera']
        cam_type = cam_config.get('type', 'webcam').lower()
        cam_source = cam_config.get('source', 0)

        self.log_event(f"Mencoba membuka kamera tipe: {cam_type} di source: {cam_source}")

        if cam_type in ['webcam', 'droidcam']:
            # Untuk webcam dan DroidCam, source adalah angka (integer)
            cap = cv2.VideoCapture(int(cam_source))
        elif cam_type == 'ipcam':
            # Untuk IP Cam, source adalah string URL
            cap = cv2.VideoCapture(str(cam_source))
        else:
            messagebox.showerror("Error Konfigurasi", f"Tipe kamera '{cam_type}' tidak dikenal.")
            self.root.quit(); sys.exit()

        if not cap.isOpened():
            messagebox.showerror("Error Kamera", f"Gagal membuka kamera di: {cam_source}")
            self.root.quit(); sys.exit()
      
        self.log_event("Kamera berhasil terhubung.")
        return cap

    except KeyError:
        messagebox.showerror("Error Konfigurasi", "Pengaturan 'camera' tidak ditemukan di config.json.")
        self.root.quit(); sys.exit()
```

### Cara Penggunaan

1. **Siapkan kamera Anda** (HP via DroidCam atau IP Camera).
2. **Edit `config.json`** sesuai dengan tipe dan sumber kamera yang ingin Anda gunakan.
3. **Ganti fungsi `init_camera()`** di dalam file `gui_app.py` Anda dengan kode baru di atas.
4. Jalankan aplikasi seperti biasa dengan `python gui_app.py`.

Sekarang aplikasi Anda jauh lebih serbaguna dan bisa terhubung ke berbagai jenis kamera hanya dengan mengubah file konfigurasinya!
