from ultralytics import YOLO

# Muat model YOLOv8n standar kita
model = YOLO('yolov8n.pt')

# Proses export ke format TFLite dengan Integer8 Quantization
# Ini akan membuat file baru yang jauh lebih ringan
model.export(format='tflite', int8=True)

print("\n\nModel berhasil di-export menjadi 'yolov8n_saved_model/yolov8n_full_integer_quant.tflite'")
print("Silakan pindahkan file .tflite tersebut ke folder utama proyek Anda.")