import os, re, tempfile
from urllib.parse import quote, urlparse
import aiohttp
from telegram import InlineKeyboardButton, InlineKeyboardMarkup
from telegram.constants import ChatAction
from config import ADMIN_IDS

PAGE = 8
BOOK_CATS = {
 "literature":("Edebiyat","literature fiction novel poetry"), "history":("Tarih","history historical biography"),
 "psychology":("Psikoloji","psychology"), "philosophy":("Felsefe","philosophy"), "science":("Bilim","science physics biology chemistry astronomy"),
 "technology":("Teknoloji","computer science technology programming"), "society":("İnsan ve Toplum","sociology society anthropology"),
 "education":("Eğitim","education pedagogy"), "economics":("Ekonomi","economics finance business"), "law":("Hukuk","law"),
 "children":("Çocuk ve Gençlik","children juvenile literature"), "poetry":("Şiir","poetry poems")}
ARTICLE_CATS = {
 "medicine":("Tıp ve Sağlık","medicine health"), "engineering":("Mühendislik","engineering"),
 "computer":("Bilgisayar ve Yapay Zekâ","computer science artificial intelligence"), "psychology":("Psikoloji","psychology"),
 "social":("Sosyal Bilimler","social sciences sociology"), "education":("Eğitim Bilimleri","education"),
 "history":("Tarih ve Arkeoloji","history archaeology"), "law":("Hukuk","law"),
 "economics":("Ekonomi","economics"), "natural":("Fen Bilimleri","natural sciences physics biology chemistry")}
LICENSE_MARKERS = ("publicdomain","public domain","public-domain","creativecommons.org/publicdomain",
 "creativecommons.org/licenses/by","cc-by","cc0","cc-by-sa","cc-by-nc","cc-by-nd")

def licensed(value):
 value=(value or "").lower()
 return any(x in value for x in LICENSE_MARKERS)

async def get_json(session,url,params=None):
 async with session.get(url,params=params,headers={"User-Agent":"SancakKutuphane/1.0"},timeout=aiohttp.ClientTimeout(total=25)) as r:
  r.raise_for_status(); return await r.json(content_type=None)

async def ia_access(session,identifier):
 try:
  data=await get_json(session,"https://archive.org/metadata/"+quote(identifier,safe=""))
  meta=data.get("metadata") or {}
  rights=" ".join(str(meta.get(k,"")) for k in ("licenseurl","rights"))
  if not licensed(rights): return None
  pdf=[]; epub=[]
  for f in data.get("files",[]):
   name=f.get("name",""); fmt=(f.get("format") or "").lower()
   if int(f.get("size",0) or 0)>45*1024*1024: continue
   if name.lower().endswith(".pdf") or "pdf" in fmt: pdf.append(name)
   elif name.lower().endswith(".epub") or "epub" in fmt: epub.append(name)
  name=(pdf or epub or [None])[0]
  fmt="PDF" if pdf else ("EPUB" if epub else "Çevrimiçi okuma")
  url=("https://archive.org/download/"+quote(identifier,safe="")+"/"+quote(name,safe="/")) if name else None
  return {"download":url,"format":fmt,"read":"https://archive.org/details/"+quote(identifier,safe=""),"license":rights}
 except Exception: return None

async def search_books(query,limit=PAGE):
 out=[]; seen=set()
 async with aiohttp.ClientSession() as s:
  try:
   data=await get_json(s,"https://openlibrary.org/search.json",{"q":query,"fields":"title,author_name,first_publish_year,language,cover_i,ebook_access,ia","limit":limit*3})
   docs=[d for d in data.get("docs",[]) if d.get("ebook_access") in ("public","borrowable") and d.get("ia")]
   checks=await __import__("asyncio").gather(*(ia_access(s,d["ia"][0]) for d in docs),return_exceptions=True)
   for d,a in zip(docs,checks):
    if not a or isinstance(a,Exception): continue
    title=d.get("title") or "Başlıksız"; key=re.sub(r"\W+","",title.casefold())
    if key in seen: continue
    seen.add(key); out.append({"title":title,"authors":", ".join(d.get("author_name",[])[:3]) or "Yazar belirtilmemiş",
     "year":d.get("first_publish_year"),"language":", ".join(d.get("language",[])[:3]),
     "cover":("https://covers.openlibrary.org/b/id/"+str(d["cover_i"])+"-M.jpg") if d.get("cover_i") else None,
     "source":"Internet Archive / Open Library","download":a["download"],"format":a["format"],"read":a["read"],"license":a["license"]})
    if len(out)>=limit: break
  except Exception: pass
 return out

