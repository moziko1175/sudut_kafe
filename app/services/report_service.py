"""Layanan pembuatan laporan penjualan harian dan rekapitulasi closing (SRS Bab 4.3).

Menghasilkan berkas ekspor berformat CSV dan Excel (.xlsx) yang memuat rincian
transaksi berstatus pembayaran 'Berhasil' dan operasional 'Selesai'.
"""

import csv
import io
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill, Alignment, Border, Side


def _build_report_rows(orders: list) -> tuple[list[list], int]:
    """Menyusun baris data laporan kronologis serta menghitung total pendapatan kotor."""
    rows = []
    total_pendapatan = 0

    for order in orders:
        tanggal = order.waktu_transaksi.strftime("%d-%m-%Y")
        waktu = order.waktu_transaksi.strftime("%H:%M")
        rincian_items = ", ".join(
            f"{d.menu.nama_menu if d.menu else 'Menu Dihapus'} ({d.kuantitas}x)"
            for d in order.details
        )
        rows.append(
            [
                tanggal,
                waktu,
                order.id_pesanan,
                order.nomor_meja,
                order.nama_pelanggan,
                rincian_items,
                int(order.total_bayar),
            ]
        )
        total_pendapatan += int(order.total_bayar)

    return rows, total_pendapatan


def generate_csv_report(orders: list) -> bytes:
    """Menghasilkan file CSV laporan penjualan sesuai SRS Bab 3.4 & 4.3."""
    output = io.StringIO()
    writer = csv.writer(output)

    headers = [
        "Tanggal",
        "Waktu Transaksi",
        "Nomor/ID Pesanan",
        "Nomor Meja",
        "Nama Pelanggan",
        "Rincian Item Terjual",
        "Total Nominal (Rp)",
    ]
    writer.writerow(headers)

    rows, total_pendapatan = _build_report_rows(orders)
    for row in rows:
        writer.writerow(row)

    writer.writerow([])
    writer.writerow(["", "", "", "", "", "Total Pendapatan Kotor Keseluruhan", total_pendapatan])

    # UTF-8 BOM agar dibuka rapi di Microsoft Excel Indonesia
    return output.getvalue().encode("utf-8-sig")


def generate_xlsx_report(orders: list, start_date: str, end_date: str) -> bytes:
    """Menghasilkan file Excel (.xlsx) laporan penjualan dengan format rapi."""
    wb = Workbook()
    ws = wb.active
    ws.title = "Laporan Penjualan"

    # Judul
    ws.merge_cells("A1:G1")
    ws["A1"] = "LAPORAN PENJUALAN & REKAPITULASI SUDUTKAFE"
    ws["A1"].font = Font(name="Calibri", size=14, bold=True, color="4A2C1D")
    ws["A1"].alignment = Alignment(horizontal="center")

    ws.merge_cells("A2:G2")
    ws["A2"] = f"Periode: {start_date} s/d {end_date} (WIB)"
    ws["A2"].font = Font(name="Calibri", size=10, italic=True, color="6B5244")
    ws["A2"].alignment = Alignment(horizontal="center")

    headers = [
        "Tanggal",
        "Waktu Transaksi",
        "Nomor/ID Pesanan",
        "Nomor Meja",
        "Nama Pelanggan",
        "Rincian Item Terjual",
        "Total Nominal (Rp)",
    ]
    header_fill = PatternFill(start_color="4A2C1D", end_color="4A2C1D", fill_type="solid")
    header_font = Font(name="Calibri", size=11, bold=True, color="FFFFFF")
    thin_border = Border(
        left=Side(style="thin", color="D9CFC1"),
        right=Side(style="thin", color="D9CFC1"),
        top=Side(style="thin", color="D9CFC1"),
        bottom=Side(style="thin", color="D9CFC1"),
    )

    ws.append([])
    ws.append(headers)
    header_row = ws.max_row
    for col_idx in range(1, len(headers) + 1):
        cell = ws.cell(row=header_row, column=col_idx)
        cell.fill = header_fill
        cell.font = header_font
        cell.alignment = Alignment(horizontal="center", vertical="center")
        cell.border = thin_border

    rows, total_pendapatan = _build_report_rows(orders)
    for row in rows:
        ws.append(row)
        r_idx = ws.max_row
        for c_idx in range(1, len(headers) + 1):
            cell = ws.cell(row=r_idx, column=c_idx)
            cell.border = thin_border
            if c_idx == 7:
                cell.number_format = '#,##0'
                cell.alignment = Alignment(horizontal="right")
            elif c_idx in (1, 2, 4):
                cell.alignment = Alignment(horizontal="center")

    # Baris Total Pendapatan Kotor
    ws.append([])
    total_row = ws.max_row + 1
    ws.cell(row=total_row, column=6, value="Total Pendapatan Kotor Keseluruhan").font = Font(
        bold=True, color="4A2C1D"
    )
    total_cell = ws.cell(row=total_row, column=7, value=total_pendapatan)
    total_cell.font = Font(bold=True, size=12, color="4A2C1D")
    total_cell.number_format = '#,##0'
    total_cell.fill = PatternFill(start_color="EFE6D8", end_color="EFE6D8", fill_type="solid")

    # Lebar kolom
    widths = [14, 16, 22, 13, 20, 42, 20]
    for i, w in enumerate(widths, start=1):
        col_letter = chr(64 + i)
        ws.column_dimensions[col_letter].width = w

    bio = io.BytesIO()
    wb.save(bio)
    bio.seek(0)
    return bio.getvalue()

