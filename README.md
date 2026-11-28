# SudutKafe — Aplikasi Web Menu Digital & Pemesanan QR Code

Implementasi sistem pemesanan mandiri (*self-order*) berbasis **QR Code** dan pembayaran **QRIS Dinamis** untuk **SudutKafe**, dibangun sesuai dokumen Perencanaan SDLC, SRS, dan Prototype Kelompok 6.

## Teknologi yang Digunakan
- **Backend**: Python 3 + Flask (Modular Blueprint) + Flask-SQLAlchemy
- **Database**: MySQL (XAMPP / PythonAnywhere MySQL) via PyMySQL
- **Frontend**: HTML5, CSS3 (Cozy Cafe Aesthetic), Bootstrap 5, JavaScript
- **Payment Gateway**: Midtrans Core API (QRIS Dinamis + Webhook Verifikasi SHA-512)
- **Ekspor Laporan**: CSV & Excel (`.xlsx` via `openpyxl`)

---

## Cara Menjalankan di Lokal (Windows + XAMPP)

1. **Nyalakan MySQL di XAMPP**
   Buka XAMPP Control Panel, klik **Start** pada modul **MySQL**.

2. **Install Dependensi Python**
   ```bash
   pip install -r requirements.txt
   ```

3. **Konfigurasi `.env`**
   Sesuaikan file `.env` jika diperlukan (default sudah cocok untuk XAMPP lokal):
   ```env
   DB_HOST=127.0.0.1
   DB_PORT=3306
   DB_USER=root
   DB_PASSWORD=
   DB_NAME=sudutkafe_db

   MIDTRANS_SERVER_KEY=SB-Mid-server-xxxx
   MIDTRANS_CLIENT_KEY=SB-Mid-client-xxxx
   MIDTRANS_IS_PRODUCTION=False
   ```

4. **Inisialisasi Database & Data Awal**
   Jalankan script berikut untuk membuat database `sudutkafe_db`, seluruh tabel, akun admin, dan 19 menu awal sesuai prototype:
   ```bash
   python init_db.py
   ```
   *(Opsional: Anda juga dapat mengimpor `database/schema.sql` secara manual melalui phpMyAdmin).*

5. **Jalankan Server Flask**
   ```bash
   python app.py
   ```
   Buka browser dan akses:
   - **Halaman Pelanggan**: `http://127.0.0.1:5000/` (atau simulasi QR meja: `http://127.0.0.1:5000/?meja=10`)
   - **Halaman Admin**: `http://127.0.0.1:5000/admin/login`

---

## Akun Login Admin Default
- **Username**: `Moziko` | **Password**: `sudutkafe123`
- **Username**: `admin` | **Password**: `admin123`

---

## Integrasi Midtrans QRIS
1. Daftar akun di [Midtrans Dashboard](https://dashboard.midtrans.com/) (pilih environment **Sandbox** untuk pengujian).
2. Salin **Server Key** dan **Client Key** ke file `.env`.
3. Untuk menerima callback webhook dari Midtrans ke lokal, gunakan tunnel seperti `ngrok` dan daftarkan URL `https://<domain-anda>/api/midtrans/notification` di pengaturan Notification URL Midtrans.
4. Jika `MIDTRANS_SERVER_KEY` belum diisi saat testing lokal, halaman pembayaran menyediakan tombol **Mode Pengujian / Sandbox** untuk menyimulasikan pembayaran berhasil maupun kedaluwarsa.

---

## Deployment ke PythonAnywhere
1. Upload seluruh folder proyek ke PythonAnywhere.
2. Buat database MySQL di tab **Databases** PythonAnywhere dan sesuaikan `.env`.
3. Jalankan `python init_db.py` di Bash console PythonAnywhere.
4. Pada tab **Web**, arahkan **WSGI configuration file** ke `wsgi.py` (`from wsgi import application`).

