#!/usr/bin/env python3
"""Slot Finder — kablosuz ADB ile ekran izleyici.

Realme telefonundaki hedef uygulamada (Mac'ten kablosuz ADB üzerinden):
  1) sayfayı yeniler (aşağı çek-yenile / dokunma / tuş),
  2) ekran görüntüsü alır,
  3) OCR ile senin anahtar kelimelerini arar,
  4) uygun slot bulunca ALARM çalar.

Telefona hiçbir şey kurulmaz, erişilebilirlik servisi kullanılmaz.

Örnek:
  python3 slot_watcher.py --connect 192.168.1.20:5555      # ilk bağlanış
  python3 slot_watcher.py --test                            # tek kare oku, OCR'ı göster
  python3 slot_watcher.py                                   # izlemeyi başlat
"""

from __future__ import annotations

import argparse
import json
import math
import sys
import time
from datetime import datetime
from pathlib import Path
from random import SystemRandom

# İşletim sistemi entropisinden (os.urandom) çeker — Mersenne Twister gibi
# deterministik/tahmin edilebilir bir algoritma DEĞİL; gerçekten rastgele.
_RNG = SystemRandom()

from adb import AdbClient, AdbError
from alarm import AlarmConfig, notify, trigger
from detector import Detector, DetectorError, hhmm_to_min, min_to_hhmm, turkish_lower

DEBUG_DIR = Path("debug")


def load_config(path: Path) -> dict:
    if not path.exists():
        sys.exit(f"Yapılandırma yok: {path}. config.json oluştur (örnek depoda var).")
    with path.open(encoding="utf-8") as f:
        return json.load(f)


def build_detector(cfg: dict) -> Detector:
    s = cfg.get("sessions", {})
    return Detector(
        mode=cfg.get("mode", "sessions"),
        ocr_lang=cfg.get("ocr_lang", "eng"),
        tess_config=cfg.get("tess_config", "--oem 3 --psm 6"),
        tesseract_cmd=cfg.get("tesseract_cmd", ""),
        region=cfg.get("region"),
        min_duration_minutes=int(s.get("min_duration_minutes", 180)),
        window_start=hhmm_to_min(s.get("window_start")),
        window_end=hhmm_to_min(s.get("window_end")),
        book_button_text=s.get("book_button_text", "Book"),
        keywords=cfg.get("keywords", []),
        match_mode=cfg.get("match_mode", "all"),
        must_not_contain=cfg.get("must_not_contain", []),
    )


def maybe_book(adb: AdbClient, detector: Detector, result, cfg: dict) -> None:
    """sessions.auto_book açıksa: eşleşen seansın 'Ayırt' butonuna dokunur, sonra açılan
    onay penceresindeki butonlara ('Takası ayırt' gibi) sırayla dokunarak tamamlar."""
    s = cfg.get("sessions", {})
    if not s.get("auto_book"):
        return
    btn = s.get("book_button_text", "Ayırt")
    if result.book_xy is None:
        print(f"  [uyarı] auto_book açık ama '{btn}' butonu konumlanamadı; sadece alarm.")
        return
    jit = int(s.get("tap_jitter_px", 16))
    x, y = result.book_xy
    human_tap(adb, x, y, jit)
    print(f"  [book] '{btn}' butonuna dokunuldu (~{x},{y}, jitter'lı).")

    confirms = s.get("confirm_button_texts", [])
    if not confirms:
        return
    base = float(s.get("confirm_wait_sec", 1.2))
    time.sleep(base * _RNG.uniform(0.8, 1.3))  # onay penceresi açılsın (biraz rastgele)
    try:
        png = adb.screencap_png()
    except AdbError as e:
        print(f"  [uyarı] onay için ekran alınamadı: {e}")
        return
    # Slot tipine göre buton değişir: normal → 'Slot ayırt', takas → 'Takası ayırt'.
    # Listedeki adaylardan ekranda GÖRÜNEN ilkini tıkla.
    for ctext in confirms:
        xy = detector.find_text_xy(png, ctext)
        if xy:
            human_tap(adb, xy[0], xy[1], jit)
            print(f"  [onay] '{ctext}' butonuna dokunuldu (~{xy}, jitter'lı) → rezervasyon tamam.")
            return
    print(f"  [uyarı] onay butonu bulunamadı {confirms} — pencereyi elle tamamla.")


