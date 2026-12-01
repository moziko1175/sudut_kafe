"""Definisi model ORM SQLAlchemy untuk skema basis data SudutKafe (SRS Bab 4)."""

from datetime import datetime, timedelta, timezone
from werkzeug.security import generate_password_hash, check_password_hash
from app import db

# Zona waktu operasional kafe: Waktu Indonesia Barat (UTC+7)
WIB = timezone(timedelta(hours=7))


def now_wib() -> datetime:
    """Mengembalikan waktu saat ini dalam WIB (UTC+7) sebagai naive datetime untuk MySQL."""
    return datetime.now(WIB).replace(tzinfo=None)


class Admin(db.Model):
    """Entitas pengelola/kasir kafe yang memiliki otorisasi penuh terhadap dasbor admin."""

    __tablename__ = "admin"

    id_admin = db.Column(db.Integer, primary_key=True, autoincrement=True)
    username = db.Column(db.String(50), unique=True, nullable=False)
    password = db.Column(db.String(255), nullable=False)
    nama = db.Column(db.String(100), nullable=False)

    menus = db.relationship("Menu", backref="pengelola", lazy=True)
    pesanans = db.relationship("Pesanan", backref="admin_pemantau", lazy=True)

    def set_password(self, raw_password: str) -> None:
        """Menghasilkan dan menyimpan hash kata sandi secara aman (SRS Bab 6.3)."""
        self.password = generate_password_hash(raw_password)

    def check_password(self, raw_password: str) -> bool:
        """Memverifikasi kata sandi mentah terhadap hash yang tersimpan."""
        return check_password_hash(self.password, raw_password)


class KategoriMenu(db.Model):
    """Entitas pengelompokan menu (contoh: Kopi, Non-Kopi, Makanan)."""

    __tablename__ = "kategori_menu"

    id_kategori = db.Column(db.Integer, primary_key=True, autoincrement=True)
    nama_kategori = db.Column(db.String(50), unique=True, nullable=False)

    menus = db.relationship("Menu", backref="kategori", lazy=True)


class Menu(db.Model):
    """Entitas produk makanan dan minuman beserta stok dan status ketersediaannya."""

    __tablename__ = "menu"

    id_menu = db.Column(db.Integer, primary_key=True, autoincrement=True)
    id_kategori = db.Column(
        db.Integer, db.ForeignKey("kategori_menu.id_kategori"), nullable=False
    )
    id_admin = db.Column(
        db.Integer, db.ForeignKey("admin.id_admin"), nullable=True
    )
    nama_menu = db.Column(db.String(100), nullable=False)
    foto_url = db.Column(db.String(255), nullable=True)
    harga = db.Column(db.Integer, nullable=False)
    deskripsi = db.Column(db.Text, nullable=True)
    kuantitas_stok = db.Column(db.Integer, nullable=False, default=0)
    status_sold_out = db.Column(
        db.Enum("Tersedia", "Sold Out", name="status_sold_out_enum"),
        nullable=False,
        default="Tersedia",
    )
    is_aktif = db.Column(db.Boolean, nullable=False, default=True)
    is_favorit = db.Column(db.Boolean, nullable=False, default=False)

    detail_pesanans = db.relationship("DetailPesanan", backref="menu", lazy=True)

    def sync_sold_out(self) -> None:
        """Sinkronisasi otomatis status_sold_out berdasarkan kuantitas_stok."""
        self.status_sold_out = "Sold Out" if self.kuantitas_stok <= 0 else "Tersedia"

    @property
    def is_available(self) -> bool:
        """Menentukan apakah menu dapat dipesan oleh pelanggan saat ini."""
        return self.is_aktif and self.kuantitas_stok > 0 and self.status_sold_out == "Tersedia"

    def to_dict(self) -> dict:
        """Mengonversi objek Menu menjadi dictionary siap serialisasi JSON."""
        return {
            "id_menu": self.id_menu,
            "id_kategori": self.id_kategori,
            "nama_kategori": self.kategori.nama_kategori if self.kategori else "",
            "nama_menu": self.nama_menu,
            "foto_url": self.foto_url,
            "harga": self.harga,
            "deskripsi": self.deskripsi or "",
            "kuantitas_stok": self.kuantitas_stok,
            "status_sold_out": self.status_sold_out,
            "is_aktif": self.is_aktif,
            "is_favorit": self.is_favorit,
            "is_available": self.is_available,
        }


