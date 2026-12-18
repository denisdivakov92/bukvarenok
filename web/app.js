/* Букварёнок — детский движок чтения. Всё управляется голосом и крупными иконками:
   ребёнок ещё не читает, поэтому каждая инструкция проговаривается вслух. */

const stageEl = document.getElementById("stage");
const hud = document.getElementById("hud");
const player = document.getElementById("player");
const starCountEl = document.getElementById("star-count");

let CUR = null;
let stars = 0;
let known = new Set();     // буквы, узнанные на проверке уровня
let si = 0, ii = 0;        // индекс этапа / элемента
let lastSpoken = "";       // для кнопки «повторить»

/* Пул похвалы (у каждой фразы есть предрендеренный клип). */
const PRAISE = ["Молодец!", "Здорово!", "Умница!", "Супер!", "Отлично получилось!",
  "Вот это да!", "Ты справился!", "Как хорошо!", "Браво!", "Ура!"];

/* ----------------------------------------------------------- Звук ---- */
let MANIFEST = {};  // текст -> путь к предрендеренному аудио (офлайн, голос Piper)

/* Озвучка: сначала готовый файл из манифеста (Android/офлайн), иначе — живой
   синтез через сервер (удобно в dev, когда контент ещё меняется). */
function ttsURL(text) {
  const f = MANIFEST[(text || "").trim()];
  return f ? f : "/api/tts?text=" + encodeURIComponent(text);
}

function play(url) {
  return new Promise((res) => {
    try { player.pause(); } catch (e) {}
    player.src = url;
    const done = () => { player.onended = null; player.onerror = null; res(); };
    player.onended = done; player.onerror = done;
    player.play().catch(done);
  });
}
async function speak(text) { lastSpoken = text; await play(ttsURL(text)); }

document.getElementById("btn-repeat").onclick = () => { if (lastSpoken) play(ttsURL(lastSpoken)); };
document.getElementById("mascot").onclick = () => { if (lastSpoken) play(ttsURL(lastSpoken)); };

/* ------------------------------------------------- Запись голоса ---- */
let mediaStream = null;
async function getStream() {
  if (mediaStream) return mediaStream;
  try { mediaStream = await navigator.mediaDevices.getUserMedia({ audio: true }); }
  catch (e) { mediaStream = null; }
  return mediaStream;
}

/* tap -> старт записи, авто-стоп через 3.5 с или повторный tap. Режим мягкий:
   что бы ни распозналось, ребёнка хвалим и не блокируем.
   Android — нативное распознавание (плагин); dev — запись + сервер Whisper;
   фолбэк — просто запись (анимация), результат «не распознано». */
async function recordOnce(btn) {
  const SR = window.Capacitor && window.Capacitor.Plugins && window.Capacitor.Plugins.SpeechRecognition;
  if (SR) {
    try {
      if (SR.requestPermissions) await SR.requestPermissions();
      btn.classList.add("recording");
      const res = await SR.start({ language: "ru-RU", maxResults: 1, partialResults: false, popup: false });
      btn.classList.remove("recording");
      const text = (res && res.matches && res.matches[0]) || "";
      return { text, spoke: !!text };
    } catch (e) { btn.classList.remove("recording"); return { text: "", spoke: false }; }
  }
  if (window.Capacitor) {  // Android без плагина распознавания — мягкий фолбэк
    btn.classList.add("recording");
    await new Promise((r) => setTimeout(r, 1200));
    btn.classList.remove("recording");
    return { text: "", spoke: false };
  }
  return new Promise(async (resolve) => {
    const stream = await getStream();
    if (!stream) { resolve({ text: "", spoke: false, noMic: true }); return; }
    const rec = new MediaRecorder(stream);
    const chunks = [];
    rec.ondataavailable = (e) => { if (e.data.size) chunks.push(e.data); };
    rec.onstop = async () => {
      btn.classList.remove("recording");
      const blob = new Blob(chunks, { type: chunks[0]?.type || "audio/webm" });
      try {
        const r = await fetch("/api/listen", { method: "POST", body: blob });
        resolve(await r.json());
      } catch (e) { resolve({ text: "", spoke: false }); }
    };
    btn.classList.add("recording");
    rec.start();
    const stop = () => { if (rec.state !== "inactive") rec.stop(); btn.onclick = null; };
    btn.onclick = stop;
    setTimeout(stop, 3500);
  });
}

