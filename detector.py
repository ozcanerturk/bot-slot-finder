"""Ekran görüntüsünde OCR ile seansları okuma ve filtreleme.

İki mod:
  - "sessions": her seansın başlangıç–bitiş saatini ve süresini ("(2h)", "(1h 45m)")
    ayrıştırır; "en az X saat" ve "şu saat aralığında" gibi kurallarla eşleştirir.
    Eşleşen seansın "Book" butonunun koordinatını da bulur (otomatik rezervasyon için).
  - "keywords": basit anahtar kelime araması (eski davranış).
"""

from __future__ import annotations

import io
import os
import re
import shutil
import sys
from dataclasses import dataclass, field

from PIL import Image

try:
    import pytesseract
except ImportError:  # pragma: no cover
    pytesseract = None


class DetectorError(RuntimeError):
    pass


def _ensure_tesseract(cmd: str = "") -> None:
    if pytesseract is None:
        raise DetectorError("pytesseract kurulu değil. Kurulumu çalıştır (setup.sh/setup.ps1).")
    if cmd:
        pytesseract.pytesseract.tesseract_cmd = cmd
    exe = pytesseract.pytesseract.tesseract_cmd  # varsayılan "tesseract"
    if shutil.which(exe) or os.path.isfile(exe):
        return
    # Windows: yaygın kurulum konumunu otomatik bul (PATH'e eklenmemiş olabilir).
    if sys.platform.startswith("win"):
        for p in (r"C:\Program Files\Tesseract-OCR\tesseract.exe",
                  r"C:\Program Files (x86)\Tesseract-OCR\tesseract.exe"):
            if os.path.isfile(p):
                pytesseract.pytesseract.tesseract_cmd = p
                return
    raise DetectorError(
        "tesseract bulunamadı. macOS: brew install tesseract | "
        "Windows: UB-Mannheim Tesseract kur, sonra config.json'da 'tesseract_cmd' ile "
        r"yolu ver (ör. C:\Program Files\Tesseract-OCR\tesseract.exe)."
    )


# Türkçe karakterleri ASCII'ye katlar. OCR çoğu zaman ı/i, ş/s, ğ/g, ç/c, ö/o, ü/u'yu
# karıştırır (ör. "Ayırt" → "Ayirt"); eşleştirmeyi bu karışıklığa dayanıklı yapar.
_TR_FOLD = str.maketrans({
    "İ": "i", "I": "i", "ı": "i",
    "Ş": "s", "ş": "s",
    "Ğ": "g", "ğ": "g",
    "Ç": "c", "ç": "c",
    "Ö": "o", "ö": "o",
    "Ü": "u", "ü": "u",
})


def turkish_lower(s: str) -> str:
    """Eşleştirme için normalleştirir: Türkçe karakterleri ASCII'ye katlar + küçük harf."""
    return s.translate(_TR_FOLD).lower()


def hhmm_to_min(s: str | None) -> int | None:
    """'09:00' -> 540. Geçersizse None."""
    if not s:
        return None
    m = re.match(r"^\s*(\d{1,2})[:.](\d{2})\s*$", s)
    if not m:
        return None
    h, mi = int(m.group(1)), int(m.group(2))
    return h * 60 + mi


def min_to_hhmm(v: int) -> str:
    return f"{v // 60:02d}:{v % 60:02d}"


# --- ayrıştırma yardımcıları ---

# OCR rakamları bazen harf okur: O/o→0, l/I/|→1. Saat/süre çözümlemesini buna dayanıklı yapar.
_OCR_DIGITS = str.maketrans({"O": "0", "o": "0", "l": "1", "I": "1", "|": "1"})
_DC = r"[0-9OolI|]"  # rakam veya rakamla karışan harf
_TIME = re.compile(rf"({_DC}{{1,2}})[:.]({_DC}{{2}})")
# (2h) / (1h 45m) / (1h45m) / (45m)  — sayılar yine rakam-veya-harf olabilir
_DUR = re.compile(rf"\(\s*(?:({_DC}{{1,2}})\s*h)?\s*(?:({_DC}{{1,2}})\s*m)?\s*\)")


def _digit(s: str | None) -> int:
    """OCR rakam karışıklıklarını düzeltip int'e çevirir ('1O' → 10)."""
    return int(s.translate(_OCR_DIGITS)) if s else 0


def _parse_duration(line: str) -> int | None:
    for m in _DUR.finditer(line):
        h, mi = m.group(1), m.group(2)
        if h is None and mi is None:
            continue
        return _digit(h) * 60 + _digit(mi)
    return None


@dataclass
class Session:
    start_min: int
    end_min: int
    dur_min: int
    text: str
    cy: int  # satırın dikey merkezi (cihaz pikseli)


