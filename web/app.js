/* Букварёнок — движок. Главное меню (путь уроков как в Duolingo), сохранение
   прогресса, озвучка из предрендеренных файлов (офлайн). Всё управляется голосом
   и крупными иконками: ребёнок ещё не читает. */

const stageEl = document.getElementById("stage");
const hud = document.getElementById("hud");
const player = document.getElementById("player");
const starCountEl = document.getElementById("star-count");
const progressBar = document.getElementById("progress-bar");
const repeatBtn = document.getElementById("btn-repeat");
const homeBtn = document.getElementById("btn-home");
const mascotEl = document.getElementById("mascot");

let CUR = null;
let MANIFEST = {};
let PROGRESS = { stars: 0, done: {}, placementDone: false };

let LESSON = null, itemIndex = 0;
let currentRepeat = null;   // что повторяет кнопка 🔁 (буква/задание текущего экрана)

const PRAISE = ["Молодец!", "Здорово!", "Умница!", "Супер!", "Отлично получилось!",
  "Вот это да!", "Ты справился!", "Как хорошо!", "Браво!", "Ура!"];
const VOWELS = "аоуыиэяёюеАОУЫИЭЯЁЮЕ";
const VERSION = "0.33";
// Окно прослушивания 🎤: LISTEN_MS — максимум (ребёнок может читать не спеша),
// QUIET_MS — если уже что-то услышали и столько тишины, заканчиваем раньше.
const LISTEN_MS = 8000, QUIET_MS = 2000;

/* ---------------------------- Профили игроков + сохранение ---- */
const PROFILES_KEY = "bukvarenok_profiles";
let currentProfile = "";
function loadProfiles() { try { return JSON.parse(localStorage.getItem(PROFILES_KEY)) || []; } catch (e) { return []; } }
function saveProfiles(p) { try { localStorage.setItem(PROFILES_KEY, JSON.stringify(p)); } catch (e) {} }
function progressKey() { return "bukvarenok_progress_v1_" + currentProfile; }
function loadProgress() {
  try { return Object.assign({ stars: 0, done: {}, placementDone: false }, JSON.parse(localStorage.getItem(progressKey())) || {}); }
  catch (e) { return { stars: 0, done: {}, placementDone: false }; }
}
function saveProgress() { try { localStorage.setItem(progressKey(), JSON.stringify(PROGRESS)); } catch (e) {} }

/* --------------------------------------------------------- Звук ---- */
function ttsURL(text) { return MANIFEST[(text || "").trim()] || null; }
function play(url) {
  return new Promise((res) => {
    try { player.pause(); } catch (e) {}
    if (!url) { res(); return; }
    player.src = url;
    const done = () => { player.onended = null; player.onerror = null; res(); };
    player.onended = done; player.onerror = done;
    player.play().catch(done);
  });
}
async function speak(text) { await play(ttsURL(text)); }
function sound(name) { const a = new Audio("audio/" + name + ".wav"); a.play().catch(() => {}); }

repeatBtn.onclick = () => { if (currentRepeat) currentRepeat(); };
mascotEl.onclick = () => { if (currentRepeat) currentRepeat(); };
homeBtn.onclick = () => home();

/* --------------------------------------------- Запись голоса ---- */
let mediaStream = null;
async function getStream() {
  if (mediaStream) return mediaStream;
  try { mediaStream = await navigator.mediaDevices.getUserMedia({ audio: true }); }
  catch (e) { mediaStream = null; }
  return mediaStream;
}
/* Короткая подсказка-«тост» внизу экрана (диагностика распознавания). */
function toast(msg) {
  const t = el("div", "toast", msg);
  document.body.appendChild(t);
  setTimeout(() => { t.classList.add("show"); }, 10);
  setTimeout(() => { t.classList.remove("show"); setTimeout(() => t.remove(), 300); }, 3200);
}
async function ensureMicPermission(SR) {
  try {
    let p = await SR.checkPermissions();
    if (p && p.speechRecognition === "granted") return true;
    p = await SR.requestPermissions();
    return !!(p && p.speechRecognition === "granted");
  } catch (e) { return true; }   // старые версии без checkPermissions — не блокируем
}
/* Лёгкий прогрев: заранее берём разрешение микрофона, пока звучит вступление.
   РЕАЛЬНЫЙ холостой start/stop тут НЕ делаем (как было в v0.25): Android-движок
   SpeechRecognizer допускает лишь одну сессию и медленно освобождается — после
   такого прогрева следующий тап 🎤 ловил ERROR_RECOGNIZER_BUSY, и микрофон у
   ребёнка «не включался». Холодный первый старт закрываем повтором в
   recognizeSpeech. */
