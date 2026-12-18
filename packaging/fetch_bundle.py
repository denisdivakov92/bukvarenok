"""Готовит тяжёлые ресурсы для бандла в packaging/_bundle/:
  - модель Whisper как ПЛОСКУЮ папку (WhisperModel грузит её по пути) — чтобы на
    ноуте ребёнка ничего не качалось;
  - ffmpeg.exe (на Windows) — для декодирования аудио из браузера.

Используется и build_windows.ps1, и GitHub Actions. Запуск:
    python packaging/fetch_bundle.py [--size small|medium] [--ffmpeg]
"""
from __future__ import annotations

import argparse
import io
import os
import zipfile

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
BUNDLE = os.path.join(HERE, "_bundle")
VOICES_DIR = os.path.join(ROOT, "assets", "voices")
FFMPEG_URL = ("https://github.com/BtbN/FFmpeg-Builds/releases/download/latest/"
              "ffmpeg-master-latest-win64-gpl.zip")
VOICE_BASE = "https://huggingface.co/rhasspy/piper-voices/resolve/main/ru/ru_RU"
VOICES = {
    "ru_RU-irina-medium": "irina/medium",
    "ru_RU-dmitri-medium": "dmitri/medium",
}


def fetch_voices() -> None:
    import urllib.request
    os.makedirs(VOICES_DIR, exist_ok=True)
    for name, sub in VOICES.items():
        for ext in (".onnx", ".onnx.json"):
            dst = os.path.join(VOICES_DIR, name + ext)
            if os.path.exists(dst) and os.path.getsize(dst) > 1000:
                continue
            url = f"{VOICE_BASE}/{sub}/{name}{ext}"
            print(f"[bundle] voice {name}{ext}")
            urllib.request.urlretrieve(url, dst)
    print("[bundle] voices ready:", sorted(os.listdir(VOICES_DIR)))


def fetch_model(size: str) -> None:
    from huggingface_hub import snapshot_download
    dst = os.path.join(BUNDLE, "models", "whisper")
    os.makedirs(dst, exist_ok=True)
    print(f"[bundle] whisper '{size}' -> {dst}")
    snapshot_download(
        repo_id=f"Systran/faster-whisper-{size}",
        local_dir=dst,
        allow_patterns=["*.bin", "*.json", "*.txt", "vocabulary*", "tokenizer*",
                        "preprocessor*", "config*"],
    )
    print("[bundle] model ready:", sorted(os.listdir(dst)))


def fetch_ffmpeg() -> None:
    import urllib.request
    os.makedirs(BUNDLE, exist_ok=True)
    print("[bundle] downloading ffmpeg.exe …")
    with urllib.request.urlopen(FFMPEG_URL, timeout=120) as r:
        data = r.read()
    with zipfile.ZipFile(io.BytesIO(data)) as z:
        name = next(n for n in z.namelist() if n.endswith("bin/ffmpeg.exe"))
        with z.open(name) as src, open(os.path.join(BUNDLE, "ffmpeg.exe"), "wb") as out:
            out.write(src.read())
    print("[bundle] ffmpeg.exe ready")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--size", default=os.environ.get("BUKVA_WHISPER_MODEL", "small"))
    ap.add_argument("--ffmpeg", action="store_true", help="скачать ffmpeg.exe (Windows)")
    a = ap.parse_args()
    fetch_voices()
    fetch_model(a.size)
    if a.ffmpeg or os.name == "nt":
        fetch_ffmpeg()
    print("[bundle] done")
