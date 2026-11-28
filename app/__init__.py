import os
from flask import Flask
from flask_sqlalchemy import SQLAlchemy
from config import Config

db = SQLAlchemy()


def format_rupiah(value: int | float | None) -> str:
    """Format angka ke standar lokal Rupiah dengan pemisah titik: Rp18.500."""
    if value is None:
        return "Rp0"
    try:
        num = int(round(float(value)))
    except (TypeError, ValueError):
        return "Rp0"
    return f"Rp{num:,}".replace(",", ".")


def format_wib_date(dt) -> str:
    if not dt:
        return "-"
    return dt.strftime("%d-%m-%Y")


def format_wib_time(dt) -> str:
    if not dt:
        return "-"
    return dt.strftime("%H:%M")


def create_app(config_class=Config) -> Flask:
    app = Flask(__name__)
    app.config.from_object(config_class)

    os.makedirs(app.config["UPLOAD_FOLDER"], exist_ok=True)
    db.init_app(app)

    # Jinja2 filters sesuai SRS Bab 7 (Lokalisasi Indonesia)
    app.jinja_env.filters["rupiah"] = format_rupiah
    app.jinja_env.filters["wib_date"] = format_wib_date
    app.jinja_env.filters["wib_time"] = format_wib_time

    from app.routes.customer import customer_bp
    from app.routes.admin import admin_bp

    app.register_blueprint(customer_bp)
    app.register_blueprint(admin_bp, url_prefix="/admin")

    return app

