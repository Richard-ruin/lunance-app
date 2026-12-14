# Lunance v2 — Asisten Manajemen Keuangan Pribadi Berbasis IndoBERT Lokal

**Lunance v2** adalah aplikasi manajemen keuangan pribadi (Flutter + FastAPI + MongoDB) yang sepenuhnya mengandalkan **AI lokal berbasis `indobenchmark/indobert-base-p1`** yang di-fine-tune ulang—**tanpa API LLM eksternal** (`external_api: false`).

Dirancang ulang dari arsitektur lama agar benar-benar memanfaatkan kekuatan **IndoBERT** pada domain yang tepat (**NLU Bahasa Indonesia + Semantic Embedding**), lalu memadukannya dengan **Deterministic Financial Engine** dan **Local Machine Learning Analytics** (`statsmodels` & `scikit-learn`) yang terhubung langsung ke data transaksi MongoDB pengguna.

---

## Arsitektur Utama

```
[Flutter Mobile App (Material 3)]
        │  REST API + WebSocket (http://10.0.2.2:8000)
        ▼
[FastAPI Backend (backend/app/)]
  ├── IndoBERT v2 Local NLU Engine (Singleton, GPU/CUDA FP16)
  │     ├── Intent Classifier (indobert-base-p1, 10 kelas intent)
  │     ├── Category Classifier (indobert-base-p1, 18 kategori -> 50/30/20)
  │     ├── Indonesian Financial Entity Extractor (nominal, slang, tanggal, periode)
  │     └── Semantic Search Encoder (CLS/mean-pool cosine similarity)
  ├── Luna Dynamic Local Response Engine
  │     └── Menggabungkan hasil NLU IndoBERT + query MongoDB real-time + kartu konfirmasi
  ├── Financial & Analytics Engine
  │     ├── Manajemen Transaksi, Saldo, Target Tabungan (Goals), Alokasi 50/30/20, Health Score
  │     ├── Time-Series Forecasting (statsmodels Holt-Winters / Linear Regression fallback)
  │     ├── Deteksi Anomali Pengeluaran (scikit-learn IsolationForest)
  │     └── Ekspor Laporan Excel (.xlsx via openpyxl)
  └── MongoDB (localhost:27017) + Argon2id / PyJWT Auth
```

---

## Performa Model IndoBERT v2 (Fine-Tuned Lokal)

Dilatih secara lokal pada GPU **NVIDIA GeForce GTX 1650 (FP16)** menggunakan `indobenchmark/indobert-base-p1` dan tersimpan di `backend/models/indobert-financial-v2/`:

| Komponen | Dataset (Train / Val) | Val Accuracy | Macro F1 | Waktu Latih |
| :--- | :---: | :---: | :---: | :---: |
| **Intent Classifier** (10 kelas) | 2.560 / 640 | **83.75%** | **0.7964** | 377.09 dtk |
| **Category Classifier** (18 kategori) | 2.304 / 576 | **95.66%** | **0.9476** | 462.56 dtk |

### Unseen Real-World Benchmark (22 Skenario Bahasa Indonesia Sehari-hari)
- **Akurasi Intent & Kategori**: **22/22 (100.0%)**
- **Latensi Inferensi (CUDA)**: Median **21.25 ms**, P95 **35.65 ms**
- **Semantic Search**: Terverifikasi menemukan transaksi relevan berdasarkan makna (contoh: query `"ngopi"` cocok ke transaksi kopi dengan cosine similarity `0.888`)

---

## Struktur Direktori

