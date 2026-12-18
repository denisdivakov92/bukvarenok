"""Букварёнок — настольный запуск (и точка входа для .exe).

Поднимает Flask в фоне и открывает UI в окне-приложении (pywebview → на Windows
это системный WebView2). Если окно недоступно — открывает браузер. Флаг
--selftest проверяет голосовой слой без сети (используется в CI-сборке)."""
from __future__ import annotations

import os
import sys
import threading
import time

# В dev модули лежат в server/; в .exe они уже вшиты (pathex в .spec).
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "server"))

import app as flaskapp  # noqa: E402
import voice  # noqa: E402

PORT = int(os.environ.get("BUKVA_PORT", "5000"))


def selftest() -> int:
    """Проверка бандла: синтез речи + распознавание, без поднятия порта."""
    wav = voice.synth("ма. Молодец!")
    size = os.path.getsize(wav)
    with open(wav, "rb") as f:
        res = voice.listen(f.read())
    print(f"[selftest] TTS={size}B  STT={res}")
    ok = size > 44 and "error" not in res
    print("[selftest]", "OK" if ok else "FAIL")
    # Windowed .exe (console=False) не печатает в консоль — пишем ещё и в файл,
    # чтобы CI мог проверить результат.
    import paths
    try:
        with open(os.path.join(paths.APP_DIR, "selftest-result.txt"), "w", encoding="utf-8") as f:
            f.write(("OK" if ok else "FAIL") + f" tts={size} stt={res}\n")
    except Exception:
        pass
    return 0 if ok else 1


def _serve() -> None:
    flaskapp.app.run(host="127.0.0.1", port=PORT, threaded=True)


def main() -> int:
    if "--selftest" in sys.argv:
        return selftest()
    threading.Thread(target=_serve, daemon=True).start()
    url = f"http://127.0.0.1:{PORT}"
    # ждём, пока сервер поднимется
    import urllib.request
    for _ in range(60):
        try:
            urllib.request.urlopen(url + "/api/praise", timeout=1); break
        except Exception:
            time.sleep(0.25)
    try:
        import webview
        webview.create_window("Букварёнок", url, width=1120, height=820, min_size=(900, 700))
        webview.start()
    except Exception:
        import webbrowser
        webbrowser.open(url)
        while True:
            time.sleep(3600)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
