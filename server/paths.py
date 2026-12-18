"""Единая точка разрешения путей — работает и в dev, и в собранном .exe.

В замороженном (PyInstaller) приложении ресурсы лежат в sys._MEIPASS, а не в
дереве репозитория. Всё, что читает файлы (web, content, голоса, модель Whisper,
ffmpeg), ходит сюда."""
from __future__ import annotations

import os
import sys

FROZEN = getattr(sys, "frozen", False)

if FROZEN:
    BASE = sys._MEIPASS                       # распакованные данные бандла
    APP_DIR = os.path.dirname(sys.executable)  # папка рядом с exe
else:
    BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))  # корень репо
    APP_DIR = BASE


def res(*parts: str) -> str:
    return os.path.join(BASE, *parts)


WEB = res("web")
CURRICULUM = res("content", "curriculum.json")
VOICES_DIR = res("assets", "voices")
AUDIO_CACHE = os.path.join(APP_DIR, "audio-cache") if FROZEN else res("assets", "audio")

# Модель Whisper: в бандле — готовая папка models/whisper-<size>; в dev —
# имя модели + кэш Dios (уже скачана, не тянем заново).
_BUNDLED_WHISPER = res("models", "whisper")


def whisper_model_and_cache(default_size: str) -> tuple[str, str | None]:
    if FROZEN and os.path.isdir(_BUNDLED_WHISPER):
        return _BUNDLED_WHISPER, None          # путь к готовой модели
    cache = os.environ.get(
        "BUKVA_WHISPER_CACHE", os.path.expanduser("~/.dios/voice/models/whisper")
    )
    return default_size, cache


def ffmpeg_bin() -> str:
    """В бандле — ffmpeg рядом с exe или в данных; иначе из PATH."""
    name = "ffmpeg.exe" if os.name == "nt" else "ffmpeg"
    for cand in (os.path.join(APP_DIR, name), res(name)):
        if os.path.exists(cand):
            return cand
    return "ffmpeg"


os.makedirs(AUDIO_CACHE, exist_ok=True)
