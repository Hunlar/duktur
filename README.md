# Sancak Kütüphane

Telegram üzerinde ücretsiz erişimli kitapları ve akademik yayınları kaynaklardan arayan, erişim durumuna göre dosya veya okuma sayfası sunan bot.

## Özellikler
- /genel: Kategorilerle kitap ve akademik yayın keşif paneli.
- Telegram PDF/EPUB arşivi; dosya adı, başlık ve açıklamaya göre konu kategorilerine otomatik ayrılır. Eski indeks kayıtları veritabanı açıldığında geriye dönük sınıflandırılır.
- /ara <kitap adı>: Google Books kamu malı kayıtları ve Internet Archive/Open Library kataloğunda arama.
- /makale <konu>: OpenAlex açık erişim yayınları ve arXiv ön baskılarında arama.
- /Staff: Bulunamayan kitap veya makale için yönetici ekibine talep.
- PDF varsa PDF, PDF yoksa EPUB; dosya yoksa ücretsiz okuma sayfası.
- Fotoğraf → PDF ve metin tabanlı PDF → Word dönüştürme araçları.

## Ücretsiz erişim ilkesi
Bot ücretli satın alma bağlantıları göstermez. Google Books tarafında yalnızca FULL_PUBLIC_DOMAIN ve tüm sayfaları erişilebilir eserler otomatik dosya indirmeye adaydır. Internet Archive tarafında dosya indirme için kamu malı veya tanınan Creative Commons lisansı aranır. OpenAlex'te açık erişim kaydı tek başına yeniden dağıtım izni sayılmaz; otomatik PDF gönderimi için lisans ayrıca kontrol edilir. arXiv kayıtları ücretsiz ön baskı erişimi sağlar. Eserin ülkeye göre telif durumu ve kaynak kullanım koşulları değişebileceğinden, botun her kaynağın erişim/izin bilgisini esas alması gerekir.

## API kaynakları ve anahtarlar
- Google Books API: Kitap metadata ve kamu malı erişim kontrolü. Google Cloud Console üzerinden Books API etkinleştirilerek API key alınır. GOOGLE_BOOKS_API_KEY olarak eklenir.
- OpenAlex API: Akademik yayın arama. Ücretsiz API key alınarak OPENALEX_API_KEY olarak eklenir. Anahtarsız deneme istekleri olabilir; üretimde ücretsiz anahtar kullanılması önerilir.
- Open Library / Internet Archive: Kitap katalog ve dosya metaverisi; normal arama için ayrıca API key gerektirmez.
- arXiv API: Akademik ön baskı araması; normal arama için ayrıca API key gerektirmez.

API anahtarları GitHub'a yazılmaz. Yalnızca Heroku Config Vars bölümünde tutulur.

## Komutlar
- /start — Başlangıç.
- /genel — Ana kütüphane paneli.
- /ara <kitap adı> — Kitap ara.
- /makale <konu> — Akademik yayın ara.
- /Staff veya /staff — Kitap/makale talebi gönder.
- /help — Yardım.
- /admin, /stats, /broadcast <mesaj> — Yönetici araçları.
- Fotoğraf → PDF için fotoğrafları gönderip /bitir yaz.
- PDF → Word için PDF dosyasını gönder.

## Heroku kurulumu
Heroku → Settings → Config Vars bölümünde BOT_TOKEN, ADMIN_IDS, GOOGLE_BOOKS_API_KEY ve OPENALEX_API_KEY değerlerini ekleyin. STAFF_CHAT_ID isteğe bağlıdır. MAX_DOWNLOAD_MB varsayılan olarak 45 MB'dir.

### Kişisel Telegram PDF arşivini bağlama
- API_ID ve API_HASH: my.telegram.org üzerinden alınır.
- LIBRARY_SESSION_STRING: Kitaplık okuyucusu için, müzik botunda kullanılan aynı Telegram hesabıyla oluşturulmuş ayrı bir Pyrogram oturum dizesi.
- LIBRARY_CHANNEL: Kanalın @kullanıcıadı veya -100 ile başlayan kanal ID'si.
- Bu ayarlar yalnızca Sancak Kütüphane uygulamasının Heroku Config Vars alanına eklenir. Müzik botunun deposuna veya Heroku uygulamasına hiçbir ayar eklenmez.
- Mevcut kanaldaki PDF/EPUB dosyaları bot açıldığında taranır. İlk tarama tamamlanınca Telegram kullanıcı oturumu kapatılır; daha sonra dosya istendiğinde kısa süreli açılarak dosya indirilir ve tekrar kapatılır. Sonradan eklenen kanal gönderileri bir sonraki taramada (ör. worker yeniden başlatıldığında) indekslenir.
- Güvenlik için müzik botunun kullandığı mevcut oturum dizesini kopyalamayın. Aynı hesaba ait ayrı bir Pyrogram oturum dizesi oluşturup yalnızca LIBRARY_SESSION_STRING olarak ekleyin.
- Heroku'nun geçici dosya sistemi nedeniyle indeks veritabanı dyno yeniden oluşturulduğunda sıfırlanabilir ve kanal yeniden taranır.

## Teknik notlar
- Arama sağlayıcıları birleştirilir; bir kaynak hata verse bile diğer kaynaklardan sonuç getirilmeye çalışılır.
- Dosyalar en fazla 45 MB olacak şekilde indirilir.
- Heroku yerel dosya sistemi kalıcı değildir; kullanıcı listesi dyno yeniden başlatıldığında kaybolabilir.
- PDF → Word dönüşümü metin tabanlı PDF'lerde çalışır; OCR henüz eklenmemiştir.
