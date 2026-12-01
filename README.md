# SudutKafe — Aplikasi Web Menu Digital & Pemesanan Mandiri Berbasis QR Code

Platform web *contactless ordering* untuk digitalisasi operasional **SudutKafe** yang memungkinkan pelanggan memindai QR Code di meja, menjelajahi katalog menu secara visual, memesan melalui keranjang belanja, dan membayar dengan **QRIS Dinamis (Midtrans)**, serta menyediakan dasbor manajemen pesanan *real-time*, manajemen stok/menu, dan rekapitulasi laporan keuangan (*closing*) bagi Admin.

Disusun oleh **Kelompok 6** — Jurusan Sistem Informasi, Universitas Gunadarma:
- Annisa Fitriani Maulana (10124367)
- Lora Chere Oktofannie (10124678)
- Muhammad Irfan Fauzi (10124889)
- Muhammad Sulthon (10124976)
- Radhitya Shafa Umarga (11124101)

---

## Teknologi (Tech Stack)
- **Backend**: Python 3, Flask 3 (Modular Blueprint), Flask-SQLAlchemy
- **Database**: MySQL (XAMPP lokal / PythonAnywhere MySQL) via PyMySQL
- **Frontend**: HTML5, CSS3 (*Cozy Cafe Aesthetic*), Bootstrap 5, JavaScript (ES6)
- **Payment Gateway**: Midtrans Core API (QRIS Dinamis + Webhook Verifikasi SHA-512)
- **Ekspor Laporan**: CSV (UTF-8 BOM) & Excel (`.xlsx` via `openpyxl`)

---

## Struktur Proyek

```text
sudut_kafe/
├── app.py                        # Entry point pengembangan lokal
├── wsgi.py                       # Entry point WSGI untuk PythonAnywhere
├── config.py                     # Konfigurasi aplikasi berbasis .env
├── init_db.py                    # Inisialisasi skema DB & seed data awal
├── requirements.txt              # Daftar dependensi Python
├── .env.example                  # Template variabel lingkungan
├── database/
│   └── schema.sql                # Skema DDL MySQL (5 tabel + kategori awal)
└── app/
    ├── __init__.py               # Application factory & filter lokalisasi (Rp, WIB)
    ├── models.py                 # Model ORM (Admin, KategoriMenu, Menu, Pesanan, DetailPesanan)
    ├── routes/
    │   ├── customer.py           # Blueprint Customer (Sambutan, Katalog, Keranjang, QRIS, Struk)
    │   └── admin.py              # Blueprint Admin (Login, Dasbor, Pesanan, Menu, Laporan, QR Meja)
    ├── services/
    │   ├── midtrans_service.py   # Integrasi Midtrans Core API QRIS & validasi signature webhook
    │   └── report_service.py     # Generator laporan penjualan CSV & XLSX
    ├── static/
    │   ├── css/style.css         # Stylesheet tema Cozy Cafe
    │   ├── js/customer.js        # Interaksi katalog, filter, keranjang & sinkronisasi stok
    │   └── uploads/              # Direktori unggahan foto menu
    └── templates/
        ├── base.html
        ├── customer/             # welcome.html, menu.html, cart.html, payment.html, receipt.html
        └── admin/                # login.html, base_admin.html, dashboard.html, orders.html,
                                  # menus.html, reports.html, qr_tables.html
```

---

## Skema Basis Data

1. **`admin`** — Akun pengelola/kasir (`id_admin`, `username`, `password` *hashed*, `nama`).
2. **`kategori_menu`** — Klasifikasi menu (`Kopi`, `Non-Kopi`, `Makanan`).
3. **`menu`** — Data katalog produk (`nama_menu`, `harga`, `deskripsi`, `kuantitas_stok`, `status_sold_out`, `is_aktif`, `is_favorit`, `foto_url`).
4. **`pesanan`** — Header transaksi pelanggan (`id_pesanan` format `ORD-YYYYMMDD-NNNN`, `nama_pelanggan`, `nomor_meja`, `catatan`, `waktu_transaksi` WIB, `total_bayar`, `status_pembayaran`, `status_pesanan`, `qris_url`, `expired_at`).
5. **`detail_pesanan`** — Rincian item per pesanan (`id_pesanan`, `id_menu`, `kuantitas`, `subtotal`).

---

## Daftar Endpoint Utama

