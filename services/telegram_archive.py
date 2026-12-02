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
        date TEXT
    )""")
    conn.execute("CREATE INDEX IF NOT EXISTS idx_books_title ON books(title)")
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
    return (message.id, title, caption, doc.file_id, name, doc.file_size, mime, message.date.isoformat() if message.date else "")


def _save(message):
    record = _file_record(message)
    if not record:
        return False
    conn = _db()
    try:
        conn.execute("""INSERT OR REPLACE INTO books
            (message_id,title,caption,file_id,file_name,file_size,mime_type,date)
            VALUES (?,?,?,?,?,?,?,?)""", record)
        conn.commit()
    finally:
        conn.close()
    return True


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
    _client = Client(
        "sancak_library_reader",
        api_id=int(api_id),
        api_hash=api_hash,
        session_string=session,
        in_memory=True,
        no_updates=False,
    )

    @_client.on_message(filters.channel)
    async def _new_channel_document(client, message):
        try:
            chat = message.chat
            wanted = _CHANNEL.lstrip("@")
            if str(chat.id) == _CHANNEL or (chat.username and chat.username.lower() == wanted.lower()):
                if _save(message):
                    log.info("New library file indexed: message_id=%s", message.id)
        except Exception:
            log.exception("Could not index new channel post")

    await _client.start()
    log.info("Telegram library reader connected.")

    async def scan_history():
        try:
            async with _lock:
                count = 0
                async for message in _client.get_chat_history(_CHANNEL):
                    if _save(message):
                        count += 1
                    if count and count % 200 == 0:
                        await asyncio.sleep(1)
                log.info("Telegram library history scan completed: %s files indexed.", count)
        except Exception:
            log.exception("Telegram library history scan failed")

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
        await _client.stop()
        _client = None


async def search_archive(query, limit=8):
    if not query.strip():
        return []
    terms = [x for x in re.split(r"\s+", query.strip()) if x]
    where = " AND ".join(["(title LIKE ? OR caption LIKE ? OR file_name LIKE ?)"] * len(terms))
    params = []
    for term in terms:
        pattern = f"%{term}%"
        params.extend((pattern, pattern, pattern))
    params.append(max(1, min(int(limit), 30)))
    try:
        conn = _db()
        try:
            rows = conn.execute(
                f"SELECT message_id,title,caption,file_id,file_name,file_size,mime_type,date FROM books WHERE {where} ORDER BY title LIMIT ?",
                params,
            ).fetchall()
        finally:
            conn.close()
        results = []
        for message_id, title, caption, file_id, file_name, file_size, mime, date in rows:
            results.append({
                "title": title,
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
    # Oturum ilk taramadan sonra kapatıldığı için yalnızca dosya istenirken
    # kısa süreli açılır ve indirme bitince tekrar kapatılır.
    session = os.getenv("LIBRARY_SESSION_STRING", "").strip()
    api_id = os.getenv("API_ID", "").strip()
    api_hash = os.getenv("API_HASH", "").strip()
    if not (session and api_id.isdigit() and api_hash):
        raise RuntimeError("Telegram archive credentials are not configured")
    client = Client(
        "sancak_library_reader_download",
        api_id=int(api_id),
        api_hash=api_hash,
        session_string=session,
        in_memory=True,
    )
    await client.start()
    try:
        message = await client.get_messages(_CHANNEL, int(message_id))
        return await client.download_media(message=message, file_name=destination)
    finally:
        await client.stop()
