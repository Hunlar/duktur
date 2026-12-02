# Sancak PDF

Telegram üzerinde kitap/akademik yayın arama ve dosya dönüştürme botu.

## Özellikler
- Google Books üzerinden kitap ve erişim bilgisi arama.
- OpenAlex ve arXiv üzerinden açık erişimli akademik yayın arama.
- Birden fazla fotoğrafı tek PDF dosyasına dönüştürme.
- Metin tabanlı PDF'yi DOCX'e aktarma.
- Yönetici paneli, kullanıcı sayısı ve duyuru komutu.

## Heroku kurulumu
1. Heroku'da uygulama oluşturup GitHub deposu olarak `Hunlar/duktur` seçin.
2. **Settings → Config Vars** bölümüne `BOT_TOKEN` değerini ekleyin.
3. `ADMIN_IDS` değerine yönetici Telegram kullanıcı ID'lerini virgülle ayırarak yazın.
4. **Resources** bölümünde `worker` dyno'sunu etkinleştirin. Bu projede `Procfile` worker sürecini başlatır.

## Komutlar
- `/start` menüyü açar.
- `/help` kullanım bilgisini gösterir.
- `/admin` yönetici panelini açar.
- `/stats` kullanıcı sayısını gösterir.
- `/broadcast Mesaj` kullanıcılara duyuru gönderir.
- Fotoğraf → PDF akışında `/bitir` fotoğrafları birleştirir.

## Ortam değişkenleri
- `BOT_TOKEN`: BotFather tokenı (zorunlu).
- `ADMIN_IDS`: Yönetici Telegram kullanıcı ID'leri (virgülle ayrılabilir).
- `MAX_DOWNLOAD_MB`: Kabul edilen PDF boyutu; varsayılan 45 MB.
- `MAX_PHOTOS`: PDF'ye dönüştürülebilecek fotoğraf sayısı; varsayılan 20.
- `DATA_FILE`: Kullanıcı listesinin dosya yolu; varsayılan `/tmp/sancak_pdf_users.json`.

## Önemli teknik notlar
- Heroku'nun yerel dosya sistemi kalıcı değildir. Kullanıcı listesi bu başlangıç sürümünde `/tmp` altında tutulur; dyno yeniden başladığında sıfırlanabilir. Kalıcı kullanıcı verisi için Heroku Postgres veya harici veritabanı entegrasyonu gerekir.
- Google Books'taki her kayıt indirilebilir PDF değildir. Bot, indirme izni olan bağlantı yoksa önizleme/kayıt sayfasını gösterir.
- OpenAlex ve arXiv açık erişimli yayınları listeler; telif veya erişim kısıtlamaları aşılmaz.
- PDF → Word dönüşümü metin tabanlı PDF'lerde çalışır. Taranmış belgeler için OCR henüz eklenmemiştir.
- Bu, ilk çalışan proje iskeletidir. Arama sonuçlarındaki PDF'leri doğrudan indirip Telegram dosyası olarak gönderme özelliği henüz tamamlanmamıştır.
