import os
import re
import asyncio
import logging
import sqlite3
from pathlib import Path

from pyrogram import Client, filters

log = logging.getLogger(__name__)
_client = None
_scan_task = None
_lock = asyncio.Lock()
_DB = os.getenv("LIBRARY_DB_PATH", "data/telegram_library.db")
_CHANNEL = os.getenv("LIBRARY_CHANNEL", "").strip()


CATEGORY_TERMS = {
    "literature": ("edebiyat", "roman", "öykü", "hikaye", "novel", "fiction", "short story", "anlatı", "dram"),
    "history": ("tarih", "history", "osmanlı", "ottoman", "savaş", "war", "medeniyet", "biyografi", "biography"),
    "psychology": ("psikoloji", "psychology", "psikolojik", "davranış", "behavior", "terapi", "therapy"),
    "philosophy": ("felsefe", "philosophy", "etik", "ethics", "mantık", "logic", "metafizik"),
    "science": ("bilim", "science", "fizik", "physics", "kimya", "chemistry", "biyoloji", "biology", "astronomi", "astronomy", "matematik", "mathematics"),
    "technology": ("teknoloji", "technology", "programlama", "programming", "yazılım", "software", "computer", "bilgisayar", "yapay zeka", "artificial intelligence", "ai"),
    "society": ("toplum", "society", "sosyoloji", "sociology", "antropoloji", "anthropology", "siyaset", "politics"),
    "education": ("eğitim", "education", "pedagoji", "pedagogy", "öğretim", "teaching"),
    "economics": ("ekonomi", "economics", "finance", "finans", "işletme", "business", "pazarlama", "marketing"),
    "law": ("hukuk", "law", "mevzuat", "anayasa", "constitution", "legal"),
    "children": ("çocuk", "children", "gençlik", "juvenile", "masal", "fairy tale"),
    "poetry": ("şiir", "poetry", "poem", "şair", "poet", "manzum"),
}

def _classify(title="", caption="", file_name=""):
    title_text = (title or "").casefold()
    text = " ".join((title or "", caption or "", file_name or "")).casefold()
    scores = {key: sum(2 if term in title_text else 1 for term in terms if term in text)
              for key, terms in CATEGORY_TERMS.items()}
    best = max(scores, key=scores.get)
    return best if scores[best] else "general"

def _db():
    Path(_DB).parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(_DB)
    conn.execute("""CREATE TABLE IF NOT EXISTS books (
        message_id INTEGER PRIMARY KEY,
        title TEXT NOT NULL,
        caption TEXT,
        file_id TEXT NOT NULL,
        file_name TEXT,
        file_size INTEGER,
        mime_type TEXT,
        date TEXT,
        category TEXT
    )""")
    columns = {row[1] for row in conn.execute("PRAGMA table_info(books)")}
    if "category" not in columns:
        conn.execute("ALTER TABLE books ADD COLUMN category TEXT")
    conn.execute("CREATE INDEX IF NOT EXISTS idx_books_title ON books(title)")
    conn.execute("CREATE INDEX IF NOT EXISTS idx_books_category ON books(category)")
    rows = conn.execute("SELECT message_id,title,caption,file_name FROM books WHERE category IS NULL OR category=''").fetchall()
    for message_id, title, caption, file_name in rows:
        conn.execute("UPDATE books SET category=? WHERE message_id=?",
                     (_classify(title, caption, file_name), message_id))
    return conn

def _file_record(message):
    doc = message.document
    if not doc:
        return None
    name = (doc.file_name or "").strip()
    mime = (doc.mime_type or "").lower()
    if not (name.lower().endswith((".pdf", ".epub")) or mime in ("application/pdf", "application/epub+zip")):
        return None
    caption = (message.caption or "").strip()
    title = Path(name).stem if name else (caption.splitlines()[0][:180] if caption else f"Kitap {message.id}")
    return (message.id, title, caption, doc.file_id, name, doc.file_size, mime, message.date.isoformat() if message.date else "", _classify(title, caption, name))


def _save(message):
    record = _file_record(message)
    if not record:
        return False
    conn = _db()
    try:
        conn.execute("""INSERT OR REPLACE INTO books
            (message_id,title,caption,file_id,file_name,file_size,mime_type,date,category)
            VALUES (?,?,?,?,?,?,?,?,?)""", record)
        conn.commit()
    finally:
        conn.close()
    return True


async def _resolve_library_chat(client):
    """Load Telegram dialogs so Pyrogram has the channel peer in its local cache."""
    target = _CHANNEL.strip()
    target_id = None
    if target.lstrip("-").isdigit():
        target_id = int(target)

    wanted_username = target.lstrip("@").lower()
    async for dialog in client.get_dialogs():
        chat = dialog.chat
        if target_id is not None and chat.id == target_id:
            return chat
        if wanted_username and chat.username and chat.username.lower() == wanted_username:
            return chat

    raise RuntimeError(
        f"LIBRARY_CHANNEL={target!r} dialog listesinde bulunamadı. "
        "LIBRARY_SESSION_STRING hesabının doğru kanala katıldığını ve LIBRARY_CHANNEL değerini kontrol edin."
    )


