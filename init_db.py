"""Utilitas inisialisasi skema basis data MySQL dan pengisian data awal (seeding) SudutKafe."""

import pymysql
from config import Config
from app import create_app, db
from app.models import Admin, KategoriMenu, Menu


def ensure_database_exists() -> None:
    """Membuat database target jika belum ada pada server MySQL lokal.

    Pada lingkungan shared hosting seperti PythonAnywhere, hak akses CREATE DATABASE
    melalui klien SQL umumnya dinonaktifkan sehingga galat operasional ditangani
    secara aman agar proses pembuatan tabel tetap berlanjut.
    """
    try:
        conn = pymysql.connect(
            host=Config.DB_HOST,
            port=int(Config.DB_PORT),
            user=Config.DB_USER,
            password=Config.DB_PASSWORD,
            charset="utf8mb4",
        )
        try:
            with conn.cursor() as cursor:
                cursor.execute(
                    f"CREATE DATABASE IF NOT EXISTS `{Config.DB_NAME}` "
                    "CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;"
                )
            conn.commit()
        finally:
            conn.close()
    except pymysql.err.OperationalError as exc:
        print(f"Info: melewati CREATE DATABASE otomatis ({exc}). Melanjutkan ke create_all()...")


def seed_data() -> None:
    """Mengisi akun admin default, kategori menu, dan katalog menu awal secara idempoten."""
    # Akun admin awal dengan kata sandi terenkripsi (Werkzeug hash)
    if not Admin.query.filter_by(username="Moziko").first():
        admin_moziko = Admin(username="Moziko", nama="Moziko (Pengelola SudutKafe)")
        admin_moziko.set_password("sudutkafe123")
        db.session.add(admin_moziko)

    if not Admin.query.filter_by(username="admin").first():
        admin_default = Admin(username="admin", nama="Admin Kasir SudutKafe")
        admin_default.set_password("admin123")
        db.session.add(admin_default)

    db.session.flush()
    first_admin = Admin.query.first()

    # Kategori menu utama sesuai rancangan katalog
    kategori_names = ["Kopi", "Non-Kopi", "Makanan"]
    kategori_map = {}
    for name in kategori_names:
        kat = KategoriMenu.query.filter_by(nama_kategori=name).first()
        if not kat:
            kat = KategoriMenu(nama_kategori=name)
            db.session.add(kat)
            db.session.flush()
        kategori_map[name] = kat.id_kategori

    # Katalog menu awal (hanya diisi jika tabel menu masih kosong)
    initial_menus = [
        # Kopi
        ("Kopi", "Cappuccino", 28000, "Espresso & susu segar", 15, True, "https://images.unsplash.com/photo-1572442388796-11668a67e53d?auto=format&fit=crop&w=600&q=80"),
        ("Kopi", "Caffe Latte", 30000, "Espresso & milk foam", 15, True, "https://images.unsplash.com/photo-1561882468-9110e03e0f78?auto=format&fit=crop&w=600&q=80"),
        ("Kopi", "Americano", 18000, "Kopi hitam panas", 20, False, "https://images.unsplash.com/photo-1514432324607-a09d9b4aefdd?auto=format&fit=crop&w=600&q=80"),
        ("Kopi", "Espresso", 20000, "Kopi pekat konsentrat", 20, False, "https://images.unsplash.com/photo-1510591509098-f4fdc6d0ff04?auto=format&fit=crop&w=600&q=80"),
        ("Kopi", "Mocha", 31000, "Kopi & coklat hangat", 12, False, "https://images.unsplash.com/photo-1578314675249-a6910f80cc4e?auto=format&fit=crop&w=600&q=80"),
        ("Kopi", "Flat White", 29000, "Kopi & microfoam", 12, False, "https://images.unsplash.com/photo-1577968897966-3d4325b36b61?auto=format&fit=crop&w=600&q=80"),
        ("Kopi", "Kopi Susu", 22000, "Kopi espresso dengan susu segar.", 10, True, "https://images.unsplash.com/photo-1461023058943-07fcbe16d735?auto=format&fit=crop&w=600&q=80"),
        # Non-Kopi
        ("Non-Kopi", "Matcha Latte", 32000, "Green tea & susu", 14, True, "https://images.unsplash.com/photo-1515823064-d6e0c04616a7?auto=format&fit=crop&w=600&q=80"),
        ("Non-Kopi", "Es Coklat", 25000, "Coklat segar & es batu", 18, False, "https://images.unsplash.com/photo-1572490122747-3968b75cc699?auto=format&fit=crop&w=600&q=80"),
        ("Non-Kopi", "Matcha Frappe", 34000, "Matcha dingin & cream", 10, False, "https://images.unsplash.com/photo-1582785513054-8d1bf9d69c1a?auto=format&fit=crop&w=600&q=80"),
        ("Non-Kopi", "Chocolate Milk", 20000, "Susu coklat hangat", 15, False, "https://images.unsplash.com/photo-1542990253-0d0f5be5f0ed?auto=format&fit=crop&w=600&q=80"),
        ("Non-Kopi", "Hot Chocolate", 21000, "Coklat panas kental", 15, False, "https://images.unsplash.com/photo-1517578239113-b03992dcdd25?auto=format&fit=crop&w=600&q=80"),
        ("Non-Kopi", "Yogurt Drink", 23000, "Yogurt & buah segar", 12, False, "https://images.unsplash.com/photo-1553530666-ba11a7da3888?auto=format&fit=crop&w=600&q=80"),
        # Makanan
        ("Makanan", "Roti Bakar", 22000, "Coklat keju & meses", 12, True, "https://images.unsplash.com/photo-1525351484163-7529414344d8?auto=format&fit=crop&w=600&q=80"),
        ("Makanan", "Nasi Goreng", 35000, "Spesial telur & kerupuk", 10, True, "https://images.unsplash.com/photo-1603133872878-684f208fb84b?auto=format&fit=crop&w=600&q=80"),
        ("Makanan", "Avocado Toast", 24000, "Roti panggang & alpukat", 10, False, "https://images.unsplash.com/photo-1588137378633-dea1336ce1e2?auto=format&fit=crop&w=600&q=80"),
        ("Makanan", "French Fries", 18000, "Kentang goreng renyah", 20, False, "https://images.unsplash.com/photo-1573080496219-bb080dd4f877?auto=format&fit=crop&w=600&q=80"),
        ("Makanan", "Pancake", 28000, "Pancake buttermilk", 10, False, "https://images.unsplash.com/photo-1567620905732-2d1ec7ab7445?auto=format&fit=crop&w=600&q=80"),
        ("Makanan", "Chicken Quesadilla", 38000, "Tortilla & ayam leleh", 8, False, "https://images.unsplash.com/photo-1618040996337-56904b7850b9?auto=format&fit=crop&w=600&q=80"),
    ]

    if Menu.query.count() == 0:
        for kat_name, nama, harga, deskripsi, stok, is_fav, foto in initial_menus:
            menu = Menu(
                id_kategori=kategori_map[kat_name],
                id_admin=first_admin.id_admin if first_admin else None,
                nama_menu=nama,
                harga=harga,
                deskripsi=deskripsi,
                kuantitas_stok=stok,
                status_sold_out="Tersedia" if stok > 0 else "Sold Out",
                is_aktif=True,
                is_favorit=is_fav,
                foto_url=foto,
            )
            db.session.add(menu)

    db.session.commit()
    print("Database & seed data SudutKafe berhasil diinisialisasi!")


if __name__ == "__main__":
    ensure_database_exists()
    app = create_app()
    with app.app_context():
        db.create_all()
        seed_data()

