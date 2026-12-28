"""Предрендер озвучки (Silero, офлайн). Голос и тон задаются ниже.

- SPEAKER/PITCH — какой голос Silero и насколько выше тон (детский).
- Короткие буквы ТЯНЕМ через ffmpeg (Silero сам не тянет).
- success/ding — колокольчиковые (с затуханием), не «писк».
Пишет web/audio/<hash>.wav + web/audio/manifest.json.

Запуск: .venv/bin/python tools/render_audio.py
Сменить голос: BUKVA_SPEAKER=kseniya BUKVA_PITCH=1.18 .venv/bin/python tools/render_audio.py
"""
from __future__ import annotations
import hashlib, json, os, subprocess, wave

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "web", "audio")
os.makedirs(OUT, exist_ok=True)

SPEAKER = os.environ.get("BUKVA_SPEAKER", "aidar")     # Сава — мальчик: мужской голос Silero…
PITCH = float(os.environ.get("BUKVA_PITCH", "1.25"))   # …с повышенным тоном = «мальчишеский», но мягче (1.35→1.25)
SR = 24000
VOWELS = set("аоуыиэяёюе")
ELONG_VOWELS = set("аоуыиэ")   # чистые гласные тянем ПРИ СИНТЕЗЕ (повтором), а не тайм-стретчем — звучит естественно
VOWEL_REPEAT = 7               # ~0.8 с протяжного гласного — чуть короче (6→0.66с, 7→0.78с, 10→1.03с)
LONG_CONS = set("мнлрсшжзвфхщ")

UI_PHRASES = [
    "Привет! Я совёнок Сава. Давай учиться читать. Это будет весело!",
    "С возвращением! Хочешь повторить прошлый урок?",
    "С чего начнём? Выбери уровень.",
    "Я пока не слышу тебя. Нажми стрелочку, если прочитал.",
    "Выбери урок.", "Урок пройден!",
    "Верно!", "Попробуй ещё разок.",
    "Я тебя услышал! Умница!",
    "Тяни звук и беги ко второму.", "Прочитай по слогам.", "Слушай и повторяй.",
    "Как в слове:", "Повтори за мной!", "А теперь слог:", "Повтори слово:",
    "Выбери уровень ребёнка.",
    "Прочитай сам, потом нажми микрофончик.", "Прочитай сам!",
    "Нажми микрофончик и читай.",
    "Молодец, что стараешься! Идём дальше.",
    "Почти! Послушай ещё разок и повтори.",
    "Молодец!", "Здорово!", "Умница!", "Супер!", "Отлично получилось!",
    "Вот это да!", "Ты справился!", "Как хорошо!", "Браво!", "Ура!",
]


def synth_text(text: str):
    """Текст для СИНТЕЗА (может отличаться от ключа): чистый гласный тянем повтором —
    Silero выдаёт непрерывный протяжный звук, естественнее тайм-стретча."""
    t = text.strip().lower()
    if len(t) == 1 and t in ELONG_VOWELS:
        return t * VOWEL_REPEAT
    return text


def target_duration(text: str):
    """Нужен ли тайм-стретч ffmpeg ПОСЛЕ синтеза. Гласные больше НЕ тянем стретчем
    (их тянет сам синтез, см. synth_text) — только короткие согласные."""
    t = text.strip().lower()
    if len(t) == 1 and t in VOWELS:
        return None
    if 1 <= len(t) <= 2 and all(c not in VOWELS for c in t) and any(c in LONG_CONS for c in t):
        return 1.2
    return None


def collect():
    cur = json.load(open(os.path.join(ROOT, "content", "curriculum.json"), encoding="utf-8"))
    texts = list(UI_PHRASES)
    a = cur.get("assessment")
    if a:
        texts.append(a["prompt_intro"]); texts += [r["say"] for r in a["rounds"]]
    for les in cur["lessons"]:
        if les.get("intro"):
            texts.append(les["intro"])
        for it in les["items"]:
            for k in ("say", "hint", "praise", "example", "repeat"):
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


