# Sancak Kütüphane

Telegram üzerinde ücretsiz ve yasal erişimli kitapları kategorilerle keşfetmek, lisansı doğrulanmış dijital dosyaları indirmek ve açık erişimli akademik yayınları bulmak için hazırlanmış bot.

## Özellikler
- `/genel`: Kitap ve akademik arşiv kategorilerinin bulunduğu butonlu gezinme paneli.
- `/ara kitap adı`: Ücretsiz erişimi doğrulanabilen kitapları arar.
- `/makale konu`: OpenAlex üzerinden açık erişimli akademik yayınları arar.
- `/Staff`: Bulunamayan kitap veya makale için yönetici ekibine talep gönderir.
- Kategori → sonuçlar → eser detayı → indirme/çevrimiçi okuma akışı.
- Internet Archive kayıtlarında kamu malı veya Creative Commons lisansı doğrulanmadan dosya indirme butonu gösterilmez.
- PDF varsa PDF, PDF yoksa EPUB; dosya yoksa ücretsiz çevrimiçi okuma sayfası sunulur.
- Fotoğraf → PDF ve metin tabanlı PDF → Word dönüştürme araçları.
- Yönetici paneli, kullanıcı sayısı ve duyuru komutu.

## Ücretsiz erişim ve telif ilkesi
Bot ücretli katalogları veya satın alma bağlantılarını göstermez. Bir kitabın yalnızca katalogda bulunması indirme için yeterli değildir. Otomatik dosya gönderimi için Internet Archive kayıt metaverisinde kamu malı veya Creative Commons lisansı aranır. Lisansı doğrulanamayan dosyalar gönderilmez. OpenAlex makaleleri açık erişim kayıtlarından gelir; otomatik PDF gönderimi için ayrıca tanınan bir Creative Commons/kamu malı lisansı aranır. Lisans bulunmuyorsa ücretsiz erişim sayfası gösterilir. Lisansların ülkeye göre geçerliliği değişebileceğinden eser bazındaki haklar ve kaynak koşulları ayrıca kontrol edilmelidir.

## Komutlar
- `/start` — Başlangıç.
- `/genel` — Ana kütüphane paneli.
- `/ara <kitap adı>` — Kitap ara.
- `/makale <konu>` — Akademik makale ara.
- `/Staff` veya `/staff` — Kitap/makale talebi gönder.
- `/help` — Yardım.
- `/admin`, `/stats`, `/broadcast <mesaj>` — Yönetici araçları.
- Fotoğraf → PDF için fotoğrafları gönderip `/bitir` yaz.
- PDF → Word için PDF dosyasını gönder.

## Heroku kurulumu
1. Heroku'da uygulama oluşturup GitHub deposu `Hunlar/duktur` ile bağlayın.
2. Settings → Config Vars bölümüne `BOT_TOKEN` ve `ADMIN_IDS` ekleyin.
3. İsteğe bağlı `STAFF_CHAT_ID` değerine taleplerin gönderileceği yönetici grubunun chat ID'sini ekleyin. Bot bu grupta yönetici olmalıdır.
4. İsteğe bağlı `MAX_DOWNLOAD_MB` değerini ayarlayın (varsayılan 45 MB).
5. Resources bölümünde `worker` dyno'sunu etkinleştirin.

## Ortam değişkenleri
- `BOT_TOKEN`: BotFather tokenı (zorunlu).
- `ADMIN_IDS`: Yönetici Telegram kullanıcı ID'leri (virgülle ayrılabilir).
- `STAFF_CHAT_ID`: İsteklerin gönderileceği özel yönetici grubu (isteğe bağlı).
- `MAX_DOWNLOAD_MB`: Dosya indirme üst sınırı (varsayılan 45 MB).
- `MAX_PHOTOS`: PDF'ye dönüştürülebilecek fotoğraf sayısı (varsayılan 20).
- `DATA_FILE`: Kullanıcı listesi dosya yolu (varsayılan `/tmp/sancak_pdf_users.json`).

## Teknik notlar
- Kataloglar canlı kaynaklardan sorgulanır; sonuçlar ve dosya erişimi kaynakların API/erişim durumuna bağlıdır.
- Internet Archive dosyaları yalnızca HTTPS ve izin verilen alan adlarından indirilir; dosya boyutu 45 MB ile sınırlandırılır.
- Heroku yerel dosya sistemi kalıcı değildir. Mevcut kullanıcı listesi `/tmp` altında tutulur; dyno yeniden başlarsa sıfırlanabilir.
- PDF → Word dönüşümü metin tabanlı PDF'lerde çalışır; OCR henüz eklenmemiştir.
