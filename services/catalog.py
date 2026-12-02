import os
import asyncio
import logging
from urllib.parse import quote
import aiohttp

log = logging.getLogger(__name__)
TIMEOUT = aiohttp.ClientTimeout(total=25)
HEADERS = {"User-Agent": "SancakKutuphane/2.0 (free educational library)"}
MAX_FILE_BYTES = 45 * 1024 * 1024

def _license_ok(value):
    v = (value or "").lower()
    return any(x in v for x in (
        "publicdomain", "public domain", "public-domain",
        "creativecommons.org/publicdomain", "creativecommons.org/licenses/",
        "cc0", "cc-by", "cc-by-sa", "cc-by-nc", "cc-by-nd"
    ))

async def _json(session, url, params=None):
    async with session.get(url, params=params, headers=HEADERS) as response:
        response.raise_for_status()
        return await response.json(content_type=None)

async def google_books(query, limit=10):
    """Only return fully public-domain books; never surface paid/sample-only books."""
    key = os.getenv("GOOGLE_BOOKS_API_KEY", "").strip()
    params = {"q": query, "maxResults": min(limit * 2, 40), "printType": "books"}
    if key:
        params["key"] = key
    async with aiohttp.ClientSession(timeout=TIMEOUT) as session:
        data = await _json(session, "https://www.googleapis.com/books/v1/volumes", params)
    results = []
    for item in data.get("items", []):
        info = item.get("volumeInfo") or {}
        access = item.get("accessInfo") or {}
        status = access.get("accessViewStatus")
        if status != "FULL_PUBLIC_DOMAIN" or access.get("viewability") != "ALL_PAGES":
            continue
        pdf = access.get("pdf") or {}
        epub = access.get("epub") or {}
        file_url = (pdf.get("downloadLink") if pdf.get("isAvailable") else None)
        fmt = "PDF"
        if not file_url:
            file_url = epub.get("downloadLink") if epub.get("isAvailable") else None
            fmt = "EPUB"
        if not file_url:
            continue
        results.append({
            "title": info.get("title") or "Başlıksız",
            "authors": ", ".join(info.get("authors", [])[:3]) or "Yazar belirtilmemiş",
            "year": (info.get("publishedDate") or "")[:4],
            "language": info.get("language", ""),
            "source": "Google Books (kamu malı)",
            "download": file_url,
            "download_host": "google",
            "format": fmt if file_url else "Çevrimiçi okuma",
            "read": info.get("previewLink") or item.get("selfLink"),
            "license": "FULL_PUBLIC_DOMAIN"
        })
    return results

async def internet_archive_books(query, limit=10):
    """Use IA metadata to verify that files are public-domain/Creative-Commons."""
    results = []
    async with aiohttp.ClientSession(timeout=TIMEOUT) as session:
        data = await _json(session, "https://openlibrary.org/search.json", {
            "q": query, "fields": "title,author_name,first_publish_year,language,cover_i,ebook_access,ia",
            "limit": min(limit * 8, 100)
        })
        docs = [d for d in data.get("docs", []) if d.get("ia") and d.get("ebook_access") == "public"]
        semaphore = asyncio.Semaphore(6)

        async def inspect(doc):
            async with semaphore:
                identifier = doc["ia"][0]
                try:
                    meta = await _json(session, "https://archive.org/metadata/" + quote(identifier, safe=""))
                    metadata = meta.get("metadata") or {}
                    rights = " ".join(str(metadata.get(k, "")) for k in ("licenseurl", "rights", "license"))
                    if not _license_ok(rights):
                        return None
                    pdfs, epubs = [], []
                    for f in meta.get("files", []):
                        name = f.get("name", "")
                        try:
                            size = int(f.get("size", 0) or 0)
                        except (TypeError, ValueError):
                            size = 0
                        if size and size > MAX_FILE_BYTES:
                            continue
                        if name.lower().endswith(".pdf"):
                            pdfs.append(name)
                        elif name.lower().endswith(".epub"):
                            epubs.append(name)
                    filename = (pdfs or epubs or [None])[0]
                    fmt = "PDF" if pdfs else ("EPUB" if epubs else "Çevrimiçi okuma")
                    url = ("https://archive.org/download/" + quote(identifier, safe="") + "/" + quote(filename, safe="/")) if filename else None
                    return {
                        "title": doc.get("title") or "Başlıksız",
                        "authors": ", ".join(doc.get("author_name", [])[:3]) or "Yazar belirtilmemiş",
                        "year": doc.get("first_publish_year"),
                        "language": ", ".join(doc.get("language", [])[:3]),
                        "cover": ("https://covers.openlibrary.org/b/id/" + str(doc["cover_i"]) + "-M.jpg") if doc.get("cover_i") else None,
                        "source": "Internet Archive / Open Library",
                        "download": url, "download_host": "archive.org",
                        "format": fmt, "read": "https://archive.org/details/" + quote(identifier, safe=""),
                        "license": rights or "Lisans bilgisi yok"
                    }
                except Exception:
                    log.exception("IA record lookup failed")
                    return None

        checked = await asyncio.gather(*(inspect(d) for d in docs))
        results.extend(x for x in checked if x)
    return results[:limit]

