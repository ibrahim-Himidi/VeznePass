"""
SQLite veritabanı bağlantısı ve tablo yönetimi.
WAL (Write-Ahead Logging) modu ile yüksek eşzamanlılık desteği.
"""

import aiosqlite
import os

DB_DIR = os.path.join(os.path.dirname(__file__), "data")
DB_PATH = os.path.join(DB_DIR, "queue.db")


async def get_db() -> aiosqlite.Connection:
    """Yeni bir veritabanı bağlantısı döndürür."""
    os.makedirs(DB_DIR, exist_ok=True)
    db = await aiosqlite.connect(DB_PATH)
    db.row_factory = aiosqlite.Row
    await db.execute("PRAGMA journal_mode=WAL")
    await db.execute("PRAGMA foreign_keys=ON")
    return db


async def init_db():
    """Veritabanı tablolarını oluşturur."""
    db = await get_db()
    try:
        await db.executescript("""
            -- Aktif Maaş Dönemi Yönetimi
            CREATE TABLE IF NOT EXISTS payroll_periods (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                period_name TEXT NOT NULL,
                is_active BOOLEAN DEFAULT 1,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            );

            -- Excel'den Yüklenen Çalışan Verileri
            CREATE TABLE IF NOT EXISTS employees (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                period_id INTEGER NOT NULL,
                full_name TEXT NOT NULL,
                tc_last4 TEXT NOT NULL,
                amount REAL NOT NULL,
                page_no INTEGER NOT NULL,
                line_no INTEGER NOT NULL,
                status TEXT DEFAULT 'PENDING',
                FOREIGN KEY(period_id) REFERENCES payroll_periods(id),
                UNIQUE(period_id, full_name, tc_last4)
            );

            -- Anlık Sıra Takibi
            CREATE TABLE IF NOT EXISTS queue (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                employee_id INTEGER NOT NULL UNIQUE,
                queue_number TEXT NOT NULL,
                status TEXT DEFAULT 'WAITING',
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                called_at TIMESTAMP,
                completed_at TIMESTAMP,
                FOREIGN KEY(employee_id) REFERENCES employees(id)
            );

            -- Sistem Ayarları Tablosu
            CREATE TABLE IF NOT EXISTS system_settings (
                key TEXT PRIMARY KEY,
                value TEXT NOT NULL
            );

            INSERT OR IGNORE INTO system_settings (key, value) VALUES ('tv_enabled', '1');
            INSERT OR IGNORE INTO system_settings (key, value) VALUES ('queue_enabled', '1');
            INSERT OR IGNORE INTO system_settings (key, value) VALUES ('face_rec_mode', 'SIMULATION');
        """)
        await db.commit()
    finally:
        await db.close()
