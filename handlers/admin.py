from telegram import InlineKeyboardMarkup, InlineKeyboardButton
from config import ADMIN_IDS
from services.storage import user_count

def is_admin(user_id):
    return user_id in ADMIN_IDS

async def admin_command(update, context):
    if not is_admin(update.effective_user.id):
        await update.message.reply_text("⛔ Bu komut yalnızca yöneticilere açık.")
        return
    keyboard = InlineKeyboardMarkup([[InlineKeyboardButton("📊 İstatistik", callback_data="admin:stats")],[InlineKeyboardButton("📢 Duyuru", callback_data="admin:broadcast_help")]])
    await update.message.reply_text("🛠 *Sancak PDF Yönetim Paneli*", reply_markup=keyboard, parse_mode="Markdown")

async def stats_command(update, context):
    if not is_admin(update.effective_user.id):
        await update.message.reply_text("⛔ Yetkin yok.")
        return
    await update.message.reply_text(f"👥 Kayıtlı kullanıcı: {user_count()}")

async def broadcast_command(update, context):
    if not is_admin(update.effective_user.id):
        await update.message.reply_text("⛔ Yetkin yok.")
        return
    message = " ".join(context.args).strip()
    if not message:
        await update.message.reply_text("Kullanım: /broadcast Duyuru metni")
        return
    from services.storage import load_users
    sent = failed = 0
    for uid in load_users():
        try:
            await context.bot.send_message(chat_id=uid, text=message)
            sent += 1
        except Exception:
            failed += 1
    await update.message.reply_text(f"📢 Gönderim tamamlandı. Başarılı: {sent} · Başarısız: {failed}")

async def admin_callback(update, context):
    q = update.callback_query
    await q.answer()
    if not is_admin(q.from_user.id):
        await q.message.reply_text("⛔ Yetkin yok.")
        return
    if q.data == "admin:stats":
        await q.message.reply_text(f"👥 Kayıtlı kullanıcı: {user_count()}")
    elif q.data == "admin:broadcast_help":
        await q.message.reply_text("Duyuru göndermek için: /broadcast Mesajınız")
