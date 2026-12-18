# Букварёнок — HANDOFF для нового чата

_Обновлено: 2026-12-18. Текущий релиз: **v0.13**._

Приложение, которое учит ребёнка 4–5 лет читать по-русски с нуля (дочка Дениса, 4 года,
букв пока не знает). Android-приложение (Capacitor), веб-интерфейс, всё офлайн.

## Что это и где лежит
- **Локально:** `~/bukvarenok` (на этой Linux-машине ведётся разработка).
- **GitHub:** `github.com/denisdivakov92/bukvarenok` (публичный). Сборка APK — GitHub Actions.
- **Релизы с APK:** https://github.com/denisdivakov92/bukvarenok/releases
- **Память проекта:** `~/.claude/projects/-home-denis/memory/bukvarenok-reading-app.md` — прочитать ПЕРВЫМ.

## Архитектура (всё офлайн, на стеке Dios)
- **UI:** `web/` — `index.html`, `app.js` (движок), `style.css`. Ванильный JS, без сборки.
- **Контент:** генерируется `tools/gen_curriculum.py` → `content/curriculum.json`.
  ⚠️ **curriculum.json НЕ править руками** — он перезаписывается генератором. Менять логику/данные в генераторе.
  Потом копируется в `web/curriculum.json` (его грузит фронт).
- **Озвучка:** предрендер `tools/render_audio.py` (Silero TTS, speaker **baya**, pitch 1.18 — «детский») →
  `web/audio/<md5>.wav` + `web/audio/manifest.json` (текст→файл). Короткие буквы тянутся через ffmpeg.
  Нужны `torch`(CPU)+`omegaconf` в `.venv` (уже стоят). Модель Silero в `~/.cache/torch/hub`.
- **Android:** `android/` (Capacitor 6). Подпись — стабильный ключ из GitHub-секрета (см. ниже).
- **server/** — только для dev-прогона в браузере (Flask + Piper/Whisper), в APK не используется.

## Структура обучения (v0.12–0.13)
3 раздела (`chapter`): **1 Буквы**, **2 Слоги**, **3 Читаем бегло**. 51 урок, каждый короткий (3–6 заданий ≈3–4 мин — под внимание 4-летки).
- Главное меню = 3 карточки-раздела с прогрессом → вход в раздел → список уроков → 🏠 назад.
- Родитель выбирает **уровень** (не знает буквы / знает буквы / читает по слогам) → `PROGRESS.startIndex`.
- От уровня уроки идут **по порядку с замками**; пройденные с ✅ и реиграбельны; текущий подсвечен.
- Урок буквы: Сава показывает букву+картинку(=слово-пример)+звук, «как в слове…», «повтори за мной» (🎤).
- Совёнок зовут **Сава**. Профили игроков (имя → свой прогресс). При возврате Сава предлагает повторить прошлый урок.

## Как собрать новый APK (проверенный цикл)
```bash
cd ~/bukvarenok
# 1) если менялся контент:
.venv/bin/python tools/gen_curriculum.py
# 2) если менялись ФРАЗЫ/слова (новая озвучка):
.venv/bin/python tools/render_audio.py            # ~2-4 мин
# 3) всегда:
cp content/curriculum.json web/curriculum.json
node --check web/app.js                            # синтаксис
# (проверить покрытие манифеста — см. память, скрипт на Python)
# 4) поднять версию:
#    web/app.js: const VERSION = "0.14"
#    android/app/build.gradle: versionCode 14 / versionName "0.14"
npx cap sync android
git add -A && git commit -m "..." && git push origin main
gh workflow run build-android.yml -R denisdivakov92/bukvarenok
gh run watch <id> -R denisdivakov92/bukvarenok --exit-status
gh run download <id> -R denisdivakov92/bukvarenok -n Bukvarenok-apk -D ~/Downloads/bukvarenok-apk
gh release create v0.14 ~/Downloads/bukvarenok-apk/Bukvarenok.apk -R denisdivakov92/bukvarenok --title "..." --notes "..."
```
Прямая ссылка на APK: `https://github.com/denisdivakov92/bukvarenok/releases/download/vX/Bukvarenok.apk`

## Доступы и ограничения среды (важно!)
- **Создавать GitHub-репо агенту НЕЛЬЗЯ** (режется классификатором) — репо уже создано Денисом.
- **git push, gh workflow run, gh run download, gh release create — агенту МОЖНО** (разрешено).
- **GitLab из сессии недоступен** (токен не подхватывается) — только GitHub.
- **Фоновый сервер на порту режется песочницей** — dev-проверки делать одноразовыми скриптами.
- **Подпись APK:** стабильный ключ в GitHub-секретах `KEYSTORE_B64` (+ `KEYSTORE_PW`), CI декодирует в сборке.
  Благодаря этому с **v0.7** обновления ставятся ПОВЕРХ (прогресс сохраняется). До v0.7 — удалить старую один раз.
- Диск был забит; чистил `~/.cache/{huggingface,google-chrome,tracker3}` (не трогать `~/.config`, `~/.ollama`, бэкапы).

## ⏳ ПЕРВОЕ, что спросить/сделать завтра
**Выбор голоса ждёт ответа Дениса.** Он слушает образцы в `voice-samples/` (baya/kseniya/xenia, норм и +тон):
`https://raw.githubusercontent.com/denisdivakov92/bukvarenok/main/voice-samples/<name>.wav`.
Когда выберет (напр. «kseniya детский») → перегенерить озвучку:
`BUKVA_SPEAKER=kseniya BUKVA_PITCH=1.18 .venv/bin/python tools/render_audio.py` → собрать новый APK.

## Известные нюансы / возможные правки
- Распознавание речи (🎤): на устройствах без русского офлайн-движка чтение НЕ засчитывается (мягко просит нажать ➡️). Это осознанно.
- Изолированные согласные у Silero иногда могут звучать как «имя буквы» — проверить на слух на устройстве.
- Стадию 2 (Нефёдова) можно расширять словами/предложениями (в генераторе функции `W()`/`S()`).
- Денис тестирует на устройстве и даёт правки итеративно — ждать его список.

## История версий (кратко)
v0.1 первый APK · v0.2 меню+Стадия2 · v0.3 распознавание речи · v0.4 буквы НЛР/КТП · v0.5 мини-игры ·
v0.6 больше слов · v0.7 стабильная подпись · v0.8 всё открыто+профили · v0.9 голос xenia ·
v0.10 весь алфавит+короткие уроки+Сава · v0.11 знакомство с буквой+пример · v0.12 3 раздела+уровни+замки ·
v0.13 меню 3 карточки+экран раздела+фикс прокрутки.
