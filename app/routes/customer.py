"""Blueprint rute sisi pelanggan (Customer) SudutKafe.

Menangani alur pemesanan mandiri berbasis QR Code meja: halaman sambutan,
katalog menu visual, pengelolaan keranjang belanja, checkout dengan reservasi
stok atomik, pembayaran QRIS dinamis Midtrans, webhook callback, serta struk digital.
"""

from datetime import timedelta
from flask import (
    Blueprint,
    current_app,
    jsonify,
    redirect,
    render_template,
    request,
    session,
    url_for,
    flash,
)
from app import db
from app.models import DetailPesanan, KategoriMenu, Menu, Pesanan, now_wib
from app.services.midtrans_service import (
    check_qris_status,
    create_qris_charge,
    verify_midtrans_signature,
)

customer_bp = Blueprint("customer", __name__)


def _expire_stale_orders():
    """Mengubah pesanan Pending yang sudah lewat batas waktu menjadi Kedaluwarsa dan mengembalikan stok."""
    now = now_wib()
    stale_orders = Pesanan.query.filter(
        Pesanan.status_pembayaran == "Pending",
        Pesanan.expired_at.isnot(None),
        Pesanan.expired_at < now,
    ).all()

    if not stale_orders:
        return

    for order in stale_orders:
        order.status_pembayaran = "Kedaluwarsa"
        for detail in order.details:
            menu = Menu.query.get(detail.id_menu)
            if menu:
                menu.kuantitas_stok += detail.kuantitas
                menu.sync_sold_out()

    db.session.commit()


def _generate_order_id() -> str:
    """Menghasilkan ID Pesanan berformat ORD-YYYYMMDD-NNNN."""
    today_str = now_wib().strftime("%Y%m%d")
    prefix = f"ORD-{today_str}-"
    last_order = (
        Pesanan.query.filter(Pesanan.id_pesanan.like(f"{prefix}%"))
        .order_by(Pesanan.id_pesanan.desc())
        .first()
    )
    if last_order:
        try:
            last_seq = int(last_order.id_pesanan.split("-")[-1])
        except ValueError:
            last_seq = 0
        next_seq = last_seq + 1
    else:
        next_seq = 1
    return f"{prefix}{next_seq:04d}"


def _get_cart() -> dict:
    """Mengambil keranjang dari session: {str(id_menu): qty}."""
    cart = session.get("cart", {})
    if not isinstance(cart, dict):
        cart = {}
    return cart


def _build_cart_summary(cart: dict) -> tuple[list[dict], int, int]:
    """Mengembalikan (items, total_qty, subtotal_harga)."""
    if not cart:
        return [], 0, 0

    menu_ids = [int(mid) for mid in cart.keys() if str(mid).isdigit()]
    menus = Menu.query.filter(Menu.id_menu.in_(menu_ids)).all()
    menu_map = {m.id_menu: m for m in menus}

    items = []
    total_qty = 0
    subtotal_harga = 0

    for mid_str, qty in cart.items():
        if not str(mid_str).isdigit():
            continue
        mid = int(mid_str)
        menu = menu_map.get(mid)
        if not menu or qty <= 0:
            continue
        item_sub = menu.harga * int(qty)
        items.append(
            {
                "id_menu": menu.id_menu,
                "nama_menu": menu.nama_menu,
                "deskripsi": menu.deskripsi or "",
                "foto_url": menu.foto_url,
                "harga": menu.harga,
                "kuantitas": int(qty),
                "stok": menu.kuantitas_stok,
                "is_available": menu.is_available,
                "subtotal": item_sub,
            }
        )
        total_qty += int(qty)
        subtotal_harga += item_sub

    return items, total_qty, subtotal_harga