/* --------------------------------------------------- Геймификация ---- */
function addStar() {
  stars += 1; starCountEl.textContent = stars;
  starCountEl.parentElement.animate(
    [{ transform: "scale(1)" }, { transform: "scale(1.3)" }, { transform: "scale(1)" }], { duration: 400 });
}
const COLORS = ["#ff6b6b", "#ffd166", "#4ec16e", "#4d96ff", "#ff7aa2", "#a06bff"];
function confetti() {
  const layer = document.getElementById("celebrate");
  layer.classList.remove("hidden"); layer.innerHTML = "";
  for (let i = 0; i < 60; i++) {
    const c = document.createElement("div");
    c.className = "confetti";
    c.style.left = Math.random() * 100 + "vw";
    c.style.background = COLORS[i % COLORS.length];
    c.style.animationDuration = 1.2 + Math.random() * 1.3 + "s";
    c.style.animationDelay = Math.random() * 0.4 + "s";
    layer.appendChild(c);
  }
  setTimeout(() => { layer.classList.add("hidden"); layer.innerHTML = ""; }, 2600);
}
async function reward(emoji) {
  confetti();
  const r = document.createElement("div"); r.className = "big-reward"; r.textContent = emoji || "⭐";
  document.body.appendChild(r);
  await speak(PRAISE[Math.floor(Math.random() * PRAISE.length)]);
  r.remove();
}

/* ------------------------------------------------------- Экраны ---- */
function clear() { stageEl.innerHTML = ""; }
function el(tag, cls, html) { const e = document.createElement(tag); if (cls) e.className = cls; if (html != null) e.innerHTML = html; return e; }

function welcome() {
  hud.classList.add("hidden");
  clear();
  stageEl.appendChild(el("h1", "title", "Букварёнок"));
  const big = el("button", "play-big", "▶");
  stageEl.appendChild(big);
  stageEl.appendChild(el("div", "title", "Нажми, чтобы начать"));
  big.onclick = async () => {
    hud.classList.remove("hidden");
    await speak("Привет! Я совёнок Филя. Давай учиться читать. Это будет весело!");
    startAssessment();
  };
}

/* -------- Проверка уровня -------- */
let aIdx = 0;
function startAssessment() { aIdx = 0; known = new Set(); nextAssess(); }

async function nextAssess() {
  const A = CUR.assessment;
  if (aIdx === 0) await speak(A.prompt_intro);
  if (aIdx >= A.rounds.length) { finishAssessment(); return; }
  const round = A.rounds[aIdx];
  clear();
  stageEl.appendChild(el("div", "title", "🔎 Найди букву, которую слышишь"));
  const row = el("div", "card-row");
  round.choices.forEach((ch) => {
    const card = el("div", "letter-card", ch);
    card.onclick = async () => {
      if (ch === round.target) {
        card.classList.add("right");
        known.add(round.target);
        addStar();
        await speak("Верно!");
        aIdx += 1; nextAssess();
      } else {
        card.classList.add("wrong");
        setTimeout(() => card.classList.remove("wrong"), 450);
        await speak("Попробуй ещё разок.");
        await play(ttsURL(round.say));
      }
    };
    row.appendChild(card);
  });
  stageEl.appendChild(row);
  await play(ttsURL(round.say));
}

function finishAssessment() {
  const vowels = ["А", "У", "О", "И"];
  const knowsVowels = vowels.every((v) => known.has(v));
  const knowsM = known.has("М");
  if (knowsVowels && knowsM) si = 2;        // сразу слоги
  else if (knowsVowels) si = 1;             // согласный М
  else si = 0;                              // с нуля — гласные
  ii = 0;
  runStage();
}

/* -------- Этапы и элементы -------- */
async function runStage() {
  if (si >= CUR.stages.length) { finishAll(); return; }
  const stage = CUR.stages[si];
  if (ii === 0) {
    clear();
    stageEl.appendChild(el("div", "title", stage.title));
    await speak(stage.intro);
  }
  nextItem();
}

function stageComplete() {
  reward("🏆");
  setTimeout(() => { si += 1; ii = 0; runStage(); }, 2600);
}