async def search_articles(query,limit=PAGE):
 out=[]
 async with aiohttp.ClientSession() as s:
  try:
   data=await get_json(s,"https://api.openalex.org/works",{"search":query,"filter":"open_access.is_oa:true","per-page":limit,
    "select":"display_name,authorships,publication_year,best_oa_location"})
   for w in data.get("results",[]):
    loc=w.get("best_oa_location") or {}; lic=loc.get("license") or ""
    authors=[x.get("author",{}).get("display_name","") for x in w.get("authorships",[])[:3]]
    out.append({"title":w.get("display_name") or "Başlıksız","authors":", ".join(x for x in authors if x) or "Yazar belirtilmemiş",
     "year":w.get("publication_year"),"source":"OpenAlex","download":loc.get("pdf_url") if licensed(lic) else None,
     "format":"PDF" if licensed(lic) and loc.get("pdf_url") else "Açık erişim sayfası",
     "read":loc.get("landing_page_url") or w.get("id"),"license":lic})
  except Exception: pass
 return out

def home_kb():
 return InlineKeyboardMarkup([[InlineKeyboardButton("📚 Kitap Kütüphanesi",callback_data="lib:books"),InlineKeyboardButton("🎓 Akademik Arşiv",callback_data="lib:articles")],
 [InlineKeyboardButton("🔎 Kitap Ara",callback_data="lib:search:books"),InlineKeyboardButton("🔬 Makale Ara",callback_data="lib:search:articles")],
 [InlineKeyboardButton("🙋 Kitap / Makale İste",callback_data="lib:staff")],
 [InlineKeyboardButton("🖼 Fotoğraf → PDF",callback_data="image_pdf"),InlineKeyboardButton("📝 PDF → Word",callback_data="pdf_word")],
 [InlineKeyboardButton("ℹ️ Yardım",callback_data="help")]])

def cats_kb(kind):
 cats=BOOK_CATS if kind=="books" else ARTICLE_CATS; rows=[]; row=[]
 for key,(label,_) in cats.items():
  row.append(InlineKeyboardButton(label,callback_data=f"lib:cat:{kind}:{key}:0"))
  if len(row)==2: rows.append(row); row=[]
 if row: rows.append(row)
 rows.append([InlineKeyboardButton("⬅️ Ana Menü",callback_data="lib:home")])
 return InlineKeyboardMarkup(rows)

def results_kb(items,kind,page=0):
 rows=[[InlineKeyboardButton(f"{i+1}. {x['title'][:48]}",callback_data=f"lib:item:{kind}:{i}")] for i,x in enumerate(items)]
 nav=[]
 if page: nav.append(InlineKeyboardButton("⬅️ Önceki",callback_data=f"lib:page:{kind}:{page-1}"))
 if len(items)==PAGE: nav.append(InlineKeyboardButton("Sonraki ➡️",callback_data=f"lib:page:{kind}:{page+1}"))
 if nav: rows.append(nav)
 rows.append([InlineKeyboardButton("📂 Kategoriler",callback_data=f"lib:{kind}"),InlineKeyboardButton("🏠 Ana Menü",callback_data="lib:home")])
 return InlineKeyboardMarkup(rows)

def detail_kb(item):
 rows=[]
 if item.get("download"): rows.append([InlineKeyboardButton("📥 Ücretsiz dosyayı indir",callback_data="lib:download")])
 if item.get("read"): rows.append([InlineKeyboardButton("🌐 Ücretsiz kaynakta oku",url=item["read"])])
 rows.append([InlineKeyboardButton("⬅️ Sonuçlara dön",callback_data="lib:back"),InlineKeyboardButton("🏠 Ana Menü",callback_data="lib:home")])
 return InlineKeyboardMarkup(rows)

