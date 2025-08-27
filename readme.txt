.\venv\Scripts\activate
py deteksi.py

example config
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

Penjelasan bagian "camera":

"type": Ini menentukan jenis kamera. Pilihannya adalah "webcam", "droidcam", atau "ipcam".

"source": Ini adalah alamat atau nomor indeks kamera.

Jika type adalah "webcam", source adalah angka indeks (biasanya 0 untuk webcam internal).

Jika type adalah "droidcam", source juga angka indeks (biasanya 0 atau 1).

Jika type adalah "ipcam", source adalah URL streaming video dari kamera tersebut.


Install
pip install pyinstaller
pyinstaller --noconsole --onefile --add-data "yolov8n.pt;." --add-data "alarm.mp3;." --add-data "config.json;." gui_app.py