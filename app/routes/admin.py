"""Blueprint rute sisi pengelola/kasir (Admin) SudutKafe.

Menangani autentikasi admin, ringkasan dasbor harian, manajemen pesanan masuk
secara real-time, operasi CRUD katalog & stok menu, pelaporan keuangan/closing
(ekspor CSV dan Excel), serta generator QR Code untuk setiap meja kafe.
"""

import os
import uuid
from datetime import datetime
from functools import wraps
from flask import (
    Blueprint,
    Response,
    current_app,
    flash,
    jsonify,
    redirect,
    render_template,
    request,
    session,
    url_for,
)
from sqlalchemy import func
from werkzeug.utils import secure_filename
from app import db
from app.models import Admin, DetailPesanan, KategoriMenu, Menu, Pesanan, now_wib
from app.services.report_service import generate_csv_report, generate_xlsx_report

admin_bp = Blueprint("admin", __name__)


def login_required(f):
    @wraps(f)
    def decorated(*args, **kwargs):
        if not session.get("admin_id"):
            flash("Silakan login terlebih dahulu untuk mengakses dasbor.", "warning")
            return redirect(url_for("admin.login"))
        return f(*args, **kwargs)

    return decorated


def _allowed_file(filename: str) -> bool:
    return (
        "." in filename
        and filename.rsplit(".", 1)[1].lower()
        in current_app.config["ALLOWED_EXTENSIONS"]
    )


def _save_uploaded_image(file_storage) -> str | None:
    if not file_storage or not file_storage.filename:
        return None
    if not _allowed_file(file_storage.filename):
        return None
    ext = file_storage.filename.rsplit(".", 1)[1].lower()
    unique_name = f"menu_{uuid.uuid4().hex[:12]}.{ext}"
    safe_name = secure_filename(unique_name)
    save_path = os.path.join(current_app.config["UPLOAD_FOLDER"], safe_name)
    file_storage.save(save_path)
    return url_for("static", filename=f"uploads/{safe_name}")


@admin_bp.route("/login", methods=["GET", "POST"])
def login():
    if session.get("admin_id"):
        return redirect(url_for("admin.dashboard"))

    if request.method == "POST":
        username = request.form.get("username", "").strip()
        password = request.form.get("password", "")
        remember = request.form.get("remember") == "on"

        admin = Admin.query.filter_by(username=username).first()
        if admin and admin.check_password(password):
            session["admin_id"] = admin.id_admin
            session["admin_nama"] = admin.nama
            session["admin_username"] = admin.username
            session.permanent = remember
            return redirect(url_for("admin.dashboard"))

        flash("Username atau password salah.", "danger")
        return render_template("admin/login.html", username=username)

    return render_template("admin/login.html", username="")


@admin_bp.route("/logout", methods=["POST", "GET"])
def logout():
    session.pop("admin_id", None)
    session.pop("admin_nama", None)
    session.pop("admin_username", None)
    flash("Anda telah keluar dari dasbor admin.", "info")
    return redirect(url_for("admin.login"))


@admin_bp.route("/")
@admin_bp.route("/dashboard")
@login_required
def dashboard():
    """Dashboard Hari Ini sesuai Prototype hal. 13."""
    today = now_wib().date()
    start_today = datetime.combine(today, datetime.min.time())
    end_today = datetime.combine(today, datetime.max.time())

    # Hanya transaksi dengan pembayaran Berhasil (SRS 3.2.3 FR-03)
    paid_today = Pesanan.query.filter(
        Pesanan.status_pembayaran == "Berhasil",
        Pesanan.waktu_transaksi >= start_today,
        Pesanan.waktu_transaksi <= end_today,
    ).all()

    pendapatan_hari_ini = sum(p.total_bayar for p in paid_today)
    total_pesanan_hari_ini = len(paid_today)
    pesanan_aktif_count = sum(
        1 for p in paid_today if p.status_pesanan in ("Masuk", "Diproses")
    )

    # Menu Terlaris & Stok Terjual Hari Ini
    terjual_rows = (
        db.session.query(
            Menu.nama_menu,
            func.sum(DetailPesanan.kuantitas).label("total_qty"),
            func.sum(DetailPesanan.subtotal).label("total_nominal"),
        )
        .join(DetailPesanan, DetailPesanan.id_menu == Menu.id_menu)
        .join(Pesanan, Pesanan.id_pesanan == DetailPesanan.id_pesanan)
        .filter(
            Pesanan.status_pembayaran == "Berhasil",
            Pesanan.waktu_transaksi >= start_today,
            Pesanan.waktu_transaksi <= end_today,
        )
        .group_by(Menu.id_menu, Menu.nama_menu)
        .order_by(func.sum(DetailPesanan.kuantitas).desc())
        .all()
    )

    total_stok_terjual = sum(int(r.total_qty) for r in terjual_rows)
    menu_terlaris = terjual_rows[:5]

    return render_template(
        "admin/dashboard.html",
        pendapatan_hari_ini=pendapatan_hari_ini,
        total_pesanan_hari_ini=total_pesanan_hari_ini,
        pesanan_aktif_count=pesanan_aktif_count,
        total_stok_terjual=total_stok_terjual,
        menu_terlaris=menu_terlaris,
        terjual_rows=terjual_rows,
        today_str=today.strftime("%d-%m-%Y"),
    )


