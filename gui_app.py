import tkinter as tk
from tkinter import ttk, messagebox
from PIL import Image, ImageTk
import cv2
from ultralytics import YOLO
from pygame import mixer
import datetime
import os
import json
import sys
import time
import threading

class SecurityApp:
    def __init__(self, root):
        self.root = root
        self.root.title("Aplikasi Deteksi Keamanan v2.0 (GUI Config)")
        self.root.resizable(False, False)

        # --- Inisialisasi State Aplikasi ---
        self.config = self.load_config()
        self.alarm_enabled = tk.BooleanVar(value=True)
        self.is_drawing_zone = False
        self.zone_start_point = None
        self.current_zone = self.config['zone']
        self.detection_active = tk.BooleanVar(value=True)
        
        mixer.init()
        self.model = self.load_yolo_model()
        
        # [FITUR BARU] Inisialisasi kamera dipindahkan ke metode terpisah
        self.cap = None # Akan diinisialisasi oleh init_camera
        
        self.current_frame = None
        self.frame_lock = threading.Lock()
        self.is_camera_switching = False # Flag untuk proses ganti kamera
        
        self.frame_count = 0
        self.last_detections = []
        self.already_captured = False

        self.create_widgets()
        
        # [FITUR BARU] Jalankan inisialisasi kamera awal di thread
        threading.Thread(target=self.init_camera, daemon=True).start()

        self.root.protocol("WM_DELETE_WINDOW", self.on_closing)
        self.update_frame()
        
    # ... (load_config, save_config, load_yolo_model tetap sama) ...
    def load_config(self, config_path="config.json"):
        try:
            with open(config_path, 'r') as f: return json.load(f)
        except Exception as e:
            messagebox.showerror("Error Konfigurasi", f"Gagal memuat config.json: {e}")
            self.root.quit(); sys.exit()
    def save_config(self):
        try:
            with open("config.json", 'w') as f:
                # Update config dengan nilai terkini sebelum menyimpan
                self.config['camera']['type'] = self.cam_type_var.get()
                self.config['camera']['source'] = self.cam_source_var.get()
                self.config['zone'] = self.current_zone
                json.dump(self.config, f, indent=2)
            self.log_event("Konfigurasi berhasil disimpan.")
        except Exception as e: self.log_event(f"ERROR: Gagal menyimpan config: {e}")
    def load_yolo_model(self):
        if not os.path.exists(self.config['model_path']):
            messagebox.showerror("Error Model", f"File model '{self.config['model_path']}' tidak ditemukan.")
            self.root.quit(); sys.exit()
        return YOLO(self.config['model_path'])

    def create_widgets(self):
        main_frame = ttk.Frame(self.root, padding="10")
        main_frame.grid(row=0, column=0, sticky="nsew")
        
        video_frame = ttk.LabelFrame(main_frame, text="Live Feed")
        video_frame.grid(row=0, column=0, padx=5, pady=5, sticky="nsew")
        self.video_label = ttk.Label(video_frame, text="Menghubungkan ke kamera...")
        self.video_label.pack(padx=5, pady=5)
        
        self.video_label.bind("<ButtonPress-1>", self.on_mouse_press)
        self.video_label.bind("<B1-Motion>", self.on_mouse_drag)
        self.video_label.bind("<ButtonRelease-1>", self.on_mouse_release)
        
        control_frame = ttk.Frame(main_frame)
        control_frame.grid(row=0, column=1, padx=5, pady=5, sticky="ns")
        control_panel = ttk.LabelFrame(control_frame, text="Kontrol Sistem")
        control_panel.pack(fill="x", pady=5)
        
        # [FITUR BARU] Tombol untuk membuka pengaturan kamera
        ttk.Button(control_panel, text="Pengaturan Kamera", command=self.open_camera_settings).pack(padx=10, pady=(10, 5), fill="x")
        
        self.toggle_detection_button = ttk.Button(control_panel, text="Stop Deteksi", command=self.toggle_detection)
        self.toggle_detection_button.pack(padx=10, pady=5, fill="x")
        ttk.Checkbutton(control_panel, text="Aktifkan Alarm", variable=self.alarm_enabled).pack(padx=10, pady=5, anchor="w")
        ttk.Button(control_panel, text="Set Zona Baru", command=self.start_drawing_zone).pack(padx=10, pady=5, fill="x")
        self.stop_alarm_button = ttk.Button(control_panel, text="Hentikan Alarm", command=self.stop_alarm, state=tk.DISABLED)
        self.stop_alarm_button.pack(padx=10, pady=5, fill="x")
        
        # ... (sisa widget sama) ...
        log_panel = ttk.LabelFrame(control_frame, text="Log Kejadian"); log_panel.pack(fill="both", expand=True, pady=5)
        log_sub_frame = ttk.Frame(log_panel); log_sub_frame.pack(fill="both", expand=True, padx=5, pady=5)
        self.log_listbox = tk.Listbox(log_sub_frame, height=15, width=40); self.log_listbox.pack(side="left", fill="both", expand=True)
        scrollbar = ttk.Scrollbar(log_sub_frame, orient="vertical", command=self.log_listbox.yview); scrollbar.pack(side="right", fill="y")
        self.log_listbox.config(yscrollcommand=scrollbar.set)
        self.status_bar = ttk.Label(main_frame, text="Sistem Siap.", relief=tk.SUNKEN, anchor=tk.W)
        self.status_bar.grid(row=1, column=0, columnspan=2, sticky="ew", pady=(10,0))
        self.log_event("Aplikasi berhasil dimulai.")

    def update_frame(self):
        if self.is_camera_switching:
            # Tampilkan pesan saat kamera sedang diganti
            self.video_label.config(text="Mengganti kamera...", image='')
            self.root.after(100, self.update_frame); return

        if self.cap is None or not self.cap.isOpened():
            self.video_label.config(text="Kamera tidak terhubung. Cek Pengaturan Kamera.", image='')
            self.root.after(1000, self.update_frame); return

        if not mixer.music.get_busy() and self.stop_alarm_button['state'] == tk.NORMAL:
            self.stop_alarm_button.config(state=tk.DISABLED)

        ret, frame = self.cap.read()
        if not ret:
            self.root.after(20, self.update_frame); return

        frame = cv2.flip(frame, 1)
        
        self.process_detection(frame)
        with self.frame_lock: self.current_frame = frame.copy()

        img = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB); img = Image.fromarray(img)
        img_tk = ImageTk.PhotoImage(image=img)

        self.video_label.config(image=img_tk, text="")
        self.video_label.imgtk = img_tk

        self.root.after(15, self.update_frame)

    # ... (fungsi-fungsi lain hingga on_closing tetap sama) ...
    def process_detection(self, frame):
        if not self.detection_active.get():
            z = self.current_zone
            cv2.rectangle(frame, (z[0], z[1]), (z[2], z[3]), (255, 0, 0), 2)
            return
        intrusion_detected = False
        if self.frame_count % self.config['detection_interval_frames'] == 0:
            self.last_detections = []
            results = self.model(frame, verbose=False)
            for r in results:
                for box in r.boxes:
                    if int(box.cls[0]) == 0 and float(box.conf[0]) > self.config['confidence_threshold']:
                        self.last_detections.append(list(map(int, box.xyxy[0])))
        for box in self.last_detections:
            overlap = self.calculate_overlap(box, self.current_zone)
            color = (0, 255, 0)
            if overlap > self.config['overlap_threshold_percent']:
                intrusion_detected = True; color = (0, 0, 255)
            cv2.rectangle(frame, (box[0], box[1]), (box[2], box[3]), color, 2)
        z = self.current_zone
        cv2.rectangle(frame, (z[0], z[1]), (z[2], z[3]), (255, 0, 0), 2)
        if intrusion_detected:
            if not self.already_captured:
                self.already_captured = True
                threading.Thread(target=self.capture_burst_task, daemon=True).start()
                if self.alarm_enabled.get():
                    threading.Thread(target=self.delayed_alarm_task, daemon=True).start()
        else:
            self.already_captured = False
        self.frame_count += 1
    def toggle_detection(self):
        is_active = not self.detection_active.get()
        self.detection_active.set(is_active)
        if is_active:
            self.toggle_detection_button.config(text="Stop Deteksi"); self.status_bar.config(text="Deteksi Aktif."); self.log_event("Deteksi kembali diaktifkan.")
        else:
            self.toggle_detection_button.config(text="Mulai Deteksi"); self.status_bar.config(text="Deteksi dihentikan. Video tetap berjalan."); self.log_event("Deteksi dihentikan.")
            self.already_captured = False
    def save_log_to_file(self):
        log_dir = "logs"; os.makedirs(log_dir, exist_ok=True)
        timestamp = datetime.datetime.now().strftime("%Y-%m-%d_%H-%M-%S")
        filename = os.path.join(log_dir, f"log_{timestamp}.txt")
        log_entries = self.log_listbox.get(0, tk.END)
        try:
            with open(filename, 'w', encoding='utf-8') as f:
                for entry in reversed(log_entries): f.write(entry + "\n")
            print(f"Log berhasil disimpan di: {filename}")
        except Exception as e: print(f"Gagal menyimpan file log: {e}")
    def on_closing(self):
        if messagebox.askokcancel("Keluar", "Apakah Anda yakin ingin keluar?"):
            self.save_log_to_file()
            if self.cap: self.cap.release()
            self.root.destroy()

    # --- [FITUR BARU] Semua fungsi di bawah ini baru atau dimodifikasi secara signifikan ---
    def init_camera(self):
        """Membaca konfigurasi dan menginisialisasi sumber video."""
        # ... (kode di bawah ini ditambahkan/dimodifikasi) ...
        try:
            cam_config = self.config['camera']
            cam_type = cam_config.get('type', 'webcam').lower()
            cam_source = cam_config.get('source', 0)
            # self.switch_camera_task(cam_type, cam_source, is_initial=True)
            

            # [OPTIMASI] Ambil pengaturan resolusi dari config
            width = cam_config.get('width')
            height = cam_config.get('height')

            self.log_event(f"Mencoba membuka kamera tipe: {cam_type} di source: {cam_source}")

            if cam_type in ['webcam', 'droidcam']:
                cap = cv2.VideoCapture(int(cam_source))
            elif cam_type == 'ipcam':
                cap = cv2.VideoCapture(str(cam_source))
            else: # ... (error handling sama)
                messagebox.showerror("Error Konfigurasi", f"Tipe kamera '{cam_type}' tidak dikenal.")
                self.root.quit(); sys.exit()

            # [OPTIMASI] Atur resolusi kamera jika ada di config
            if width and height:
                self.log_event(f"Mengatur resolusi ke {width}x{height}")
                cap.set(cv2.CAP_PROP_FRAME_WIDTH, width)
                cap.set(cv2.CAP_PROP_FRAME_HEIGHT, height)

            if not cap.isOpened():
                messagebox.showerror("Error Kamera", f"Gagal membuka kamera di: {cam_source}")
                self.root.quit(); sys.exit()

            self.log_event("Kamera berhasil terhubung.")
            self.cap = cap

        except Exception as e:
            self.log_event(f"ERROR saat inisialisasi kamera: {e}")
            self.cap = None

    def open_camera_settings(self):
        """Membuka jendela pop-up untuk pengaturan kamera."""
        settings_window = tk.Toplevel(self.root)
        settings_window.title("Pengaturan Kamera")
        settings_window.resizable(False, False)
        settings_window.transient(self.root) # Selalu di atas window utama
        settings_window.grab_set() # Fokus hanya pada window ini

        frame = ttk.Frame(settings_window, padding="10")
        frame.pack(expand=True, fill="both")

        ttk.Label(frame, text="Tipe Kamera:").grid(row=0, column=0, padx=5, pady=5, sticky="w")
        self.cam_type_var = tk.StringVar(value=self.config['camera']['type'])
        cam_type_combo = ttk.Combobox(frame, textvariable=self.cam_type_var, values=["webcam", "droidcam", "ipcam"], state="readonly")
        cam_type_combo.grid(row=0, column=1, padx=5, pady=5, sticky="ew")

        ttk.Label(frame, text="Sumber Kamera (Indeks/URL):").grid(row=1, column=0, padx=5, pady=5, sticky="w")
        self.cam_source_var = tk.StringVar(value=self.config['camera']['source'])
        cam_source_entry = ttk.Entry(frame, textvariable=self.cam_source_var, width=40)
        cam_source_entry.grid(row=1, column=1, padx=5, pady=5, sticky="ew")

        button_frame = ttk.Frame(frame)
        button_frame.grid(row=2, column=0, columnspan=2, pady=10)

        def apply_changes():
            new_type = self.cam_type_var.get()
            new_source = self.cam_source_var.get()
            # Jalankan proses ganti kamera di thread agar GUI tidak freeze
            threading.Thread(target=self.switch_camera_task, args=(new_type, new_source), daemon=True).start()
            settings_window.destroy()

        ttk.Button(button_frame, text="Terapkan & Hubungkan Ulang", command=apply_changes).pack(side="left", padx=5)
        ttk.Button(button_frame, text="Batal", command=settings_window.destroy).pack(side="left", padx=5)

    def switch_camera_task(self, cam_type, cam_source, is_initial=False):
        """Tugas yang berjalan di thread untuk mengganti kamera."""
        self.is_camera_switching = True
        self.log_event(f"Mencoba menghubungkan ke kamera {cam_type} di '{cam_source}'...")
        
        if not is_initial and self.cap:
            self.cap.release()

        try:
            if cam_type in ['webcam', 'droidcam']:
                source = int(cam_source)
            else: # ipcam
                source = str(cam_source)
            
            new_cap = cv2.VideoCapture(source)
            
            if new_cap.isOpened():
                self.cap = new_cap
                self.log_event("Kamera baru berhasil terhubung.")
                # Update config dengan nilai baru
                self.config['camera']['type'] = cam_type
                self.config['camera']['source'] = cam_source
            else:
                self.log_event(f"ERROR: Gagal terhubung ke kamera baru. Coba lagi.")
                # Jika gagal, coba sambungkan kembali ke kamera lama jika ada
                if not is_initial: self.init_camera()
        
        except ValueError:
            self.log_event(f"ERROR: Sumber kamera untuk '{cam_type}' harus berupa angka.")
        except Exception as e:
            self.log_event(f"ERROR saat ganti kamera: {e}")
        
        self.is_camera_switching = False

    # ... (Sisa fungsi-fungsi lain yang sudah ada sebelumnya) ...
    def start_drawing_zone(self): #...
        self.is_drawing_zone = True
        self.status_bar.config(text="Mode Set Zona: Klik dan tarik mouse pada video untuk menentukan zona baru.")
    def on_mouse_press(self, event): #...
        if self.is_drawing_zone: self.zone_start_point = (event.x, event.y)
    def on_mouse_drag(self, event): pass
    def on_mouse_release(self, event): #...
        if self.is_drawing_zone and self.zone_start_point:
            x1, y1 = self.zone_start_point; x2, y2 = event.x, event.y
            self.current_zone = [min(x1, x2), min(y1, y2), max(x1, x2), max(y1, y2)]
            self.is_drawing_zone = False; self.zone_start_point = None
            self.status_bar.config(text="Zona baru berhasil ditentukan. Menyimpan...")
            self.save_config()
    def log_event(self, message): #...
        timestamp = datetime.datetime.now().strftime("%H:%M:%S")
        self.log_listbox.insert(0, f"[{timestamp}] {message}")
    def calculate_overlap(self, box, zone): #...
        bx1, by1, bx2, by2 = box; zx1, zy1, zx2, zy2 = zone
        inter_x1=max(bx1,zx1); inter_y1=max(by1,zy1); inter_x2=min(bx2,zx2); inter_y2=min(by2,zy2)
        inter_area = max(0, inter_x2 - inter_x1) * max(0, inter_y2 - inter_y1)
        box_area = (bx2 - bx1) * (by2 - by1)
        return (inter_area / box_area) * 100 if box_area > 0 else 0
    def capture_burst_task(self): #...
        self.log_event("Intrusi terdeteksi! Memulai burst capture (5 gambar)...")
        capture_dir = self.config['capture_dir']; os.makedirs(capture_dir, exist_ok=True)
        for i in range(5):
            time.sleep(0.5)
            with self.frame_lock: frame_to_save = self.current_frame.copy()
            ts = datetime.datetime.now().strftime("%Y-%m-%d_%H-%M-%S")
            filename = os.path.join(capture_dir, f"capture_{ts}_burst_{i+1}.jpg")
            try:
                cv2.imwrite(filename, frame_to_save)
                self.log_event(f"Gambar ({i+1}/5) disimpan: {os.path.basename(filename)}")
            except Exception as e: self.log_event(f"ERROR: Gagal simpan gambar: {e}")
        self.log_event("Burst capture selesai.")
    def trigger_alarm(self): #...
        if not mixer.music.get_busy() and self.alarm_enabled.get():
            self.log_event("!!! ALARM DIBUNYIKAN !!!")
            self.stop_alarm_button.config(state=tk.NORMAL)
            mixer.music.load(self.config['alarm_file'])
            mixer.music.play()
    def delayed_alarm_task(self): #...
        self.log_event("Menunggu 2 detik sebelum alarm...")
        time.sleep(2)
        self.trigger_alarm()
    def stop_alarm(self): #...
        mixer.music.stop(); self.stop_alarm_button.config(state=tk.DISABLED)
        self.log_event("Alarm dihentikan secara manual.")


if __name__ == "__main__":
    root = tk.Tk()
    app = SecurityApp(root)
    root.mainloop()