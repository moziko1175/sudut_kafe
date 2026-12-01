"""Konfigurasi aplikasi Flask SudutKafe berbasis variabel lingkungan (.env)."""

import os
from datetime import timedelta
from dotenv import load_dotenv

BASE_DIR = os.path.abspath(os.path.dirname(__file__))
load_dotenv(os.path.join(BASE_DIR, ".env"))


class Config:
    """Konfigurasi utama untuk database MySQL, Midtrans QRIS, unggahan, dan sesi."""

    SECRET_KEY = os.getenv("SECRET_KEY", "sudutkafe-secret-key-2026")

    # Koneksi basis data MySQL (XAMPP lokal atau PythonAnywhere)
    DB_HOST = os.getenv("DB_HOST", "127.0.0.1")
    DB_PORT = os.getenv("DB_PORT", "3306")
    DB_USER = os.getenv("DB_USER", "root")
    DB_PASSWORD = os.getenv("DB_PASSWORD", "")
    DB_NAME = os.getenv("DB_NAME", "sudutkafe_db")

    SQLALCHEMY_DATABASE_URI = (
        f"mysql+pymysql://{DB_USER}:{DB_PASSWORD}@{DB_HOST}:{DB_PORT}/{DB_NAME}?charset=utf8mb4"
    )
    SQLALCHEMY_TRACK_MODIFICATIONS = False
    SQLALCHEMY_ENGINE_OPTIONS = {
        "pool_recycle": 280,  # Mencegah koneksi MySQL timeout pada hosting WSGI
        "pool_pre_ping": True,
    }

    # Pengaturan unggahan foto menu
    UPLOAD_FOLDER = os.path.join(BASE_DIR, "app", "static", "uploads")
    MAX_CONTENT_LENGTH = 5 * 1024 * 1024  # Batas ukuran berkas 5 MB
    ALLOWED_EXTENSIONS = {"png", "jpg", "jpeg", "webp"}

    # Integrasi payment gateway Midtrans (Core API QRIS)
    MIDTRANS_SERVER_KEY = os.getenv("MIDTRANS_SERVER_KEY", "").strip()
    MIDTRANS_CLIENT_KEY = os.getenv("MIDTRANS_CLIENT_KEY", "").strip()
    MIDTRANS_IS_PRODUCTION = os.getenv("MIDTRANS_IS_PRODUCTION", "False").lower() == "true"

    # Parameter operasional kafe
    BIAYA_LAINNYA = int(os.getenv("BIAYA_LAINNYA", "0"))
    QRIS_TIMEOUT_MINUTES = int(os.getenv("QRIS_TIMEOUT_MINUTES", "10"))
    PERMANENT_SESSION_LIFETIME = timedelta(
        minutes=int(os.getenv("CART_TIMEOUT_MINUTES", "30"))
    )

