# Slot Finder — Kablosuz ADB Seans İzleyici

Realme 9i'deki seans/vardiya uygulamasını **Mac'ten kablosuz ADB** ile izler:
1. sayfayı **yeniler** (aşağı çek-yenile),
2. ekranın **görüntüsünü** alır,
3. **OCR** ile listedeki seansları okur ve **süre + saat aralığı** kuralına göre filtreler,
4. uygun seans çıkınca **alarm** çalar (istersen o seansın **Book** butonuna otomatik basar).

> **Neden bu yöntem?** Hedef uygulama cihaz *içindeki* otomasyona (erişilebilirlik) izin
> vermiyor. Ama ekran görüntüsü alınabildiği için telefonu **dışarıdan** kontrol ediyoruz:
> `adb screencap` ekranı okur, `adb input swipe` sayfayı yeniler. Telefona **hiçbir şey
> kurulmaz**, erişilebilirlik kullanılmaz; uygulamanın fark etmesi çok daha zordur.
> **Kameraya / ikinci telefona (Redmi) gerek yok.**

> ℹ️ Giriş ve yüz tanımayı yine **sen** yaparsın. Araç, sen uygulamaya girip "Available
> sessions" listesine geldikten sonra yenileme + arama + alarm işini üstlenir.

---

## Senaryon
> "09:00–14:00 arasında **en az 3 saatlik** bir seans almak istiyorum."

Bu, `config.json` içinde şöyle tanımlı (varsayılan):
```json
"sessions": {
  "min_duration_minutes": 180,
  "window_start": "09:00",
  "window_end": "14:00",
  "auto_book": false,
  "book_button_text": "Book"
}
```
Araç her seansı `11:45 – 13:45 (2h)` biçiminden ayrıştırır; **süresi ≥ 180 dk** ve **başlangıç
≥ 09:00 / bitiş ≤ 14:00** olan ilk seansı bulunca alarm çalar. Ekrandaki uygulanan filtre çipi
("09:00-14:00") yanlışlıkla seans sanılmaz (parantezli süresi olmadığı için elenir).

---

## Gereken
- Bir bilgisayar (**macOS veya Windows**) — kontrol burada çalışır.
- **Realme 9i** ve Mac **aynı Wi‑Fi ağında**.
- Realme'de **Geliştirici Seçenekleri** açık. (İlk eşleştirme için bir USB kablosu işi kolaylaştırır.)

---

## 1) Kurulum (tek sefer)
```bash
cd /Users/ozcanerturk/Desktop/bot-slot-finder
chmod +x setup.sh
./setup.sh
```
`setup.sh`: `adb`, `tesseract` (+`tesseract-lang`, Türkçe `tur` dahil) ve `.venv` içine Python
paketlerini kurar. Her terminalde çalıştırmadan önce: `source .venv/bin/activate`
(Uygulama Türkçe olduğu için `ocr_lang` varsayılanı `tur+eng`, buton `Ayırt`.)

### Windows kullanıyorsan
Aynı araç Windows'ta da çalışır. Kurulum (PowerShell, proje klasöründe):
```powershell
powershell -ExecutionPolicy Bypass -File .\setup.ps1
```
(Elle: Python 3 + `winget install Google.PlatformTools` + `winget install UB-Mannheim.TesseractOCR`,
sonra `python -m venv .venv` ve `.\.venv\Scripts\python.exe -m pip install -r requirements.txt`.)

Çalıştırırken komutu mac'teki `./.venv/bin/python` yerine **`.\.venv\Scripts\python.exe`** ver:
```powershell
.\.venv\Scripts\python.exe slot_watcher.py --image sample.png
.\.venv\Scripts\python.exe slot_watcher.py --refresh-test
.\.venv\Scripts\python.exe slot_watcher.py --test
.\.venv\Scripts\python.exe slot_watcher.py
```
- **tesseract PATH'te değilse**: `config.json` → `"tesseract_cmd": "C:\\Program Files\\Tesseract-OCR\\tesseract.exe"`
  (araç bu standart konumu otomatik de aramayı dener).
