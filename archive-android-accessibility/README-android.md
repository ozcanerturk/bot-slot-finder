# Slot Finder — Android Otomasyonu

Senin yerine telefonunda **seçtiğin uygulamayı kullanıp**, belirlediğin **filtreye uyan bir
slotu/randevuyu arayan** ve ayarına göre **alan** bir Android uygulaması.

Tamamen telefonda çalışır (bilgisayar gerekmez). Android **Erişilebilirlik Servisi** ile
ekrandaki metinleri okur ve senin yerine dokunur.

> ⚠️ **Önemli tasarım kararı:** Uygulama **giriş (kullanıcı adı/şifre) ve yüz tanıma /
> CAPTCHA adımlarına dokunmaz.** Bu adımları **sen** yaparsın; otomasyon yalnızca sen
> giriş yapıp slot listesine geldikten sonra **arama ve alma** kısmını üstlenir. Hatta bu
> ekranları tespit edince otomatik **duraklar** (yanlışlıkla dokunmasın diye).

---

## Ne yapar / Ne yapmaz

**Yapar**
- Seçtiğin uygulama önde iken ekranı periyodik tarar.
- Girdiğin anahtar kelimelere (ör. `20:00`, `Müsait`) uyan slotu bulur.
- Slot yoksa: kaydırır / aşağı çekip yeniler / bir butona dokunur (senin seçimine göre).
- Slot bulununca üç moddan birine göre davranır:
  1. **Otomatik al** – slota ve devam butonlarına (`Devam`, `Onayla` …) sırayla dokunur.
  2. **Seç, onayı sana bırak** – slotu açar, son onayı sen verirsin.
  3. **Sadece bildir** – hiçbir şeye dokunmaz, yüksek sesli/titreşimli bildirim atar.

**Yapmaz (bilerek)**
- Giriş yapmaz, şifre girmez.
- Yüz tanıma / "gülümse, başını çevir" gibi canlılık doğrulamasını veya CAPTCHA'yı geçmeye
  **çalışmaz** (bunlar tam da otomasyonu engellemek için var; aşmaya çalışmak hem
  güvenilmez hem de uygun değildir).

---

## Gereksinimler

