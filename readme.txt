.\venv\Scripts\activate
py deteksi.py

example config
{
  "zone": [100, 100, 540, 380],
  "alarm_file": "alarm.mp3",
  "capture_dir": "captures",
  "model_path": "yolov8n.pt",
  "confidence_threshold": 0.5,
  "detection_interval_frames": 5,
  "overlap_threshold_percent": 10
}