@customer_bp.route("/", methods=["GET", "POST"])
def welcome():
    """Halaman Sambutan Pelanggan + deteksi parameter nomor meja dari QR Code."""
    meja_qr = request.args.get("meja", "").strip()
    if meja_qr:
        session["nomor_meja"] = meja_qr[:10]

    if request.method == "POST":
        nama = request.form.get("nama", "").strip()
        nomor_meja = request.form.get("nomor_meja", "").strip()

        if not nama or not nomor_meja:
            flash("Nama dan Nomor Meja wajib diisi untuk melanjutkan.", "warning")
            return render_template(
                "customer/welcome.html",
                nama=nama,
                nomor_meja=nomor_meja or meja_qr,
            )

        session.permanent = True
        session["nama_pelanggan"] = nama[:100]
        session["nomor_meja"] = nomor_meja[:10]
        return redirect(url_for("customer.menu_catalog"))

    return render_template(
        "customer/welcome.html",
        nama=session.get("nama_pelanggan", ""),
        nomor_meja=meja_qr or session.get("nomor_meja", ""),
    )


@customer_bp.route("/menu")
def menu_catalog():
    """Halaman Katalog Menu Visual Grid."""
    if not session.get("nomor_meja"):
        return redirect(url_for("customer.welcome"))

    _expire_stale_orders()

    kategoris = KategoriMenu.query.order_by(KategoriMenu.id_kategori.asc()).all()
    menus = (
        Menu.query.filter_by(is_aktif=True)
        .order_by(Menu.id_kategori.asc(), Menu.is_favorit.desc(), Menu.nama_menu.asc())
        .all()
    )

    cart = _get_cart()
    _, total_qty, subtotal_harga = _build_cart_summary(cart)

    return render_template(
        "customer/menu.html",
        kategoris=kategoris,
        menus=menus,
        cart=cart,
        total_qty=total_qty,
        subtotal_harga=subtotal_harga,
        nama_pelanggan=session.get("nama_pelanggan", "Pelanggan"),
        nomor_meja=session.get("nomor_meja", "-"),
    )


@customer_bp.route("/api/menu/stock")
def api_menu_stock():
    """Endpoint sinkronisasi stok real-time untuk halaman katalog pelanggan."""
    _expire_stale_orders()
    menus = Menu.query.filter_by(is_aktif=True).all()
    return jsonify(
        {
            "menus": [
                {
                    "id_menu": m.id_menu,
                    "kuantitas_stok": m.kuantitas_stok,
                    "status_sold_out": m.status_sold_out,
                    "is_available": m.is_available,
                }
                for m in menus
            ]
        }
    )


@customer_bp.route("/api/cart/update", methods=["POST"])
def api_cart_update():
    """Menambah, mengubah, atau menghapus item di keranjang dengan validasi stok real-time."""
    if not session.get("nomor_meja"):
        return jsonify({"success": False, "message": "Sesi meja tidak ditemukan."}), 400

    data = request.get_json(silent=True) or {}
    id_menu = data.get("id_menu")
    action = data.get("action", "set")  # add, sub, set, remove
    qty_input = data.get("kuantitas")

    if not id_menu:
        return jsonify({"success": False, "message": "ID menu tidak valid."}), 400

    menu = Menu.query.get(int(id_menu))
    if not menu or not menu.is_aktif:
        return jsonify({"success": False, "message": "Menu tidak ditemukan."}), 404

    cart = _get_cart()
    key = str(menu.id_menu)
    current_qty = int(cart.get(key, 0))

    if action == "add":
        new_qty = current_qty + 1
    elif action == "sub":
        new_qty = max(0, current_qty - 1)
    elif action == "remove":
        new_qty = 0
    else:
        try:
            new_qty = max(0, int(qty_input))
        except (TypeError, ValueError):
            new_qty = current_qty

    # Validasi stok sesuai SRS 3.1.3 FR-03 & FR-04
    if new_qty > current_qty:
        if menu.kuantitas_stok <= 0 or menu.status_sold_out == "Sold Out":
            return (
                jsonify(
                    {
                        "success": False,
                        "message": "Mohon maaf, stok untuk menu ini baru saja habis",
                        "kuantitas": current_qty,
                        "stok": menu.kuantitas_stok,
                        "status_sold_out": menu.status_sold_out,
                    }
                ),
                409,
            )
        if new_qty > menu.kuantitas_stok:
            return (
                jsonify(
                    {
                        "success": False,
                        "message": f"Mohon maaf, sisa stok {menu.nama_menu} hanya {menu.kuantitas_stok}.",
                        "kuantitas": current_qty,
                        "stok": menu.kuantitas_stok,
                        "status_sold_out": menu.status_sold_out,
                    }
                ),
                409,
            )

    if new_qty <= 0:
        cart.pop(key, None)
    else:
        cart[key] = new_qty

    session["cart"] = cart
    session.modified = True

    items, total_qty, subtotal_harga = _build_cart_summary(cart)
    biaya_lainnya = current_app.config.get("BIAYA_LAINNYA", 0) if total_qty > 0 else 0

    return jsonify(
        {
            "success": True,
            "id_menu": menu.id_menu,
            "kuantitas": new_qty,
            "total_qty": total_qty,
            "subtotal": subtotal_harga,
            "biaya_lainnya": biaya_lainnya,
            "total_bayar": subtotal_harga + biaya_lainnya,
            "items": items,
        }
    )


