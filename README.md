# Hakikat Dergisi Mobil Okuyucu — Pro Sürüm (v3)

`https://www.hakikat.com/hakikat-dergisi` adresindeki tüm dergi sayılarını (**323 sayı**) cep telefonunda kitap ve sesli kitap kalitesinde okumak, aramak ve paylaşmak için hazırlanmış çevrimdışı (IndexedDB + PWA) mobil web uygulamasıdır.

**Canlı Adres:** https://sametegeli-oss.github.io/HakikatDergi/

## Özellikler
- **IndexedDB yerel depolama & çevrimdışı kapaklar:** Tüm sayılar tek tıkla (**⬇ Tümünü İndir**) 4 paralel kanaldan telefonun IndexedDB veritabanına indirilir; okurken belleğe yalnızca açık tek yazı yüklenir. Kapak görselleri de Service Worker ile çevrimdışı önbelleğe alınır.
- **4 Sekmeli Mobil Arayüz (Alt Menü):**
  - **📚 Kütüphane:** Kaldığınız yerden devam kartı, yıla göre hızlı filtre (`2026..2000`), Kapak / Liste görünümü, açılışta yeni sayı otomatik kontrolü ve indirme.
  - **🔍 Arşivde Ara:** Tüm indirilen sayılarda çoklu kelime (`sabır şükür`), şapkasız Türkçe uyum (`islam` → `İslâm`, `teala` → `Teâlâ`), yıl ve kategori (Başyazı / Dizi) filtresi, arama geçmişi, tekli veya toplu seçimle paylaşım.
  - **📖 Diziler:** *Tefsir, İnciler ve Hatıralar, Başyazılar, Tasavvuf, İslâm İlmihali, Ashâb-ı Kiram* gibi serileri sayılar arasında sıralı (Eskiden Yeniye / Yeniden Eskiye) kitap gibi takip etme.
  - **🔖 Notlarım:** Renkli vurgulamalar (sarı/yeşil/mavi), kişisel notlar ve yer imleri (türe göre filtreleme ve tek tıkla ilgili paragrafa dönüş).
- **Sesli Kitap Kalitesinde TTS (Satır Satır):**
  - Satır satır okuma, canlı satır vurgulama, satır bazlı ileri/geri (`⏮ / ⏭`) ve herhangi bir satıra dokunup oradan devam etme.
  - **Doğal Türkçe telaffuz filtresi:** `s.a.v.`, `k.s.`, `r.a.`, `c.c.`, `Hz.` ve ayet parantezlerini akıcı Türkçe okur.
  - **Kalıcı mini oynatıcı:** Okuyucudan çıkıp kütüphanede gezerken altta kesintisiz çalmaya devam eder; kaldığınız satır otomatik kaydedilir.
  - Hız (`0.5x–2.0x`), ses tonu, Türkçe ses seçimi, uyku zamanlayıcısı (`10–60 dk` veya `Yazı bitince`), sonraki yazıya otomatik geçiş ve ekranı açık tutma (Wake Lock).
- **🎨 Görsel Alıntı Kartı (PNG):** Beğendiğiniz veya aramada bulduğunuz herhangi bir paragrafı **4 şık tema** (Zümrüt, Krem, Gece, Sade) ve **Kare / Dikey** boyut seçenekleriyle yüksek çözünürlüklü PNG karta çevirip doğrudan WhatsApp/Instagram'da paylaşabilir veya galeriye indirebilirsiniz.
- **Okuma Konforu & Yedekleme:** 4 tema (Açık / Sepya / Koyu / AMOLED), **Gece Karartma sürgüsü**, iki yana yaslama, kenar boşluğu, otomatik kaydırma (teleprompter), Odak Modu ve **Yedek İndir / Yedekten Yükle (.json)**.

## Telefona Uygulama Olarak Kurma
1. Telefon tarayıcısında **https://sametegeli-oss.github.io/HakikatDergi/** adresini açın.
2. **Android (Chrome):** Sağ üst `⋮` → **"Uygulamayı yükle / Ana ekrana ekle"**
3. **iPhone (Safari):** Paylaş simgesi → **"Ana Ekrana Ekle"**
