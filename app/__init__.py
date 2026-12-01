"""Application factory dan registrasi ekstensi serta filter lokalisasi SudutKafe."""

import os
from flask import Flask
from flask_sqlalchemy import SQLAlchemy
from config import Config

db = SQLAlchemy()


def format_rupiah(value: int | float | None) -> str:
    """Memformat angka nominal menjadi mata uang Rupiah standar lokal (contoh: Rp18.500)."""
    if value is None:
        return "Rp0"
    try:
        num = int(round(float(value)))
    except (TypeError, ValueError):
        return "Rp0"
    return f"Rp{num:,}".replace(",", ".")


def format_wib_date(dt) -> str:
    """Memformat objek datetime menjadi tanggal DD-MM-YYYY."""
    if not dt:
        return "-"
    return dt.strftime("%d-%m-%Y")


def format_wib_time(dt) -> str:
    """Memformat objek datetime menjadi jam 24-jam HH:MM."""
    if not dt:
        return "-"
    return dt.strftime("%H:%M")


def create_app(config_class=Config) -> Flask:
    """Membangun dan mengonfigurasi instance aplikasi Flask beserta seluruh Blueprint.

    Args:
        config_class: Kelas konfigurasi yang digunakan (default: ``Config``).

    Returns:
        Instance ``Flask`` yang siap dijalankan.
    """
    app = Flask(__name__)
    app.config.from_object(config_class)

    os.makedirs(app.config["UPLOAD_FOLDER"], exist_ok=True)
    db.init_app(app)

    # Filter Jinja2 untuk standar lokalisasi Indonesia (SRS Bab 7)
    app.jinja_env.filters["rupiah"] = format_rupiah
    app.jinja_env.filters["wib_date"] = format_wib_date
    app.jinja_env.filters["wib_time"] = format_wib_time

    from app.routes.customer import customer_bp
    from app.routes.admin import admin_bp

    app.register_blueprint(customer_bp)
    app.register_blueprint(admin_bp, url_prefix="/admin")

    return app