class Pesanan(db.Model):
    """Entitas transaksi pesanan pelanggan beserta status pembayaran QRIS dan dapur."""

    __tablename__ = "pesanan"

    id_pesanan = db.Column(db.String(18), primary_key=True)
    nama_pelanggan = db.Column(db.String(100), nullable=False, default="Pelanggan")
    nomor_meja = db.Column(db.String(10), nullable=False)
    catatan = db.Column(db.Text, nullable=True)
    waktu_transaksi = db.Column(db.DateTime, nullable=False, default=now_wib)
    subtotal = db.Column(db.Integer, nullable=False, default=0)
    biaya_lainnya = db.Column(db.Integer, nullable=False, default=0)
    total_bayar = db.Column(db.Integer, nullable=False)
    status_pembayaran = db.Column(
        db.Enum("Pending", "Berhasil", "Kedaluwarsa", name="status_pembayaran_enum"),
        nullable=False,
        default="Pending",
    )
    status_pesanan = db.Column(
        db.Enum("Masuk", "Diproses", "Selesai", name="status_pesanan_enum"),
        nullable=False,
        default="Masuk",
    )
    midtrans_order_id = db.Column(db.String(64), nullable=True)
    qris_url = db.Column(db.Text, nullable=True)
    qris_string = db.Column(db.Text, nullable=True)
    expired_at = db.Column(db.DateTime, nullable=True)
    id_admin = db.Column(
        db.Integer, db.ForeignKey("admin.id_admin"), nullable=True
    )

    details = db.relationship(
        "DetailPesanan", backref="pesanan", lazy=True, cascade="all, delete-orphan"
    )

    def to_dict(self) -> dict:
        """Mengonversi transaksi beserta rincian itemnya ke format JSON untuk dasbor admin."""
        return {
            "id_pesanan": self.id_pesanan,
            "nama_pelanggan": self.nama_pelanggan,
            "nomor_meja": self.nomor_meja,
            "catatan": self.catatan or "",
            "waktu_transaksi": self.waktu_transaksi.strftime("%d-%m-%Y %H:%M"),
            "jam_transaksi": self.waktu_transaksi.strftime("%H:%M"),
            "tanggal_transaksi": self.waktu_transaksi.strftime("%d %b %Y"),
            "subtotal": self.subtotal,
            "biaya_lainnya": self.biaya_lainnya,
            "total_bayar": self.total_bayar,
            "status_pembayaran": self.status_pembayaran,
            "status_pesanan": self.status_pesanan,
            "items": [
                {
                    "id_menu": d.id_menu,
                    "nama_menu": d.menu.nama_menu if d.menu else "Menu Dihapus",
                    "kuantitas": d.kuantitas,
                    "subtotal": d.subtotal,
                }
                for d in self.details
            ],
        }


class DetailPesanan(db.Model):
    """Entitas rincian item menu yang dipesan pada setiap transaksi Pesanan."""

    __tablename__ = "detail_pesanan"

    id_detail = db.Column(db.Integer, primary_key=True, autoincrement=True)
    id_pesanan = db.Column(
        db.String(18), db.ForeignKey("pesanan.id_pesanan"), nullable=False
    )
    id_menu = db.Column(db.Integer, db.ForeignKey("menu.id_menu"), nullable=False)
    kuantitas = db.Column(db.Integer, nullable=False)
    subtotal = db.Column(db.Integer, nullable=False)

