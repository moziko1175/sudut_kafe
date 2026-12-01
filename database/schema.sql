-- =============================================================================
-- Skema Basis Data MySQL — Aplikasi Web Menu Digital SudutKafe
-- Mengacu pada Spesifikasi Kebutuhan Perangkat Lunak (SRS) Bab 4.1 & 4.2
-- =============================================================================

CREATE DATABASE IF NOT EXISTS `sudutkafe_db`
  CHARACTER SET utf8mb4
  COLLATE utf8mb4_unicode_ci;

USE `sudutkafe_db`;

-- 1. Tabel Admin
CREATE TABLE IF NOT EXISTS `admin` (
  `id_admin` INT(11) NOT NULL AUTO_INCREMENT,
  `username` VARCHAR(50) NOT NULL UNIQUE,
  `password` VARCHAR(255) NOT NULL,
  `nama` VARCHAR(100) NOT NULL,
  PRIMARY KEY (`id_admin`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 2. Tabel Kategori_menu
CREATE TABLE IF NOT EXISTS `kategori_menu` (
  `id_kategori` INT(11) NOT NULL AUTO_INCREMENT,
  `nama_kategori` VARCHAR(50) NOT NULL UNIQUE,
  PRIMARY KEY (`id_kategori`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 3. Tabel Menu
CREATE TABLE IF NOT EXISTS `menu` (
  `id_menu` INT(11) NOT NULL AUTO_INCREMENT,
  `id_kategori` INT(11) NOT NULL,
  `id_admin` INT(11) NULL,
  `nama_menu` VARCHAR(100) NOT NULL,
  `foto_url` VARCHAR(255) NULL,
  `harga` INT(11) NOT NULL,
  `deskripsi` TEXT NULL,
  `kuantitas_stok` INT(5) NOT NULL DEFAULT 0,
  `status_sold_out` ENUM('Tersedia', 'Sold Out') NOT NULL DEFAULT 'Tersedia',
  `is_aktif` TINYINT(1) NOT NULL DEFAULT 1,
  `is_favorit` TINYINT(1) NOT NULL DEFAULT 0,
  PRIMARY KEY (`id_menu`),
  CONSTRAINT `fk_menu_kategori` FOREIGN KEY (`id_kategori`) REFERENCES `kategori_menu` (`id_kategori`) ON UPDATE CASCADE ON DELETE RESTRICT,
  CONSTRAINT `fk_menu_admin` FOREIGN KEY (`id_admin`) REFERENCES `admin` (`id_admin`) ON UPDATE CASCADE ON DELETE SET NULL
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 4. Tabel Pesanan
CREATE TABLE IF NOT EXISTS `pesanan` (
  `id_pesanan` VARCHAR(18) NOT NULL,
  `nama_pelanggan` VARCHAR(100) NOT NULL DEFAULT 'Pelanggan',
  `nomor_meja` VARCHAR(10) NOT NULL,
  `catatan` TEXT NULL,
  `waktu_transaksi` DATETIME NOT NULL,
  `subtotal` INT(11) NOT NULL DEFAULT 0,
  `biaya_lainnya` INT(11) NOT NULL DEFAULT 0,
  `total_bayar` INT(11) NOT NULL,
  `status_pembayaran` ENUM('Pending', 'Berhasil', 'Kedaluwarsa') NOT NULL DEFAULT 'Pending',
  `status_pesanan` ENUM('Masuk', 'Diproses', 'Selesai') NOT NULL DEFAULT 'Masuk',
  `midtrans_order_id` VARCHAR(64) NULL,
  `qris_url` TEXT NULL,
  `qris_string` TEXT NULL,
  `expired_at` DATETIME NULL,
  `id_admin` INT(11) NULL,
  PRIMARY KEY (`id_pesanan`),
  CONSTRAINT `fk_pesanan_admin` FOREIGN KEY (`id_admin`) REFERENCES `admin` (`id_admin`) ON UPDATE CASCADE ON DELETE SET NULL
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 5. Tabel Detail_pesanan
CREATE TABLE IF NOT EXISTS `detail_pesanan` (
  `id_detail` INT(11) NOT NULL AUTO_INCREMENT,
  `id_pesanan` VARCHAR(18) NOT NULL,
  `id_menu` INT(11) NOT NULL,
  `kuantitas` INT(5) NOT NULL,
  `subtotal` INT(11) NOT NULL,
  PRIMARY KEY (`id_detail`),
  CONSTRAINT `fk_detail_pesanan` FOREIGN KEY (`id_pesanan`) REFERENCES `pesanan` (`id_pesanan`) ON UPDATE CASCADE ON DELETE CASCADE,
  CONSTRAINT `fk_detail_menu` FOREIGN KEY (`id_menu`) REFERENCES `menu` (`id_menu`) ON UPDATE CASCADE ON DELETE RESTRICT
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- Seed Kategori Menu
INSERT IGNORE INTO `kategori_menu` (`id_kategori`, `nama_kategori`) VALUES
(1, 'Kopi'),
(2, 'Non-Kopi'),
(3, 'Makanan');