@admin_bp.route("/orders")
@login_required
def orders():
    """Halaman Manajemen Pesanan (Sedang Dikerjakan & Selesai)."""
    tab = request.args.get("tab", "active")

    # SRS 3.2.3 FR-03: Pesanan hanya muncul jika status_pembayaran == 'Berhasil'
    active_orders = (
        Pesanan.query.filter(
            Pesanan.status_pembayaran == "Berhasil",
            Pesanan.status_pesanan.in_(["Masuk", "Diproses"]),
        )
        .order_by(Pesanan.waktu_transaksi.asc())
        .all()
    )

    done_orders = (
        Pesanan.query.filter(
            Pesanan.status_pembayaran == "Berhasil",
            Pesanan.status_pesanan == "Selesai",
        )
        .order_by(Pesanan.waktu_transaksi.desc())
        .limit(50)
        .all()
    )

    return render_template(
        "admin/orders.html",
        tab=tab,
        active_orders=active_orders,
        done_orders=done_orders,
    )


@admin_bp.route("/api/orders")
@login_required
def api_orders():
    """Endpoint polling real-time untuk Dasbor Manajemen Pesanan (SRS 3.3.3 FR-02)."""
    active_orders = (
        Pesanan.query.filter(
            Pesanan.status_pembayaran == "Berhasil",
            Pesanan.status_pesanan.in_(["Masuk", "Diproses"]),
        )
        .order_by(Pesanan.waktu_transaksi.asc())
        .all()
    )
    done_orders = (
        Pesanan.query.filter(
            Pesanan.status_pembayaran == "Berhasil",
            Pesanan.status_pesanan == "Selesai",
        )
        .order_by(Pesanan.waktu_transaksi.desc())
        .limit(50)
        .all()
    )

    return jsonify(
        {
            "active_orders": [o.to_dict() for o in active_orders],
            "done_orders": [o.to_dict() for o in done_orders],
            "active_count": len(active_orders),
        }
    )


@admin_bp.route("/orders/<id_pesanan>/status", methods=["POST"])
@login_required
def update_order_status(id_pesanan):
    """Mengubah status pesanan: Masuk -> Diproses -> Selesai."""
    pesanan = Pesanan.query.get_or_404(id_pesanan)
    new_status = request.form.get("status_pesanan") or (
        request.get_json(silent=True) or {}
    ).get("status_pesanan")

    if new_status not in ("Masuk", "Diproses", "Selesai"):
        if request.is_json:
            return jsonify({"success": False, "message": "Status tidak valid."}), 400
        flash("Status pesanan tidak valid.", "danger")
        return redirect(url_for("admin.orders"))

    pesanan.status_pesanan = new_status
    pesanan.id_admin = session.get("admin_id")
    db.session.commit()

    if request.is_json:
        return jsonify({"success": True, "status_pesanan": new_status})

    flash(f"Pesanan {pesanan.id_pesanan} diperbarui ke status {new_status}.", "success")
    return redirect(url_for("admin.orders"))


@admin_bp.route("/menus")
@login_required
def menus():
    """Halaman Katalog & Stok Menu (CRUD Menu)."""
    q = request.args.get("q", "").strip()
    kategori_id = request.args.get("kategori", "").strip()

    query = Menu.query
    if q:
        query = query.filter(Menu.nama_menu.ilike(f"%{q}%"))
    if kategori_id and kategori_id.isdigit():
        query = query.filter(Menu.id_kategori == int(kategori_id))

    all_menus = query.order_by(Menu.id_kategori.asc(), Menu.nama_menu.asc()).all()
    kategoris = KategoriMenu.query.order_by(KategoriMenu.id_kategori.asc()).all()

    return render_template(
        "admin/menus.html",
        menus=all_menus,
        kategoris=kategoris,
        q=q,
        selected_kategori=kategori_id,
    )


