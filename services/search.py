import aiohttp
TIMEOUT=aiohttp.ClientTimeout(total=20)

async def google_books(query,limit=5):
    url="https://www.googleapis.com/books/v1/volumes"; params={"q":query,"maxResults":limit,"printType":"books"}
    async with aiohttp.ClientSession(timeout=TIMEOUT) as s:
        async with s.get(url,params=params) as r: r.raise_for_status(); data=await r.json()
    results=[]
    for item in data.get("items",[]):
        info=item.get("volumeInfo",{}); access=item.get("accessInfo",{}); pdf=access.get("pdf",{})
        link=pdf.get("downloadLink") if pdf.get("isAvailable") else None
        results.append({"title":info.get("title","Başlıksız"),"authors":", ".join(info.get("authors",[])) or "Yazar belirtilmemiş","url":link or info.get("previewLink") or item.get("selfLink"),"kind":"PDF indirilebilir" if link else "Önizleme / kitap bilgisi","download":bool(link)})
    return results

async def open_access_search(query,limit=7):
    url="https://api.openalex.org/works"; params={"search":query,"filter":"open_access.is_oa:true","per-page":limit,"select":"id,display_name,authorships,publication_year,open_access,best_oa_location"}
    async with aiohttp.ClientSession(timeout=TIMEOUT) as s:
        async with s.get(url,params=params) as r: r.raise_for_status(); data=await r.json()
    results=[]
    for item in data.get("results",[]):
        loc=item.get("best_oa_location") or {}; pdf=loc.get("pdf_url"); landing=loc.get("landing_page_url") or item.get("id")
        authors=[a.get("author",{}).get("display_name","") for a in item.get("authorships",[])[:3]]
        results.append({"title":item.get("display_name","Başlıksız"),"authors":", ".join(x for x in authors if x) or "Yazar belirtilmemiş","url":pdf or landing,"kind":"Açık erişim PDF" if pdf else "Açık erişim kayıt sayfası","download":bool(pdf),"year":item.get("publication_year")})
    return results

async def arxiv_search(query,limit=5):
    url="https://export.arxiv.org/api/query"; params={"search_query":f"all:{query}","start":0,"max_results":limit}
    async with aiohttp.ClientSession(timeout=TIMEOUT) as s:
        async with s.get(url,params=params) as r: r.raise_for_status(); body=await r.text()
    import xml.etree.ElementTree as ET
    ns={"a":"http://www.w3.org/2005/Atom"}; root=ET.fromstring(body); results=[]
    for entry in root.findall("a:entry",ns):
        title=" ".join(entry.findtext("a:title",default="",namespaces=ns).split())
        authors=[x.findtext("a:name",default="",namespaces=ns) for x in entry.findall("a:author",ns)[:3]]
        link=next((x.attrib.get("href") for x in entry.findall("a:link",ns) if x.attrib.get("title")=="pdf"),None) or entry.findtext("a:id",default="",namespaces=ns)
        results.append({"title":title,"authors":", ".join(authors),"url":link,"kind":"arXiv açık erişim PDF","download":bool(link and "/pdf/" in link)})
    return results
