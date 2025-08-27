import cv2
from ultralytics import YOLO
from pygame import mixer
import datetime
import os

# ====================================================================
# --- PENGATURAN & KONFIGURASI ---
# ====================================================================
# 1. Tentukan Zona Terlarang [x1, y1, x2, y2]
ZONE = [100, 100, 540, 380]

# 2. Nama file suara alarm
NAMA_FILE_ALARM = "alarm.mp3"

# 3. Folder untuk menyimpan gambar hasil capture
CAPTURE_DIR = "captures"

# 4. Tingkat kepercayaan minimum untuk deteksi (0.0 - 1.0)
CONFIDENCE_THRESHOLD = 0.5

# ====================================================================
# --- FUNGSI-FUNGSI UTAMA ---
# ====================================================================

def capture_intruder(frame):
    """Menyimpan frame saat ini sebagai gambar dengan timestamp."""
    # Buat nama file unik berdasarkan tanggal dan waktu
    timestamp = datetime.datetime.now().strftime("%Y-%m-%d_%H-%M-%S")
    filename = os.path.join(CAPTURE_DIR, f"capture_{timestamp}.jpg")
    
    # Simpan gambar
    cv2.imwrite(filename, frame)
    print(f"[INFO] Gambar penyusup disimpan: {filename}")

def trigger_alarm():
    """Memicu suara alarm jika belum ada yang sedang diputar."""
    # Cek apakah ada suara yang sedang diputar
    if not mixer.music.get_busy():
        print("!!! ALERT: Seseorang terdeteksi di zona terlarang !!!")
        mixer.music.load(NAMA_FILE_ALARM)
        mixer.music.play()

def process_frame(frame, model):
    """
    Memproses satu frame video: mendeteksi orang, menggambar kotak,
    dan memeriksa apakah ada di dalam zona terlarang.
    """
    intrusion_detected = False
    
    # Lakukan deteksi objek
    results = model(frame, verbose=False)

    for result in results:
        for box in result.boxes:
            # Periksa jika objek adalah 'person' dengan confidence yang cukup
            if int(box.cls[0]) == 0 and float(box.conf[0]) > CONFIDENCE_THRESHOLD:
                x1, y1, x2, y2 = map(int, box.xyxy[0])
                center_x = (x1 + x2) // 2
                center_y = (y1 + y2) // 2

                # Cek jika berada di dalam zona terlarang
                if ZONE[0] < center_x < ZONE[2] and ZONE[1] < center_y < ZONE[3]:
                    intrusion_detected = True
                    # Gambar kotak MERAH tebal sebagai tanda bahaya
                    cv2.rectangle(frame, (x1, y1), (x2, y2), (0, 0, 255), 3)
                    cv2.putText(frame, "DI ZONA TERLARANG", (x1, y1 - 10), cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0, 0, 255), 2)
                else:
                    # Gambar kotak HIJAU jika di luar zona
                    cv2.rectangle(frame, (x1, y1), (x2, y2), (0, 255, 0), 2)

    # Gambar kotak Zona Terlarang agar selalu terlihat
    cv2.rectangle(frame, (ZONE[0], ZONE[1]), (ZONE[2], ZONE[3]), (255, 0, 0), 2)
    cv2.putText(frame, "Zona Aman", (ZONE[0], ZONE[1] - 10), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (255, 0, 0), 2)

    return frame, intrusion_detected

def main():
    """Fungsi utama untuk menjalankan seluruh program."""
    # --- Inisialisasi ---
    mixer.init()
    model = YOLO('yolov8n.pt')
    
    # Cek dan buat folder 'captures' jika belum ada
    if not os.path.exists(CAPTURE_DIR):
        os.makedirs(CAPTURE_DIR)
        print(f"Folder '{CAPTURE_DIR}' berhasil dibuat.")

    # Cek ketersediaan webcam
    cap = cv2.VideoCapture(0)
    if not cap.isOpened():
        print("Error: Tidak bisa membuka webcam index 0. Mencoba index 1...")
        cap = cv2.VideoCapture(1)
        if not cap.isOpened():
            print("Error: Gagal membuka webcam. Program berhenti.")
            return

    print("Sistem Deteksi Alarm Dimulai...")
    print("Tekan 'q' pada jendela webcam untuk keluar.")

    already_captured = False # Penanda untuk memastikan capture hanya sekali per intrusi

    # --- Loop Utama ---
    while True:
        ret, frame = cap.read()
        if not ret:
            print("Gagal membaca frame.")
            break
        
        frame = cv2.flip(frame, 1) # Balik frame seperti cermin
        
        # Proses frame untuk deteksi
        processed_frame, intrusion_detected = process_frame(frame, model)

        if intrusion_detected:
            # Jika terdeteksi, bunyikan alarm
            trigger_alarm()
            
            # Ambil gambar hanya saat pertama kali terdeteksi
            if not already_captured:
                capture_intruder(frame)
                already_captured = True
        else:
            # Reset status capture jika tidak ada orang di zona
            already_captured = False

        # Tampilkan hasil
        cv2.imshow('Sistem Deteksi Alarm (Tekan q untuk keluar)', processed_frame)

        if cv2.waitKey(1) & 0xFF == ord('q'):
            break

    # --- Cleanup ---
    print("Program dihentikan.")
    cap.release()
    cv2.destroyAllWindows()

# ====================================================================
# --- JALANKAN PROGRAM ---
# ====================================================================
if __name__ == "__main__":
    main()