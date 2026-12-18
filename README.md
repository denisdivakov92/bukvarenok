# Букварёнок 🦉

Приложение, которое учит ребёнка 4–5 лет читать по-русски **с нуля**, по
советскому звуковому аналитико-синтетическому методу (Горецкий): звук → буква →
слияние в слог → слово. Всё **офлайн и локально**, на стеке Dios.

## Что уже работает (вертикальный срез)

- **Определение уровня.** Короткая игра «найди букву, которую слышишь» — по
  результату приложение решает, с чего начать: с нуля (гласные), с согласного М
  или сразу со слогов.
- **Уроки.** Гласные `А У О И Ы` → звук `М` → слоги `МА МУ МО МИ МЫ` → слово `МАМА`.
  Данные в `content/curriculum.json` — расширяется до полного Букваря добавлением JSON.
- **Голос ведёт за руку.** Ребёнок ещё не читает → **каждая инструкция
  произносится вслух** (Piper, русский голос `ru_RU-irina`), интерфейс — крупные
  иконки (▶ 🔊 🎤 ➡️ 🔁) и картинки.
- **Чтение вслух, мягкий режим.** Жмёт 🎤, читает — Whisper слушает и **хвалит**,
  но прогресс не блокирует (распознавание детской речи ненадёжно — это осознанно).
- **Геймификация.** Звёзды, маскот-совёнок Филя, конфетти и голосовая похвала.

## Стек (из Dios / whisper-хэндоффов)

| Слой | Чем | Где |
|---|---|---|
| Синтез речи (TTS) | Piper `ru_RU-irina-medium` через pip `piper-tts` | `server/voice.py`, кэш в `assets/audio/` |
| Распознавание (STT) | faster-whisper `small` (multilingual, ru) | модель из кэша `~/.dios/voice/models/whisper` |
| «Мозг» (опционально) | локальная LLM на `/v1` (`qwen2.5:3b-cpu`) | `/api/tutor`, вне игрового цикла (на CPU ~10 c) |

**Почему pip `piper-tts`, а не бинарь `~/.dios/piper`:** старый бинарь (2023.11)
роняет современные русские голоса (`"aɪ" is not a single codepoint` — перекос
версий espeak-ng). pip-пакет версионно-совместим и ставится так же на Windows.

**Грабля Whisper (из whisper-dictation HANDOFF):** faster-whisper 1.2.1 + av 19
роняют `decode_audio`. Обход — звук из браузера декодируем `ffmpeg`-ом в numpy
float32 и отдаём Whisper массив, а не путь к файлу.

## Запуск (Linux-разработка)

```bash
./run.sh                      # → http://127.0.0.1:5000
```
Нужен `ffmpeg` в PATH. Для живого чтения вслух браузеру нужен доступ к микрофону
(на `127.0.0.1` Chrome его даёт). Голос `/api/tutor` требует запущенной Ollama.

Переменные: `BUKVA_PORT`, `BUKVA_VOICE`, `BUKVA_WHISPER_MODEL` (small|medium —
`medium` точнее по-русски, но ~3.7 c на CPU), `DIOS_MODEL`.

## Упаковка под Windows (`.exe`)

Цель — `dist\Bukvarenok\Bukvarenok.exe`: дочка запускает двойным кликом, без
установки Python. UI открывается в окне-приложении (pywebview → системный
WebView2 на Windows 10/11), а не в браузере. Всё в бандле — модель Whisper,
голос Piper, `ffmpeg.exe` — на машине ребёнка ничего не качается.

**Важно:** `.exe` нельзя кросс-собрать из Linux (PyInstaller не кросс-компилирует).
Собирать на Windows. Два пути:

### Путь А — GitHub Actions (без своей Windows-машины) ⭐
1. Залить проект в GitHub-репозиторий.
2. Вкладка **Actions → build-windows → Run workflow** (можно выбрать `small`/`medium`).
3. Скачать артефакт **Bukvarenok-windows.zip**, распаковать, запустить `Bukvarenok.exe`.

Workflow сам ставит зависимости, тянет голос+модель+ffmpeg, собирает и прогоняет
самопроверку. Файл: `.github/workflows/build-windows.yml`.

### Путь Б — локально на Windows
```powershell
# Нужен Python 3.11/3.12 (py -0)
powershell -ExecutionPolicy Bypass -File packaging\build_windows.ps1
```
Скрипт делает venv → зависимости → `fetch_bundle.py` (голоса, модель, ffmpeg) →
PyInstaller → самопроверку. Готовый `.exe` — в `dist\Bukvarenok\`.
Модель: `set BUKVA_WHISPER_MODEL=medium` перед запуском — точнее по-русски
(хэндофф: small ~1.3 c «слабо», medium ~3.7 c «хорошо» на CPU).

### Проверено
Валидационная сборка собрана и прогнана на Linux (тот же `.spec`):
`Bukvarenok --selftest` → **OK** — Piper синтезировал речь и Whisper распознал её
внутри замороженного бандла (espeak-ng-data и голоса вшиты корректно). Windows-CI
использует ровно этот спек.

### Детали упаковки
- `desktop.py` — точка входа: Flask в фоне + окно WebView; `--selftest` проверяет
  голос без сети (используется в CI).
- `server/paths.py` — пути к ресурсам работают и в dev, и в `.exe` (`sys._MEIPASS`).
- `packaging/bukvarenok.spec` — onedir, `collect_all` для piper_tts/faster-whisper/
  onnxruntime/ctranslate2; модель и ffmpeg берутся из `packaging/_bundle/`.
- Размер бандла ≈ 0.5 ГБ + модель (small ≈ 0.5 ГБ). Иконку положить в
  `packaging/icon.ico` — подхватится автоматически.

## Структура

```
content/curriculum.json   учебный план (данные)
server/voice.py           Piper (TTS) + Whisper (STT), обход граблей av
server/app.py             Flask: /api/{curriculum,tts,listen,praise,tutor}
web/{index.html,style.css,app.js}   детский голосовой интерфейс
assets/voices/            русские голоса Piper (irina, dmitri)
assets/audio/             кэш озвучки (создаётся)
```
