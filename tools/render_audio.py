"""Предрендер всей озвучки в аудиофайлы — «перенос голоса Dios/Piper» на любую
платформу (Android APK, веб, что угодно) без Piper в рантайме.

Собирает все произносимые строки (учебный план + фразы интерфейса), синтезирует
каждую голосом Piper и складывает в web/audio/ со стабильными именами (по хэшу).
Пишет web/audio/manifest.json: {текст -> "audio/<hash>.wav"}. Фронтенд проигрывает
файл из манифеста, а в dev падает обратно на /api/tts.
"""
from __future__ import annotations

import hashlib
import json
import os
import shutil
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "server"))
import voice  # noqa: E402

OUT = os.path.join(ROOT, "web", "audio")
os.makedirs(OUT, exist_ok=True)

# Фразы интерфейса (должны совпадать с web/app.js и пулом похвалы server/app.py).
UI_PHRASES = [
    "Привет! Я совёнок Филя. Давай учиться читать. Это будет весело!",
    "Найди букву, которую слышишь.",
    "Верно!", "Попробуй ещё разок.",
    "Я тебя услышала! Умница!",
    "Попробуй сказать погромче. Молодец, что стараешься!",
    "Молодец, что прочитал вслух!",
    "Тяни звук и беги ко второму.",
    "Прочитай по слогам.",
    "Ты сегодня настоящий молодец! До встречи!",
    # пул похвалы
    "Молодец!", "Здорово!", "Умница!", "Супер!", "Отлично получилось!",
    "Вот это да!", "Ты справился!", "Как хорошо!", "Браво!", "Ура!",
]


def collect_from_curriculum() -> list[str]:
    with open(os.path.join(ROOT, "content", "curriculum.json"), encoding="utf-8") as f:
        cur = json.load(f)
    texts: list[str] = []
    a = cur["assessment"]
    texts.append(a["prompt_intro"])
    for r in a["rounds"]:
        texts.append(r["say"])
    for st in cur["stages"]:
        texts.append(st["intro"])
        for it in st["items"]:
            for key in ("say", "hint", "praise"):
                if it.get(key):
                    texts.append(it[key])
            for m in it.get("merge", []):
                texts.append(m)
            for s in it.get("syllables", []):
                texts.append(s)
    return texts


def fname(text: str) -> str:
    return hashlib.md5(text.encode("utf-8")).hexdigest() + ".wav"


def main() -> int:
    texts = []
    seen = set()
    for t in collect_from_curriculum() + UI_PHRASES:
        t = (t or "").strip()
        if t and t not in seen:
            seen.add(t); texts.append(t)

    manifest: dict[str, str] = {}
    for i, t in enumerate(texts, 1):
        wav = voice.synth(t)                 # синтез + кэш
        dst_name = fname(t)
        shutil.copyfile(wav, os.path.join(OUT, dst_name))
        manifest[t] = "audio/" + dst_name
        print(f"[{i:3}/{len(texts)}] {dst_name}  {t[:48]}")

    with open(os.path.join(OUT, "manifest.json"), "w", encoding="utf-8") as f:
        json.dump(manifest, f, ensure_ascii=False, indent=1)
    total = sum(os.path.getsize(os.path.join(OUT, n)) for n in os.listdir(OUT)
                if n.endswith(".wav"))
    print(f"\nГотово: {len(manifest)} клипов, {total/1024:.0f} КБ в web/audio/")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