@admin_bp.route("/menus/create", methods=["POST"])
@login_required
def create_menu():
    nama_menu = request.form.get("nama_menu", "").strip()
    harga = request.form.get("harga", "0").strip()
    deskripsi = request.form.get("deskripsi", "").strip()
    id_kategori = request.form.get("id_kategori", "1").strip()
    kuantitas_stok = request.form.get("kuantitas_stok", "10").strip()
    is_favorit = request.form.get("is_favorit") == "on"

    if not nama_menu or not harga.isdigit() or int(harga) <= 0:
        flash("Nama menu dan harga positif wajib diisi dengan benar.", "danger")
        return redirect(url_for("admin.menus"))

    stok_val = max(0, int(kuantitas_stok)) if kuantitas_stok.isdigit() else 0
    kat_val = int(id_kategori) if id_kategori.isdigit() else 1

    foto_url = _save_uploaded_image(request.files.get("foto"))
    if not foto_url:
        foto_url = request.form.get("foto_url", "").strip() or None

    menu = Menu(
        id_kategori=kat_val,
        id_admin=session.get("admin_id"),
        nama_menu=nama_menu[:100],
        harga=int(harga),
        deskripsi=deskripsi,
        kuantitas_stok=stok_val,
        is_aktif=True,
        is_favorit=is_favorit,
        foto_url=foto_url,
    )
    menu.sync_sold_out()

    db.session.add(menu)
    db.session.commit()

    flash(f"Menu '{menu.nama_menu}' berhasil ditambahkan.", "success")
    return redirect(url_for("admin.menus"))


@admin_bp.route("/menus/<int:id_menu>/edit", methods=["POST"])
@login_required
def edit_menu(id_menu):
    menu = Menu.query.get_or_404(id_menu)
    nama_menu = request.form.get("nama_menu", "").strip()
    harga = request.form.get("harga", "").strip()
    deskripsi = request.form.get("deskripsi", "").strip()
    id_kategori = request.form.get("id_kategori", "").strip()
    kuantitas_stok = request.form.get("kuantitas_stok", "").strip()
    is_favorit = request.form.get("is_favorit") == "on"

    if not nama_menu or not harga.isdigit() or int(harga) <= 0:
        flash("Nama menu dan harga positif wajib diisi.", "danger")
        return redirect(url_for("admin.menus"))

    menu.nama_menu = nama_menu[:100]
    menu.harga = int(harga)
    menu.deskripsi = deskripsi
    if id_kategori.isdigit():
        menu.id_kategori = int(id_kategori)
    if kuantitas_stok.isdigit():
        menu.kuantitas_stok = max(0, int(kuantitas_stok))
    menu.is_favorit = is_favorit
    menu.id_admin = session.get("admin_id")

    uploaded = _save_uploaded_image(request.files.get("foto"))
    if uploaded:
        menu.foto_url = uploaded
    elif request.form.get("foto_url", "").strip():
        menu.foto_url = request.form.get("foto_url", "").strip()

    menu.sync_sold_out()
    db.session.commit()

    flash(f"Menu '{menu.nama_menu}' berhasil diperbarui.", "success")
    return redirect(url_for("admin.menus"))


@admin_bp.route("/menus/<int:id_menu>/stock", methods=["POST"])
@login_required
def update_stock(id_menu):
    menu = Menu.query.get_or_404(id_menu)
    stok_str = request.form.get("kuantitas_stok", "").strip()
    if not stok_str.isdigit():
        flash("Kuantitas stok harus berupa angka >= 0.", "danger")
        return redirect(url_for("admin.menus"))

    menu.kuantitas_stok = max(0, int(stok_str))
    menu.sync_sold_out()
    menu.id_admin = session.get("admin_id")
    db.session.commit()

    flash(f"Stok '{menu.nama_menu}' diperbarui menjadi {menu.kuantitas_stok}.", "success")
    return redirect(url_for("admin.menus"))


@admin_bp.route("/menus/<int:id_menu>/toggle", methods=["POST"])
@login_required
def toggle_menu(id_menu):
    menu = Menu.query.get_or_404(id_menu)
    menu.is_aktif = not menu.is_aktif
    menu.id_admin = session.get("admin_id")
    db.session.commit()

    status_label = "diaktifkan" if menu.is_aktif else "dinonaktifkan"
    flash(f"Menu '{menu.nama_menu}' berhasil {status_label}.", "info")
    return redirect(url_for("admin.menus"))