@customer_bp.route("/cart")
def cart_view():
    """Halaman Keranjang Belanja (Pesanan Kamu)."""
    if not session.get("nomor_meja"):
        return redirect(url_for("customer.welcome"))

    _expire_stale_orders()
    cart = _get_cart()
    items, total_qty, subtotal_harga = _build_cart_summary(cart)
    biaya_lainnya = current_app.config.get("BIAYA_LAINNYA", 0) if total_qty > 0 else 0
    total_bayar = subtotal_harga + biaya_lainnya

    return render_template(
        "customer/cart.html",
        items=items,
        total_qty=total_qty,
        subtotal_harga=subtotal_harga,
        biaya_lainnya=biaya_lainnya,
        total_bayar=total_bayar,
        catatan=session.get("catatan", ""),
        nama_pelanggan=session.get("nama_pelanggan", "Pelanggan"),
        nomor_meja=session.get("nomor_meja", "-"),
    )


@customer_bp.route("/checkout", methods=["POST"])
def checkout():
    """Mengunci keranjang, reservasi stok, membuat Pesanan & QRIS dinamis."""
    if not session.get("nomor_meja"):
        return redirect(url_for("customer.welcome"))

    _expire_stale_orders()

    cart = _get_cart()
    if not cart:
        flash("Keranjang belanja kamu masih kosong.", "warning")
        return redirect(url_for("customer.menu_catalog"))

    catatan = request.form.get("catatan", "").strip()
    session["catatan"] = catatan

    menu_ids = sorted([int(mid) for mid in cart.keys() if str(mid).isdigit()])
    if not menu_ids:
        flash("Keranjang belanja tidak valid.", "warning")
        return redirect(url_for("customer.menu_catalog"))

    try:
        # Lock baris menu untuk mencegah double-ordering / race condition
        locked_menus = (
            db.session.query(Menu)
            .filter(Menu.id_menu.in_(menu_ids))
            .with_for_update()
            .all()
        )
        menu_map = {m.id_menu: m for m in locked_menus}

        order_items = []
        subtotal_harga = 0

        for mid in menu_ids:
            qty = int(cart.get(str(mid), 0))
            if qty <= 0:
                continue
            menu = menu_map.get(mid)
            if not menu or not menu.is_aktif:
                db.session.rollback()
                flash("Salah satu menu sudah tidak tersedia.", "danger")
                return redirect(url_for("customer.cart_view"))

            if menu.kuantitas_stok < qty:
                db.session.rollback()
                flash(
                    f"Mohon maaf, stok untuk {menu.nama_menu} tidak mencukupi (tersisa {menu.kuantitas_stok}).",
                    "danger",
                )
                return redirect(url_for("customer.cart_view"))

            item_sub = menu.harga * qty
            subtotal_harga += item_sub
            order_items.append(
                {
                    "menu": menu,
                    "id_menu": menu.id_menu,
                    "nama_menu": menu.nama_menu,
                    "harga": menu.harga,
                    "kuantitas": qty,
                    "subtotal": item_sub,
                }
            )

        if not order_items:
            db.session.rollback()
            flash("Keranjang belanja kamu masih kosong.", "warning")
            return redirect(url_for("customer.menu_catalog"))

        # Reservasi stok (akan dikembalikan otomatis jika pembayaran Kedaluwarsa)
        for item in order_items:
            m = item["menu"]
            m.kuantitas_stok -= item["kuantitas"]
            m.sync_sold_out()

        biaya_lainnya = current_app.config.get("BIAYA_LAINNYA", 0)
        total_bayar = subtotal_harga + biaya_lainnya
        now = now_wib()
        expired_at = now + timedelta(
            minutes=current_app.config.get("QRIS_TIMEOUT_MINUTES", 10)
        )
        order_id = _generate_order_id()

        pesanan = Pesanan(
            id_pesanan=order_id,
            nama_pelanggan=session.get("nama_pelanggan", "Pelanggan"),
            nomor_meja=session.get("nomor_meja", "-"),
            catatan=catatan,
            waktu_transaksi=now,
            subtotal=subtotal_harga,
            biaya_lainnya=biaya_lainnya,
            total_bayar=total_bayar,
            status_pembayaran="Pending",
            status_pesanan="Masuk",
            midtrans_order_id=order_id,
            expired_at=expired_at,
        )
        db.session.add(pesanan)
        db.session.flush()

        for item in order_items:
            detail = DetailPesanan(
                id_pesanan=pesanan.id_pesanan,
                id_menu=item["id_menu"],
                kuantitas=item["kuantitas"],
                subtotal=item["subtotal"],
            )
            db.session.add(detail)

        # Panggil Midtrans Core API untuk generate QRIS dinamis
        qris_res = create_qris_charge(pesanan, order_items)
        if qris_res.get("success"):
            pesanan.qris_url = qris_res.get("qris_url")
            pesanan.qris_string = qris_res.get("qris_string")

        db.session.commit()

        # Kosongkan keranjang setelah checkout dikunci
        session.pop("cart", None)
        session.pop("catatan", None)
        session.modified = True

        return redirect(url_for("customer.payment_page", id_pesanan=pesanan.id_pesanan))

    except Exception as exc:
        db.session.rollback()
        flash(f"Terjadi kesalahan saat memproses pesanan: {exc}", "danger")
        return redirect(url_for("customer.cart_view"))


