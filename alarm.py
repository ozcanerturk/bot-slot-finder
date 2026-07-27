"""Slot bulununca ANINDA sesli/görsel alarm. Çapraz platform: macOS, Windows, Linux."""

from __future__ import annotations

import subprocess
import sys
import time
from dataclasses import dataclass

IS_MAC = sys.platform == "darwin"
IS_WIN = sys.platform.startswith("win")
IS_LINUX = sys.platform.startswith("linux")


@dataclass
class AlarmConfig:
    sound: str = ""        # boşsa platform varsayılanı/bip kullanılır
    repeat: int = 12
    notify: bool = True
    say: str = "Slot bulundu"


def _console_bell() -> None:
    print("\a", end="", flush=True)


def _play_once(sound: str) -> None:
    """Tek bir alarm sesi çalar (senkron)."""
    try:
        if IS_MAC:
            s = sound or "/System/Library/Sounds/Sosumi.aiff"
            if subprocess.run(["afplay", s], capture_output=True).returncode != 0:
                _console_bell()
            return
        if IS_WIN:
            import winsound
            if sound and sound.lower().endswith(".wav"):
                winsound.PlaySound(sound, winsound.SND_FILENAME)
            else:
                winsound.Beep(988, 250)
                winsound.Beep(1319, 300)
            return
        # Linux / diğer: bir oynatıcı dene, yoksa terminal zili
        if sound:
            for player in ("paplay", "aplay", "ffplay"):
                try:
                    subprocess.run([player, sound], capture_output=True, timeout=3)
                    return
                except FileNotFoundError:
                    continue
        _console_bell()
    except Exception:
        _console_bell()


def _notify(title: str, message: str) -> None:
    try:
        if IS_MAC:
            subprocess.Popen(
                ["osascript", "-e",
                 f'display notification "{message}" with title "{title}" sound name "Glass"'],
                stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        elif IS_LINUX:
            subprocess.Popen(["notify-send", title, message],
                             stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        # Windows'ta yerleşik basit toast yok; ses + sesli okuma + konsol yeterli.
    except Exception:
        pass


def _speak(text: str) -> None:
    try:
        if IS_MAC:
            subprocess.Popen(["say", text],
                             stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        elif IS_WIN:
            safe = text.replace("'", "''")
            ps = ("Add-Type -AssemblyName System.Speech; "
                  f"(New-Object System.Speech.Synthesis.SpeechSynthesizer).Speak('{safe}')")
            subprocess.Popen(["powershell", "-NoProfile", "-Command", ps],
                             stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        elif IS_LINUX:
            subprocess.Popen(["spd-say", text],
                             stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    except Exception:
        pass


def notify(message: str, title: str = "Slot Finder") -> None:
    """Tek seferlik bildirim + kısa ses (tekrarlı alarm DEĞİL). Bilgilendirme için."""
    print(f"\n🔔 {message}", flush=True)
    _console_bell()
    _notify(title, message)
    _play_once("")


def trigger(cfg: AlarmConfig, message: str = "Uygun slot bulundu!") -> None:
    # 1) ANINDA uyarı: konsol zili + bildirim + sesli okuma (beklemeden)
    print(f"\n🔔  {message}  (durdurmak için Ctrl+C)", flush=True)
    _console_bell()
    if cfg.notify:
        _notify("Slot Finder", message)
    if cfg.say:
        _speak(cfg.say)

    # 2) Tekrarlı alarm sesi
    try:
        for _ in range(max(1, cfg.repeat)):
            _play_once(cfg.sound)
            time.sleep(0.2)
    except KeyboardInterrupt:
        print("\nAlarm durduruldu.")
