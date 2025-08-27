import cv2
from ultralytics import YOLO
from pygame import mixer
import datetime
import os
import json
import sys
import time
import threading

# ====================================================================
# --- FUNGSI-FUNGSI UTAMA ---
# ====================================================================

def load_config(config_path="config.json"):
    """[PENINGKATAN 1] Memuat pengaturan dari file config.json."""
    try:
        with open(config_path, 'r') as f:
            config = json.load(f)
        print("[INFO] Konfigurasi berhasil dimuat dari config.json.")
        return config
    except FileNotFoundError:
        print(f"[ERROR] File konfigurasi '{config_path}' tidak ditemukan. Program berhenti.")
        sys.exit(1)
    except json.JSONDecodeError:
        print(f"[ERROR] Gagal membaca '{config_path}'. Pastikan format JSON sudah benar.")
        sys.exit(1)

def calculate_overlap(box, zone):
    """[PENINGKATAN 4] Menghitung persentase tumpang tindih antara box dan zone."""
    bx1, by1, bx2, by2 = box
    zx1, zy1, zx2, zy2 = zone
    
    # Hitung koordinat area interseksi (tumpang tindih)
    inter_x1 = max(bx1, zx1)
    inter_y1 = max(by1, zy1)
    inter_x2 = min(bx2, zx2)
    inter_y2 = min(by2, zy2)
    
    # Hitung area interseksi
    inter_width = max(0, inter_x2 - inter_x1)
    inter_height = max(0, inter_y2 - inter_y1)
    intersection_area = inter_width * inter_height
    
    # Hitung area box deteksi
    box_area = (bx2 - bx1) * (by2 - by1)
    
    if box_area == 0:
        return 0
        
    return (intersection_area / box_area) * 100 # Kembalikan dalam persen

def capture_intruder(frame, config):
    """Menyimpan frame saat ini sebagai gambar dengan timestamp."""
    capture_dir = config['capture_dir']
    timestamp = datetime.datetime.now().strftime("%Y-%m-%d_%H-%M-%S")
    filename = os.path.join(capture_dir, f"capture_{timestamp}.jpg")
    
    try:
        cv2.imwrite(filename, frame)
        print(f"[INFO] Gambar penyusup disimpan: {filename}")
    except cv2.error as e:
        print(f"[ERROR] Gagal menyimpan gambar: {e}")

def trigger_alarm(config):
    """Memicu suara alarm jika belum ada yang sedang diputar."""
    if not mixer.music.get_busy():
        print("!!! ALERT: Seseorang terdeteksi di zona terlarang !!!")
        mixer.music.load(config['alarm_file'])
        mixer.music.play()

def delayed_alarm_task(config):
    """Tugas yang berjalan di background: menunggu 2 detik lalu membunyikan alarm."""
    print("[INFO] Intrusi terdeteksi. Menunggu 2 detik sebelum membunyikan alarm...")
    time.sleep(2)
    trigger_alarm(config)

def main():
    """Fungsi utama untuk menjalankan seluruh program."""
    # --- Inisialisasi ---
    config = load_config()
    mixer.init()

    # [PENINGKATAN 2] Penanganan error jika file model/alarm tidak ada
    if not os.path.exists(config['model_path']):
        print(f"[ERROR] File model '{config['model_path']}' tidak ditemukan. Silakan download terlebih dahulu.")
        sys.exit(1)
    if not os.path.exists(config['alarm_file']):
        print(f"[WARNING] File alarm '{config['alarm_file']}' tidak ditemukan. Fitur alarm audio tidak akan berfungsi.")
        
    # Buat folder 'captures' jika belum ada
    os.makedirs(config['capture_dir'], exist_ok=True)
    
    model = YOLO(config['model_path'])
    cap = cv2.VideoCapture(0)
    if not cap.isOpened():
        print("[ERROR] Gagal membuka webcam. Program berhenti.")
        return

    print("Sistem Deteksi Alarm Dimulai...")
    print("Tekan 'q' pada jendela webcam untuk keluar.")

    frame_count = 0
    last_detections = [] # Menyimpan hasil deteksi terakhir
    already_captured = False

    # --- Loop Utama ---
    while True:
        ret, frame = cap.read()
        if not ret:
            break
        
        frame = cv2.flip(frame, 1)
        intrusion_detected_in_frame = False

        # [PENINGKATAN 3] Optimasi Kinerja: Deteksi hanya setiap N frame
        if frame_count % config['detection_interval_frames'] == 0:
            last_detections = [] # Kosongkan deteksi lama
            results = model(frame, verbose=False)
            for result in results:
                for box in result.boxes:
                    if int(box.cls[0]) == 0 and float(box.conf[0]) > config['confidence_threshold']:
                        coords = list(map(int, box.xyxy[0]))
                        last_detections.append(coords)
        
        # Gambar hasil deteksi terakhir di setiap frame agar visual tetap mulus
        for box_coords in last_detections:
            overlap_percent = calculate_overlap(box_coords, config['zone'])
            
            if overlap_percent > config['overlap_threshold_percent']:
                intrusion_detected_in_frame = True
                # Gambar kotak MERAH tebal
                cv2.rectangle(frame, (box_coords[0], box_coords[1]), (box_coords[2], box_coords[3]), (0, 0, 255), 3)
                cv2.putText(frame, "TERDETEKSI", (box_coords[0], box_coords[1] - 10), cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0, 0, 255), 2)
            else:
                # Gambar kotak HIJAU
                cv2.rectangle(frame, (box_coords[0], box_coords[1]), (box_coords[2], box_coords[3]), (0, 255, 0), 2)

        # Logika untuk memicu alarm dan capture
        # --- DENGAN VERSI BARU INI ---
        if intrusion_detected_in_frame:
            # Aksi hanya dilakukan saat PERTAMA KALI terdeteksi
            if not already_captured:
                already_captured = True # Langsung kunci status agar tidak berulang
                
                # 1. Langsung ambil gambar
                print("[INFO] Intrusi terdeteksi. Mengambil gambar...")
                capture_intruder(frame, config)
                
                # 2. Jadwalkan alarm untuk berbunyi 2 detik lagi di background
                alarm_thread = threading.Thread(target=delayed_alarm_task, args=(config,))
                alarm_thread.start()
        else:
            # Reset status jika tidak ada lagi orang di zona terlarang
            already_captured = False

        # Gambar zona terlarang
        zone_coords = config['zone']
        cv2.rectangle(frame, (zone_coords[0], zone_coords[1]), (zone_coords[2], zone_coords[3]), (255, 0, 0), 2)
        
        cv2.imshow('Sistem Deteksi Alarm Profesional', frame)
        frame_count += 1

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