@dataclass
class DetectResult:
    matched: bool
    reason: str
    text: str
    book_xy: tuple[int, int] | None = None
    sessions: list[Session] = field(default_factory=list)
    matches: list[Session] = field(default_factory=list)


@dataclass
class Detector:
    mode: str = "sessions"  # "sessions" | "keywords"
    ocr_lang: str = "eng"
    # Hız için: psm 6 = "tek tip metin bloğu" (liste için hızlı). Bölge (region) kırpmak
    # OCR'ı çok daha hızlandırır.
    tess_config: str = "--oem 3 --psm 6"
    # Windows'ta tesseract.exe PATH'te değilse buraya tam yol verilebilir.
    tesseract_cmd: str = ""
    region: list[int] | None = None
    # sessions modu
    min_duration_minutes: int = 180
    window_start: int | None = None  # dakika
    window_end: int | None = None
    book_button_text: str = "Book"
    # keywords modu
    keywords: list[str] = field(default_factory=list)
    match_mode: str = "all"
    must_not_contain: list[str] = field(default_factory=list)

    # --- OCR ---

    def _resolve_region(self, iw: int, ih: int) -> tuple[int, int, int, int] | None:
        """region'ı piksele çevirir. Tüm değerler ≤ 1 ise ORAN (yüzde) kabul edilir ve
        ekran boyutuna göre ölçeklenir → her çözünürlüğe uyar. Aksi halde piksel sayılır."""
        if not self.region:
            return None
        x, y, w, h = self.region
        if max(self.region) <= 1.0:
            return int(x * iw), int(y * ih), int(w * iw), int(h * ih)
        return int(x), int(y), int(w), int(h)

    def _image(self, png_bytes: bytes) -> tuple[Image.Image, int, int]:
        """Görüntüyü açar, region varsa kırpar. (görüntü, ofset_x, ofset_y) döndürür."""
        img = Image.open(io.BytesIO(png_bytes))
        reg = self._resolve_region(img.width, img.height)
        if reg:
            x, y, w, h = reg
            img = img.crop((x, y, x + w, y + h))
            return img, x, y
        return img, 0, 0

    def _ocr_data(self, img: Image.Image) -> dict:
        _ensure_tesseract(self.tesseract_cmd)
        try:
            return pytesseract.image_to_data(
                img, lang=self.ocr_lang, config=self.tess_config,
                output_type="dict",
            )
        except pytesseract.TesseractError:
            return pytesseract.image_to_data(
                img, lang="eng", config=self.tess_config,
                output_type="dict",
            )

    @staticmethod
    def _lines(data: dict) -> list[dict]:
        """OCR kelimelerini satırlara grupla; her satır için metin + kutu."""
        groups: dict[tuple, dict] = {}
        n = len(data["text"])
        for i in range(n):
            word = data["text"][i].strip()
            if not word:
                continue
            key = (data["block_num"][i], data["par_num"][i], data["line_num"][i])
            left, top = data["left"][i], data["top"][i]
            right, bottom = left + data["width"][i], top + data["height"][i]
            g = groups.setdefault(
                key, {"words": [], "left": left, "top": top, "right": right, "bottom": bottom}
            )
            g["words"].append(word)
            g["left"] = min(g["left"], left)
            g["top"] = min(g["top"], top)
            g["right"] = max(g["right"], right)
            g["bottom"] = max(g["bottom"], bottom)
        lines = []
        for g in groups.values():
            lines.append(
                {
                    "text": " ".join(g["words"]),
                    "cx": (g["left"] + g["right"]) // 2,
                    "cy": (g["top"] + g["bottom"]) // 2,
                    "left": g["left"],
                    "right": g["right"],
                    "top": g["top"],
                    "bottom": g["bottom"],
                }
            )
        return lines

    def find_text_xy(self, png_bytes: bytes, text: str) -> tuple[int, int] | None:
        """TÜM ekranı OCR'lar (region'a bakmaz) ve metni içeren satırın merkezini döndürür.
        Onay penceresindeki butona ('Takası ayırt' gibi) dokunmak için."""
        img = Image.open(io.BytesIO(png_bytes))  # region YOK: pencere ekranın ortasında olabilir
        data = self._ocr_data(img)
        target = turkish_lower(text.strip())
        if not target:
            return None
        for ln in self._lines(data):
            if target in turkish_lower(ln["text"]):
                return (ln["cx"], ln["cy"])
        return None

    def _book_boxes(self, data: dict) -> list[tuple[int, int]]:
        target = turkish_lower(self.book_button_text.strip())
        out = []
        for i in range(len(data["text"])):
            w = turkish_lower(data["text"][i].strip())
            if not w:
                continue
            # Tam eşleşme, ya da noktalama eklenmişse içerme (kısa kelimelerde değil).
            if w == target or (len(target) >= 4 and target in w):
                cx = data["left"][i] + data["width"][i] // 2
                cy = data["top"][i] + data["height"][i] // 2
                out.append((cx, cy))
        return out

    # --- seans modu ---

    def _parse_sessions(self, lines: list[dict]) -> list[Session]:
        sessions = []
        for ln in lines:
            text = ln["text"]
            times = _TIME.findall(text)
            if len(times) < 2:
                continue
            dur = _parse_duration(text)
            if dur is None:
                # Parantezli süre yoksa bunu seans sayma. Bu, ekrandaki uygulanan
                # filtre çipinin (ör. "09:00-14:00") yanlışlıkla 5 saatlik seans gibi
                # algılanmasını önler.
                continue
            start = _digit(times[0][0]) * 60 + _digit(times[0][1])
            end = _digit(times[1][0]) * 60 + _digit(times[1][1])
            if not (0 <= start < 24 * 60) or not (0 <= end <= 24 * 60):
                continue
            sessions.append(Session(start, end, dur, text, ln["cy"]))
        return sessions

    def _session_ok(self, s: Session) -> bool:
        if s.dur_min < self.min_duration_minutes:
            return False
        if self.window_start is not None and s.start_min < self.window_start:
            return False
        if self.window_end is not None and s.end_min > self.window_end:
            return False
        return True

    def _check_sessions(self, png_bytes: bytes) -> DetectResult:
        img, ox, oy = self._image(png_bytes)
        data = self._ocr_data(img)
        lines = self._lines(data)
        sessions = self._parse_sessions(lines)
        matches = [s for s in sessions if self._session_ok(s)]
        flat = "\n".join(ln["text"] for ln in lines)

        if not matches:
            seen = ", ".join(
                f"{min_to_hhmm(s.start_min)}-{min_to_hhmm(s.end_min)}({s.dur_min}d)"
                for s in sessions
            )
            reason = (
                f"kural: ≥{self.min_duration_minutes}d"
                + (f", {min_to_hhmm(self.window_start)}-{min_to_hhmm(self.window_end)}"
                   if self.window_start is not None else "")
                + f" | görülen: {seen or 'seans yok'}"
            )
            return DetectResult(False, reason, flat, None, sessions, [])

        # Eşleşen ilk seans için Book/Ayırt butonunu bul (dikeyde en yakın).
        # NOT: region kırpılmışsa koordinatlar kırpılmış görüntüye göredir; dokunma
        # için kırpma ofsetini (ox, oy) ekleyip TAM EKRAN koordinatına çeviriyoruz.
        best = matches[0]
        book_xy = None
        boxes = self._book_boxes(data)
        if boxes:
            tol = max(60, int(img.size[1] * 0.07))
            near = [b for b in boxes if abs(b[1] - best.cy) <= tol]
            if near:
                bx, by = min(near, key=lambda b: abs(b[1] - best.cy))
                book_xy = (bx + ox, by + oy)

        desc = ", ".join(
            f"{min_to_hhmm(s.start_min)}-{min_to_hhmm(s.end_min)} ({s.dur_min}d)" for s in matches
        )
        return DetectResult(True, f"uygun seans: {desc}", flat, book_xy, sessions, matches)

    # --- anahtar kelime modu ---

    def _check_keywords(self, png_bytes: bytes) -> DetectResult:
        img, _ox, _oy = self._image(png_bytes)
        _ensure_tesseract(self.tesseract_cmd)
        try:
            text = pytesseract.image_to_string(img, lang=self.ocr_lang, config=self.tess_config)
        except pytesseract.TesseractError:
            text = pytesseract.image_to_string(img, lang="eng", config=self.tess_config)
        t = turkish_lower(text)
        for bad in self.must_not_contain:
            if bad and turkish_lower(bad) in t:
                return DetectResult(False, f"engelleyici kelime: '{bad}'", text)
        if not self.keywords:
            return DetectResult(False, "anahtar kelime tanımlı değil", text)
        hits = [k for k in self.keywords if turkish_lower(k) in t]
        ok = len(hits) > 0 if self.match_mode == "any" else len(hits) == len(self.keywords)
        if ok:
            return DetectResult(True, f"eşleşen: {hits}", text)
        return DetectResult(False, f"eksik: {[k for k in self.keywords if k not in hits]}", text)

    # --- genel ---

    def check(self, png_bytes: bytes) -> DetectResult:
        if self.mode == "keywords":
            return self._check_keywords(png_bytes)
        return self._check_sessions(png_bytes)