### Sisi Pelanggan (`customer_bp`)
| Method | Endpoint | Deskripsi |
|---|---|---|
| `GET, POST` | `/` | Halaman sambutan pelanggan (mendukung parameter `?meja=10` dari QR Code) |
| `GET` | `/menu` | Katalog menu visual grid dengan filter kategori & pencarian |
| `GET` | `/api/menu/stock` | Sinkronisasi status stok & `Sold Out` secara *real-time* |
| `POST` | `/api/cart/update` | Tambah/ubah/hapus item keranjang dengan validasi stok |
| `GET` | `/cart` | Halaman keranjang belanja & rincian pembayaran |
| `POST` | `/checkout` | Penguncian pesanan, reservasi stok atomik, & pembuatan QRIS dinamis |
| `GET` | `/payment/<id_pesanan>` | Halaman pembayaran QRIS dinamis & *countdown* kedaluwarsa |
| `GET` | `/api/order/<id_pesanan>/status` | *Polling* status pembayaran ke database & Midtrans Status API |
| `POST` | `/api/midtrans/notification` | Webhook *callback* resmi Midtrans (verifikasi SHA-512) |
| `GET` | `/receipt/<id_pesanan>` | Halaman Pembayaran Berhasil & rincian struk digital |

### Sisi Admin (`/admin` — `admin_bp`)
| Method | Endpoint | Deskripsi |
|---|---|---|
| `GET, POST` | `/admin/login` | Halaman login admin & staf |
| `GET, POST` | `/admin/logout` | Keluar dari sesi dasbor |
| `GET` | `/admin/dashboard` | Ringkasan pendapatan harian, total pesanan, & menu terlaris |
| `GET` | `/admin/orders` | Manajemen pesanan *real-time* (notifikasi suara, detail pesanan, ubah status) |
| `GET` | `/admin/api/orders` | Endpoint JSON untuk *smart-diff polling* pesanan masuk |
| `POST` | `/admin/orders/<id>/status` | Pembaruan status operasional (`Masuk` → `Diproses` → `Selesai`) |
| `GET` | `/admin/menus` | Katalog & stok menu (pencarian & filter kategori) |
| `POST` | `/admin/menus/create` | Tambah menu baru |
| `POST` | `/admin/menus/<id>/edit` | Ubah detail menu |
| `POST` | `/admin/menus/<id>/stock` | Perbarui stok (otomatis menandai `Sold Out` jika 0) |
| `POST` | `/admin/menus/<id>/toggle` | Aktifkan / nonaktifkan menu |
| `POST` | `/admin/menus/<id>/delete` | Hapus menu (atau nonaktifkan jika sudah memiliki riwayat transaksi) |
| `GET` | `/admin/reports` | Filter laporan penjualan berdasarkan rentang tanggal |
| `GET` | `/admin/reports/export/<fmt>` | Ekspor laporan ke format `csv` atau `xlsx` |
| `GET` | `/admin/qr-tables` | Generator QR Code meja siap cetak |

---

## Panduan Instalasi Lokal (Windows + XAMPP)

1. **Nyalakan MySQL di XAMPP** melalui XAMPP Control Panel.
2. **Install dependensi Python**:
   ```bash
   pip install -r requirements.txt
   ```
3. **Salin dan sesuaikan `.env`**:
   ```bash
   cp .env.example .env
   ```
4. **Inisialisasi database & data awal (19 menu + akun admin)**:
   ```bash
   python init_db.py
   ```
5. **Jalankan server**:
   ```bash
   python app.py
   ```
   Akses `http://127.0.0.1:5000/?meja=10` (Pelanggan) atau `http://127.0.0.1:5000/admin/login` (Admin).

### Akun Admin Default
- **Username**: `Moziko` | **Password**: `sudutkafe123`
- **Username**: `admin` | **Password**: `admin123`

---

## Konfigurasi Midtrans QRIS
1. Masuk ke [Midtrans Dashboard](https://dashboard.midtrans.com/) (gunakan **Sandbox** untuk pengujian).
2. Buka **Settings → Access Keys**, salin **Server Key** dan **Client Key** ke `.env`.
3. Daftarkan **Payment Notification URL** di Midtrans ke:
   `https://<domain-anda>/api/midtrans/notification`
4. Untuk pengujian Sandbox, gunakan simulator resmi Midtrans: https://simulator.sandbox.midtrans.com/qris/index

---

## Deployment ke PythonAnywhere
1. *Clone* repositori ini di Bash Console PythonAnywhere dan buat *virtualenv* (`pip install -r requirements.txt`).
2. Buat database MySQL di tab **Databases** (`<username>$sudutkafe_db`).
3. Buat file `.env` sesuai kredensial database PythonAnywhere dan jalankan `python init_db.py`.
4. Pada tab **Web**, arahkan **WSGI configuration file** ke `wsgi.py` (`from wsgi import application`), atur **Static files** (`/static/` → `/home/<username>/sudut_kafe/app/static`), lalu klik **Reload**.