def build_alarm(cfg: dict) -> AlarmConfig:
    a = cfg.get("alarm", {})
    return AlarmConfig(
        sound=a.get("sound", "/System/Library/Sounds/Sosumi.aiff"),
        repeat=int(a.get("repeat", 10)),
        notify=bool(a.get("notify", True)),
        say=a.get("say", "Slot bulundu"),
    )


def resolve_swipe(refresh: dict, size: tuple[int, int]) -> tuple[int, int, int, int, int]:
    """Aşağı çek-yenile için (x1, y1, x2, y2, süre) döndürür. Her çağrıda insan-benzeri
    küçük JITTER eklenir: başlangıç/bitiş noktaları ve süre biraz rastgele olur ki kaydırma
    pixel-perfect/sabit bir kalıp oluşturmasın.

    Pull-to-refresh: kaydırma SABİT başlık (tarih/sekme/filtre) yerine SLOT LİSTESİNİN
    içinden (ekranın ortasından) başlamalı; aksi halde yenileme tetiklenmez.
    """
    w, h = size
    s = refresh.get("swipe", {})
    bx = s.get("x") if s.get("x") is not None else w // 2
    by1 = s.get("y1") if s.get("y1") is not None else int(h * 0.58)
    by2 = s.get("y2") if s.get("y2") is not None else int(h * 0.92)
    dur = int(s.get("duration_ms", 500))
    # jitter: başlangıç ve bitiş x'i AYRI kaydır (tam dikey olmasın), y'leri ve süreyi oynat
    jx, jy = max(4, int(w * 0.03)), max(4, int(h * 0.02))
    x1 = bx + _RNG.randint(-jx, jx)
    x2 = bx + _RNG.randint(-jx, jx)
    y1 = by1 + _RNG.randint(-jy, jy)
    y2 = by2 + _RNG.randint(-jy, jy)
    dur = max(150, int(dur * _RNG.uniform(0.8, 1.4)))
    return x1, y1, x2, y2, dur


def human_tap(adb: AdbClient, x: int, y: int, jitter_px: int = 16) -> None:
    """Dokunmayı butonun tam merkezine değil, küçük rastgele bir kayma ile yapar
    (bot'a özgü pixel-perfect dokunma kalıbını kırar)."""
    j = max(0, int(jitter_px))
    adb.tap(x + _RNG.randint(-j, j), y + _RNG.randint(-j, j))


def interval_range(refresh: dict) -> tuple[float, float]:
    """Yenileme arası beklemenin TİPİK bandı (saniye). Varsayılan 4-7s.
    config.json → refresh.interval_min_sec / interval_max_sec ile değiştirilir."""
    lo = float(refresh.get("interval_min_sec", 4))
    hi = float(refresh.get("interval_max_sec", 7))
    if lo > hi:
        lo, hi = hi, lo
    return lo, hi


def human_delay(refresh: dict) -> float:
    """Bir sonraki yenilemeye kadar GERÇEKTEN rastgele, insan-benzeri bekleme (sn).

    Kaynak: OS entropisi (_RNG). Dağılım, düz/uniform yerine sağa çarpık seçilir ki
    sabit bir ortalama/keskin sınır 'bot' kalıbı oluşturmasın.
      - "lognormal" (varsayılan): değerler tipik bantta kümelenir, ara sıra daha uzun
        molalar olur; keskin üst sınır yoktur.
      - "exponential": bellek-siz (Poisson); cadence tahmin edilemez.
      - "uniform": eski düz davranış (önerilmez).
    """
    lo, hi = interval_range(refresh)
    lo = max(0.3, lo)
    hi = max(lo + 0.1, hi)
    dist = str(refresh.get("interval_distribution", "lognormal")).lower()

    if dist == "uniform":
        return _RNG.uniform(lo, hi)

    if dist == "exponential":
        mean = (lo + hi) / 2.0
        return lo + _RNG.expovariate(1.0 / max(0.1, mean - lo))

    # lognormal: medyan = bandın geometrik ortası; sigma bandı ~±1.5σ kapsar.
    median = math.sqrt(lo * hi)
    mu = math.log(median)
    sigma = max(0.05, (math.log(hi) - math.log(lo)) / 3.0)
    val = _RNG.lognormvariate(mu, sigma)
    # ~%7 ihtimalle daha uzun "dikkat dağıldı" molası (sağ kuyruk; kalıbı kırar).
    if _RNG.random() < 0.07:
        val += _RNG.uniform(hi, hi * 2.0)
    return max(lo * 0.6, val)


