# LabPinjam di Vercel
1. Unggah isi folder ini ke repository GitHub (vercel.json harus berada di root).
2. Vercel > Add New > Project > import repository, Framework Preset: Other.
3. Environment Variables: APP_ENV=production, ADMIN_EMAIL, ADMIN_PASSWORD (bukan admin123).
4. Deploy, lalu buka domain .vercel.app (halaman profil: /profil.html).

Data disimpan di memori function, sehingga data dan sesi login dapat hilang sewaktu-waktu.