- **Android Studio** (en kolay yol — gerekli Android SDK ve Gradle'ı kendi indirir).
- Android **7.0 (API 24)** veya üzeri bir telefon.
- USB kablosu **veya** üretilen APK'yı telefona kopyalayıp kurma imkânı.

> Bu Mac'te şu an Android SDK / Gradle kurulu değil; bu yüzden proje **derlenmedi**, yalnızca
> kaynak kodu üretildi. Aşağıdaki adımlarla Android Studio üzerinden derleyip kurabilirsin.

---

## Kurulum ve telefona yükleme

### Yol 1 — Android Studio (önerilen)
1. Android Studio'yu aç → **Open** → bu klasörü (`bot-slot-finder`) seç.
2. İlk açılışta Gradle senkronizasyonu otomatik çalışır (SDK eksikse indirmeyi önerir, kabul et).
3. Telefonu USB ile bağla, **Geliştirici Seçenekleri → USB hata ayıklama**'yı aç.
4. Üstteki **Run ▶** ile uygulamayı telefona kur ve çalıştır.
5. APK üretmek istersen: **Build → Build Bundle(s)/APK(s) → Build APK(s)**. Çıkan dosya:
   `app/build/outputs/apk/debug/app-debug.apk` — bunu telefona atıp da kurabilirsin.

### Yol 2 — Komut satırı (SDK kuruluysa)
Proje Gradle wrapper içerir. `local.properties` dosyasına SDK yolunu yaz:
```
sdk.dir=/Users/<kullanıcı>/Library/Android/sdk
```
Sonra:
```
./gradlew assembleDebug
```
APK: `app/build/outputs/apk/debug/app-debug.apk`. (Android Studio'nun gömülü JDK'sini
kullanmak en sorunsuz yoldur.)

---

## Telefonda ilk ayarlar
1. Uygulamayı aç.
2. **Bildirim izni** istenince ver (slot bulununca uyarı için).
3. **"Erişilebilirlik ayarlarını aç"** butonuna bas → listede **Slot Finder Otomasyonu**'nu
   bul → **aç**. (Sistem "bu servis ekranını okuyabilir ve dokunabilir" uyarısı verir; bu
   otomasyonun çalışması için gereklidir.)
4. Uygulamaya dön; "Durum" kartında **Erişilebilirlik servisi ✓** ve **Servise bağlı ✓**
   görmelisin.

---

## Bir görev nasıl ayarlanır

1. **Hedef uygulama** → "Yüklü uygulamalardan seç" ile restoran/bilet uygulamanı seç.
2. **Slot filtresi → Anahtar kelimeler:** Bir slotu tanımlayan metinleri **her satıra bir
   tane** yaz. Örnekler:
   - `20:00` ve `Müsait`  (saat + uygunluk)
   - `15 Haziran`
   - `2 Kişi`
   - **Eşleşme türü = "Tüm kelimeler aynı slotta olsun"** seçiliyse, yazdığın kelimelerin
     hepsi **aynı satırda/kartta** geçmelidir. Emin değilsen tek ayırt edici kelime yaz veya
     "Herhangi biri yeterli"yi seç.
3. **Slot bulununca → Davranış:** Üç moddan birini seç.
   - **Dokunulacak buton metni:** Slot satırı yerine belirli bir butona basılsın istiyorsan
     buton yazısını gir (ör. `Rezerve Et`). Boş bırakırsan eşleşen satırın kendisine dokunur.
   - **Devam butonları** (yalnız "Otomatik al"da): Rezervasyonu tamamlamak için sırayla
     basılacak yazılar (ör. `Devam`, sonra `Onayla`). Her satıra bir tane.
4. **Slot yoksa tazeleme:** Liste kendiliğinden güncelleniyorsa "Tazeleme yok"; değilse
   "Aşağı çekerek yenile", "Listeyi kaydır" veya bir butona dokunma ("Yenile" gibi) seç.
5. **Zamanlama:** Tarama aralığı (ms) ve güvenlik için en fazla çalışma süresi (dk).
6. **Kaydet**'e bas.

---

## Kullanım akışı
1. Hedef uygulamayı **sen** aç, **giriş yap ve yüz tanımayı tamamla**, slot listesinin
   olduğu ekrana gel.
2. Slot Finder'a dön, **Başlat**'a bas.
3. Hemen hedef uygulamaya geç (slot listesi ekranında kal). Otomasyon arka planda çalışır;
   üstte kalıcı bir bildirim ve "Durum" satırı ilerlemeyi gösterir.
4. Slot bulununca seçtiğin moda göre davranır ve **yüksek sesli/titreşimli bildirim** atar.
5. İstediğin an bildirimdeki **Durdur** ile veya uygulamadaki **Durdur** ile durdurabilirsin.

---

## Nasıl çalışır (teknik özet)
- `SlotFinderAccessibilityService` her `scanIntervalMs`'de `rootInActiveWindow`'u okur.
- Yalnızca **hedef uygulama öndeyken** ve **duraklatma kelimeleri** (giriş/şifre/doğrula/
  captcha/gülümse…) ekranda yokken işlem yapar.
- `NodeUtils.findBestMatch` filtreye uyan **en dar kapsamlı** düğümü (tek slot satırını)
  seçer; tıklanamıyorsa tıklanabilir atasını bulur, o da yoksa koordinata jest gönderir.
- Tazeleme ve devam adımları yine erişilebilirlik aksiyonları / jestlerle yapılır.

Önemli dosyalar:
```
app/src/main/java/com/slotfinder/app/
  service/SlotFinderAccessibilityService.kt  → tarama/eşleştirme/dokunma motoru
  service/StopReceiver.kt                    → bildirimden durdurma
  engine/NodeUtils.kt                        → ekran ağacı arama + jestler
  engine/SlotFinderController.kt             → arayüz ↔ servis köprüsü, durum
  data/SlotConfig.kt, SettingsRepository.kt  → ayar modeli + kalıcılık
  notify/Notifier.kt                         → bildirimler
  ui/MainActivity.kt, SlotFinderScreen.kt    → Compose arayüz
```

---

## Sınırlar ve ipuçları
- Bu **genel** bir araçtır; her uygulamanın ekranı farklı olduğundan anahtar kelimeleri ve
  buton metinlerini hedef uygulamana göre denemen gerekir. Önce **"Sadece bildir"** moduyla
  doğru eşleşip eşleşmediğini test et, sonra "Otomatik al"a geç.
- Bazı uygulamalar ekran içeriğini erişilebilirliğe kapatabilir (`FLAG_SECURE`); o zaman metin
  okunamaz.
- "Otomatik al" modunda devam butonları farklı ekranlarda gecikmeli açılabilir; aralarda
  ~1 sn beklenir. Akış uymuyorsa adımları/aralıkları ayarla.

## Yasal / kullanım uyarısı
Bu araç **kişisel kullanım** içindir. Otomasyon kullanmak bazı uygulamaların **kullanım
şartlarına** aykırı olabilir (özellikle bilet/etkinlik uygulamalarında bot kullanımı
yasaklanabilir). Kullanmadan önce hedef uygulamanın şartlarını kontrol et; doğabilecek
sonuçların sorumluluğu kullanıcıya aittir. Araç, giriş veya kimlik/biyometrik doğrulamayı
aşmaya yönelik hiçbir işlev içermez.