let micWarmed = false, micWarming = null;
function warmUpMic() {
  const SR = window.Capacitor && window.Capacitor.Plugins && window.Capacitor.Plugins.SpeechRecognition;
  if (!SR || micWarmed || micWarming) return micWarming;
  micWarming = (async () => {
    try { await ensureMicPermission(SR); micWarmed = true; }
    catch (e) {} finally { micWarming = null; }
  })();
  return micWarming;
}
/* Снять микрофон при уходе с задания/в меню. ВАЖНО: fire-and-forget, НИКОГДА не
   ждём (нет await): на Android плагин-метод stop() не резолвит промис, если в
   этот момент не слушали — поэтому await stop() в активном пути распознавания
   «вешал» 🎤 навсегда выключенным (регрессия v0.29). Здесь только гасим возможную
   зависшую сессию между заданиями, не блокируя интерфейс. */
function cancelMic() {
  const SR = window.Capacitor && window.Capacitor.Plugins && window.Capacitor.Plugins.SpeechRecognition;
  if (SR) { try { const p = SR.stop(); if (p && p.catch) p.catch(() => {}); } catch (e) {} }
}
/* Настоящее распознавание речи (системный движок Android через плагин).
   Режим partialResults:true с управляемым ИЗ JS окном прослушивания (LISTEN_MS/
   QUIET_MS) — чтобы дать ребёнку дочитать не спеша (single-shot обрезал его по
   таймауту движка). Возвращает {matches, spoke, recognized, error}. */
async function recognizeSpeech(btn) {
  const SR = window.Capacitor && window.Capacitor.Plugins && window.Capacitor.Plugins.SpeechRecognition;
  if (SR) {
    try { player.pause(); } catch (e) {}                 // не слушать хвост TTS
    if (micWarming) { try { await micWarming; } catch (e) {} }   // не стартовать поверх прогрева
    await new Promise((r) => setTimeout(r, 250));         // дать аудио отпустить микрофон
    if (!(await ensureMicPermission(SR))) {
      toast("Нет доступа к микрофону — разреши в настройках");
      return { matches: [], spoke: false, recognized: false, error: "no-permission" };
    }
    const avail = await SR.available().catch(() => null);
    if (avail && avail.available === false) {
      toast("Распознавание речи недоступно на телефоне");
      return { matches: [], spoke: false, recognized: false, error: "unavailable" };
    }
    btn.classList.add("recording");
    // Режим partialResults:true — start() резолвится СРАЗУ, гипотезы приходят
    // событиями "partialResults", а СТОП делаем МЫ. Так окно прослушивания под
    // нашим контролем: в обычном single-shot длину окна задаёт движок (обрезает
    // ребёнка, который читает медленно) — растянуть её из JS нельзя. Слушаем до
    // LISTEN_MS; если уже что-то услышали и наступила тишина QUIET_MS — заканчиваем
    // раньше, чтобы не тормозить.
    const result = await new Promise((resolve) => {
      let matches = [], lastHeard = 0, done = false, handle = null;
      const started = Date.now();
      const finish = (err) => {
        if (done) return; done = true;
        try { if (handle && handle.remove) handle.remove(); } catch (e) {}
        try { SR.removeAllListeners(); } catch (e) {}
        try { const p = SR.stop(); if (p && p.catch) p.catch(() => {}); } catch (e) {}
        resolve({ matches, err });
      };
      const tick = () => {
        if (done) return;
        const t = Date.now();
        if (t - started >= LISTEN_MS) return finish("timeout");           // дослушали до максимума
        if (matches.length && t - lastHeard >= QUIET_MS) return finish(null);  // прочитал и замолчал
        setTimeout(tick, 200);
      };
      (async () => {
        try {
          handle = await SR.addListener("partialResults", (data) => {
            const m = (data && data.matches) || [];
            if (m.length && (m[0] || "").trim()) { matches = m; lastHeard = Date.now(); }
          });
        } catch (e) {}
        try { await SR.start({ language: "ru-RU", maxResults: 5, partialResults: true, popup: false }); }
        catch (e) { /* в partial-режиме start резолвится сразу; сбой закроет страховка ниже */ }
        setTimeout(tick, 200);
      })();
      setTimeout(() => finish("safety"), LISTEN_MS + 1500);   // абсолютная страховка от зависания
    });
    btn.classList.remove("recording");
    const matches = result.matches;
    if (!matches.length) toast(result.err && result.err !== "timeout" ? "Не расслышал: " + result.err : "Не расслышал — скажи чётче");
    return { matches, spoke: matches.length > 0, recognized: true, error: result.err };
  }
  return new Promise(async (resolve) => {   // dev-браузер + сервер Whisper
    const stream = await getStream();
    if (!stream) { resolve({ matches: [], spoke: false, recognized: false }); return; }
    const rec = new MediaRecorder(stream);
    const chunks = [];
    rec.ondataavailable = (e) => { if (e.data.size) chunks.push(e.data); };
    rec.onstop = async () => {
      btn.classList.remove("recording");
      const blob = new Blob(chunks, { type: chunks[0] && chunks[0].type || "audio/webm" });
      try { const j = await (await fetch("/api/listen", { method: "POST", body: blob })).json();
        resolve({ matches: j.text ? [j.text] : [], spoke: !!j.spoke, recognized: true }); }
      catch (e) { resolve({ matches: [], spoke: false, recognized: false }); }
    };
    btn.classList.add("recording"); rec.start();
    const stop = () => { if (rec.state !== "inactive") rec.stop(); btn.onclick = null; };
    btn.onclick = stop; setTimeout(stop, 3500);
  });
}