@admin_bp.route("/menus/<int:id_menu>/delete", methods=["POST"])
@login_required
def delete_menu(id_menu):
    menu = Menu.query.get_or_404(id_menu)
    if DetailPesanan.query.filter_by(id_menu=id_menu).first():
        menu.is_aktif = False
        db.session.commit()
        flash(
            f"Menu '{menu.nama_menu}' memiliki riwayat transaksi sehingga dinonaktifkan agar data laporan tetap terjaga.",
            "warning",
        )
        return redirect(url_for("admin.menus"))

    db.session.delete(menu)
    db.session.commit()
    flash(f"Menu '{menu.nama_menu}' berhasil dihapus.", "success")
    return redirect(url_for("admin.menus"))


def _parse_date_range(start_str: str, end_str: str) -> tuple[datetime, datetime, str, str]:
    today = now_wib().date()
    try:
        start_d = datetime.strptime(start_str, "%Y-%m-%d").date() if start_str else today
    except ValueError:
        start_d = today
    try:
        end_d = datetime.strptime(end_str, "%Y-%m-%d").date() if end_str else today
    except ValueError:
        end_d = today

    if end_d < start_d:
        end_d = start_d

    start_dt = datetime.combine(start_d, datetime.min.time())
    end_dt = datetime.combine(end_d, datetime.max.time())
    return start_dt, end_dt, start_d.strftime("%Y-%m-%d"), end_d.strftime("%Y-%m-%d")


@admin_bp.route("/reports")
@login_required
def reports():
    """Halaman Laporan Penjualan & Rekapitulasi (Closing)."""
    start_dt, end_dt, start_str, end_str = _parse_date_range(
        request.args.get("start_date", ""),
        request.args.get("end_date", ""),
    )

    # SRS 4.3: status pembayaran "Berhasil" dan status operasional "Selesai"
    orders = (
        Pesanan.query.filter(
            Pesanan.status_pembayaran == "Berhasil",
            Pesanan.status_pesanan == "Selesai",
            Pesanan.waktu_transaksi >= start_dt,
            Pesanan.waktu_transaksi <= end_dt,
        )
        .order_by(Pesanan.waktu_transaksi.asc())
        .all()
    )

    total_pendapatan = sum(o.total_bayar for o in orders)

    return render_template(
        "admin/reports.html",
        orders=orders,
        total_pendapatan=total_pendapatan,
        start_date=start_str,
        end_date=end_str,
    )


@admin_bp.route("/reports/export/<fmt>")
@login_required
def export_report(fmt):
    """Ekspor Laporan Penjualan ke CSV atau Excel (.xlsx)."""
    start_dt, end_dt, start_str, end_str = _parse_date_range(
        request.args.get("start_date", ""),
        request.args.get("end_date", ""),
    )

    orders = (
        Pesanan.query.filter(
            Pesanan.status_pembayaran == "Berhasil",
            Pesanan.status_pesanan == "Selesai",
            Pesanan.waktu_transaksi >= start_dt,
            Pesanan.waktu_transaksi <= end_dt,
        )
        .order_by(Pesanan.waktu_transaksi.asc())
        .all()
    )

    if fmt == "csv":
        data = generate_csv_report(orders)
        return Response(
            data,
            mimetype="text/csv; charset=utf-8",
            headers={
                "Content-Disposition": f"attachment; filename=laporan_sudutkafe_{start_str}_sd_{end_str}.csv"
            },
        )
    elif fmt == "xlsx":
        data = generate_xlsx_report(orders, start_str, end_str)
        return Response(
            data,
            mimetype="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            headers={
                "Content-Disposition": f"attachment; filename=laporan_sudutkafe_{start_str}_sd_{end_str}.xlsx"
            },
        )

    flash("Format ekspor tidak didukung.", "danger")
    return redirect(url_for("admin.reports"))


@admin_bp.route("/qr-tables")
@login_required
def qr_tables():
    """Halaman Generator QR Code untuk Meja Kafe."""
    total_tables = request.args.get("total", "12")
    count = int(total_tables) if total_tables.isdigit() else 12
    count = max(1, min(count, 50))
    tables = [str(i) for i in range(1, count + 1)]
    return render_template("admin/qr_tables.html", tables=tables, total=count)

