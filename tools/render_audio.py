"""Предрендер всей озвучки (голос Silero xenia — молодой женский, офлайн).

Silero не умеет тянуть звук, поэтому короткие буквы ТЯНЕМ через ffmpeg (atempo):
одиночная гласная — очень протяжно, сонорный согласный (мм/сс/нн/лл/рр) — протяжно;
взрывные к/т/п и слова/фразы — как есть. Плюс звук успеха и победный «вжух».
Пишет web/audio/<hash>.wav и web/audio/manifest.json.

Запуск: .venv/bin/python tools/render_audio.py
"""
from __future__ import annotations

import hashlib
import json
import os
import subprocess
import wave

import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "web", "audio")
os.makedirs(OUT, exist_ok=True)

SPEAKER = "xenia"       # молодой женский голос Silero v4_ru
SR = 24000
VOWELS = set("аоуыиэяёюе")
LONG_CONS = set("мнлрсшжзвфхй")   # тянущиеся согласные (взрывные п/т/к — нет)

UI_PHRASES = [
    "Привет! Я совёнок Филя. Давай учиться читать. Это будет весело!",
    "Выбери урок.", "Урок пройден!",
    "Верно!", "Попробуй ещё разок.",
    "Я тебя услышала! Умница!",
    "Попробуй сказать погромче. Молодец, что стараешься!",
    "Молодец, что прочитал вслух!",
    "Тяни звук и беги ко второму.",
    "Прочитай по слогам.", "Слушай и повторяй.",
    "Молодец, что стараешься! Идём дальше.",
    "Почти! Послушай ещё разок и повтори.",
    "Молодец!", "Здорово!", "Умница!", "Супер!", "Отлично получилось!",
    "Вот это да!", "Ты справился!", "Как хорошо!", "Браво!", "Ура!",
]


def target_duration(text: str):
    """Сколько должна длиться протяжка (сек) или None — не тянуть."""
    t = text.strip().lower()
    if len(t) == 1 and t in VOWELS:
        return 1.4
    if 1 <= len(t) <= 2 and all(c not in VOWELS for c in t) and any(c in LONG_CONS for c in t):
        return 1.2
    return None


def collect() -> list[str]:
    with open(os.path.join(ROOT, "content", "curriculum.json"), encoding="utf-8") as f:
        cur = json.load(f)
    texts = list(UI_PHRASES)
    a = cur["assessment"]; texts.append(a["prompt_intro"]); texts += [r["say"] for r in a["rounds"]]
    for les in cur["lessons"]:
        if les.get("intro"):
            texts.append(les["intro"])
        for it in les["items"]:
            for k in ("say", "hint", "praise"):
                if it.get(k):
                    texts.append(it[k])
            texts += it.get("merge", []); texts += it.get("syllables", []); texts += it.get("syll", [])
            for w in it.get("words", []):
                texts += w["syll"]
    seen, out = set(), []
    for t in (x.strip() for x in texts):
        if t and t not in seen:
            seen.add(t); out.append(t)
    return out


def wav_dur(path: str) -> float:
    with wave.open(path, "rb") as w:
        return w.getnframes() / w.getframerate()


def stretch(src: str, dst: str, target: float) -> None:
    tempo = max(0.05, wav_dur(src) / target)       # <1 => длиннее
    parts = []
    while tempo < 0.5:
        parts.append("atempo=0.5"); tempo /= 0.5
    parts.append("atempo=%.4f" % tempo)
    subprocess.run(["ffmpeg", "-y", "-i", src, "-af", ",".join(parts), dst, "-loglevel", "error"], check=True)


def make_sound(filters: str, dst: str) -> None:
    subprocess.run(["ffmpeg", "-y", "-filter_complex", filters, dst, "-loglevel", "error"], check=True)


def main() -> int:
    import torch
    torch.set_num_threads(os.cpu_count() or 4)
    model, _ = torch.hub.load("snakers4/silero-models", "silero_tts",
                              language="ru", speaker="v4_ru", trust_repo=True)
    model.to("cpu")

    def synth_raw(text: str, path: str) -> None:
        a = model.apply_tts(text=text, speaker=SPEAKER, sample_rate=SR, put_accent=True, put_yo=True)
        a = (a.numpy() * 32767).astype("<i2")
        with wave.open(path, "wb") as w:
            w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR); w.writeframes(a.tobytes())

    texts = collect()
    manifest: dict[str, str] = {}
    tmp = os.path.join(OUT, "_tmp.wav")
    for i, t in enumerate(texts, 1):
        name = hashlib.md5(t.encode("utf-8")).hexdigest() + ".wav"
        dst = os.path.join(OUT, name)
        synth_raw(t, tmp)
        tgt = target_duration(t)
        if tgt:
            stretch(tmp, dst, tgt)
        else:
            os.replace(tmp, dst)
        manifest[t] = "audio/" + name
        print(f"[{i:3}/{len(texts)}] {name}  {'тяну ' if tgt else '     '}{t[:40]}")
    if os.path.exists(tmp):
        os.remove(tmp)

    make_sound(
        "sine=523:d=0.12[a];sine=659:d=0.12[b];sine=784:d=0.12[c];sine=1047:d=0.18[d];"
        "sine=784:d=0.1[e];sine=1047:d=0.1[f];sine=1319:d=0.4[g];"
        "[a][b][c][d][e][f][g]concat=n=7:v=0:a=1,aformat=sample_rates=24000,volume=0.6",
        os.path.join(OUT, "success.wav"))
    make_sound(
        "sine=659:d=0.07[a];sine=880:d=0.07[b];sine=1175:d=0.08[c];sine=1568:d=0.24[d];"
        "[a][b][c][d]concat=n=4:v=0:a=1,aformat=sample_rates=24000,volume=0.6",
        os.path.join(OUT, "ding.wav"))

    with open(os.path.join(OUT, "manifest.json"), "w", encoding="utf-8") as f:
        json.dump(manifest, f, ensure_ascii=False, indent=1)
    total = sum(os.path.getsize(os.path.join(OUT, n)) for n in os.listdir(OUT) if n.endswith(".wav"))
    print(f"\nГотово (xenia): {len(manifest)} фраз + success + ding, {total/1024:.0f} КБ")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
