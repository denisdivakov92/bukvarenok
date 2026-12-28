"""Дорендерить ОДНУ фразу и добавить её в manifest.json (без полного ре-рендера —
диск почти полон). Переиспользует голос/тон и пайплайн из render_audio.py.
Запуск: .venv/bin/python tools/render_one.py "Текст фразы"
"""
import hashlib, importlib.util, json, os, sys, wave

HERE = os.path.dirname(os.path.abspath(__file__))
spec = importlib.util.spec_from_file_location("ra", os.path.join(HERE, "render_audio.py"))
ra = importlib.util.module_from_spec(spec); spec.loader.exec_module(ra)

phrase = sys.argv[1] if len(sys.argv) > 1 else "Нажми микрофончик и читай."

import torch
torch.set_num_threads(os.cpu_count() or 4)
model, _ = torch.hub.load("snakers4/silero-models", "silero_tts",
                          language="ru", speaker="v4_ru", trust_repo=True)
model.to("cpu")

name = hashlib.md5(phrase.encode("utf-8")).hexdigest() + ".wav"
tmp = os.path.join(ra.OUT, "_tmp_one.wav")
a = model.apply_tts(text=ra.synth_text(phrase), speaker=ra.SPEAKER, sample_rate=ra.SR,
                    put_accent=True, put_yo=True)
a = (a.numpy() * 32767).astype("<i2")
with wave.open(tmp, "wb") as w:
    w.setnchannels(1); w.setsampwidth(2); w.setframerate(ra.SR); w.writeframes(a.tobytes())
ra.process(tmp, os.path.join(ra.OUT, name), ra.target_duration(phrase))
os.remove(tmp)

mp = os.path.join(ra.OUT, "manifest.json")
m = json.load(open(mp, encoding="utf-8"))
m[phrase] = "audio/" + name
json.dump(m, open(mp, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
print("OK:", repr(phrase), "->", name,
      os.path.getsize(os.path.join(ra.OUT, name)), "bytes;", len(m), "phrases total")