/* Бережное сравнение услышанного с ожидаемым (детская речь неточна). */
function normSpeech(s) { return (s || "").toLowerCase().replace(/ё/g, "е").replace(/[^а-я ]/g, "").trim(); }
function lev(a, b) {
  const d = Array.from({ length: a.length + 1 }, (_, i) => [i].concat(Array(b.length).fill(0)));
  for (let j = 0; j <= b.length; j++) d[0][j] = j;
  for (let i = 1; i <= a.length; i++) for (let j = 1; j <= b.length; j++)
    d[i][j] = Math.min(d[i - 1][j] + 1, d[i][j - 1] + 1, d[i - 1][j - 1] + (a[i - 1] === b[j - 1] ? 0 : 1));
  return d[a.length][b.length];
}
/* Имя буквы и близкие варианты: ребёнок тянет ЗВУК, а движок часто слышит ИМЯ
   буквы или слово, начинающееся на неё. Для одной буквы засчитываем мягко. */
const LETTER_ALIASES = {
  б: ["бэ", "бе"], в: ["вэ", "ве"], г: ["гэ", "ге"], д: ["дэ", "де"],
  ж: ["жэ", "же"], з: ["зэ", "зе"], й: ["и краткое", "йот"], к: ["ка"],
  л: ["эль", "эл", "ле"], м: ["эм", "ем", "ме", "мэ"], н: ["эн", "ен", "не"],
  п: ["пэ", "пе"], р: ["эр", "ер", "ре", "рэ"], с: ["эс", "ес", "се", "сэ"],
  т: ["тэ", "те"], ф: ["эф", "еф", "фе"], х: ["ха", "хэ"], ц: ["цэ", "це"],
  ч: ["че", "чэ"], ш: ["ша", "шэ"], щ: ["ща", "ще"],
  ъ: ["твёрдый знак", "твердый знак"], ь: ["мягкий знак"],
};
function matchSpeech(matches, expect) {
  const e = normSpeech(expect);
  if (!e) return false;
  // Урок буквы/слога (≤2 символов: «а», «ма») — слушаем МЯГКО по ведущей букве.
  // С v0.18 согласные повторяем слогом («ма»), поэтому мягкий режим должен
  // работать не только для одиночной буквы, иначе ребёнка «не слышит».
  const soft = e.length <= 2;
  const key = e[0];                                      // ведущая буква (согласный/гласный)
  const aliases = soft ? (LETTER_ALIASES[key] || []) : null;
  for (const m of matches) {
    const h = normSpeech(m);
    if (!h) continue;
    if (h === e || h.includes(e) || e.includes(h)) return true;
    if (soft) {
      if (h.includes(key)) return true;                              // нужная буква где-то прозвучала
      if (h.split(" ").some((w) => w && w[0] === key)) return true;  // любое слово начинается с неё
      if (aliases.some((a) => h === a || h.includes(a))) return true;  // услышано имя буквы
    }
    if (lev(h, e) <= Math.max(1, Math.round(e.length * 0.5))) return true;
  }
  return false;
}

/* --------------------------------------------- Геймификация ---- */
function addStar() { PROGRESS.stars += 1; starCountEl.textContent = PROGRESS.stars; saveProgress();
  starCountEl.parentElement.animate([{ transform: "scale(1)" }, { transform: "scale(1.3)" }, { transform: "scale(1)" }], { duration: 360 }); }
function setProgressBar() {
  const total = CUR.lessons.length;
  const done = CUR.lessons.filter((l) => PROGRESS.done[l.id]).length;
  progressBar.style.width = Math.round((done / total) * 100) + "%";
}
const COLORS = ["#ff6b6b", "#ffd166", "#4ec16e", "#4d96ff", "#ff7aa2", "#a06bff"];
function confetti() {
  const layer = document.getElementById("celebrate");
  layer.classList.remove("hidden"); layer.innerHTML = "";
  for (let i = 0; i < 70; i++) {
    const c = document.createElement("div"); c.className = "confetti";
    c.style.left = Math.random() * 100 + "vw"; c.style.background = COLORS[i % COLORS.length];
    c.style.animationDuration = 1.2 + Math.random() * 1.3 + "s"; c.style.animationDelay = Math.random() * 0.4 + "s";
    layer.appendChild(c);
  }
  setTimeout(() => { layer.classList.add("hidden"); layer.innerHTML = ""; }, 2800);
}

