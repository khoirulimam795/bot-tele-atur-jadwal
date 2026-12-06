import sqlite3
from datetime import datetime
from zoneinfo import ZoneInfo

DB_FILE = "jadwal.db"
WIB = ZoneInfo("Asia/Jakarta")


def get_conn():
    conn = sqlite3.connect(DB_FILE)
    conn.row_factory = sqlite3.Row
    return conn


def init_db():
    with get_conn() as conn:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS jadwal (
                id           INTEGER PRIMARY KEY AUTOINCREMENT,
                chat_id      INTEGER NOT NULL,
                judul        TEXT NOT NULL,
                waktu_mulai  TEXT NOT NULL,
                status       TEXT NOT NULL DEFAULT 'belum',
                dibuat_pada  TEXT NOT NULL
            )
            """
        )

def tambah_jadwal(chat_id, judul, waktu_mulai):
    """waktu_mulai: string WIB format 'YYYY-MM-DD HH:MM'. Return id baru."""
    dibuat = datetime.now(WIB).strftime("%Y-%m-%d %H:%M:%S")
    with get_conn() as conn:
        cur = conn.execute(
            "INSERT INTO jadwal (chat_id, judul, waktu_mulai, dibuat_pada) "
            "VALUES (?, ?, ?, ?)",
            (chat_id, judul, waktu_mulai, dibuat),
        )
        return cur.lastrowid


def ambil_semua(chat_id):
    with get_conn() as conn:
        rows = conn.execute(
            "SELECT * FROM jadwal WHERE chat_id = ? ORDER BY waktu_mulai",
            (chat_id,),
        ).fetchall()
        return [dict(r) for r in rows]

def ambil_per_tanggal(chat_id, tanggal):
    """tanggal: string 'YYYY-MM-DD'. Return jadwal hari itu, urut jam."""
    with get_conn() as conn:
        rows = conn.execute(
            "SELECT * FROM jadwal WHERE chat_id = ? AND waktu_mulai LIKE ? "
            "ORDER BY waktu_mulai",
            (chat_id, tanggal + "%"),
        ).fetchall()
        return [dict(r) for r in rows]

def ubah_status(chat_id, jadwal_id, status_baru):
    """Return True kalau ada baris yang berubah."""
    with get_conn() as conn:
        cur = conn.execute(
            "UPDATE jadwal SET status = ? WHERE id = ? AND chat_id = ?",
            (status_baru, jadwal_id, chat_id),
        )
        return cur.rowcount > 0


def hapus_jadwal(chat_id, jadwal_id):
    with get_conn() as conn:
        cur = conn.execute(
            "DELETE FROM jadwal WHERE id = ? AND chat_id = ?",
            (jadwal_id, chat_id),
        )
        return cur.rowcount > 0

if __name__ == "__main__":
    init_db()
    new_id = tambah_jadwal(123, "Tes belajar RAG", "2026-12-08 20:00")
    print("Jadwal baru id:", new_id)
    for j in ambil_semua(123):
        print(j)