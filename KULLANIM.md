# Hakikat Dergisi Mobil Okuyucu (HTML / PWA)

`https://www.hakikat.com/hakikat-dergisi` adresindeki tüm dergi sayılarını cep telefonunda rahatça okumak için hazırlanmış, verileri telefonun yerel **IndexedDB** veritabanına indiren mobil web uygulamasıdır.

## Özellikler
- **IndexedDB yerel depolama (hafıza dostu):** Dergi yazıları telefonun IndexedDB veritabanına yazı yazı kaydedilir. Okurken belleğe (RAM) yalnızca o an açık olan tek yazı yüklenir; yüzlerce sayı indirilse bile hafıza/kasma sorunu yaşanmaz.
- **Kaldığı yerden devam:** Hangi sayıda, hangi yazıda ve hangi paragrafta kaldığınız otomatik kaydedilir. Ana ekranda **"OKUMAYA DEVAM ET"** kartına veya dergiye dokunarak tam kaldığınız satırdan devam edebilirsiniz. Yazı boyutunu değiştirseniz bile paragraf konumu korunur.
- **Açılışta otomatik yeni sayı kontrolü:** Uygulama açıldığında yeni çıkan sayı olup olmadığını kontrol eder; yeni sayı varsa **"🆕 Yeni sayı var! X. sayı indiriliyor…"** uyarısı göstererek otomatik indirir ve üzerine **YENİ** etiketi koyar.
- **Çevrimdışı (internetsiz) çalışma:** Service Worker ve IndexedDB sayesinde indirilen sayılar internet yokken de okunabilir.
- **Sesli Okuma (Metinden Sese / TTS):**
  - Okuyucudaki `🔊` tuşuyla kaldığınız paragraftan sesli okumayı başlatın (veya herhangi bir paragrafa dokunup **"🔊 Buradan oku"** deyin).
  - Canlı paragraf vurgulama ve otomatik kaydırma takibi, önceki/sonraki paragraf atlama (`⏮ / ⏭`).
  - Okuma hızı (`0.5x – 2.0x`), ses tonu, cihazdaki Türkçe sesler arasından seçim, **uyku zamanlayıcısı** (`10–60 dk` veya `Yazı bitince`) ve **yazı bitince sonraki yazıya otomatik geçiş**.
  - Sesli okuma sırasında ekran otomatik açık tutulur (Wake Lock).
- **Tüm sayıları tek tıkla indirme:** Ana ekrandaki **"⬇ Tümünü İndir"** çubuğuyla tüm sayıları 4 paralel kanaldan hızla telefonun IndexedDB belleğine indirebilir, istediğiniz zaman durdurup kaldığınız yerden devam edebilirsiniz.
- **Gelişmiş Metin Okuma ve Paylaşma Özellikleri:**
  - **Tüm arşivde şapkasız Türkçe arama & paylaşma:** Ana ekranda **"Metin Ara"** sekmesi indirilen tüm sayılardaki yazıları bellek yormadan tarar (`islam` yazınca `İslâm`, `teala` yazınca `Teâlâ` eşleşir). Bulunan her paragrafı tek tek veya kutucuklarla **toplu seçip** kaynak bilgisiyle **Telefon Paylaşımı / WhatsApp / Telegram / Kopyala** seçenekleriyle paylaşabilirsiniz. Okuyucuda `🔍` arama çubuğundaki `📤` tuşuyla da bulunan metin doğrudan paylaşılır.
  - **Yer imleri, renkli vurgulama ve not alma:** Herhangi bir paragrafa dokunup sarı/yeşil/mavi vurgulayabilir, kendi notunuzu yazabilir, yer imi ekleyebilir veya kaynak bilgisiyle kopyalayıp paylaşabilirsiniz. Tüm notlarınıza ana ekrandaki `🔖` tuşundan ulaşılır.
  - **Otomatik kaydırma (Teleprompter):** `Aa` veya `☰` menüsünden hızı ayarlanabilir eller serbest kaydırma.
  - **Okuma konforu:** Yazı boyutu (`A− / A+`), satır aralığı, metin hizalama (sola / iki yana yaslı), kenar boşluğu (dar / normal / geniş), 4 tema (**Açık / Sepya / Koyu / AMOLED Siyah**), **Odak Modu (Tam Ekran)**, tahmini kalan okuma süresi, okuma istatistikleri ve yatay parmak hareketiyle yazı değiştirme.

## Kurulum ve Telefonda Kullanma

`hakikat.com` sunucusu tarayıcı güvenlik kuralı (CORS) nedeniyle doğrudan tarayıcıdan veri çekilmesine izin vermez. Bu yüzden aşağıdaki **3 kolay yöntemden birini** kullanabilirsiniz:

### Yöntem 1 — Doğrudan GitHub Pages (Ek site gerekmez — Önerilen)
Bu repoda yer alan **GitHub Actions** görevi (`.github/workflows/pages.yml`), her gün otomatik olarak `hakikat.com`'u kontrol edip yeni sayıları `gh-pages` dalında statik JSON olarak hazırlar.
1. GitHub reposunda **Settings → Pages → Build and deployment** kısmında **Branch: `gh-pages` / `(root)`** seçip **Save** deyin.
2. Telefonunuzda **`https://sametegeli-oss.github.io/HakikatDergi/`** adresini açın:
   - **Android (Chrome):** Sağ üst menü `⋮` → **"Uygulamayı yükle / Ana ekrana ekle"**
   - **iPhone (Safari):** Paylaş tuşu → **"Ana Ekrana Ekle"**

### Yöntem 2 — Ücretsiz Netlify / Vercel (Alternatif)
1. [app.netlify.com/drop](https://app.netlify.com/drop) veya Vercel'e bu klasörü yükleyin (`_redirects` ve `vercel.json` hazır).

### Yöntem 3 — Bilgisayarda Node.js olmadan hemen çalıştırma
1. Klasördeki `BASLAT.bat` dosyasına **çift tıklayın** (sistemdeki Python'u, yoksa Windows PowerShell'i kullanır; Node.js gerekmez).
2. Tarayıcı otomatik olarak `http://localhost:8080` adresini açar. Aynı Wi-Fi'deki telefondan pencerede yazan `http://BILGISAYAR-IP:8080` adresini açabilirsiniz.

### Yöntem 3 — Kendi Cloudflare Worker proxy'niz ile
1. [dash.cloudflare.com](https://dash.cloudflare.com) → **Workers & Pages** → **Create Worker** ekranına `cloudflare-worker.js` dosyasının içeriğini yapıştırıp yayınlayın.
2. Uygulamada sağ üstteki **⚙ Ayarlar → Bağlantı** alanına `https://SIZIN-WORKER.workers.dev/?url=` adresini yazıp **Kaydet ve test et** deyin.

## Dosyalar
- `index.html` — Tüm arayüz, IndexedDB yönetimi, okuyucu ve güncelleme kontrolü
- `manifest.webmanifest`, `sw.js`, `icon.svg`, `icon-192.png`, `icon-512.png` — PWA (telefon ana ekranına kurulum ve çevrimdışı açılış) dosyaları
- `server.js` — Bağımlılıksız yerel sunucu + CORS proxy
- `_redirects` / `vercel.json` — Netlify ve Vercel için hazır proxy ayarları
- `cloudflare-worker.js` — Ücretsiz Cloudflare Worker proxy kodu
