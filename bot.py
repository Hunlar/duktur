import logging
from telegram.ext import Application, CommandHandler, CallbackQueryHandler, MessageHandler, filters
from config import BOT_TOKEN
from handlers.start import start, help_command, menu_callback, text_router, photo_handler, document_handler, finish_photos
from handlers.admin import admin_command, admin_callback, broadcast_command, stats_command
from handlers.library import general_command, books_command, articles_command, staff_command, library_callback, library_text_router
from services.telegram_archive import start_archive, stop_archive

async def _post_init(application):
    await start_archive()

async def _post_shutdown(application):
    await stop_archive()

logging.basicConfig(format="%(asctime)s - %(name)s - %(levelname)s - %(message)s", level=logging.INFO)
logging.getLogger("httpx").setLevel(logging.WARNING)

def main():
    if not BOT_TOKEN:
        raise RuntimeError("BOT_TOKEN ortam değişkeni tanımlanmamış.")
    app = Application.builder().token(BOT_TOKEN).post_init(_post_init).post_shutdown(_post_shutdown).build()
    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("help", help_command))
    app.add_handler(CommandHandler("genel", general_command))
    app.add_handler(CommandHandler("ara", books_command))
    app.add_handler(CommandHandler("makale", articles_command))
    app.add_handler(CommandHandler("staff", staff_command))
    app.add_handler(MessageHandler(filters.Regex(r"^/Staff(?:@\w+)?(?:\s|$)"), staff_command))
    app.add_handler(CommandHandler("bitir", finish_photos))
    app.add_handler(CommandHandler("admin", admin_command))
    app.add_handler(CommandHandler("stats", stats_command))
    app.add_handler(CommandHandler("broadcast", broadcast_command))
    app.add_handler(CallbackQueryHandler(admin_callback, pattern=r"^admin:"))
    app.add_handler(CallbackQueryHandler(library_callback, pattern=r"^lib:"))
    app.add_handler(CallbackQueryHandler(menu_callback))
    app.add_handler(MessageHandler(filters.PHOTO, photo_handler))
    app.add_handler(MessageHandler(filters.Document.ALL, document_handler))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, text_router), group=0)
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, library_text_router), group=1)
    app.run_polling(allowed_updates=["message", "callback_query"])

if __name__ == "__main__":
    main()
