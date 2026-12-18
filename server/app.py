"""Букварёнок — локальный сервер. Отдаёт детский веб-интерфейс и голосовой слой.

Всё офлайн на стеке Dios: Piper (TTS) + faster-whisper (STT) + локальная LLM /v1.
Ребёнок ещё не читает — поэтому ВСЕ инструкции произносятся голосом (/api/tts),
а не пишутся текстом.
"""
from __future__ import annotations

import json
import os
import random
import urllib.request

from flask import Flask, Response, jsonify, request, send_file, send_from_directory

import paths
import voice

WEB = paths.WEB
CURRICULUM = paths.CURRICULUM

LLM_API = os.environ.get("DIOS_API", "http://127.0.0.1:11434/v1")
LLM_MODEL = os.environ.get("DIOS_MODEL", "qwen2.5:3b-cpu")

PRAISE = [
    "Молодец!", "Здорово!", "Умница!", "Супер!", "Отлично получилось!",
    "Вот это да!", "Ты справился!", "Как хорошо!", "Браво!", "Ура!",
]

app = Flask(__name__, static_folder=None)


@app.get("/")
def index():
    return send_from_directory(WEB, "index.html")


@app.get("/<path:path>")
def static_files(path):
    return send_from_directory(WEB, path)


@app.get("/api/curriculum")
def curriculum():
    with open(CURRICULUM, encoding="utf-8") as f:
        return Response(f.read(), mimetype="application/json")


@app.get("/api/tts")
def tts():
    text = request.args.get("text", "")
    try:
        wav = voice.synth(text)
    except Exception as e:  # noqa: BLE001
        return jsonify({"error": str(e)}), 500
    return send_file(wav, mimetype="audio/wav", conditional=True)


@app.post("/api/listen")
def listen():
    blob = request.get_data()
    if not blob:
        return jsonify({"text": "", "spoke": False})
    return jsonify(voice.listen(blob))


@app.get("/api/praise")
def praise():
    return jsonify({"text": random.choice(PRAISE)})


@app.get("/api/tutor")
def tutor():
    """Необязательная «живая» реплика от локальной LLM (весёлый факт о букве).
    На CPU модель небыстрая, поэтому вызывается вне игрового цикла и с фолбэком."""
    about = request.args.get("about", "")
    prompt = (
        f"Ты добрый помощник для ребёнка 4 лет. Одним коротким весёлым предложением "
        f"(до 10 слов, без кавычек) скажи что-нибудь про букву или слог «{about}», "
        f"что помогает запомнить. Только по-русски."
    )
    try:
        body = json.dumps({
            "model": LLM_MODEL,
            "messages": [{"role": "user", "content": prompt}],
            "max_tokens": 48, "temperature": 0.8,
        }).encode("utf-8")
        req = urllib.request.Request(
            LLM_API.rstrip("/") + "/chat/completions", data=body,
            headers={"Content-Type": "application/json"},
        )
        with urllib.request.urlopen(req, timeout=20) as r:
            data = json.load(r)
        text = data["choices"][0]["message"]["content"].strip()
        return jsonify({"text": text})
    except Exception as e:  # noqa: BLE001
        return jsonify({"text": "", "error": str(e)[-200:]})


if __name__ == "__main__":
    port = int(os.environ.get("BUKVA_PORT", "5000"))
    print(f"Букварёнок → http://127.0.0.1:{port}")
    app.run(host="127.0.0.1", port=port, threaded=True)