@customer_bp.route("/payment/<id_pesanan>")
def payment_page(id_pesanan):
    """Halaman QRIS Dinamis dan Menunggu Verifikasi Pembayaran."""
    _expire_stale_orders()
    pesanan = Pesanan.query.get_or_404(id_pesanan)

    if pesanan.status_pembayaran == "Berhasil":
        return redirect(url_for("customer.receipt_page", id_pesanan=pesanan.id_pesanan))

    midtrans_configured = bool(current_app.config.get("MIDTRANS_SERVER_KEY"))
    is_debug = bool(current_app.config.get("DEBUG"))

    return render_template(
        "customer/payment.html",
        pesanan=pesanan,
        midtrans_configured=midtrans_configured,
        is_debug=is_debug,
    )


@customer_bp.route("/api/order/<id_pesanan>/status")
def api_order_status(id_pesanan):
    """Polling status pembayaran real-time (DB + Midtrans Status API)."""
    _expire_stale_orders()
    pesanan = Pesanan.query.get_or_404(id_pesanan)

    if pesanan.status_pembayaran == "Pending" and current_app.config.get("MIDTRANS_SERVER_KEY"):
        mt_status = check_qris_status(pesanan.id_pesanan)
        if mt_status.get("success"):
            tx_status = mt_status.get("transaction_status")
            if tx_status in ("settlement", "capture"):
                pesanan.status_pembayaran = "Berhasil"
                db.session.commit()
            elif tx_status in ("expire", "cancel", "deny"):
                pesanan.status_pembayaran = "Kedaluwarsa"
                for detail in pesanan.details:
                    m = Menu.query.get(detail.id_menu)
                    if m:
                        m.kuantitas_stok += detail.kuantitas
                        m.sync_sold_out()
                db.session.commit()

    return jsonify(
        {
            "id_pesanan": pesanan.id_pesanan,
            "status_pembayaran": pesanan.status_pembayaran,
            "status_pesanan": pesanan.status_pesanan,
            "redirect_url": (
                url_for("customer.receipt_page", id_pesanan=pesanan.id_pesanan)
                if pesanan.status_pembayaran == "Berhasil"
                else None
            ),
        }
    )


