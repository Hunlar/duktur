from telegram import InlineKeyboardButton, InlineKeyboardMarkup

def main_menu():
    return InlineKeyboardMarkup([[InlineKeyboardButton("📚 Kitap Ara", callback_data="books"), InlineKeyboardButton("🎓 Akademik PDF", callback_data="academic")],[InlineKeyboardButton("🖼 Fotoğraf → PDF", callback_data="image_pdf"), InlineKeyboardButton("📝 PDF → Word", callback_data="pdf_word")],[InlineKeyboardButton("ℹ️ Yardım", callback_data="help")]])
