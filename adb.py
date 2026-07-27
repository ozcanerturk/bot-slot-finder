"""Realme telefonuna kablosuz ADB ile bağlanma, ekran görüntüsü alma ve
dokunma/kaydırma komutları için ince bir sarmalayıcı.

Telefona hiçbir şey kurulmaz; her şey `adb` üzerinden, kablosuz hata ayıklama
ile yapılır. FLAG_SECURE olmadığı için `screencap` ekranı normal yakalar;
`input` komutları erişilebilirlik servisi DEĞİLDİR, bu yüzden uygulamanın
fark etmesi çok daha zordur.
"""

from __future__ import annotations

import re
import shutil
import subprocess
from dataclasses import dataclass


class AdbError(RuntimeError):
    pass


@dataclass
class AdbClient:
    device: str = ""  # boşsa: tek bağlı cihaz kullanılır

    def __post_init__(self) -> None:
        if shutil.which("adb") is None:
            raise AdbError(
                "adb bulunamadı. Önce kurulumu yap: ./setup.sh "
                "(veya: brew install android-platform-tools)"
            )

    # --- düşük seviye ---

    def _base(self) -> list[str]:
        cmd = ["adb"]
        if self.device:
            cmd += ["-s", self.device]
        return cmd

    def _run(self, args: list[str], capture_binary: bool = False) -> bytes:
        try:
            result = subprocess.run(
                self._base() + args,
                capture_output=True,
                check=True,
                timeout=30,
            )
        except subprocess.CalledProcessError as e:
            raise AdbError(
                f"adb {' '.join(args)} başarısız:\n{e.stderr.decode(errors='replace')}"
            ) from e
        except subprocess.TimeoutExpired as e:
            raise AdbError(f"adb {' '.join(args)} zaman aşımına uğradı") from e
        return result.stdout if capture_binary else result.stdout

    # --- bağlantı ---

    def connect(self, addr: str) -> str:
        """`ip:port` adresine bağlanır (kablosuz hata ayıklama)."""
        out = subprocess.run(
            ["adb", "connect", addr], capture_output=True, text=True
        )
        msg = (out.stdout + out.stderr).strip()
        if "connected" not in msg.lower():
            raise AdbError(f"Bağlanılamadı ({addr}): {msg}")
        return msg

    def list_devices(self) -> list[str]:
        out = subprocess.run(["adb", "devices"], capture_output=True, text=True)
        devices = []
        for line in out.stdout.splitlines()[1:]:
            line = line.strip()
            if line and "\tdevice" in line:
                devices.append(line.split("\t")[0])
        return devices

    def ensure_ready(self) -> str:
        """Bir cihazın bağlı ve hazır olduğundan emin olur, serisini döndürür."""
        devices = self.list_devices()
        if self.device:
            if self.device not in devices:
                raise AdbError(
                    f"'{self.device}' bağlı değil. Bağlı cihazlar: {devices or 'yok'}"
                )
            return self.device
        if not devices:
            raise AdbError(
                "Bağlı cihaz yok. Kablosuz hata ayıklamayı açıp 'adb connect ip:port' yap "
                "(README'ye bak)."
            )
        if len(devices) > 1:
            raise AdbError(
                f"Birden fazla cihaz bağlı: {devices}. config.json içinde 'device' belirt."
            )
        self.device = devices[0]
        return self.device

    # --- ekran ---

    def screencap_png(self) -> bytes:
        """Ekranı PNG bayt dizisi olarak yakalar."""
        data = self._run(["exec-out", "screencap", "-p"], capture_binary=True)
        if not data:
            raise AdbError("screencap boş döndü (cihaz kilitli olabilir).")
        return data

    def screen_size(self) -> tuple[int, int]:
        """(genişlik, yükseklik) piksel. 'Override size' varsa onu önceler."""
        out = subprocess.run(
            self._base() + ["shell", "wm", "size"],
            capture_output=True,
            text=True,
        ).stdout
        override = re.search(r"Override size:\s*(\d+)x(\d+)", out)
        physical = re.search(r"Physical size:\s*(\d+)x(\d+)", out)
        m = override or physical
        if not m:
            raise AdbError(f"Ekran boyutu okunamadı: {out!r}")
        return int(m.group(1)), int(m.group(2))

    # --- girdi enjeksiyonu ---

    def swipe(self, x1: int, y1: int, x2: int, y2: int, duration_ms: int = 300) -> None:
        self._run(
            ["shell", "input", "swipe", str(x1), str(y1), str(x2), str(y2), str(duration_ms)]
        )

    def tap(self, x: int, y: int) -> None:
        self._run(["shell", "input", "tap", str(x), str(y)])

    def keyevent(self, code: str) -> None:
        self._run(["shell", "input", "keyevent", code])

    # --- ağ sıfırlama (reCAPTCHA/hız sınırından kurtulmak için) ---
    # NOT: Bunlar yalnızca USB bağlantıda güvenlidir; kablosuz ADB'de bağlantı kopar.

    def airplane(self, on: bool) -> None:
        """Uçak modunu açar/kapar. Yeni Android'de connectivity servisi, eskide
        settings+broadcast ile."""
        state = "enable" if on else "disable"
        try:
            self._run(["shell", "cmd", "connectivity", "airplane-mode", state])
            return
        except AdbError:
            pass
        # Eski yöntem (yedek)
        self._run(["shell", "settings", "put", "global", "airplane_mode_on", "1" if on else "0"])
        try:
            self._run(["shell", "am", "broadcast", "-a", "android.intent.action.AIRPLANE_MODE",
                       "--ez", "state", "true" if on else "false"])
        except AdbError:
            pass

    def mobile_data(self, on: bool) -> None:
        self._run(["shell", "svc", "data", "enable" if on else "disable"])

    def wifi(self, on: bool) -> None:
        self._run(["shell", "svc", "wifi", "enable" if on else "disable"])