/* ------------------------------------------------------- Утилиты ---- */
function el(tag, cls, html) { const e = document.createElement(tag); if (cls) e.className = cls; if (html != null) e.innerHTML = html; return e; }
function clear() { stageEl.innerHTML = ""; }
function isVowel(ch) { return VOWELS.includes(ch); }
function accent(syl) {           // ударение: ставим ´ над первой гласной слога
  for (let i = 0; i < syl.length; i++) if (isVowel(syl[i])) return syl.slice(0, i + 1) + "́" + syl.slice(i + 1);
  return syl;
}

/* ------------------------------------------------ Профили ---- */
function profileScreen() {
  hud.classList.add("hidden"); currentRepeat = null; clear();
  stageEl.appendChild(el("h1", "title", "Кто играет?"));
  const list = el("div", "path");
  loadProfiles().forEach((name) => {
    const n = el("div", "node open");
    n.appendChild(el("div", "node-icon", "👤"));
    n.appendChild(el("div", "node-title", name));
    n.onclick = () => selectProfile(name);
    list.appendChild(n);
  });
  const add = el("div", "node open");
  add.appendChild(el("div", "node-icon", "➕"));
  add.appendChild(el("div", "node-title", "Новый игрок"));
  add.onclick = newPlayer;
  list.appendChild(add);
  stageEl.appendChild(list);
}
function newPlayer() {
  clear();
  stageEl.appendChild(el("div", "title", "Как тебя зовут?"));
  const inp = document.createElement("input");
  inp.className = "name-input"; inp.maxLength = 12; inp.autocomplete = "off";
  stageEl.appendChild(inp);
  const go = el("button", "big-action next", "✅");
  const save = () => {
    const name = (inp.value || "").trim() || "Игрок";
    const ps = loadProfiles(); if (!ps.includes(name)) { ps.push(name); saveProfiles(ps); }
    selectProfile(name);
  };
  go.onclick = save;
  inp.addEventListener("keydown", (e) => { if (e.key === "Enter") save(); });
  stageEl.appendChild(go);
  setTimeout(() => inp.focus(), 50);
}
function lessonById(id) { return CUR.lessons.find((l) => l.id === id); }
function selectProfile(name) {
  currentProfile = name; PROGRESS = loadProgress(); starCountEl.textContent = PROGRESS.stars;
  if (!PROGRESS.placementDone) { startScreen(); return; }
  hud.classList.remove("hidden");
  if (PROGRESS.lastLesson && lessonById(PROGRESS.lastLesson)) reviewPrompt();
  else home();
}
async function reviewPrompt() {
  clear(); repeatBtn.classList.add("hidden"); homeBtn.classList.add("hidden"); setProgressBar();
  const last = lessonById(PROGRESS.lastLesson);
  stageEl.appendChild(el("div", null, `<div style="font-size:90px">🦉</div>`));
  stageEl.appendChild(el("div", "title", "Повторим прошлое задание?"));
  stageEl.appendChild(el("div", "title", last.title));
  const row = el("div", "actions");
  const yes = el("button", "big-action next", "✅ Да"); yes.onclick = () => openLesson(last);
  const no = el("button", "big-action", "🏠 Нет"); no.onclick = () => home();
  row.appendChild(yes); row.appendChild(no);
  stageEl.appendChild(row);
  await speak("С возвращением! Хочешь повторить прошлый урок?");
}

/* ------------------------------------------------ Старт/приветствие ---- */
function startScreen() {
  hud.classList.add("hidden"); clear();
  stageEl.appendChild(el("h1", "title", "Букварёнок"));
  const big = el("button", "play-big", "▶");
  stageEl.appendChild(big);
  stageEl.appendChild(el("div", "title", "Нажми, чтобы начать"));
  let used = false;
  big.onclick = async () => {
    if (used) return; used = true; big.disabled = true;
    hud.classList.remove("hidden");
    await speak("Привет! Я совёнок Сава. Давай учиться читать. Это будет весело!");
    levelScreen();                                   // родитель выбирает уровень -> меню
  };
}