async def general_command(update,context):
 context.user_data["mode"]=None
 await update.message.reply_text("📚 *SANCAK KÜTÜPHANE*\nÜcretsiz ve lisansı doğrulanmış kitapları keşfet, akademik yayınları incele.",reply_markup=home_kb(),parse_mode="Markdown")

async def _search(update,context,query,kind):
 await update.effective_chat.send_action(ChatAction.TYPING)
 items=await (search_books(query) if kind=="books" else search_articles(query))
 context.user_data.update({"library_items":items,"library_kind":kind,"library_page":0,"library_query":query,"mode":None})
 if not items:
  await update.effective_message.reply_text("Bu aramada ücretsiz erişimi ve lisansı doğrulanabilen kayıt bulamadım. Farklı kelimeler dene veya /Staff ile talep gönder.")
  return
 title="📚 Ücretsiz kitaplar" if kind=="books" else "🎓 Açık erişimli makaleler"
 await update.effective_message.reply_text(title+"\nBir kayıt seç:",reply_markup=results_kb(items,kind))

async def books_command(update,context):
 query=" ".join(context.args).strip()
 if not query: context.user_data["mode"]="lib_books"; await update.message.reply_text("Kitap adı, yazar veya ISBN yaz:"); return
 await _search(update,context,query,"books")

async def articles_command(update,context):
 query=" ".join(context.args).strip()
 if not query: context.user_data["mode"]="lib_articles"; await update.message.reply_text("Makale konusu veya anahtar kelimeleri yaz:"); return
 await _search(update,context,query,"articles")

async def staff_command(update,context):
 context.user_data["mode"]="staff"
 await update.message.reply_text("Bulamadığın kitabı veya makaleyi; varsa yazarını ve istediğin dili de belirterek yaz.")

async def library_text_router(update,context):
 mode=context.user_data.get("mode"); text=update.message.text.strip()
 if mode=="lib_books": await _search(update,context,text,"books")
 elif mode=="lib_articles": await _search(update,context,text,"articles")
 elif mode=="staff":
  u=update.effective_user; payload=f"📨 Yeni kitap / makale talebi\nKullanıcı: {u.full_name}\nTelegram ID: {u.id}\nKullanıcı adı: @{u.username or 'yok'}\n\nTalep:\n{text}"
  targets=set(ADMIN_IDS); staff=os.getenv("STAFF_CHAT_ID","").strip()
  if staff.lstrip("-").isdigit(): targets.add(int(staff))
  sent=0
  for target in targets:
   try: await context.bot.send_message(chat_id=target,text=payload); sent+=1
   except Exception: pass
  context.user_data["mode"]=None
  await update.message.reply_text("✅ Talebin ekibe iletildi." if sent else "⚠️ Talep iletilemedi. ADMIN_IDS veya STAFF_CHAT_ID ayarını kontrol edin.",reply_markup=home_kb())

async def _download_send(q,context):
 item=context.user_data.get("library_selected") or {}; url=item.get("download")
 if not url: await q.message.reply_text("Bu kayıt için lisansı doğrulanmış dosya yok. Kaynak sayfasını açabilirsin."); return
 parsed=urlparse(url)
 if parsed.scheme!="https" or not (parsed.hostname=="archive.org" or (parsed.hostname or "").endswith(".archive.org")):
  await q.message.reply_text("Güvenli dosya kaynağı doğrulanamadı."); return
 path=None
 try:
  fd,path=tempfile.mkstemp(prefix="sancak_",suffix=".pdf" if item.get("format")=="PDF" else ".epub"); os.close(fd); size=0
  async with aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=90)) as s:
   async with s.get(url,allow_redirects=True,headers={"User-Agent":"SancakKutuphane/1.0"}) as r:
    r.raise_for_status()
    host=urlparse(str(r.url)).hostname or ""
    if not (host=="archive.org" or host.endswith(".archive.org")): raise ValueError("Kaynak alan adı doğrulanamadı")
    with open(path,"wb") as f:
     async for chunk in r.content.iter_chunked(65536):
      size+=len(chunk)
      if size>45*1024*1024: raise ValueError("Dosya 45 MB sınırını aşıyor")
      f.write(chunk)
  with open(path,"rb") as f: await q.message.reply_document(f,filename=item.get("title","SancakKitap")[:60]+(".pdf" if item.get("format")=="PDF" else ".epub"),caption="📚 Sancak Kütüphane · Ücretsiz, lisansı doğrulanmış eser")
 except Exception as e: await q.message.reply_text(f"Dosya indirilemedi: {type(e).__name__}. Kaynak sayfasını deneyebilirsin.")
 finally:
  if path and os.path.exists(path): os.remove(path)