def do_refresh(adb: AdbClient, refresh: dict, size: tuple[int, int]) -> None:
    method = refresh.get("method", "swipe")
    if method == "none":
        return
    if method == "swipe":
        x1, y1, x2, y2, dur = resolve_swipe(refresh, size)
        adb.swipe(x1, y1, x2, y2, dur)
    elif method == "tap":
        t = refresh.get("tap", {})
        if t.get("x") is None or t.get("y") is None:
            raise AdbError("refresh.method=tap için config'te tap.x ve tap.y gerekli.")
        adb.tap(int(t["x"]), int(t["y"]))
    elif method == "key":
        adb.keyevent(refresh.get("key", "KEYCODE_F5"))
    else:
        raise AdbError(f"Bilinmeyen refresh.method: {method}")


def has_error(text: str, keywords: list[str]) -> bool:
    """OCR metninde reCAPTCHA/hata bannerı kelimesi var mı?"""
    t = turkish_lower(text)
    return any(turkish_lower(k) in t for k in keywords if k)


def _rand_wait(val, lo_default: float, hi_default: float) -> float:
    """Bir bekleme süresini döndürür. Değer [min, max] listesiyse OS entropisiyle
    aralıkta RASTGELE seçer; tek sayıysa sabit kabul eder; yoksa varsayılan aralıktan
    rastgele seçer."""
    if isinstance(val, (list, tuple)) and len(val) == 2:
        a, b = float(val[0]), float(val[1])
        return _RNG.uniform(min(a, b), max(a, b))
    if isinstance(val, (int, float)) and not isinstance(val, bool):
        return float(val)
    return _RNG.uniform(lo_default, hi_default)


def do_recovery(adb: AdbClient, recovery: dict) -> None:
    """reCAPTCHA/hız sınırından kurtulmak için ağı sıfırlar: uçak modu (ya da
    mobil veri / wifi) aç-kapa. Süreler rastgele (insan gibi). Yalnızca USB'de güvenli."""
    method = recovery.get("method", "airplane")
    on_wait = _rand_wait(recovery.get("on_wait_sec"), 2, 5)
    reconnect = _rand_wait(recovery.get("reconnect_wait_sec"), 6, 12)
    cooldown = _rand_wait(recovery.get("cooldown_sec"), 12, 30)
    try:
        if method == "data":
            adb.mobile_data(False); time.sleep(on_wait); adb.mobile_data(True)
        elif method == "wifi":
            adb.wifi(False); time.sleep(on_wait); adb.wifi(True)
        else:  # airplane
            adb.airplane(True); time.sleep(on_wait); adb.airplane(False)
    except AdbError as e:
        print(f"  [uyarı] ağ sıfırlama başarısız: {e} "
              "(USB bağlı mı? Bazı komutlar cihazda kısıtlı olabilir.)")
        return
    print(f"  ağ sıfırlandı ({method}); uçak modu {on_wait:.1f}s açık kaldı; "
          f"yeniden bağlanma {reconnect:.1f}s + cooldown {cooldown:.1f}s (rastgele)")
    time.sleep(reconnect + cooldown)