/* -------- Выбор уровня родителем: открывает разделы 1..level -------- */
function levelScreen() {
  LESSON = null; currentRepeat = null;
  clear(); hud.classList.remove("hidden"); repeatBtn.classList.add("hidden"); homeBtn.classList.add("hidden");
  stageEl.appendChild(el("div", null, `<div style="font-size:64px">🦉</div>`));
  stageEl.appendChild(el("div", "title", "Уровень ребёнка"));
  stageEl.appendChild(el("div", "example-cap", "Выбор для взрослого — откроет нужные разделы"));
  const list = el("div", "path");
  [["Не знает буквы", "🔤", 1, "только «Буквы»"],
   ["Знает буквы", "🧩", 2, "«Буквы» и «Слоги»"],
   ["Читает по слогам", "📖", 3, "все разделы"]].forEach(([t, ic, ch, sub]) => {
    const n = el("div", "node open");
    n.appendChild(el("div", "node-icon", ic));
    const col = el("div", "node-col");
    col.appendChild(el("div", "node-title", t));
    col.appendChild(el("div", "node-sub", sub));
    n.appendChild(col);
    n.onclick = () => setLevel(ch);
    list.appendChild(n);
  });
  stageEl.appendChild(list);
  speak("Выбери уровень ребёнка.");
}
function setLevel(ch) {
  PROGRESS.level = ch;              // открыты разделы с 1 по ch включительно
  PROGRESS.placementDone = true;
  saveProgress(); home();
}
function currentLevel() { return 99; }   // все разделы всегда открыты, замков нет

/* ------------------------------------------------- Главное меню ---- */
// Главное меню — 3 карточки-раздела.
function home() {
  cancelMic();
  LESSON = null; currentRepeat = null;
  hud.classList.remove("hidden"); repeatBtn.classList.add("hidden"); homeBtn.classList.add("hidden"); setProgressBar();
  starCountEl.textContent = PROGRESS.stars;
  clear();
  const bar = el("div", "player-bar");
  bar.appendChild(el("span", "player-name", "👤 " + currentProfile));
  const lv = el("button", "mini-btn", "Уровень"); lv.onclick = levelScreen; bar.appendChild(lv);
  const sw = el("button", "mini-btn", "Игрок"); sw.onclick = profileScreen; bar.appendChild(sw);
  stageEl.appendChild(bar);
  stageEl.appendChild(el("div", "title", "Выбери раздел"));
  const chapters = CUR.chapters || {};
  const icons = { "1": "📘", "2": "🧩", "3": "📖", "4": "👁️" };
  const grid = el("div", "path");
  Object.keys(chapters).forEach((ch) => {
    const list = CUR.lessons.filter((l) => String(l.chapter) === String(ch));
    const done = list.filter((l) => PROGRESS.done[l.id]).length;
    const locked = Number(ch) > currentLevel();
    const node = el("div", "node " + (locked ? "locked" : "open"));
    node.appendChild(el("div", "node-icon", locked ? "🔒" : (icons[ch] || "📚")));
    const col = el("div", "node-col");
    col.appendChild(el("div", "node-title", chapters[ch]));
    col.appendChild(el("div", "node-sub", locked ? "открой в «Уровень»" : (done + " из " + list.length + " пройдено")));
    node.appendChild(col);
    node.onclick = () => { if (locked) { node.classList.add("shake"); setTimeout(() => node.classList.remove("shake"), 450); } else sectionScreen(ch); };
    grid.appendChild(node);
  });
  stageEl.appendChild(grid);
  stageEl.appendChild(el("div", "ver", "версия " + VERSION));
}
// Экран раздела — список его уроков с замками; 🏠 — назад в меню.
function sectionScreen(ch) {
  cancelMic();
  LESSON = null; currentRepeat = null;
  hud.classList.remove("hidden"); repeatBtn.classList.add("hidden"); homeBtn.classList.remove("hidden"); setProgressBar();
  clear();
  stageEl.appendChild(el("div", "title", (CUR.chapters || {})[ch] || ""));
  const path = el("div", "path");
  let curMarked = false;
  CUR.lessons.forEach((les, idx) => {
    if (String(les.chapter) !== String(ch)) return;
    const done = !!PROGRESS.done[les.id];
    const open = Number(ch) <= currentLevel();   // раздел открыт целиком, если в пределах уровня
    let cls = done ? "done" : open ? "open" : "locked";
    if (open && !done && !curMarked) { cls += " current"; curMarked = true; }
    const node = el("div", "node " + cls);
    node.appendChild(el("div", "node-icon", done ? "✅" : open ? les.icon : "🔒"));
    node.appendChild(el("div", "node-title", les.title));
    node.onclick = () => {
      if (open) openLesson(les);
      else { node.classList.add("shake"); setTimeout(() => node.classList.remove("shake"), 450); }
    };
    path.appendChild(node);
  });
  stageEl.appendChild(path);
}

