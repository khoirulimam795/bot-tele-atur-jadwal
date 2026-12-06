import os
from datetime import datetime, timedelta
from dotenv import load_dotenv
from telegram import InlineKeyboardButton, InlineKeyboardMarkup, Update
from telegram.ext import (
    Application,
    CallbackQueryHandler,
    CommandHandler,
    ContextTypes,
)
import db
from db import WIB
from functools import wraps

load_dotenv()
TOKEN = os.getenv("BOT_TOKEN")
OWNER_ID = int(os.getenv("OWNER_ID", "0"))
FMT = "%Y-%m-%d %H:%M"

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


def tombol_pengingat(jadwal_id):
    return InlineKeyboardMarkup(
        [
            [
                InlineKeyboardButton("✅ Selesai", callback_data=f"selesai:{jadwal_id}"),
                InlineKeyboardButton("⏳ Tunda 30 mnt", callback_data=f"tunda:{jadwal_id}"),
            ]
        ]
    )


async def tombol(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    chat_id = update.effective_chat.id

    # decorator hanya_owner nggak bisa dipakai di sini (nggak ada update.message)
    if chat_id != OWNER_ID:
        await query.answer("Bot ini privat.", show_alert=True)
        return

    await query.answer()  # matiin indikator loading di tombol

    aksi, id_str = query.data.split(":")
    jid = int(id_str)

    if aksi == "selesai":
        ok = db.ubah_status(chat_id, jid, "selesai")
        hasil = "✅ Mantap, ditandai selesai." if ok else "Jadwal nggak ketemu."
    else:
        waktu_baru = (datetime.now(WIB) + timedelta(minutes=30)).strftime(FMT)
        ok = db.tunda_jadwal(chat_id, jid, waktu_baru)
        if ok:
            hasil = f"⏳ Ditunda, diingetin lagi jam {waktu_baru[11:]} WIB."
        else:
            hasil = "Jadwal nggak ketemu atau udah selesai."

    # edit pesan: tambah hasil, tombol hilang biar nggak kepencet dua kali
    await query.edit_message_text(f"{query.message.text}\n\n{hasil}")

async def cek_pengingat(context: ContextTypes.DEFAULT_TYPE):
    sekarang = datetime.now(WIB)
    now_str = sekarang.strftime(FMT)
    batas_str = (sekarang + timedelta(minutes=15)).strftime(FMT)
    lewat_str = (sekarang - timedelta(minutes=30)).strftime(FMT)

    # pengingat awal: mulai dalam 15 menit
    for j in db.ambil_akan_mulai(now_str, batas_str):
        mulai = datetime.strptime(j["waktu_mulai"], FMT).replace(tzinfo=WIB)
        menit = max(1, round((mulai - sekarang).total_seconds() / 60))
        await context.bot.send_message(
            chat_id=j["chat_id"],
            text=f"⏰ woiii lerrr {menit} menit lagi: {j['judul']} jangan lupaaa",
            reply_markup=tombol_pengingat(j["id"])
        )
        db.tandai_pengingat(j["id"], "kirim_15")

    # pengingat tepat waktu: pancing buat mulai
    for j in db.ambil_sudah_mulai(now_str, lewat_str):
        await context.bot.send_message(
            chat_id=j["chat_id"],
            text=f"🚀 Waktunya: {j['judul']}. Udah mulai? kalau belum, gerak anjg jgn malas",
            reply_markup=tombol_pengingat(j["id"])
        )
        db.tandai_pengingat(j["id"], "kirim_mulai")
        db.tandai_pengingat(j["id"], "kirim_15")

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
    app.job_queue.run_repeating(cek_pengingat, interval=60, first=5)
    app.add_handler(CallbackQueryHandler(tombol, pattern=r"^(selesai|tunda):\d+$"))
    print("Bot jalan. Tekan Ctrl+C untuk stop mek.")
    app.run_polling()




if __name__ == "__main__":
    main()