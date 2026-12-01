"""Layanan integrasi Midtrans Core API untuk QRIS dinamis dan verifikasi webhook.

Mendukung lingkungan Sandbox maupun Production sesuai nilai konfigurasi
``MIDTRANS_IS_PRODUCTION`` pada aplikasi.
"""

import base64
import hashlib
import requests
from flask import current_app


def _get_base_url() -> str:
    """Mengembalikan URL dasar API Midtrans sesuai mode Sandbox/Production."""
    if current_app.config.get("MIDTRANS_IS_PRODUCTION"):
        return "https://api.midtrans.com"
    return "https://api.sandbox.midtrans.com"


def _get_auth_header(server_key: str) -> dict:
    """Menyusun header otorisasi HTTP Basic menggunakan Server Key Midtrans."""
    token = base64.b64encode(f"{server_key}:".encode("utf-8")).decode("utf-8")
    return {
        "Accept": "application/json",
        "Content-Type": "application/json",
        "Authorization": f"Basic {token}",
    }


def create_qris_charge(pesanan, items: list[dict]) -> dict:
    """
    Membuat transaksi QRIS dinamis melalui Midtrans Core API (/v2/charge).

    Returns dict:
        {
            "success": bool,
            "mode": "midtrans" | "unconfigured",
            "qris_url": str | None,
            "qris_string": str | None,
            "order_id": str,
            "message": str,
        }
    """
    server_key = current_app.config.get("MIDTRANS_SERVER_KEY", "")
    if not server_key:
        return {
            "success": False,
            "mode": "unconfigured",
            "qris_url": None,
            "qris_string": None,
            "order_id": pesanan.id_pesanan,
            "message": "MIDTRANS_SERVER_KEY belum dikonfigurasi di file .env.",
        }

    url = f"{_get_base_url()}/v2/charge"
    expiry_minutes = current_app.config.get("QRIS_TIMEOUT_MINUTES", 10)

    item_details = [
        {
            "id": str(item["id_menu"]),
            "price": int(item["harga"]),
            "quantity": int(item["kuantitas"]),
            "name": item["nama_menu"][:50],
        }
        for item in items
    ]
    if pesanan.biaya_lainnya and pesanan.biaya_lainnya > 0:
        item_details.append(
            {
                "id": "FEE-01",
                "price": int(pesanan.biaya_lainnya),
                "quantity": 1,
                "name": "Biaya Layanan",
            }
        )

    payload = {
        "payment_type": "qris",
        "transaction_details": {
            "order_id": pesanan.id_pesanan,
            "gross_amount": int(pesanan.total_bayar),
        },
        "item_details": item_details,
        "customer_details": {
            "first_name": pesanan.nama_pelanggan[:50],
        },
        "qris": {
            "acquirer": "gopay",
        },
        "custom_expiry": {
            "expiry_duration": expiry_minutes,
            "unit": "minute",
        },
    }

    try:
        resp = requests.post(
            url, json=payload, headers=_get_auth_header(server_key), timeout=15
        )
        data = resp.json()
    except requests.RequestException as exc:
        return {
            "success": False,
            "mode": "error",
            "qris_url": None,
            "qris_string": None,
            "order_id": pesanan.id_pesanan,
            "message": f"Gagal terhubung ke Midtrans: {exc}",
        }

    status_code = str(data.get("status_code", ""))
    if status_code not in ("200", "201"):
        return {
            "success": False,
            "mode": "error",
            "qris_url": None,
            "qris_string": None,
            "order_id": pesanan.id_pesanan,
            "message": data.get("status_message", "Gagal membuat QRIS di Midtrans."),
        }

    qris_url = None
    for action in data.get("actions", []):
        if action.get("name") == "generate-qr-code":
            qris_url = action.get("url")
            break

    return {
        "success": True,
        "mode": "midtrans",
        "qris_url": qris_url,
        "qris_string": data.get("qr_string"),
        "order_id": data.get("order_id", pesanan.id_pesanan),
        "message": "QRIS dinamis berhasil dibuat.",
    }


def check_qris_status(order_id: str) -> dict:
    """Mengecek status transaksi langsung ke Midtrans Status API (/v2/{order_id}/status)."""
    server_key = current_app.config.get("MIDTRANS_SERVER_KEY", "")
    if not server_key:
        return {"success": False, "transaction_status": None}

    url = f"{_get_base_url()}/v2/{order_id}/status"
    try:
        resp = requests.get(url, headers=_get_auth_header(server_key), timeout=10)
        data = resp.json()
        return {
            "success": True,
            "transaction_status": data.get("transaction_status"),
            "fraud_status": data.get("fraud_status"),
            "gross_amount": data.get("gross_amount"),
        }
    except requests.RequestException:
        return {"success": False, "transaction_status": None}


def verify_midtrans_signature(
    order_id: str, status_code: str, gross_amount: str, signature_key: str
) -> bool:
    """Memverifikasi ``signature_key`` SHA-512 pada notifikasi webhook Midtrans.

    Mencegah spoofing callback pembayaran dengan mencocokkan hash dari
    ``order_id + status_code + gross_amount + server_key``.
    """
    server_key = current_app.config.get("MIDTRANS_SERVER_KEY", "")
    if not server_key or not signature_key:
        return False

    raw = f"{order_id}{status_code}{gross_amount}{server_key}"
    expected = hashlib.sha512(raw.encode("utf-8")).hexdigest()
    return expected == signature_key

