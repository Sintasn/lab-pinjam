# LabPinjam
Sistem peminjaman alat lab (HTTP, tanpa database).

## Jalankan
1. `python3 backend/app.py` (port 5000)
2. `python3 -m http.server 8000 -d frontend` (terminal lain)
3. Buka http://localhost:8000

Admin demo: admin@lab.id / admin123. Data hilang saat backend restart.
Di EC2, buka port 8000 dan 5000 di security group hanya untuk pengujian.
