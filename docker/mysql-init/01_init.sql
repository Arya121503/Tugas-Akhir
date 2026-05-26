-- Inisialisasi database untuk ProjectTA
-- Script ini dijalankan otomatis saat MySQL container pertama kali dibuat

CREATE DATABASE IF NOT EXISTS db_kp CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
USE db_kp;

-- Tabel users (digunakan oleh raw SQL di routes.py)
CREATE TABLE IF NOT EXISTS users (
    id          INT AUTO_INCREMENT PRIMARY KEY,
    name        VARCHAR(100)  NOT NULL,
    email       VARCHAR(150)  NOT NULL UNIQUE,
    password    VARCHAR(255)  NOT NULL,
    role        ENUM('admin','pengguna') NOT NULL DEFAULT 'pengguna',
    phone       VARCHAR(20)   DEFAULT NULL,
    address     TEXT          DEFAULT NULL,
    created_at  DATETIME      DEFAULT CURRENT_TIMESTAMP,
    updated_at  DATETIME      DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