/* ---------------------------------------------------- Урок ---- */
function openLesson(les) { LESSON = les; itemIndex = 0; runIntroThenItem(); }
async function runIntroThenItem() {
  clear(); repeatBtn.classList.remove("hidden"); homeBtn.classList.remove("hidden");
  stageEl.appendChild(el("div", "title", LESSON.title));
  warmUpMic();                                   // прогреть распознавание, пока звучит вступление
  if (LESSON.intro) await speak(LESSON.intro);
  renderItem();
}
function nextItem() { itemIndex += 1; if (itemIndex >= LESSON.items.length) lessonComplete(); else renderItem(); }
function renderItem() {
  cancelMic();                                  // новое задание — микрофон должен быть выключен
  const it = LESSON.items[itemIndex];
  if (it.kind === "word") return renderWordRepeat(it);   // доп. слово на букву (согласные)
  if (it.kind === "info") return renderInfo(it);         // ь / ъ — не звучат
  if (LESSON.type === "letters") renderLetter(it);
  else if (LESSON.type === "syllables") renderSyllable(it);
  else if (LESSON.type === "words") renderWord(it);
  else if (LESSON.type === "fluency") renderFluency(it);
  else if (LESSON.type === "read") renderRead(it);       // раздел 4: ребёнок читает сам
  else if (LESSON.type === "game") renderGame(it);
}
async function lessonComplete() {
  const ch = LESSON.chapter;
  PROGRESS.done[LESSON.id] = true; PROGRESS.lastLesson = LESSON.id; saveProgress(); setProgressBar();
  sound("success"); confetti();
  const r = el("div", "big-reward", "🏆"); document.body.appendChild(r);
  await speak("Урок пройден!");
  r.remove(); sectionScreen(ch);        // назад в раздел, к следующему уроку
}

function actionsRow({ onHear, onNext, expect }) {
  const row = el("div", "actions");
  const hear = el("button", "big-action hear", "🔊"); hear.onclick = onHear; row.appendChild(hear);
  const mic = el("button", "big-action mic", "🎤");
  let tries = 0;
  mic.onclick = async () => {
    if (mic.disabled) return; mic.disabled = true;
    const res = await recognizeSpeech(mic);
    mic.disabled = false;
    tries += 1;
    if (res.matches.length && matchSpeech(res.matches, expect)) {   // услышали ПРАВИЛЬНУЮ букву
      await speak("Я тебя услышал! Умница!"); sound("ding"); addStar(); onNext();
    } else if (tries >= 3) {               // три попытки — не мучаем, дальше (без «верно», без звезды)
      await speak("Молодец, что стараешься! Идём дальше."); onNext();
    } else if (res.spoke) {                // что-то сказала, но не ту букву
      await speak("Почти! Послушай ещё разок и повтори."); if (onHear) await onHear();
    } else {                               // звука не услышали
      await speak("Попробуй ещё разок.");
    }
  };
  row.appendChild(mic);
  // Стрелки пропуска нет и микрофон сам не включается — ребёнок жмёт 🎤, когда
  // готов. Дальше ведёт только 🎤: услышал верно, либо после 3-й попытки.
  return row;
}

async function renderLetter(it) {
  clear();
  const vowel = isVowel(it.letter) && (it.say || "").trim().length === 1;
  const card = el("div", "letter-card " + (vowel ? "vowel" : "cons"));
  card.appendChild(el("div", "emoji", it.image || ""));
  card.appendChild(el("div", null, it.letter));
  stageEl.appendChild(card);
  let hint, expect;
  if (vowel) {
    // Гласная: ребёнок читает (поёт) её САМ. 🔊 — подсказка (звук + слово-пример).
    expect = it.say;
    hint = async () => {
      if (it.hint) await speak(it.hint);
      await play(ttsURL(it.say));
      if (it.example) { await speak("Как в слове:"); await play(ttsURL(it.example)); }
    };
    if (it.example) stageEl.appendChild(el("div", "example-cap", "как в слове « " + it.example + " »"));
  } else {
    // Согласная: ребёнок читает СЛОВО сам. 🔊 — подсказка.
    const word = it.repeat || it.example || it.say;
    expect = word;
    hint = async () => { if (it.hint) await speak(it.hint); await speak("Как в слове:"); await play(ttsURL(word)); };
    stageEl.appendChild(el("div", "example-cap", "прочитай слово: « " + word + " »"));
  }
  card.onclick = hint;
  stageEl.appendChild(actionsRow({ onHear: hint, onNext: nextItem, expect }));
  currentRepeat = () => speak("Нажми микрофончик и читай.");
  // Сава НЕ проговаривает букву/слово заранее — ребёнок читает сам, 🔊 если застрял (просьба Дениса).
  await speak("Нажми микрофончик и читай.");
}

