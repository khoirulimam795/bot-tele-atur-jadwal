import os
from datetime import datetime, timedelta
from dotenv import load_dotenv
from telegram import Update
from telegram.ext import Application, CommandHandler, ContextTypes
import db
from db import WIB
from functools import wraps

load_dotenv()
TOKEN = os.getenv("BOT_TOKEN")

OWNER_ID = int(os.getenv("OWNER_ID", "0"))

def hanya_owner(func):
    """Decorator: tolak siapa pun yang bukan pemilik bot."""
    @wraps(func)
    async def wrapper(update: Update, context: ContextTypes.DEFAULT_TYPE):
        if update.effective_chat.id != OWNER_ID:
            await update.message.reply_text("Bot ini privat.")
            return
        return await func(update, context)
    return wrapper

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text("Halo! Bot jadwal siap dipakai.")

async def cek_id(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(f"chat_id lu: {update.effective_chat.id}")
@hanya_owner
async def tambah(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if len(context.args) < 3:
        await update.message.reply_text(
            "Format: /tambah TAHUN-BULAN-TGL JAM:MENIT judul\n"
            "Contoh: /tambah 2026-12-08 08:00 Kuliah"
        )
        return

    tanggal, jam = context.args[0], context.args[1]
    judul = " ".join(context.args[2:])

    try:
        datetime.strptime(f"{tanggal} {jam}", "%Y-%m-%d %H:%M")
    except ValueError:
        await update.message.reply_text(
            "Tanggal/jam nggak valid. Pakai format 2026-12-08 08:00"
        )
        return

    new_id = db.tambah_jadwal(
        update.effective_chat.id, judul, f"{tanggal} {jam}"
    )
    await update.message.reply_text(
        f"Oke, tersimpan (id {new_id}): {judul} pada {tanggal} {jam} WIB"
    )

def format_daftar(judul_hari, daftar):
        if not daftar:
            return f"{judul_hari}: kosong. Cocok buat slot belajar lu mek"
        baris = [f"{judul_hari}:"]
        for j in daftar:
            jam = j["waktu_mulai"][11:16]  # ambil 'HH:MM' dari 'YYYY-MM-DD HH:MM'
            baris.append(f"{j['id']}. {jam} {j['judul']} [{j['status']}]")
        return "\n".join(baris)

@hanya_owner
async def hari_ini(update: Update, context: ContextTypes.DEFAULT_TYPE):
        tanggal = datetime.now(WIB).strftime("%Y-%m-%d")
        daftar = db.ambil_per_tanggal(update.effective_chat.id, tanggal)
        await update.message.reply_text(format_daftar(f"Hari ini ({tanggal})", daftar))

@hanya_owner
async def besok(update: Update, context: ContextTypes.DEFAULT_TYPE):
        tanggal = (datetime.now(WIB) + timedelta(days=1)).strftime("%Y-%m-%d")
        daftar = db.ambil_per_tanggal(update.effective_chat.id, tanggal)
        await update.message.reply_text(format_daftar(f"Besok ({tanggal})", daftar))

def ambil_id(context):
    """Ambil angka id dari argumen. Return None kalau nggak valid."""
    if len(context.args) != 1 or not context.args[0].isdigit():
        return None
    return int(context.args[0])


@hanya_owner
async def selesai(update: Update, context: ContextTypes.DEFAULT_TYPE):
    jid = ambil_id(context)
    if jid is None:
        await update.message.reply_text("Format: /selesai <id>, contoh: /selesai 3")
        return
    if db.ubah_status(update.effective_chat.id, jid, "selesai"):
        await update.message.reply_text(f"Mantap, jadwal {jid} ditandai selesai ✅")
    else:
        await update.message.reply_text(f"Jadwal {jid} nggak ketemu.")


@hanya_owner
async def hapus(update: Update, context: ContextTypes.DEFAULT_TYPE):
    jid = ambil_id(context)
    if jid is None:
        await update.message.reply_text("Format: /hapus <id>, contoh: /hapus 3")
        return
    if db.hapus_jadwal(update.effective_chat.id, jid):
        await update.message.reply_text(f"Jadwal {jid} dihapus.")
    else:
        await update.message.reply_text(f"Jadwal {jid} nggak ketemu.")

    
def main():
    if not TOKEN:
        raise SystemExit("BOT_TOKEN belum diisi di file .env")

    db.init_db()

    app = Application.builder().token(TOKEN).build()
    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("id", cek_id))
    app.add_handler(CommandHandler("tambah", tambah))
    app.add_handler(CommandHandler("hari_ini", hari_ini))
    app.add_handler(CommandHandler("besok", besok))
    app.add_handler(CommandHandler("selesai", selesai))
    app.add_handler(CommandHandler("hapus", hapus))
    print("Bot jalan. Tekan Ctrl+C untuk stop mek.")
    app.run_polling()




if __name__ == "__main__":
    main()