```
lunance-app/
├── backend/
│   ├── app/
│   │   ├── core/          # config.py, database.py, security.py (Argon2id+JWT), timezone.py (WIB)
│   │   ├── ml/            # taxonomy.py, entity_extractor.py, dataset_builder.py,
│   │   │                  # train_indobert.py, indobert_engine.py, evaluate_indobert.py
│   │   ├── routers/       # auth.py, finance.py, chat.py, predictions.py
│   │   ├── schemas/       # auth.py, finance.py, chat.py, prediction.py
│   │   ├── services/      # auth_service.py, finance_service.py, prediction_service.py,
│   │   │                  # luna_assistant.py, chat_service.py, websocket_manager.py
│   │   └── main.py        # FastAPI lifespan (Singleton IndoBERT v2)
│   ├── models/            # Artefak model fine-tuned IndoBERT v2 (diabaikan di Git)
│   ├── tests/
│   │   └── test_api_e2e.py
│   ├── requirements.txt
│   ├── .env.example
│   └── run.py
└── lunance/               # Aplikasi Flutter v2 (Material 3)
    ├── android/           # Gradle 9.5.0, AGP 9.3.1, Kotlin 2.4.20, cleartext local traffic
    ├── lib/
    │   ├── core/          # app_config.dart, app_theme.dart, formatters.dart
    │   ├── models/        # user_model.dart, finance_model.dart, chat_model.dart, prediction_model.dart
    │   ├── providers/     # theme_provider.dart, auth_provider.dart, finance_provider.dart,
    │   │                  # chat_provider.dart, prediction_provider.dart
    │   ├── screens/       # splash, auth (login/register), onboarding,
    │   │                  # home (chat, dashboard, transactions, predictions, settings)
    │   ├── services/      # api_client.dart, auth_service.dart, finance_service.dart,
    │   │                  # chat_service.dart, prediction_service.dart
    │   └── main.dart
    └── pubspec.yaml
```

---

## Panduan Menjalankan Proyek

### Prasyarat
- **Python 3.11+** (teruji pada Python 3.14.8 + PyTorch CUDA)
- **MongoDB** berjalan di `mongodb://localhost:27017`
- **Flutter SDK 3.50+** & **Android SDK** (teruji di emulator **Google Pixel 6**, API 37)

### 1. Setup & Menjalankan Backend
```powershell
cd "D:\project\tugas akhir\lunance-app\backend"

# Buat virtual environment dan install dependensi
python -m venv .venv
.\.venv\Scripts\activate
pip install -r requirements.txt

# Salin konfigurasi environment
copy .env.example .env

# (Opsional) Latih ulang IndoBERT v2 dari awal
python -m app.ml.train_indobert
python -m app.ml.evaluate_indobert

# Jalankan server FastAPI + IndoBERT v2
python run.py
```
Verifikasi server aktif di `http://localhost:8000/health` (harus mengembalikan `"indobert_loaded": true` dan `"external_api": false`).

### 2. Menjalankan Pengujian End-to-End Backend
```powershell
cd "D:\project\tugas akhir\lunance-app\backend"
.\.venv\Scripts\python -m pytest -v
```

### 3. Menjalankan Aplikasi Flutter di Emulator Android (Pixel 6)
```powershell
cd "D:\project\tugas akhir\lunance-app\lunance"
flutter pub get
flutter build apk --debug
adb -s emulator-5554 install -r build\app\outputs\flutter-apk\app-debug.apk
adb -s emulator-5554 shell am start -n com.example.lunance/.MainActivity
```
Secara default aplikasi terhubung ke `http://10.0.2.2:8000` (alamat `localhost` komputer host dari dalam Android Emulator). URL server juga dapat diubah langsung dari menu **Pengaturan** di dalam aplikasi.

---

## Fitur Utama Aplikasi
1. **Chat Luna (IndoBERT Lokal)**: catat pemasukan/pengeluaran lewat bahasa natural Indonesia (lengkap dengan kartu konfirmasi/batal), cek saldo, cek kemampuan beli (*affordability check*), ringkasan pengeluaran, dan tips hemat tanpa koneksi internet/API luar.
2. **Dashboard Keuangan**: ringkasan saldo, arus kas bulanan, **Financial Health Score (0–100)**, grafik alokasi **50/30/20** (`fl_chart`), dan progres target tabungan (*Goals*).
3. **Transaksi & Pencarian Semantik IndoBERT**: tambah/edit/hapus transaksi serta pencarian berbasis makna (semantic search) menggunakan embedding IndoBERT.
4. **Prediksi & Deteksi Anomali**: proyeksi pengeluaran masa depan (`statsmodels`) dan deteksi transaksi tidak wajar (`IsolationForest`).
5. **Pengaturan & Ekspor**: mode Gelap/Terang, konfigurasi URL server lokal, dan ekspor riwayat transaksi ke **Excel (`.xlsx`)**.
