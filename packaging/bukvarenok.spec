# -*- mode: python ; coding: utf-8 -*-
"""PyInstaller-спек Букварёнка (onedir). Кросс-платформенный: один и тот же файл
для валидационной сборки под Linux и для Windows-CI. Тяжёлые ресурсы (модель
Whisper, ffmpeg) берутся из packaging/_bundle/, если build-скрипт их туда положил;
без них бандл всё равно собирается (для проверки упаковки нативных либ)."""
import os
from PyInstaller.utils.hooks import collect_all

ROOT = os.path.abspath(os.path.join(os.path.dirname(SPEC), ".."))
BUNDLE = os.path.join(ROOT, "packaging", "_bundle")

datas, binaries, hiddenimports = [], [], []

# Пакеты с нативными либами и data-файлами (espeak-ng-data, onnxruntime, ct2…).
for pkg in ("piper_tts", "piper", "onnxruntime", "ctranslate2",
            "faster_whisper", "av", "tokenizers", "huggingface_hub"):
    try:
        d, b, h = collect_all(pkg)
        datas += d; binaries += b; hiddenimports += h
    except Exception as e:
        print(f"[spec] collect_all({pkg}) skipped: {e}")

# pywebview — опционально (на Linux-валидации может не быть backend'а).
try:
    d, b, h = collect_all("webview"); datas += d; binaries += b; hiddenimports += h
except Exception as e:
    print(f"[spec] webview skipped: {e}")

# Ресурсы приложения.
datas += [
    (os.path.join(ROOT, "web"), "web"),
    (os.path.join(ROOT, "content"), "content"),
    (os.path.join(ROOT, "assets", "voices"), os.path.join("assets", "voices")),
]

# Тяжёлые ресурсы — только если build-скрипт их подготовил.
_model = os.path.join(BUNDLE, "models", "whisper")
if os.path.isdir(_model):
    datas += [(_model, os.path.join("models", "whisper"))]
    print("[spec] bundling whisper model")
for _ff in ("ffmpeg.exe", "ffmpeg"):
    _p = os.path.join(BUNDLE, _ff)
    if os.path.exists(_p):
        binaries += [(_p, ".")]
        print(f"[spec] bundling {_ff}")

hiddenimports += ["app", "voice", "paths", "flask", "piper_tts", "faster_whisper"]

a = Analysis(
    [os.path.join(ROOT, "desktop.py")],
    pathex=[os.path.join(ROOT, "server")],
    binaries=binaries,
    datas=datas,
    hiddenimports=hiddenimports,
    hookspath=[],
    runtime_hooks=[],
    excludes=["tkinter", "matplotlib", "PyQt5", "PyQt6", "PySide2", "PySide6"],
    noarchive=False,
)
pyz = PYZ(a.pure)

exe = EXE(
    pyz, a.scripts, [],
    exclude_binaries=True,
    name="Bukvarenok",
    console=False,          # детское приложение — без чёрного окна консоли
    icon=os.path.join(ROOT, "packaging", "icon.ico") if os.path.exists(
        os.path.join(ROOT, "packaging", "icon.ico")) else None,
)
coll = COLLECT(exe, a.binaries, a.datas, name="Bukvarenok")
