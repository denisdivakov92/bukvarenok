#!/usr/bin/env bash
# Букварёнок — локальный запуск (Linux-разработка). Офлайн: Piper + Whisper.
# Локальная LLM (/api/tutor) опциональна — ядро игры работает без неё.
set -euo pipefail
cd "$(dirname "$0")"
exec .venv/bin/python server/app.py
