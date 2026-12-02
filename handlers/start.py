import os
from telegram import InlineKeyboardMarkup, InlineKeyboardButton
from telegram.constants import ChatAction
from keyboards.main_menu import main_menu
from services.search import google_books, open_access_search, arxiv_search
from services.converters import images_to_pdf, pdf_to_docx
from services.storage import save_user
from config import MAX_DOWNLOAD_MB, MAX_PHOTOS

async def start(update,context):
    save_user(update.effective_user.id); context.user_data.clear()
    await update.message.reply_text("📚 *SANCAK KÜTÜPHANE*\nÜcretsiz ve yasal erişimli kitaplar, akademik yayınlar ve PDF araçları.\n\nAna paneli açmak için /genel yaz.",reply_markup=main_menu(),parse_mode="Markdown")

async def help_command(update,context):
    await update.message.reply_text("📌 *Kullanım*\n• /genel — Kategorilerle gezinebileceğin ana panel.\n• /ara kitap adı — Ücretsiz kitap ara.\n• /makale konu — Açık erişimli makale ara.\n• /Staff — Bulamadığın kitap veya makale için talep gönder.\n• Fotoğraf → PDF: fotoğrafları sırayla gönder, /bitir yaz.\n• PDF → Word: PDF dosyasını gönder.",parse_mode="Markdown",reply_markup=main_menu())

async def menu_callback(update,context):
    q=update.callback_query
    await q.answer()
    key=q.data
    if key=="help":
        await q.message.reply_text("/genel ile kütüphane panelini aç. /ara kitap adı ve /makale konu komutlarını kullanabilirsin.")
    elif key in ("books","academic"):
        context.user_data["mode"]="books" if key=="books" else "academic"
        await q.message.reply_text("Kitap adı, yazar veya ISBN yaz:" if key=="books" else "Ders, konu veya akademik araştırma başlığı yaz:")
    elif key=="image_pdf":
        context.user_data["mode"]="image_pdf"; context.user_data["photos"]=[]
        await q.message.reply_text(f"Fotoğrafları sırayla gönder. En fazla {MAX_PHOTOS} fotoğraf. Bitince /bitir yaz.")
    elif key=="pdf_word":
        context.user_data["mode"]="pdf_word"
        await q.message.reply_text("PDF dosyanı belge olarak gönder.")
    else:
        await q.message.reply_text("Ana panel için /genel yaz.")

async def text_router(update,context):
    query=(update.message.text or "").strip()
    mode=context.user_data.get("mode")
    # Library text states are handled by the dedicated handler in the next group.
    if mode in ("lib_books", "lib_articles", "staff"):
        return
    # Do not answer unrelated chat messages with a duplicate menu.
    if mode not in ("books","academic"):
        return
    await update.effective_chat.send_action(ChatAction.TYPING)
    try:
        if mode=="books":
            results=await google_books(query)
        else:
            results=(await open_access_search(query)+await arxiv_search(query))[:10]
        context.user_data["mode"]=None
        if not results:
            await update.message.reply_text("Sonuç bulunamadı. Başka kelimelerle tekrar dene.")
            return
        for i,item in enumerate(results[:10],1):
            label="📥 PDF bağlantısı" if item.get("download") else "🔎 Kaynağı aç"
            keyboard=InlineKeyboardMarkup([[InlineKeyboardButton(label,url=item["url"])]]) if item.get("url") else None
            year=f" · {item['year']}" if item.get("year") else ""
            # External catalogue titles are sent as plain text to avoid Markdown entity BadRequest.
            await update.message.reply_text(f"{i}. {item.get('title','Başlıksız')}\n👤 {item.get('authors','Yazar belirtilmemiş')}{year}\n📄 {item.get('kind','Katalog kaydı')}",reply_markup=keyboard)
    except Exception:
        import logging
        logging.exception("Legacy search handler failed")
        await update.message.reply_text("Arama sırasında hata oluştu. Daha sonra tekrar dene.")

async def photo_handler(update,context):
    if context.user_data.get("mode")!="image_pdf":
        await update.message.reply_text("Fotoğrafı PDF'ye çevirmek için /genel menüsünden ilgili işlemi seç.")
        return
    photos=context.user_data.setdefault("photos",[])
    if len(photos)>=MAX_PHOTOS:
        await update.message.reply_text(f"En fazla {MAX_PHOTOS} fotoğraf. /bitir yaz.")
        return
    tg=await update.message.photo[-1].get_file()
    path=f"/tmp/sancak_{update.effective_user.id}_{len(photos)}.jpg"
    await tg.download_to_drive(path); photos.append(path)
    await update.message.reply_text(f"Fotoğraf eklendi ({len(photos)}/{MAX_PHOTOS}). Devam et veya /bitir yaz.")

async def finish_photos(update,context):
    photos=context.user_data.get("photos",[])
    if not photos:
        await update.message.reply_text("Henüz fotoğraf göndermedin.")
        return
    output=f"/tmp/sancak_{update.effective_user.id}.pdf"
    try:
        images_to_pdf(photos,output)
        with open(output,"rb") as f:
            await update.message.reply_document(f,filename="SancakPDF.pdf",caption="✅ PDF dosyan hazır.")
    except Exception:
        import logging
        logging.exception("Photo to PDF conversion failed")
        await update.message.reply_text("PDF oluşturulamadı. Fotoğrafları kontrol edip tekrar dene.")
    finally:
        for p in photos+[output]:
            try: os.remove(p)
            except OSError: pass
        context.user_data.pop("photos",None); context.user_data["mode"]=None

async def document_handler(update,context):
    doc=update.message.document
    if not doc or not (doc.mime_type=="application/pdf" or (doc.file_name or "").lower().endswith(".pdf")):
        await update.message.reply_text("Lütfen PDF formatında bir belge gönder.")
        return
    if doc.file_size and doc.file_size>MAX_DOWNLOAD_MB*1024*1024:
        await update.message.reply_text(f"Dosya çok büyük. Üst sınır {MAX_DOWNLOAD_MB} MB.")
        return
    src=f"/tmp/input_{update.effective_user.id}.pdf"; dst=f"/tmp/output_{update.effective_user.id}.docx"
    try:
        f=await doc.get_file(); await f.download_to_drive(src); pdf_to_docx(src,dst)
        with open(dst,"rb") as out:
            await update.message.reply_document(out,filename="SancakPDF.docx",caption="✅ Word belgen hazır.")
    except Exception:
        import logging
        logging.exception("PDF to DOCX conversion failed")
        await update.message.reply_text("Dönüştürme başarısız. PDF metin tabanlı olmayabilir.")
    finally:
        for p in (src,dst):
            try: os.remove(p)
            except OSError: pass