def save_debug(png: bytes, text: str, tag: str, keep_files: int = 120) -> None:
    DEBUG_DIR.mkdir(exist_ok=True)
    ts = datetime.now().strftime("%Y%m%d_%H%M%S_%f")
    (DEBUG_DIR / f"{ts}_{tag}.png").write_bytes(png)
    (DEBUG_DIR / f"{ts}_{tag}.txt").write_text(text, encoding="utf-8")
    print(f"  [debug] kaydedildi: debug/{ts}_{tag}.png (+ .txt)")
    # Disk dolmasın: yalnızca en yeni keep_files dosya kalsın (uzun çalışmalarda önemli).
    try:
        files = sorted(DEBUG_DIR.glob("*_*.*"), key=lambda p: p.stat().st_mtime)
        for f in files[:-keep_files]:
            f.unlink()
    except OSError:
        pass


def _print_detection(result) -> None:
    print("\n----- OCR METNİ -----")
    print(result.text.strip() or "(boş — bölge yanlış olabilir veya ekran metinsiz)")
    print("---------------------")
    if result.sessions:
        print("Bulunan seanslar:")
        for s in result.sessions:
            mark = "✅" if s in result.matches else "  "
            print(f"  {mark} {min_to_hhmm(s.start_min)}-{min_to_hhmm(s.end_min)}  süre={s.dur_min}d")
    print(f"\nEşleşme: {'EVET ✅' if result.matched else 'hayır'}  ({result.reason})")
    if result.matched:
        print(f"Book butonu konumu: {result.book_xy or 'bulunamadı'}")


def run_test(adb: AdbClient, detector: Detector) -> None:
    adb.ensure_ready()
    print(f"Cihaz: {adb.device}")
    png = adb.screencap_png()
    result = detector.check(png)
    _print_detection(result)
    save_debug(png, result.text, "test")
    print("\nİpucu: Yanlış okuyorsa config.json içinde 'region' ile alanı kırp, "
          "saat/süre yanlış okunuyorsa ekran parlaklığını/yazı boyutunu artır.")


def run_image_test(path: Path, detector: Detector) -> None:
    """Telefon GEREKMEZ: kaydedilmiş bir ekran görüntüsü dosyası üzerinde OCR + tespit.
    Mac'te, ekran görüntüsünü klasöre koyup denetlemek için."""
    if not path.exists():
        sys.exit(f"Görsel bulunamadı: {path}")
    print(f"Görsel: {path}")
    result = detector.check(path.read_bytes())
    _print_detection(result)