function nextItem() {
  const stage = CUR.stages[si];
  if (ii >= stage.items.length) { stageComplete(); return; }
  const item = stage.items[ii];
  if (item.type === "letter") renderLetter(item);
  else if (item.type === "syllable") renderSyllable(item);
  else if (item.type === "word") renderWord(item);
}

function actionsRow({ onHear, onMic, onNext }) {
  const row = el("div", "actions");
  const hear = el("button", "big-action hear", "🔊"); hear.onclick = onHear; row.appendChild(hear);
  const mic = el("button", "big-action mic", "🎤");
  mic.onclick = async () => {
    const res = await recordOnce(mic);
    if (res.noMic) { await speak("Молодец, что прочитал вслух!"); }
    else if (res.spoke) { await speak("Я тебя услышала! Умница!"); }
    else { await speak("Попробуй сказать погромче. Молодец, что стараешься!"); }
    if (onMic) onMic(res);
  };
  row.appendChild(mic);
  const next = el("button", "big-action next", "➡️");
  next.onclick = () => { addStar(); onNext(); };
  row.appendChild(next);
  return row;
}

async function renderLetter(item) {
  clear();
  const isVowel = CUR.stages[si].id === "vowels";
  const card = el("div", "letter-card " + (isVowel ? "vowel" : "cons"));
  card.appendChild(el("div", "emoji", item.image || ""));
  card.appendChild(el("div", null, item.letter));
  card.onclick = () => play(ttsURL(item.say));
  stageEl.appendChild(card);
  stageEl.appendChild(actionsRow({
    onHear: () => play(ttsURL(item.say)),
    onNext: () => { ii += 1; nextItem(); },
  }));
  await speak(item.hint);
  await play(ttsURL(item.say));
}

async function renderSyllable(item) {
  clear();
  const m = el("div", "merge");
  const g1 = el("div", "glyph c", item.letters[0]);
  const arrow = el("div", "arrow", "➡");
  const g2 = el("div", "glyph v", item.letters[1]);
  m.appendChild(g1); m.appendChild(arrow); m.appendChild(g2);
  stageEl.appendChild(el("div", "title", "Читаем слог"));
  stageEl.appendChild(m);
  const playMerge = async () => {
    await play(ttsURL(item.merge[0]));
    await play(ttsURL(item.merge[1]));
    m.classList.add("merged");
    await play(ttsURL(item.say));
    setTimeout(() => m.classList.remove("merged"), 100);
  };
  stageEl.appendChild(actionsRow({
    onHear: playMerge,
    onNext: () => { ii += 1; nextItem(); },
  }));
  await speak("Тяни звук и беги ко второму.");
  await playMerge();
}

async function renderWord(item) {
  clear();
  stageEl.appendChild(el("div", "title", "Читаем слово по слогам"));
  const w = el("div", "word");
  item.syllables.forEach((s) => w.appendChild(el("div", "syl", s)));
  if (item.image) stageEl.appendChild(el("div", null, `<div style="font-size:90px">${item.image}</div>`));
  stageEl.appendChild(w);
  const playWord = async () => {
    for (const s of item.syllables) await play(ttsURL(s));
    await play(ttsURL(item.say));
  };
  stageEl.appendChild(actionsRow({
    onHear: playWord,
    onNext: async () => { if (item.praise) await speak(item.praise); ii += 1; nextItem(); },
  }));
  await speak("Прочитай по слогам.");
  await playWord();
}

async function finishAll() {
  clear();
  reward("🎉");
  stageEl.appendChild(el("div", "title", "Ура! На сегодня всё!"));
  stageEl.appendChild(el("div", null, `<div style="font-size:120px">🦉</div>`));
  const again = el("button", "play-big", "🔁"); again.onclick = () => startAssessment();
  stageEl.appendChild(again);
  await speak(`Ты сегодня настоящий молодец! Ты собрал ${stars} звёздочек. До встречи!`);
}

/* ------------------------------------------------------- Старт ---- */
async function loadJSON(primary, fallback) {
  try { return await (await fetch(primary)).json(); }
  catch (e) { return await (await fetch(fallback)).json(); }
}
(async function boot() {
  try { MANIFEST = await (await fetch("audio/manifest.json")).json(); }
  catch (e) { MANIFEST = {}; }  // нет манифеста -> живой синтез через сервер (dev)
  CUR = await loadJSON("curriculum.json", "/api/curriculum");
  welcome();
})();
