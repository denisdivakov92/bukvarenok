"""Предрендер всей озвучки в аудиофайлы (голос Piper, офлайн, для APK).

Делает голос приятнее/моложе (pitch +8%) и ТЯНЕТ звуки букв: одиночная гласная —
очень протяжно, согласный («мм», «сс») — протяжно; слова/слоги/фразы — обычно.
Плюс генерит звук успеха (success) и «дзынь» (ding). Пишет web/audio/<hash>.wav и
web/audio/manifest.json (текст -> путь). Фронт играет файл из манифеста.

Запуск: .venv/bin/python tools/render_audio.py
"""
from __future__ import annotations

import hashlib
import json
import os
import subprocess
import wave

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
VOICE = os.path.join(ROOT, "assets", "voices", "ru_RU-irina-medium.onnx")
OUT = os.path.join(ROOT, "web", "audio")
os.makedirs(OUT, exist_ok=True)

PITCH = 1.15          # выше тон — заметно моложе женский голос
VOWELS = set("аоуыиэяёюе")
LONG_CONS = set("мнлрсшжзвфхй")   # тянущиеся согласные (взрывные п/т/к/б/д/г — нет)

UI_PHRASES = [
    "Привет! Я совёнок Филя. Давай учиться читать. Это будет весело!",
    "Выбери урок.", "Урок пройден!",
    "Верно!", "Попробуй ещё разок.",
    "Я тебя услышала! Умница!",
    "Попробуй сказать погромче. Молодец, что стараешься!",
    "Молодец, что прочитал вслух!",
    "Тяни звук и беги ко второму.",
    "Прочитай по слогам.",
    "Слушай и повторяй.",
    "Молодец!", "Здорово!", "Умница!", "Супер!", "Отлично получилось!",
    "Вот это да!", "Ты справился!", "Как хорошо!", "Браво!", "Ура!",
]


def length_scale(text: str) -> float:
    t = text.strip().lower()
    if len(t) == 1 and t in VOWELS:
        return 2.5                     # протяжная гласная
    if 1 <= len(t) <= 2 and all(c not in VOWELS for c in t):
        return 2.2 if any(c in LONG_CONS for c in t) else 1.3   # мм/сс тянем; к/т/п — коротко
    return 1.1                         # слова/слоги/фразы


def collect() -> list[str]:
    with open(os.path.join(ROOT, "content", "curriculum.json"), encoding="utf-8") as f:
        cur = json.load(f)
    texts: list[str] = list(UI_PHRASES)
    a = cur["assessment"]
    texts.append(a["prompt_intro"])
    texts += [r["say"] for r in a["rounds"]]
    for les in cur["lessons"]:
        if les.get("intro"):
            texts.append(les["intro"])
        for it in les["items"]:
            for k in ("say", "hint", "praise"):
                if it.get(k):
                    texts.append(it[k])
            texts += it.get("merge", [])
            texts += it.get("syllables", [])
            if "syll" in it:
                texts += it["syll"]
            for w in it.get("words", []):
                texts += w["syll"]
    # dedup, keep order
    seen, out = set(), []
    for t in (x.strip() for x in texts):
        if t and t not in seen:
            seen.add(t); out.append(t)
    return out


def synth_raw(voice, text: str, path: str) -> None:
    from piper_tts import SynthesisConfig
    cfg = SynthesisConfig(length_scale=length_scale(text))
    with wave.open(path, "wb") as wf:
        voice.synthesize_wav(text, wf, syn_config=cfg)


def pitch_up(src: str, dst: str) -> None:
    """Поднять тон на PITCH, сохранив темп (моложе)."""
    sr = 22050
    subprocess.run(
        ["ffmpeg", "-y", "-i", src, "-af",
         f"asetrate={sr}*{PITCH},aresample={sr},atempo={1/PITCH:.4f}",
         dst, "-loglevel", "error"], check=True)


def make_sound(filters: str, dst: str) -> None:
    subprocess.run(["ffmpeg", "-y", "-filter_complex", filters, dst,
                    "-loglevel", "error"], check=True)


def main() -> int:
    from piper_tts import PiperVoice
    voice = PiperVoice.load(VOICE)
    texts = collect()
    manifest: dict[str, str] = {}
    tmp = os.path.join(OUT, "_tmp.wav")
    for i, t in enumerate(texts, 1):
        name = hashlib.md5(t.encode("utf-8")).hexdigest() + ".wav"
        dst = os.path.join(OUT, name)
        synth_raw(voice, t, tmp)
        pitch_up(tmp, dst)
        manifest[t] = "audio/" + name
        print(f"[{i:3}/{len(texts)}] {name}  (ls={length_scale(t)})  {t[:42]}")
    if os.path.exists(tmp):
        os.remove(tmp)

    # Звук успеха (мажорное арпеджио до-ми-соль-до) и короткий «дзынь».
    # Успех блока — торжественная фанфара.
    make_sound(
        "sine=523:d=0.12[a];sine=659:d=0.12[b];sine=784:d=0.12[c];sine=1047:d=0.18[d];"
        "sine=784:d=0.1[e];sine=1047:d=0.1[f];sine=1319:d=0.4[g];"
        "[a][b][c][d][e][f][g]concat=n=7:v=0:a=1,aformat=sample_rates=22050,volume=0.6",
        os.path.join(OUT, "success.wav"))
    # Правильный ответ — яркий победный «вжух» вверх (не писк).
    make_sound(
        "sine=659:d=0.07[a];sine=880:d=0.07[b];sine=1175:d=0.08[c];sine=1568:d=0.24[d];"
        "[a][b][c][d]concat=n=4:v=0:a=1,aformat=sample_rates=22050,volume=0.6",
        os.path.join(OUT, "ding.wav"))

    with open(os.path.join(OUT, "manifest.json"), "w", encoding="utf-8") as f:
        json.dump(manifest, f, ensure_ascii=False, indent=1)
    total = sum(os.path.getsize(os.path.join(OUT, n)) for n in os.listdir(OUT) if n.endswith(".wav"))
    print(f"\nГотово: {len(manifest)} фраз + success + ding, {total/1024:.0f} КБ в web/audio/")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