async def library_callback(update,context):
 q=update.callback_query; await q.answer(); p=q.data.split(":"); action=p[1]
 try:
  if action=="home":
   context.user_data["mode"]=None
   await q.message.edit_text("📚 *SANCAK KÜTÜPHANE*\nÜcretsiz ve yasal erişimli dijital arşiv.",reply_markup=home_kb(),parse_mode="Markdown")
  elif action in ("books","articles"):
   await q.message.edit_text("Gezinmek istediğin kategoriyi seç:",reply_markup=cats_kb(action))
  elif action=="search":
   context.user_data["mode"]="lib_books" if p[2]=="books" else "lib_articles"
   await q.message.reply_text("Kitap adı, yazar veya ISBN yaz:" if p[2]=="books" else "Makale konusu veya anahtar kelime yaz:")
  elif action=="staff":
   context.user_data["mode"]="staff"; await q.message.reply_text("Bulamadığın kitabı veya makaleyi, varsa yazar ve dil bilgisiyle yaz:")
  elif action=="cat":
   kind,key,page=p[2],p[3],int(p[4]); cats=BOOK_CATS if kind=="books" else ARTICLE_CATS
   query=cats[key][1]; allitems=await (search_books(query,PAGE*(page+1)) if kind=="books" else search_articles(query,PAGE*(page+1)))
   items=allitems[page*PAGE:(page+1)*PAGE]
   context.user_data.update({"library_items":items,"library_kind":kind,"library_page":page,"library_category":key})
   await q.message.edit_text(f"📂 *{cats[key][0]}*\nBir eser seç:",reply_markup=results_kb(items,kind,page),parse_mode="Markdown")
  elif action=="page":
   kind,page=p[2],int(p[3]); key=context.user_data.get("library_category")
   if key:
    query=(BOOK_CATS if kind=="books" else ARTICLE_CATS)[key][1]
   else: query=context.user_data.get("library_query","")
   allitems=await (search_books(query,PAGE*(page+1)) if kind=="books" else search_articles(query,PAGE*(page+1)))
   items=allitems[page*PAGE:(page+1)*PAGE]
   context.user_data.update({"library_items":items,"library_kind":kind,"library_page":page})
   await q.message.edit_text("Arama sonuçları:",reply_markup=results_kb(items,kind,page))
  elif action=="item":
   kind,idx=p[2],int(p[3]); items=context.user_data.get("library_items",[])
   if idx>=len(items): await q.message.reply_text("Sonuç bulunamadı; yeniden ara."); return
   item=items[idx]; context.user_data["library_selected"]=item
   text=f"📚 *{item['title']}*\n👤 {item.get('authors','Yazar belirtilmemiş')}\n📅 {item.get('year') or 'Yayın yılı belirtilmemiş'}\n🌐 {item.get('language') or 'Dil bilgisi yok'}\n🗂 Kaynak: {item.get('source')}\n📄 Erişim: {item.get('format')}\n⚖️ Lisans: {item.get('license') or 'Açık erişim; dosya lisansı ayrıca doğrulanamadı'}"
   if not item.get("download"): text+="\n\nℹ️ İndirilebilir PDF/EPUB bulunamadı. Ücretsiz kaynak sayfasını açabilirsin."
   await q.message.edit_text(text,reply_markup=detail_kb(item),parse_mode="Markdown",disable_web_page_preview=True)
  elif action=="download": await _download_send(q,context)
  elif action=="back":
   kind=context.user_data.get("library_kind","books"); items=context.user_data.get("library_items",[]); page=context.user_data.get("library_page",0)
   await q.message.edit_text("Arama sonuçları:",reply_markup=results_kb(items,kind,page))
 except Exception as e:
  await q.message.reply_text(f"İşlem tamamlanamadı ({type(e).__name__}). Tekrar dene.")