/* Доп. слово на изучаемую букву: показываем картинку, ребёнок повторяет СЛОВО. */
async function renderWordRepeat(it) {
  clear();
  const card = el("div", "letter-card word-card");
  card.appendChild(el("div", "emoji", it.image || "🔤"));
  const say = () => play(ttsURL(it.say));   // 🔊 — подсказка, если застрял
  card.onclick = say;
  stageEl.appendChild(card);
  stageEl.appendChild(el("div", "example-cap", "прочитай слово: « " + it.say + " »"));
  stageEl.appendChild(actionsRow({ onHear: say, onNext: nextItem, expect: it.repeat || it.say }));
  currentRepeat = () => speak("Нажми микрофончик и читай.");
  // Ребёнок читает слово сам, Сава не проговаривает заранее (просьба Дениса).
  await speak("Нажми микрофончик и читай.");
}

/* Хитрые знаки Ь/Ъ — не звучат. Показываем, объясняем, кнопка ✅ — дальше. */
async function renderInfo(it) {
  clear();
  const card = el("div", "letter-card cons");
  card.appendChild(el("div", "emoji", it.image || "🤫"));
  card.appendChild(el("div", null, it.letter));
  const tell = () => speak(it.hint);
  card.onclick = tell;
  stageEl.appendChild(card);
  const row = el("div", "actions");
  const ok = el("button", "big-action next", "✅"); ok.onclick = nextItem;
  row.appendChild(ok);
  stageEl.appendChild(row);
  currentRepeat = tell;
  if (it.hint) await tell();
}

async function renderSyllable(it) {
  clear();
  stageEl.appendChild(el("div", "title", "Читаем слог"));
  const m = el("div", "merge");
  const g1 = el("div", "glyph c", it.letters[0]);
  const g2 = el("div", "glyph v", it.letters[1]);
  m.appendChild(g1); m.appendChild(el("div", "arrow", "➡")); m.appendChild(g2);
  stageEl.appendChild(m);
  const playMerge = async () => {                   // 🔊 — подсказка: натуральный слог (без «скрипа»)
    m.classList.add("merged");
    await play(ttsURL(it.say));
    await new Promise((r) => setTimeout(r, 450)); await play(ttsURL(it.say));
    setTimeout(() => m.classList.remove("merged"), 100);
  };
  stageEl.appendChild(actionsRow({ onHear: playMerge, onNext: nextItem, expect: it.say }));
  currentRepeat = () => speak("Нажми микрофончик и читай.");
  // Ребёнок читает слог сам, Сава не проговаривает заранее (просьба Дениса).
  await speak("Нажми микрофончик и читай.");
}

async function renderWord(it) {
  clear();
  if (it.image) stageEl.appendChild(el("div", null, `<div style="font-size:84px">${it.image}</div>`));
  const w = el("div", "word");
  it.syllables.forEach((s) => w.appendChild(el("div", "syl", s)));
  stageEl.appendChild(w);
  const playWord = async () => { for (const s of it.syllables) await play(ttsURL(s)); await play(ttsURL(it.say)); };  // 🔊 — подсказка, если застрял
  stageEl.appendChild(actionsRow({ onHear: playWord, expect: it.say, onNext: async () => { if (it.praise) await speak(it.praise); nextItem(); } }));
  currentRepeat = () => speak("Нажми микрофончик и читай.");
  // Сава НЕ читает слово за ребёнка — ребёнок читает сам и жмёт 🎤 (просьба Дениса).
  await speak("Нажми микрофончик и читай.");
}

/* -------- Стадия 2: беглость по Узоровой (слоги чертами + ударение) -------- */
function fluencyWords(it) { return it.words ? it.words : [{ syll: it.syll, stress: it.stress }]; }
function renderFluency(it) {
  clear();
  if (it.image) stageEl.appendChild(el("div", null, `<div style="font-size:72px">${it.image}</div>`));
  const line = el("div", "fluency");
  const words = fluencyWords(it);
  words.forEach((wd, wi) => {
    const wspan = el("span", "f-word");
    wd.syll.forEach((s, si) => {
      if (si > 0) wspan.appendChild(el("span", "bar", "|"));
      wspan.appendChild(el("span", "f-syl" + (si === wd.stress ? " stress" : ""), si === wd.stress ? accent(s) : s));
    });
    line.appendChild(wspan);
    if (wi < words.length - 1) line.appendChild(el("span", "f-space", " "));
  });
  stageEl.appendChild(line);
  const sylls = words.reduce((a, wd) => a.concat(wd.syll), []);
  const playFlu = async () => { for (const s of sylls) await play(ttsURL(s)); await play(ttsURL(it.say)); };  // 🔊 — подсказка, если застрял
  stageEl.appendChild(actionsRow({ onHear: playFlu, onNext: nextItem, expect: it.say }));
  currentRepeat = () => speak("Нажми микрофончик и читай.");
  // Ребёнок читает сам, Сава не проговаривает слово заранее (просьба Дениса).
  (async () => { await speak("Нажми микрофончик и читай."); })();
}