async def start_archive():
    global _client, _scan_task
    session = os.getenv("LIBRARY_SESSION_STRING", "").strip()
    api_id = os.getenv("API_ID", "").strip()
    api_hash = os.getenv("API_HASH", "").strip()
    if not (session and api_id.isdigit() and api_hash and _CHANNEL):
        log.info("Telegram archive disabled: set LIBRARY_SESSION_STRING, API_ID, API_HASH and LIBRARY_CHANNEL.")
        return
    if _client:
        return

    client = Client(
        "sancak_library_reader",
        api_id=int(api_id),
        api_hash=api_hash,
        session_string=session,
        in_memory=True,
        no_updates=False,
    )
    _client = client

    @client.on_message(filters.channel)
    async def _new_channel_document(_, message):
        try:
            chat = message.chat
            wanted = _CHANNEL.lstrip("@").lower()
            target_id = int(_CHANNEL) if _CHANNEL.lstrip("-").isdigit() else None
            if (target_id is not None and chat.id == target_id) or (
                chat.username and chat.username.lower() == wanted
            ):
                if _save(message):
                    log.info("New library file indexed: message_id=%s", message.id)
        except Exception:
            log.exception("Could not index new channel post")

    await client.start()
    log.info("Telegram library reader connected.")

    async def scan_history():
        global _client
        try:
            async with _lock:
                chat = await _resolve_library_chat(client)
                log.info("Telegram library channel resolved: chat_id=%s", chat.id)
                count = 0
                async for message in client.get_chat_history(chat.id):
                    if _save(message):
                        count += 1
                    if count and count % 200 == 0:
                        await asyncio.sleep(1)
                log.info("Telegram library history scan completed: %s files indexed.", count)
        except asyncio.CancelledError:
            raise
        except Exception:
            log.exception("Telegram library history scan failed")
        finally:
            # İlk tarama tamamlandığında/başarısız olduğunda oturumu serbest bırak.
            try:
                if client.is_connected:
                    await client.stop()
            except Exception:
                log.exception("Telegram library reader could not stop cleanly")
            if _client is client:
                _client = None

    _scan_task = asyncio.create_task(scan_history())


async def stop_archive():
    global _client, _scan_task
    if _scan_task and not _scan_task.done():
        _scan_task.cancel()
        try:
            await _scan_task
        except asyncio.CancelledError:
            pass
    if _client:
        client = _client
        _client = None
        if client.is_connected:
            await client.stop()


async def search_archive(query="", limit=8, category=None):
    terms = [x for x in re.split(r"\\s+", (query or "").strip()) if x]
    clauses = []
    params = []
    if category:
        clauses.append("category=?")
        params.append(category)
    for term in terms:
        clauses.append("(title LIKE ? OR caption LIKE ? OR file_name LIKE ?)")
        pattern = f"%{term}%"
        params.extend((pattern, pattern, pattern))
    if not clauses:
        return []
    where = " AND ".join(clauses)
    params.append(max(1, min(int(limit), 30)))
    try:
        conn = _db()
        try:
            rows = conn.execute(
                f"SELECT message_id,title,caption,file_id,file_name,file_size,mime_type,date,category FROM books WHERE {where} ORDER BY title LIMIT ?",
                params,
            ).fetchall()
        finally:
            conn.close()
        results = []
        for message_id, title, caption, file_id, file_name, file_size, mime, date, category_value in rows:
            results.append({
                "title": title,
                "category": category_value or _classify(title, caption, file_name),
                "authors": "Kişisel Telegram PDF arşivi",
                "year": (date or "")[:4],
                "language": "",
                "source": "Sancak Telegram Kitaplığı",
                "format": "EPUB" if (file_name or "").lower().endswith(".epub") else "PDF",
                "license": "Kanal arşivi — paylaşım izni kanal sahibinin sorumluluğundadır",
                "telegram_file_id": file_id,
                "telegram_message_id": message_id,
                "telegram_chat_id": _CHANNEL,
                "telegram_file_name": file_name,
                "telegram_file_size": file_size,
                "download": None,
                "read": None,
            })
        return results
    except Exception:
        log.exception("Telegram archive search failed")
        return []


async def download_archive_file(message_id, destination):
    # Tarama sonrası oturum kapalıdır. Dosya istenirken geçici olarak açılır.
    session = os.getenv("LIBRARY_SESSION_STRING", "").strip()
    api_id = os.getenv("API_ID", "").strip()
    api_hash = os.getenv("API_HASH", "").strip()
    if not (session and api_id.isdigit() and api_hash and _CHANNEL):
        raise RuntimeError("Telegram archive credentials or LIBRARY_CHANNEL are not configured")

    client = Client(
        "sancak_library_reader_download",
        api_id=int(api_id),
        api_hash=api_hash,
        session_string=session,
        in_memory=True,
        no_updates=True,
    )
    await client.start()
    try:
        chat = await _resolve_library_chat(client)
        message = await client.get_messages(chat.id, int(message_id))
        if not message or not message.document:
            raise RuntimeError(f"Arşiv mesajında indirilebilir belge bulunamadı: {message_id}")
        result = await client.download_media(message=message, file_name=destination)
        if not result:
            raise RuntimeError("Telegram dosya indirme işlemi boş sonuç döndürdü")
        return result
    finally:
        if client.is_connected:
            await client.stop()
