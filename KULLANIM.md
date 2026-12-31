# Hakikat Dergisi Mobil Okuyucu — Pro Sürüm (v4)

`https://www.hakikat.com/hakikat-dergisi` adresindeki tüm dergi sayılarını (**323 sayı**) cep telefonunda kitap ve **stüdyo kalitesinde sesli dergi (MP3)** olarak okumak, dinlemek, aramak ve paylaşmak için hazırlanmış çevrimdışı (IndexedDB + PWA + Android APK) uygulamadır.

- **Web / Telefon (PWA):** https://sametegeli-oss.github.io/HakikatDergi/
- **Android APK İndir:** https://github.com/sametegeli-oss/HakikatDergi/releases/download/apk-latest/HakikatDergisi.apk
- **Yeni Sayıları MP3'e Çevir (GitHub Actions):** https://github.com/sametegeli-oss/HakikatDergi/actions/workflows/audio.yml

## Öne Çıkan Özellikler
- **🎧 Gerçek İnsan Sesinde MP3 Sesli Dergi:** Microsoft Neural Türkçe sesleri (`tr-TR-AhmetNeural` / `tr-TR-EmelNeural`) ile GitHub Actions üzerinden dergi sayıları gerçek MP3'e çevrilir. Telefon ekranı kapalıyken veya arabada Bluetooth'tan podcast gibi kesintisiz dinlenir ve tek tıkla `.mp3` olarak telefona indirilebilir.
- **🔊 Satır Satır Çevrimdışı Sesli Okuma (TTS):** İnternetsiz ortamda tüm 323 sayı satır satır vurgulanarak okunur; doğal Türkçe telaffuz filtresi (`s.a.v.`, `k.s.`, `r.a.`, `c.c.`, ayet parantezleri), kalıcı mini oynatıcı ve uyku zamanlayıcısı içerir.
- **📚 Çevrimdışı EPUB 3 & PDF E-Kitap Oluşturma:** Herhangi bir sayıyı veya komple bir **Dizi Yazıyı** (ör. Fâtiha Tefsiri'nin tüm bölümlerini) tek tıkla **`.epub`** e-kitap veya yazdırılabilir **PDF** kitap olarak indirebilirsiniz.
- **📜 Otomatik 114 Sûre / Âyet Fihristi & Konular:** İndirilen sayılardaki tüm âyet atıfları sûrelere göre otomatik listelenir (ör. Bakara, İsrâ, Kehf…); ayrıca 10 hazır konu kartıyla arşivde tek tıkla keşif yapılabilir.
- **✨ Günün Alıntısı, 🎯 Günlük Hedef / Seri & 🎵 Dinleme Listesi:** Her gün arşivden ilham verici alıntı kartı, günlük okuma hedefi/serisi ve farklı sayılardan seçilen yazıları art arda dinleme kuyruğu.
- **🎨 Görsel Alıntı Kartı (PNG), Gelişmiş Arama & Yedekleme:** 4 temalı yüksek çözünürlüklü PNG kart paylaşımı, çoklu kelime + şapkasız Türkçe arama (`islam` → `İslâm`), renkli vurgulama/not alma ve JSON yedekleme.
- **📱 Otomatik Android `.APK`:** Her güncellemede GitHub Actions tarafından imzalı kurulum paketi (`HakikatDergisi.apk`) otomatik derlenir.
