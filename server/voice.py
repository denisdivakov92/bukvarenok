"""Голосовой слой Букварёнка — переиспользует стек Dios, но под детское чтение.

TTS:  Piper (pip `piper-tts`, голос ru_RU-irina-medium) через IN-PROCESS API
      (PiperVoice.synthesize_wav). Именно in-process, а не `python -m piper`:
      в собранном .exe интерпретатора для `-m` нет. Старый бинарь ~/.dios/piper
      роняет современные русские голоса ("aɪ is not a single codepoint"), pip-пакет
      версионно-совместим. WAV кэшируется на диск — повтор мгновенный, офлайн.

STT:  faster-whisper `small` (multilingual), language="ru". МЯГКИЙ режим —
      результат не блокирует прогресс, он лишь для похвалы.
      ГРАБЛЯ (whisper-dictation HANDOFF): faster-whisper 1.2.1 + av 19 роняют
      decode_audio. Обход — НИКОГДА не даём whisper путь к файлу: декодируем аудио
      браузера через ffmpeg в numpy float32 и даём массив.
"""
from __future__ import annotations

import hashlib
import os
import subprocess
import threading
import wave

import numpy as np

import paths

VOICE_NAME = os.environ.get("BUKVA_VOICE", "ru_RU-irina-medium")
VOICE_ONNX = os.path.join(paths.VOICES_DIR, VOICE_NAME + ".onnx")
WHISPER_SIZE = os.environ.get("BUKVA_WHISPER_MODEL", "small")
WHISPER_THREADS = int(os.environ.get("BUKVA_WHISPER_THREADS", "4"))
# Темп речи: >1.0 медленнее. Детям чуть медленнее — удобнее повторять.
LENGTH_SCALE = float(os.environ.get("BUKVA_RATE", "1.1"))

# -------------------------------------------------------------------- TTS ----

_voice = None
_voice_lock = threading.Lock()


def _get_voice():
    global _voice
    if _voice is None:
        with _voice_lock:
            if _voice is None:
                from piper_tts import PiperVoice
                _voice = PiperVoice.load(VOICE_ONNX)
    return _voice


def _cache_path(text: str) -> str:
    key = hashlib.md5(f"{VOICE_NAME}|{LENGTH_SCALE}|{text}".encode("utf-8")).hexdigest()
    return os.path.join(paths.AUDIO_CACHE, key + ".wav")


def synth(text: str) -> str:
    """Озвучить текст (кэшируется). Возвращает путь к WAV."""
    text = (text or "").strip()
    if not text:
        raise ValueError("пустой текст")
    out = _cache_path(text)
    if os.path.exists(out) and os.path.getsize(out) > 44:
        return out
    from piper_tts import SynthesisConfig
    cfg = SynthesisConfig(length_scale=LENGTH_SCALE)
    tmp = out + ".part"
    with wave.open(tmp, "wb") as wf:
        _get_voice().synthesize_wav(text, wf, syn_config=cfg)
    os.replace(tmp, out)
    return out

# -------------------------------------------------------------------- STT ----

_model = None
_model_lock = threading.Lock()


def _get_model():
    global _model
    if _model is None:
        with _model_lock:
            if _model is None:
                from faster_whisper import WhisperModel
                model_ref, cache = paths.whisper_model_and_cache(WHISPER_SIZE)
                kwargs = dict(device="cpu", compute_type="int8", cpu_threads=WHISPER_THREADS)
                if cache:
                    kwargs["download_root"] = cache
                _model = WhisperModel(model_ref, **kwargs)
    return _model


def _decode_to_numpy(audio_bytes: bytes) -> np.ndarray:
    """Любой контейнер браузера (webm/ogg/wav) -> float32 mono 16кГц через ffmpeg.
    Обход несовместимости faster-whisper 1.2.1 + av 19: whisper получает numpy."""
    proc = subprocess.run(
        [paths.ffmpeg_bin(), "-hide_banner", "-loglevel", "error", "-i", "pipe:0",
         "-f", "f32le", "-ac", "1", "-ar", "16000", "pipe:1"],
        input=audio_bytes, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
    )
    if proc.returncode != 0:
        raise RuntimeError("ffmpeg: " + proc.stderr.decode("utf-8", "replace")[-400:])
    return np.frombuffer(proc.stdout, dtype=np.float32)


def listen(audio_bytes: bytes) -> dict:
    """Мягкое распознавание детской речи. Никогда не кидает наружу — в худшем
    случае пустой текст, прогресс это не блокирует."""
    try:
        audio = _decode_to_numpy(audio_bytes)
        if audio.size < 16000 * 0.25:  # < 0.25 c — случайный тык
            return {"text": "", "spoke": False, "seconds": round(audio.size / 16000, 2)}
        segments, _ = _get_model().transcribe(
            audio, language="ru", beam_size=1, vad_filter=True,
            initial_prompt="Ребёнок читает букву или слог вслух.",
        )
        text = " ".join(s.text.strip() for s in segments).strip()
        return {"text": text, "spoke": bool(text), "seconds": round(audio.size / 16000, 2)}
    except Exception as e:  # noqa: BLE001 — мягкий режим: ошибка != провал урока
        return {"text": "", "spoke": False, "error": str(e)[-200:]}
