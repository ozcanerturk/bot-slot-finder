#!/usr/bin/env bash
# Slot Finder kurulumu (macOS). Gerekli sistem araçlarını ve Python paketlerini kurar.
set -e

echo "==> Homebrew paketleri (adb + tesseract + Türkçe dil paketi)"
if ! command -v brew >/dev/null 2>&1; then
  echo "Homebrew yok. Önce kur: https://brew.sh"
  exit 1
fi
brew install android-platform-tools tesseract tesseract-lang

echo "==> Python sanal ortamı (.venv)"
python3 -m venv .venv
# shellcheck disable=SC1091
source .venv/bin/activate
pip install --upgrade pip
pip install -r requirements.txt

echo
echo "==> Kurulum tamam."
echo "Kontrol:"
echo "  adb       -> $(command -v adb || echo YOK)"
echo "  tesseract -> $(command -v tesseract || echo YOK)"
echo "  Türkçe OCR dilleri:"; tesseract --list-langs 2>/dev/null | grep -E '^(tur|eng)$' || true
echo
echo "Sıradaki adım: Realme'de kablosuz hata ayıklamayı aç ve bağlan (README'ye bak),"
echo "sonra:  source .venv/bin/activate && python3 slot_watcher.py --test"