@customer_bp.route("/api/midtrans/notification", methods=["POST"])
def midtrans_notification():
    """Webhook resmi callback dari Midtrans Payment Gateway."""
    payload = request.get_json(silent=True) or {}
    order_id = payload.get("order_id", "")
    status_code = str(payload.get("status_code", ""))
    gross_amount = str(payload.get("gross_amount", ""))
    signature_key = payload.get("signature_key", "")
    tx_status = payload.get("transaction_status", "")

    if not verify_midtrans_signature(order_id, status_code, gross_amount, signature_key):
        return jsonify({"message": "Invalid signature"}), 403

    pesanan = Pesanan.query.get(order_id)
    if not pesanan:
        return jsonify({"message": "Order not found"}), 404

    if tx_status in ("settlement", "capture"):
        pesanan.status_pembayaran = "Berhasil"
        db.session.commit()
    elif tx_status in ("expire", "cancel", "deny") and pesanan.status_pembayaran == "Pending":
        pesanan.status_pembayaran = "Kedaluwarsa"
        for detail in pesanan.details:
            m = Menu.query.get(detail.id_menu)
            if m:
                m.kuantitas_stok += detail.kuantitas
                m.sync_sold_out()
        db.session.commit()

    return jsonify({"message": "OK"}), 200


@customer_bp.route("/api/payment/simulate/<id_pesanan>", methods=["POST"])
def simulate_payment(id_pesanan):
    """Simulator pembayaran lokal untuk pengujian saat Sandbox / belum ada API key Midtrans."""
    if not current_app.config.get("DEBUG") and current_app.config.get("MIDTRANS_SERVER_KEY"):
        return jsonify({"success": False, "message": "Simulasi dinonaktifkan di mode produksi."}), 403

    pesanan = Pesanan.query.get_or_404(id_pesanan)
    if pesanan.status_pembayaran != "Pending":
        return jsonify({"success": False, "message": f"Status pesanan sudah {pesanan.status_pembayaran}."}), 400

    data = request.get_json(silent=True) or {}
    outcome = data.get("outcome", "success")

    if outcome == "success":
        pesanan.status_pembayaran = "Berhasil"
        db.session.commit()
        return jsonify(
            {
                "success": True,
                "status_pembayaran": "Berhasil",
                "redirect_url": url_for("customer.receipt_page", id_pesanan=pesanan.id_pesanan),
            }
        )
    else:
        pesanan.status_pembayaran = "Kedaluwarsa"
        for detail in pesanan.details:
            m = Menu.query.get(detail.id_menu)
            if m:
                m.kuantitas_stok += detail.kuantitas
                m.sync_sold_out()
        db.session.commit()
        return jsonify({"success": True, "status_pembayaran": "Kedaluwarsa"})


@customer_bp.route("/receipt/<id_pesanan>")
def receipt_page(id_pesanan):
    """Halaman Pembayaran Berhasil & Struk Digital."""
    pesanan = Pesanan.query.get_or_404(id_pesanan)
    if pesanan.status_pembayaran != "Berhasil":
        return redirect(url_for("customer.payment_page", id_pesanan=pesanan.id_pesanan))

    return render_template("customer/receipt.html", pesanan=pesanan)