- **Türkçe OCR**: UB-Mannheim kurulumunda "Turkish" dil paketini seç; ya da `tur.traineddata`'yı
  `C:\Program Files\Tesseract-OCR\tessdata\` klasörüne kopyala
  (kaynak: github.com/tesseract-ocr/tessdata_fast).
- adb/telefon bağlama, ayarlar ve geri kalan her şey macOS ile **aynıdır** (yine USB öneririz).
- Alarm Windows'ta sistem bip sesi + sesli okuma (PowerShell SAPI) ile çalar.

## 2) Realme'de ADB ayarı (tek sefer)
**Ayarlar → Telefon hakkında → Sürüm**'de "Build number"a 7 kez dokun → Geliştirici Seçenekleri
açılır → **Kablosuz hata ayıklama**'yı (veya USB ile yapacaksan **USB hata ayıklama**) aç.

## 3) Mac'i Realme'ye bağla

**Yol A — USB ile (en kolay):**
```bash
adb devices            # cihaz "device" görünmeli
adb tcpip 5555
# Realme IP'si: Ayarlar → Wi-Fi → bağlı ağ → IP (ör. 192.168.1.20)
adb connect 192.168.1.20:5555
```
**Yol B — Tamamen kablosuz (Android 11+):** Kablosuz hata ayıklama → "Eşleştirme koduyla cihaz
eşleştir" → ekrandaki IP:PORT ve 6 haneli kodla:
```bash
adb pair 192.168.1.20:37123     # eşleştirme ekranındaki IP:PORT
adb connect 192.168.1.20:5555   # ana ekrandaki IP:PORT (port farklıdır!)
```
Doğrula: `adb devices`

---

## 4) Ayarlar — `config.json`

| Alan | Açıklama |
|---|---|
| `device` | Boş bırak (tek cihaz). Birden fazla varsa `ip:port`. |
| `mode` | `sessions` (süre/saat kurallı) veya `keywords` (basit kelime araması). |
| `ocr_lang` | `tur+eng` (uygulama Türkçe; saat/süre rakamları için `eng` de işe yarar — ikisi birlikte). Türkçe için `tur` dil paketi kurulu olmalı. |
| `tess_config` | Tesseract ayarı; hız için `"--oem 3 --psm 6"` (liste için uygun). |
| `region` | OCR'lanacak alan `[x, y, w, h]`. Değerler **≤1 ise ORAN** (ekran boyutuna göre ölçeklenir → her telefona uyar), >1 ise piksel. Varsayılan `[0, 0.40, 1.0, 0.60]` = üstteki %40 (başlık/tarih) atılır. `null` = tüm ekran. |
| **`sessions.min_duration_minutes`** | En az süre (dakika). 3 saat = `180`. |
| **`sessions.window_start` / `window_end`** | İzin verilen saat aralığı (`"09:00"`–`"14:00"`). Kapatmak için `null`. |
| `sessions.auto_book` | `true` ise eşleşen seansın **Book** butonuna otomatik dokunur. Varsayılan `false` (sadece alarm). |
| `sessions.book_button_text` | Satırdaki rezervasyon butonunun yazısı. Türkçe uygulamada **`"Ayırt"`** (varsayılan). |
| `sessions.confirm_button_texts` | "Ayırt"a basınca açılan **onay penceresindeki** buton(lar). Slot tipine göre değişir; listeden **ekranda göreni** tıklar. Türkçe app: **`["Slot ayırt", "Takası ayırt"]`** (normal / takas). |
| `sessions.confirm_wait_sec` | Onay penceresi açılsın diye bekleme (sn; her seferinde biraz rastgele). |
| `sessions.tap_jitter_px` | Dokunmada rastgele kayma (piksel). Varsayılan `16` (bot-vari pixel-perfect dokunmayı kırar). |
| `refresh.method` | `swipe` (aşağı çek-yenile) / `tap` / `key` / `none`. |
| **`refresh.interval_min_sec` / `interval_max_sec`** | Yenilemeler arası beklemenin **tipik** bandı (sn). Varsayılan **4–7**; değerlerin çoğu buraya düşer. İstediğin gibi değiştir (ör. `3`–`5`). |
| `refresh.interval_distribution` | `lognormal` (varsayılan, insan-benzeri; ara sıra daha uzun mola) / `exponential` (bellek-siz, cadence tahmin edilemez) / `uniform` (eski düz davranış; önerilmez). |
| `refresh.long_break_chance` | Her turda uzun "mola" verme ihtimali (0–1). Varsayılan `0.05`. |
| `refresh.long_break_sec` | Uzun molanın rastgele aralığı (sn). Varsayılan `[25, 70]`. |
| `refresh.settle_sec` | Yeniledikten sonra içerik yüklensin diye bekleme. |
| `refresh.swipe` | `null` ise ekran boyutundan otomatik hesaplanır; gerekirse elle gir. |
| `alarm` | `sound`, `repeat`, `notify`, `say`. |
| `stop_on_match` | `true` = bulunca dur+alarm; `false` = alarm çal, izlemeye devam. |
| `save_debug` | `true` = her tarama ekran görüntüsü + OCR metni `debug/`'a kaydedilir. |

---

## 5) Önce TEST et (alarm/booking yok)
Uygulamada giriş yap, yüz tanımayı tamamla, "Available sessions" listesine gel. Sonra:
```bash
source .venv/bin/activate
python3 slot_watcher.py --test
```

**Telefon olmadan test (Mac'te):** Bir ekran görüntüsü dosyası üzerinde OCR/tespiti
deneyebilirsin — adb/telefon gerekmez:
```bash
python3 slot_watcher.py --image sample.png    # veya kendi ekran görüntün: --image /yol/shot.png
```
(`sample.png` depoda örnek olarak vardır.)

Çıktıda **OCR metnini** ve **ayrıştırılan tüm seansları** (✅ = kurala uyan) görürsün; görüntü
`debug/`'a kaydedilir. Buradan:
- Saat/süre yanlış okunuyorsa ekran parlaklığını/yazı boyutunu artır veya `region` ile listeyi kırp,
- Kuralı (`min_duration_minutes`, `window_*`) ihtiyacına göre ayarla,
- `auto_book` kullanacaksan çıktıdaki "Book butonu konumu"nun bulunduğunu doğrula.

## 6) İzlemeyi başlat
```bash
python3 slot_watcher.py
```
Her turda yeniler, okur, kurala uyan seans çıkınca **bildirim + sesli okuma + tekrarlı alarm**.
`auto_book: true` ise önce satırdaki **"Ayırt"**a dokunur; açılan onay penceresinde slot tipine
göre **"Slot ayırt"** (normal) ya da **"Takası ayırt"** (takas) — hangisi görünürse — basıp
rezervasyonu tamamlar, sonra alarm verir. Ctrl+C ile durdurursun.

Seçenekler:
```bash
python3 slot_watcher.py --connect 192.168.1.20:5555   # başlarken bağlan
python3 slot_watcher.py --no-refresh                  # uygulama kendi yeniliyorsa
python3 slot_watcher.py --once                        # tek tur
python3 slot_watcher.py --list-devices
```

---

## Hızlı olmak — yarışı kazanmak
Akış her turda: **yenile → hemen oku → hemen uyar/al.** Her satırda okuma gecikmesi
`(123ms)` olarak yazılır; buna bakıp ayar yapabilirsin.

- **En önemlisi: `auto_book: true`.** Alarmı duyup elle "Book"a basmak çoğu zaman geç kalır
  (insan tepkisi + dokunma = saniyeler). `auto_book` açıkken araç, seansı gördüğü **aynı
  ekrandan** Book butonuna anında dokunur. Önce `--test` ile doğru seansı/Book konumunu doğrula.
- **`region` ver** (sadece seans listesi alanı): OCR'ı belirgin biçimde hızlandırır. Koordinatları
  `debug/` görüntüsünden al, `config.json`'a `[x, y, w, h]` yaz.
- **`refresh.settle_sec`'i düşür** (ör. `0.6`): yenileme sonrası içeriğin yüklenmesi için en az
  bekleme. Çok düşürürsen yarım yüklenmiş ekran okunur; `--test`/loglardan doğru değeri bul.
- **Yenileme aralığı `interval_min_sec`/`interval_max_sec`** (tipik **4–7s**): daha hızlı
  istersen düşür (ör. `3`–`5`), ama çok agresif yenileme bazı uygulamalarda şüphe/hız sınırı
  doğurabilir.

### Gerçek rastgelelik (kalıp/bot izi bırakmamak)
Yenileme aralığı **OS entropisinden** çekilir (`SystemRandom`/`os.urandom`) — Python'un
varsayılan Mersenne Twister'ı gibi deterministik bir algoritma değildir. Üstelik düz (uniform)
dağılım yerine **sağa çarpık log-normal** kullanılır: değerlerin çoğu tipik bantta kümelenir,
ara sıra daha uzun "mola" verir ve **keskin bir üst sınır yoktur**. Böylece sabit bir
ortalama/aralık "bot" kalıbı oluşturmaz. `interval_distribution: exponential` ile cadence'i
büsbütün bellek-siz (tahmin edilemez) yapabilirsin.

**Banlanmaya karşı ek insanlaştırmalar (hepsi otomatik, OS entropisiyle):**
- **Kaydırma jitter'ı:** her yenilemede başlangıç/bitiş noktaları (başlangıç ve bitiş x'i AYRI →
  tam dikey değil), y'ler ve süre biraz rastgele. Aynı pikselleri/aynı süreyi tekrarlamaz.
- **Dokunma jitter'ı:** "Ayırt"/onay butonuna tam merkez yerine ±`sessions.tap_jitter_px` kadar kayık.
- **Ara sıra uzun "mola":** her turda `refresh.long_break_chance` ihtimalle `refresh.long_break_sec`
  kadar ekstra bekler (insanın telefonu bırakması gibi); ritmi "patlama + dinlenme"ye yaklaştırır.
- **Onay beklemesi** ve **reCAPTCHA toparlanma süreleri** de her seferinde rastgele.
- Daha az şüphe için yenileme aralığını yüksek tutabilirsin (`interval_min/max_sec`).

- Alarm **anında ve eşzamansız** çalar (ilk ses + bildirim beklemeden); tespit→uyarı gecikmesi
  minimumdur.
- Telefonu uyutma: Geliştirici Seçenekleri → "Şarjdayken uyku yok" ve ekranı açık tut;
  uyuyan ekranda `screencap` boş/donuk olabilir.

> Not: Çok agresif yenileme (çok düşük aralık) bazı uygulamalarda hız sınırı/şüphe doğurabilir.
> İhtiyacın kadar hızlı tut.

---

## Farklı telefonlarda / ekran boyutlarında kullanma
Araç **çözünürlükten bağımsızdır**: yenileme kaydırması ve `region` **oran** olarak tanımlı
(ekran boyutuna göre otomatik ölçeklenir), butonlar metinle bulunur, dokunma koordinatları her
karede OCR'dan hesaplanır. Yani başka bir telefonda da çalışır.

Her yeni telefonda yapman gerekenler:
1. O telefonda **Geliştirici Seçenekleri → USB hata ayıklama**'yı aç, **"Uyanık kal"**ı aç.
2. USB ile bağla, **"her zaman izin ver"** de; `adb devices` → `device` görünsün.
3. **`--refresh-test`** ile yenileme, **`--test`** ile OCR'ı doğrula.
4. Birden fazla telefon aynı anda bağlıysa `config.json → device`'a hedef telefonun
   serisini yaz (`adb devices`'tan).

Notlar:
- `region`'ı **oran** bırak (`[0, 0.40, 1.0, 0.60]` gibi); piksel verirsen yalnız tek cihaza uyar.
- Aynı uygulama olduğu sürece buton/dil aynı kalır ("Ayırt", "Slot ayırt"/"Takası ayırt").
- Bir telefonda yenileme tetiklenmez/OCR alanı kayarsa `refresh.swipe` ve `region` oranlarını
  o cihaza göre biraz ayarla (`--refresh-test` / `--test` ile).

---

## reCAPTCHA / hız sınırı — otomatik toparlanma
Uygulama çok sık yenilemede alttan kırmızı bir **reCAPTCHA/hata** bandı gösterebilir. Araç
bunu OCR ile algılar ve **ağı sıfırlayarak** (uçak modu aç-kapa) otomatik toparlanır — senin
elle yaptığının aynısı. Sonra kaldığı yerden devam eder.

```json
"recovery": {
  "enabled": true,
  "error_keywords": ["recaptcha","captcha","robot","doğrula","verify","too many","try again"],
  "method": "airplane",
  "on_wait_sec": [2, 5],
  "reconnect_wait_sec": [6, 12],
  "cooldown_sec": [12, 30],
  "max_recoveries": 30,
  "stop_after": 3,
  "stop_window_sec": 300
}
```
> **Güvenlik ağı:** `stop_window_sec` içinde `stop_after` kadar reCAPTCHA olursa (varsayılan:
> 5 dk içinde 3) araç **tamamen durur** ve bildirim gönderir — bu, muhtemelen işaretlendiğin
> anlamına gelir; bir süre ara verip elle denemelisin. (Kapatmak için `stop_after: 0`.)
> Süreler **`[min, max]` aralığı** ise her toparlanmada OS entropisiyle **rastgele** seçilir
> (insan gibi, kalıpsız). Sabit istersen tek sayı yaz (ör. `"on_wait_sec": 3`).

- ⚠️ **USB gerektirir.** Uçak modu/veri kapatma ağı sıfırlar; **kablosuz ADB kullansaydın adb
  bağlantın da koparırdı.** USB'de adb (kablodan gittiği için) etkilenmez.
- `method`: `airplane` (uçak modu) · `data` (sadece mobil veri) · `wifi`. Hücresel veride
  `airplane` veya `data` yeni IP aldırır.
- `error_keywords`: kırmızı bantta görünen yazıya göre düzenle. Gerçek metni görmek için
  `--test` çalıştır ya da `save_debug: true` yapıp `debug/…_recaptcha.txt` dosyasına bak.
- **`region` kullanıyorsan:** bant ekranın altında olduğu için algılanması adına `region`'ı
  `null` bırak veya bandı kapsayacak şekilde seç.
- **Önlem (daha az tetiklemek):** yenileme aralığını artır (`interval_min_sec`/`interval_max_sec`),
  çok agresif yenileme yapma. Log-normal aralık zaten ara sıra uzun molalar verir.

---

## Dosyalar
```
slot_watcher.py   → ana döngü, argümanlar, test modu, auto-book
adb.py            → kablosuz ADB: bağlan, screencap, swipe/tap, ekran boyutu
detector.py       → OCR + seans ayrıştırma (süre/saat) + Book butonu konumu
alarm.py          → macOS bildirim + ses + sesli okuma
config.json       → tüm ayarlar
setup.sh          → kurulum (macOS)
setup.ps1         → kurulum (Windows / PowerShell)
archive-android-accessibility/  → ilk denenen (uygulamanın engellediği) yöntem
```

## Sorun giderme
- **`adb`/`tesseract` yok** → `./setup.sh`, sonra `source .venv/bin/activate`.
- **`adb connect` "failed"** → Aynı Wi‑Fi? Kablosuz hata ayıklama açık mı? IP/PORT doğru mu?
  Telefon uyuyunca düşebilir: Geliştirici Seçenekleri → "Şarjdayken uyku yok" + ekranı açık tut.
- **Süre/saat yanlış okunuyor** → `--test` ile bak; parlaklık/yazı boyutu artır, `region` ile kırp.
  (Türkçe↔İngilizce karakter farkı — "Ayırt"/"Ayirt", "Müsait"/"Musait" — ve yaygın rakam
  karışıklıkları — O→0, l/I→1 — otomatik düzeltilir.)
- **`debug/` çok dosya** → `save_debug: true` iken her tur kaydeder; en yeni ~120 dosya tutulur,
  eskiler otomatik silinir. Normal kullanımda `save_debug: false` yap.
- **Yanlış alarm** → kuralları sıkılaştır (`min_duration_minutes`, `window_*`).
- **auto_book yanlış satıra basıyor** → `--test` ile "Book" konumunu doğrula; gerekirse `region`
  ile sadece liste alanını ver. Önce mutlaka `auto_book:false` ile (alarm) dene.
- **Yenileme çalışmıyor** → Önce `python3 slot_watcher.py --refresh-test` ile tek bir yenileme
  gönderip telefonda listenin tazelenip tazelenmediğine bak. Tazelenmiyorsa `refresh.swipe`
  koordinatlarını elle ayarla, ya da `method: tap` ile yenile butonunun `x,y`'sini ver, ya da
  uygulama kendi yeniliyorsa `method: none` yap.

## Yasal / kullanım uyarısı
Kişisel kullanım içindir. Otomasyon bazı uygulamaların kullanım şartlarına aykırı olabilir;
kullanmadan önce hedef uygulamanın şartlarını kontrol et. Araç, giriş veya kimlik/biyometrik
doğrulamayı aşmaya yönelik hiçbir işlev içermez.