/* -------- Раздел 4: «Читаю сам» — Сава НЕ проговаривает, ребёнок читает сам -------- */
function renderRead(it) {
  clear();
  if (it.image) stageEl.appendChild(el("div", null, `<div style="font-size:72px">${it.image}</div>`));
  const line = el("div", "fluency");
  const words = fluencyWords(it);
  words.forEach((wd, wi) => {
    const wspan = el("span", "f-word");
    if (it.whole) {                                 // слово целиком, без черточек — сложнее
      wspan.appendChild(el("span", "f-syl", wd.syll.join("")));
    } else {
      wd.syll.forEach((s, si) => {
        if (si > 0) wspan.appendChild(el("span", "bar", "|"));
        wspan.appendChild(el("span", "f-syl", s));
      });
    }
    line.appendChild(wspan);
    if (wi < words.length - 1) line.appendChild(el("span", "f-space", " "));
  });
  stageEl.appendChild(line);
  const sylls = words.reduce((a, wd) => a.concat(wd.syll), []);
  // 🔊 остаётся как подсказка «если застрял», но САМ звук НЕ играем.
  const playFlu = async () => { for (const s of sylls) await play(ttsURL(s)); await play(ttsURL(it.say)); };
  stageEl.appendChild(actionsRow({ onHear: playFlu, onNext: nextItem, expect: it.say }));
  currentRepeat = () => speak("Нажми микрофончик и читай.");
  (async () => { await speak("Нажми микрофончик и читай."); })();
}

/* -------- Мини-игры -------- */
function shuffle(a) { a = a.slice(); for (let i = a.length - 1; i > 0; i--) { const j = Math.floor(Math.random() * (i + 1)); [a[i], a[j]] = [a[j], a[i]]; } return a; }
function renderGame(it) { if (LESSON.game === "build") renderBuild(it); else renderPick(it); }

/* «Поймай букву/слог»: слышишь звук — жмёшь нужную карточку. */
async function renderPick(it) {
  clear();
  stageEl.appendChild(el("div", "title", "🎯 Нажми, что слышишь"));
  const row = el("div", "card-row");
  it.choices.forEach((ch) => {
    const card = el("div", "letter-card", ch);
    card.onclick = async () => {
      if (ch === it.target) {
        card.classList.add("right"); sound("ding"); addStar();
        await speak("Верно!"); nextItem();
      } else {
        card.classList.add("wrong"); setTimeout(() => card.classList.remove("wrong"), 450);
        await speak("Попробуй ещё разок."); await play(ttsURL(it.say));
      }
    };
    row.appendChild(card);
  });
  stageEl.appendChild(row);
  currentRepeat = () => play(ttsURL(it.say));
  await play(ttsURL(it.say));
}

/* «Собери слово»: выложи слоги по порядку. */
async function renderBuild(it) {
  clear();
  if (it.image) stageEl.appendChild(el("div", null, `<div style="font-size:70px">${it.image}</div>`));
  const slots = el("div", "word");
  const slotEls = it.syll.map(() => { const s = el("div", "syl slot", "?"); slots.appendChild(s); return s; });
  stageEl.appendChild(slots);
  const tiles = el("div", "card-row");
  let next = 0;
  shuffle(it.syll.map((s, i) => ({ s, i }))).forEach(({ s }) => {
    const t = el("div", "letter-card syl-tile", s.toUpperCase());
    t.onclick = async () => {
      if (t.classList.contains("used")) return;
      if (s === it.syll[next]) {
        slotEls[next].textContent = s.toUpperCase(); slotEls[next].classList.add("filled");
        t.classList.add("used"); sound("ding"); await play(ttsURL(s)); next += 1;
        if (next >= it.syll.length) { addStar(); await play(ttsURL(it.say)); await speak("Молодец!"); nextItem(); }
      } else {
        t.classList.add("wrong"); setTimeout(() => t.classList.remove("wrong"), 450);
        await play(ttsURL(it.syll[next]));   // подсказка: какой слог нужен
      }
    };
    tiles.appendChild(t);
  });
  stageEl.appendChild(tiles);
  currentRepeat = () => play(ttsURL(it.say));
  await play(ttsURL(it.say));
}

/* ------------------------------------------------------- Boot ---- */
(async function boot() {
  try { MANIFEST = await (await fetch("audio/manifest.json")).json(); } catch (e) { MANIFEST = {}; }
  try { CUR = await (await fetch("curriculum.json")).json(); } catch (e) { CUR = await (await fetch("/api/curriculum")).json(); }
  profileScreen();
})();