def watch(adb: AdbClient, detector: Detector, alarm_cfg: AlarmConfig, cfg: dict,
          no_refresh: bool) -> None:
    adb.ensure_ready()
    size = adb.screen_size()
    refresh = cfg.get("refresh", {})
    settle = float(refresh.get("settle_sec", 1.0))
    lo, hi = interval_range(refresh)
    dist = str(refresh.get("interval_distribution", "lognormal")).lower()
    stop_on_match = bool(cfg.get("stop_on_match", True))
    save = bool(cfg.get("save_debug", False))
    auto_book = bool(cfg.get("sessions", {}).get("auto_book"))
    lb_chance = float(refresh.get("long_break_chance", 0.04))
    _lbs = refresh.get("long_break_sec", [20, 60])
    lb_lo, lb_hi = (float(min(_lbs)), float(max(_lbs))) \
        if isinstance(_lbs, (list, tuple)) and len(_lbs) == 2 else (20.0, 60.0)
    recovery = cfg.get("recovery", {})
    rec_on = bool(recovery.get("enabled", True))
    err_kw = recovery.get("error_keywords", [])
    max_rec = int(recovery.get("max_recoveries", 30))
    stop_after = int(recovery.get("stop_after", 3))      # bu kadar reCAPTCHA...
    stop_window = float(recovery.get("stop_window_sec", 300))  # ...bu süre içinde olursa dur

    print(f"Cihaz: {adb.device} | Ekran: {size[0]}x{size[1]}")
    if detector.mode == "sessions":
        win = (f"{min_to_hhmm(detector.window_start)}-{min_to_hhmm(detector.window_end)}"
               if detector.window_start is not None else "tüm gün")
        print(f"Kural: süre ≥ {detector.min_duration_minutes}d | saat aralığı {win}")
        if (detector.window_start is not None and detector.window_end is not None
                and detector.window_start >= detector.window_end):
            print("  ⚠️ window_start ≥ window_end — bu ayarla hiçbir seans eşleşmez!")
        if detector.min_duration_minutes <= 0:
            print("  ⚠️ min_duration_minutes ≤ 0 — her seans eşleşir (kural yok gibi).")
    else:
        print(f"Aranıyor: {detector.keywords} ({detector.match_mode})")
    print(f"Yenileme: {'kapalı' if no_refresh else refresh.get('method', 'swipe')} | "
          f"tipik aralık ~{lo:.0f}-{hi:.0f}s, dağılım: {dist} (OS entropisi) | "
          f"bulunca: {'dur+alarm' if stop_on_match else 'alarm+devam'}"
          + (" | auto_book: AÇIK" if auto_book else ""))
    if rec_on:
        print(f"reCAPTCHA kurtarma: AÇIK ({recovery.get('method', 'airplane')} aç-kapa) "
              f"— USB gerektirir")
    print("Başlatıldı. Durdurmak için Ctrl+C.\n")

    recoveries = 0
    recaptcha_times: list[float] = []
    try:
        while True:
            cycle_start = time.monotonic()
            if not no_refresh:
                try:
                    do_refresh(adb, refresh, size)
                    time.sleep(settle)
                except AdbError as e:
                    print(f"  [uyarı] yenileme başarısız: {e}")

            read_t0 = time.monotonic()
            png = adb.screencap_png()
            result = detector.check(png)
            read_ms = (time.monotonic() - read_t0) * 1000

            # Sonraki yenilemeye kadar gerçek-rastgele, insan-benzeri bekleme.
            period = human_delay(refresh)
            brk = ""
            if _RNG.random() < lb_chance:  # ara sıra uzun "mola" (insan gibi)
                extra = _RNG.uniform(lb_lo, lb_hi)
                period += extra
                brk = f" + uzun mola {extra:.0f}s"
            stamp = datetime.now().strftime("%H:%M:%S")

            # reCAPTCHA / hız sınırı bannerı? → ağı sıfırlayıp devam et.
            if rec_on and err_kw and has_error(result.text, err_kw):
                now = time.monotonic()
                recaptcha_times.append(now)
                recaptcha_times = [t for t in recaptcha_times if now - t <= stop_window]
                recoveries += 1
                print(f"{stamp}  ⚠️ reCAPTCHA/hata algılandı "
                      f"[son {int(stop_window)}s'de {len(recaptcha_times)}/{stop_after} | "
                      f"toplam {recoveries}]")
                if save:
                    save_debug(png, result.text, "recaptcha")
                # Güvenlik ağı: kısa sürede çok fazla reCAPTCHA → muhtemelen işaretlendin, DUR.
                if stop_after > 0 and len(recaptcha_times) >= stop_after:
                    msg = (f"Son {int(stop_window)}s içinde {len(recaptcha_times)} reCAPTCHA — "
                           "durduruldu. Bir süre bekleyip elle dene.")
                    print(f"⛔ {msg}")
                    notify("reCAPTCHA nedeniyle durduruldu — bir süre ara ver.")
                    return
                if recoveries > max_rec:
                    print("Çok fazla toplam toparlanma — durduruldu.")
                    notify("Çok fazla toparlanma — durduruldu.")
                    return
                do_recovery(adb, recovery)
                continue

            if result.matched:
                # Önce kap (yarışı bu kazanır), sonra uyar.
                maybe_book(adb, detector, result, cfg)
                print(f"{stamp}  ✅ BULUNDU ({read_ms:.0f}ms) — {result.reason}")
                if save:
                    save_debug(png, result.text, "match")
                trigger(alarm_cfg)
                if stop_on_match:
                    print("Durduruldu (stop_on_match=true).")
                    return
            else:
                print(f"{stamp}  · yok ({read_ms:.0f}ms) ({result.reason})  "
                      f"→ sonraki yenileme ~{period:.1f}s{brk}")
                if save:
                    save_debug(png, result.text, "miss")

            wait = max(0.0, period - (time.monotonic() - cycle_start))
            time.sleep(wait)
    except KeyboardInterrupt:
        print("\nDurduruldu.")


