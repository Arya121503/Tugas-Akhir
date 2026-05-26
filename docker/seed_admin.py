"""
Seed script: membuat akun admin default jika belum ada.
Dijalankan sekali saat container startup sebelum gunicorn.
"""
import os
import sys
import time

# Tambahkan project root ke path
sys.path.insert(0, '/app')

from werkzeug.security import generate_password_hash

def wait_for_db(max_retries=30, delay=2):
    """Tunggu sampai MySQL siap menerima koneksi."""
    import pymysql
    host = os.environ.get('MYSQL_HOST', 'mysql')
    port = int(os.environ.get('MYSQL_PORT', 3306))
    user = os.environ.get('MYSQL_USER', 'root')
    password = os.environ.get('MYSQL_PASSWORD', 'root')
    db = os.environ.get('MYSQL_DB', 'db_kp')

    for attempt in range(max_retries):
        try:
            conn = pymysql.connect(host=host, port=port, user=user, password=password, database=db)
            conn.close()
            print(f"[seed] Database siap (attempt {attempt + 1})")
            return True
        except Exception as e:
            print(f"[seed] Menunggu database... ({attempt + 1}/{max_retries}): {e}")
            time.sleep(delay)
    return False


def seed_admin():
    import pymysql
    host = os.environ.get('MYSQL_HOST', 'mysql')
    port = int(os.environ.get('MYSQL_PORT', 3306))
    user = os.environ.get('MYSQL_USER', 'root')
    password = os.environ.get('MYSQL_PASSWORD', 'root')
    db = os.environ.get('MYSQL_DB', 'db_kp')

    admin_email = os.environ.get('ADMIN_EMAIL', 'admin@telkom.co.id')
    admin_password = os.environ.get('ADMIN_PASSWORD', 'admin123')
    admin_name = os.environ.get('ADMIN_NAME', 'Admin Telkom')

    conn = pymysql.connect(host=host, port=port, user=user, password=password, database=db)
    try:
        with conn.cursor() as cur:
            # Pastikan tabel users ada
            cur.execute("""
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
                ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4
            """)

            # Cek apakah admin sudah ada
            cur.execute("SELECT id FROM users WHERE email = %s", (admin_email,))
            existing = cur.fetchone()

            if not existing:
                hashed = generate_password_hash(admin_password)
                cur.execute(
                    "INSERT INTO users (name, email, password, role) VALUES (%s, %s, %s, 'admin')",
                    (admin_name, admin_email, hashed)
                )
                conn.commit()
                print(f"[seed] Admin user dibuat: {admin_email} / {admin_password}")
            else:
                print(f"[seed] Admin user sudah ada: {admin_email}")
    finally:
        conn.close()


if __name__ == '__main__':
    if not wait_for_db():
        print("[seed] Database tidak dapat dijangkau. Seed dibatalkan.")
        sys.exit(1)
    seed_admin()
    print("[seed] Selesai.")