def wav_dur(p):
    with wave.open(p, "rb") as w:
        return w.getnframes() / w.getframerate()


def process(src, dst, target):
    """Растянуть (если буква) и поднять тон; одним проходом ffmpeg."""
    af = []
    if target:
        tempo = max(0.05, wav_dur(src) / target)
        while tempo < 0.5:
            af.append("atempo=0.5"); tempo /= 0.5
        af.append("atempo=%.4f" % tempo)
    af.append("asetrate=%d*%.4f" % (SR, PITCH))
    af.append("aresample=%d" % SR)
    af.append("atempo=%.4f" % (1.0 / PITCH))
    subprocess.run(["ffmpeg", "-y", "-i", src, "-af", ",".join(af), dst, "-loglevel", "error"], check=True)


def make_sound(filters, dst):
    subprocess.run(["ffmpeg", "-y", "-filter_complex", filters, dst, "-loglevel", "error"], check=True)


def main():
    import torch
    torch.set_num_threads(os.cpu_count() or 4)
    model, _ = torch.hub.load("snakers4/silero-models", "silero_tts",
                              language="ru", speaker="v4_ru", trust_repo=True)
    model.to("cpu")

    def synth_raw(text, path):
        import numpy as np
        a = model.apply_tts(text=text, speaker=SPEAKER, sample_rate=SR, put_accent=True, put_yo=True)
        a = (a.numpy() * 32767).astype("<i2")
        with wave.open(path, "wb") as w:
            w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR); w.writeframes(a.tobytes())

    texts = collect()
    manifest = {}
    tmp = os.path.join(OUT, "_tmp.wav")
    for i, t in enumerate(texts, 1):
        name = hashlib.md5(t.encode("utf-8")).hexdigest() + ".wav"
        synth_raw(synth_text(t), tmp)          # ключ t прежний, синтез — возможно протяжный
        process(tmp, os.path.join(OUT, name), target_duration(t))
        manifest[t] = "audio/" + name
        if i % 20 == 0 or i == len(texts):
            print(f"  {i}/{len(texts)}")
    if os.path.exists(tmp):
        os.remove(tmp)

    # Колокольчиковая фанфара успеха (с затуханием — не «писк»).
    make_sound(
        "aevalsrc='0.6*sin(2*PI*523*t)*exp(-5*t)':d=0.18:s=24000[a];"
        "aevalsrc='0.6*sin(2*PI*659*t)*exp(-5*t)':d=0.18:s=24000[b];"
        "aevalsrc='0.6*sin(2*PI*784*t)*exp(-5*t)':d=0.18:s=24000[c];"
        "aevalsrc='0.6*sin(2*PI*1047*t)*exp(-3.5*t)':d=0.6:s=24000[d];"
        "[a][b][c][d]concat=n=4:v=0:a=1,aformat=sample_rates=24000",
        os.path.join(OUT, "success.wav"))
    # Победный «динь» за правильный ответ (колокольчик вверх).
    make_sound(
        "aevalsrc='0.6*sin(2*PI*784*t)*exp(-5*t)':d=0.16:s=24000[a];"
        "aevalsrc='0.6*sin(2*PI*1175*t)*exp(-4.5*t)':d=0.18:s=24000[b];"
        "aevalsrc='0.6*sin(2*PI*1568*t)*exp(-3.5*t)':d=0.5:s=24000[c];"
        "[a][b][c]concat=n=3:v=0:a=1,aformat=sample_rates=24000",
        os.path.join(OUT, "ding.wav"))

    json.dump(manifest, open(os.path.join(OUT, "manifest.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    total = sum(os.path.getsize(os.path.join(OUT, n)) for n in os.listdir(OUT) if n.endswith(".wav"))
    print(f"Готово ({SPEAKER}, pitch {PITCH}): {len(manifest)} фраз, {total/1024:.0f} КБ")


if __name__ == "__main__":
    raise SystemExit(main())