async def search_books(query, limit=8):
    """Merge independent catalogues; de-duplicate by normalized title."""
    batches = await asyncio.gather(
        google_books(query, limit),
        internet_archive_books(query, limit),
        return_exceptions=True
    )
    merged, seen = [], set()
    for batch in batches:
        if isinstance(batch, Exception):
            log.warning("A book catalogue provider failed: %r", batch)
            continue
        for item in batch:
            # Yalnızca doğrudan indirilebilir dosyası olan kitapları göster.
            if not item.get("download"):
                continue
            key = " ".join(item.get("title", "").casefold().split())
            if key in seen:
                continue
            seen.add(key)
            merged.append(item)
    return merged[:limit]

async def openalex_articles(query, limit=8, page=0):
    key = os.getenv("OPENALEX_API_KEY", "").strip()
    params = {
        "search": query, "filter": "open_access.is_oa:true",
        "per-page": limit, "page": page + 1,
        "select": "display_name,authorships,publication_year,best_oa_location,open_access"
    }
    if key:
        params["api_key"] = key
    async with aiohttp.ClientSession(timeout=TIMEOUT) as session:
        data = await _json(session, "https://api.openalex.org/works", params)
    results = []
    for work in data.get("results", []):
        loc = work.get("best_oa_location") or {}
        oa = work.get("open_access") or {}
        license_name = loc.get("license") or oa.get("license") or ""
        pdf_url = loc.get("pdf_url")
        authors = [a.get("author", {}).get("display_name", "") for a in work.get("authorships", [])[:3]]
        # OA discovery and redistribution rights are different: only offer a file when the licence is explicit.
        can_send = bool(pdf_url and _license_ok(license_name))
        results.append({
            "title": work.get("display_name") or "Başlıksız",
            "authors": ", ".join(x for x in authors if x) or "Yazar belirtilmemiş",
            "year": work.get("publication_year"),
            "source": "OpenAlex",
            "download": pdf_url if can_send else None,
            "download_host": "openalex" if can_send else None,
            "format": "PDF" if can_send else "Açık erişim sayfası",
            "read": loc.get("landing_page_url") or work.get("id"),
            "license": license_name or "Açık erişim; yeniden dağıtım lisansı belirtilmemiş"
        })
    return results

async def arxiv_articles(query, limit=8, page=0):
    import xml.etree.ElementTree as ET
    params = {"search_query": "all:" + query, "start": page * limit, "max_results": limit}
    async with aiohttp.ClientSession(timeout=TIMEOUT) as session:
        async with session.get("https://export.arxiv.org/api/query", params=params, headers=HEADERS) as response:
            response.raise_for_status()
            body = await response.text()
    root = ET.fromstring(body)
    ns = {"a": "http://www.w3.org/2005/Atom"}
    results = []
    for entry in root.findall("a:entry", ns):
        title = " ".join(entry.findtext("a:title", default="", namespaces=ns).split())
        authors = [x.findtext("a:name", default="", namespaces=ns) for x in entry.findall("a:author", ns)[:3]]
        abstract_url = entry.findtext("a:id", default="", namespaces=ns)
        pdf_url = abstract_url.replace("/abs/", "/pdf/") + ".pdf" if "/abs/" in abstract_url else None
        results.append({
            "title": title or "Başlıksız", "authors": ", ".join(authors),
            "year": (entry.findtext("a:published", default="", namespaces=ns) or "")[:4],
            "source": "arXiv", "download": pdf_url, "download_host": "arxiv",
            "format": "PDF", "read": abstract_url, "license": "arXiv açık erişim"
        })
    return results

async def search_articles(query, limit=8, page=0):
    batches = await asyncio.gather(
        openalex_articles(query, limit, page),
        arxiv_articles(query, limit, page),
        return_exceptions=True
    )
    merged, seen = [], set()
    for batch in batches:
        if isinstance(batch, Exception):
            log.warning("An article provider failed: %r", batch)
            continue
        for item in batch:
            key = " ".join(item.get("title", "").casefold().split())
            if key not in seen:
                seen.add(key)
                merged.append(item)
    return merged[:limit]