def main() -> None:
    p = argparse.ArgumentParser(description="Kablosuz ADB ile slot izleyici")
    p.add_argument("--config", default="config.json", help="Yapılandırma dosyası")
    p.add_argument("--device", help="ADB cihaz serisi/adresi (config'i ezer)")
    p.add_argument("--connect", metavar="IP:PORT", help="Önce bu adrese adb connect yap")
    p.add_argument("--test", action="store_true",
                   help="Tek kare al, OCR'ı göster, alarm çalma")
    p.add_argument("--image", metavar="PATH",
                   help="Telefon gerekmez: bir ekran görüntüsü dosyasında OCR/tespit dene")
    p.add_argument("--once", action="store_true", help="Tek tur çalış ve çık")
    p.add_argument("--refresh-test", action="store_true",
                   help="Sadece bir yenileme komutu gönder (liste yenileniyor mu test et)")
    p.add_argument("--no-refresh", action="store_true", help="Yenileme komutu gönderme")
    p.add_argument("--list-devices", action="store_true", help="Bağlı cihazları listele")
    args = p.parse_args()

    cfg = load_config(Path(args.config))
    detector = build_detector(cfg)
    alarm_cfg = build_alarm(cfg)

    # --image telefon/adb gerektirmez; en başta hallet.
    if args.image:
        try:
            run_image_test(Path(args.image), detector)
        except DetectorError as e:
            sys.exit(f"Hata: {e}")
        return

    try:
        adb = AdbClient(device=args.device or "")
    except AdbError as e:
        sys.exit(str(e))

    if args.connect:
        try:
            print(adb.connect(args.connect))
        except AdbError as e:
            sys.exit(str(e))

    if args.list_devices:
        print("Bağlı cihazlar:", adb.list_devices() or "yok")
        return

    if not args.device and cfg.get("device"):
        adb.device = cfg["device"]

    try:
        if args.refresh_test:
            adb.ensure_ready()
            size = adb.screen_size()
            refresh = cfg.get("refresh", {})
            print(f"Cihaz: {adb.device} | Ekran: {size[0]}x{size[1]} | yöntem: "
                  f"{refresh.get('method', 'swipe')}")
            if refresh.get("method", "swipe") == "swipe":
                x1, y1, x2, y2, dur = resolve_swipe(refresh, size)
                print(f"Aşağı çek (jitter'lı): ({x1},{y1}) → ({x2},{y2}), {dur}ms")
            do_refresh(adb, refresh, size)
            print("✅ Yenileme komutu gönderildi. Telefonda liste yenilendi mi BAK.\n"
                  "Yenilenmediyse: refresh.swipe koordinatlarını ayarla ya da "
                  "method'u 'tap' yapıp yenile butonunun x,y'sini gir.")
        elif args.test:
            run_test(adb, detector)
        elif args.once:
            cfg["stop_on_match"] = True
            # tek tur: bir yenile + bir kontrol
            watch_once(adb, detector, alarm_cfg, cfg, args.no_refresh)
        else:
            watch(adb, detector, alarm_cfg, cfg, args.no_refresh)
    except (AdbError, DetectorError) as e:
        sys.exit(f"Hata: {e}")


def watch_once(adb, detector, alarm_cfg, cfg, no_refresh) -> None:
    adb.ensure_ready()
    size = adb.screen_size()
    refresh = cfg.get("refresh", {})
    if not no_refresh:
        do_refresh(adb, refresh, size)
        time.sleep(float(refresh.get("settle_sec", 1.5)))
    png = adb.screencap_png()
    result = detector.check(png)
    stamp = datetime.now().strftime("%H:%M:%S")
    if result.matched:
        print(f"{stamp}  ✅ BULUNDU — {result.reason}")
        maybe_book(adb, detector, result, cfg)
        trigger(alarm_cfg)
    else:
        print(f"{stamp}  · yok ({result.reason})")


if __name__ == "__main__":
    main()
