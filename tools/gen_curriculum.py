"""Генератор букваря. 4 раздела (chapter):
  1 Буквы   — знакомство с буквой; СОГЛАСНЫЕ повторяем СЛОВАМИ (не буквой!),
              гласные поём звуком.
  2 Слоги   — слияние букв в слог, чтение слогов.
  3 Читаем бегло — слова по слогам + предложения.
  4 Читаю сам — ребёнок уже умеет читать: слово/предложение показывается,
              Сава НЕ проговаривает — ребёнок читает сам (микрофон проверяет).

Уроки крупные (в ~4 раза больше заданий, чем в старых версиях). Контент — только
здесь; curriculum.json НЕ править руками. Озвучку добирает tools/render_audio.py
из полей say/example/repeat/merge/syll/syllables/words[].syll.

Запуск: .venv/bin/python tools/gen_curriculum.py
Отладка слогоделения: BUKVA_DEBUG=1 .venv/bin/python tools/gen_curriculum.py
"""
from __future__ import annotations
import json, os, random
from collections import Counter

random.seed(7)
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DEBUG = os.environ.get("BUKVA_DEBUG")

VOWELS_SIMPLE = ["а", "о", "у", "ы", "и", "э"]
VOWELS_IOT = ["е", "ё", "ю", "я"]
CONS_GROUPS = [["м", "с", "х"], ["р", "ш", "л"], ["н", "к", "т"],
               ["п", "з", "й"], ["г", "в", "д"], ["б", "ж", "ч"], ["ц", "ф", "щ"]]
CONS_ORDER = [c for g in CONS_GROUPS for c in g]
SIGNS = ["ь", "ъ"]
LONG = set("мслнрзвфхжшщ")
ALL_VOWELS = set("аоуыиэеёюя")
SEMI = set("йьъ")

# ---- Картинка-символ буквы (для интро гласных) ----
IMG = {"а": "🍉", "о": "☁️", "у": "🦆", "ы": "🧀", "и": "🪡", "э": "🔊",
       "е": "🌲", "ё": "🦔", "ю": "🪀", "я": "🍏",
       "ь": "🔇", "ъ": "🔇"}

# ---- Слова на каждую согласную: ребёнок ПОВТОРЯЕТ слово, а не букву ----
CONS_WORDS = {
    "м": [("мама", "👩"), ("мяч", "⚽"), ("мёд", "🍯"), ("мышка", "🐭")],
    "с": [("сок", "🧃"), ("собака", "🐕"), ("сыр", "🧀"), ("самолёт", "✈️")],
    "х": [("хлеб", "🍞"), ("хомяк", "🐹"), ("халат", "🥼"), ("хвост", "🦫")],
    "р": [("рыба", "🐟"), ("рука", "✋"), ("роза", "🌹"), ("ракета", "🚀")],
    "ш": [("шар", "🎈"), ("шуба", "🧥"), ("шапка", "🧢"), ("шишка", "🌰")],
    "л": [("луна", "🌙"), ("лиса", "🦊"), ("лампа", "💡"), ("лимон", "🍋")],
    "н": [("нос", "👃"), ("носок", "🧦"), ("нога", "🦵"), ("ножницы", "✂️")],
    "к": [("кот", "🐱"), ("книга", "📖"), ("корова", "🐄"), ("ключ", "🔑")],
    "т": [("торт", "🎂"), ("тигр", "🐯"), ("тыква", "🎃"), ("туча", "☁️")],
    "п": [("папа", "👨"), ("пила", "🪚"), ("панда", "🐼"), ("паук", "🕷️")],
    "з": [("зонт", "☂️"), ("замок", "🔒"), ("заяц", "🐰"), ("звезда", "⭐")],
    "й": [("чайка", "🐦"), ("майка", "👕"), ("зайка", "🐰"), ("лейка", "🚿")],
    "г": [("гусь", "🪿"), ("гриб", "🍄"), ("гора", "⛰️"), ("груша", "🍐")],
    "в": [("волк", "🐺"), ("вода", "💧"), ("ваза", "🏺"), ("ворона", "🐦‍⬛")],
    "д": [("дом", "🏠"), ("дрова", "🪵"), ("дыня", "🍈"), ("дерево", "🌳")],
    "б": [("банан", "🍌"), ("барабан", "🥁"), ("бабочка", "🦋"), ("булка", "🥖")],
    "ж": [("жук", "🪲"), ("жираф", "🦒"), ("жаба", "🐸"), ("жёлудь", "🌰")],
    "ч": [("часы", "⏰"), ("чайник", "🫖"), ("чашка", "🍵"), ("черепаха", "🐢")],
    "ц": [("цветок", "🌼"), ("цыплёнок", "🐤"), ("цирк", "🎪"), ("цапля", "🦩")],
    "ф": [("фонарик", "🔦"), ("флаг", "🚩"), ("фрукт", "🍎"), ("футбол", "⚽")],
    "щ": [("щётка", "🪥"), ("щенок", "🐶"), ("щука", "🐟"), ("щит", "🛡️")],
}
# ---- Слова-примеры для гласных (гласную ПОЁМ, слово только слушаем) ----
VOW_WORDS = {
    "а": [("арбуз", "🍉"), ("аист", "🦢"), ("азбука", "🔤")],
    "о": [("облако", "☁️"), ("осы", "🐝"), ("окно", "🪟")],
    "у": [("утка", "🦆"), ("ухо", "👂"), ("улитка", "🐌")],
    "ы": [("сыр", "🧀"), ("дым", "💨"), ("мышка", "🐭")],
    "и": [("иголка", "🪡"), ("ива", "🌿"), ("индюк", "🦃")],
    "э": [("эхо", "🔊"), ("этаж", "🏢"), ("экран", "📺")],
    "е": [("ель", "🌲"), ("енот", "🦝")],
    "ё": [("ёжик", "🦔"), ("ёлка", "🎄")],
    "ю": [("юла", "🪀"), ("юбка", "👗")],
    "я": [("яблоко", "🍏"), ("ягода", "🍓"), ("якорь", "⚓")],
}


# ======================= Слогоделение (авто) =======================
def syllabify(word):
    """Открытое слогоделение для букваря: один гласный на слог; одиночный
    согласный уходит к следующему слогу (ма-ма, ко-за), в стечении первый
    согласный остаётся (кош-ка, пал-ка); й/ь/ъ держатся за предыдущий слог."""
    word = word.lower()
    vpos = [i for i, c in enumerate(word) if c in ALL_VOWELS]
    if len(vpos) <= 1:
        return [word]
    sylls, start = [], 0
    for k in range(len(vpos) - 1):
        v, nv = vpos[k], vpos[k + 1]
        gap = word[v + 1:nv]            # согласные между гласными
        if len(gap) <= 1:
            cut = v + 1                 # открытый слог: согласный к следующему
        else:
            cut = v + 2                 # стечение: первый согласный остаётся
            while cut < nv and word[cut] in SEMI:
                cut += 1                # ь/ъ/й не начинают слог — тянем к текущему (боль-шой)
        sylls.append(word[start:cut])
        start = cut
    sylls.append(word[start:])
    return sylls


def _syll_of(sylls, idx):
    c = 0
    for i, s in enumerate(sylls):
        if idx < c + len(s):
            return i
        c += len(s)
    return len(sylls) - 1


def _first_vowel(word):
    for i, c in enumerate(word):
        if c in ALL_VOWELS:
            return i
    return 0


def word_entry(marked, emoji=""):
    """Разобрать размеченное слово в {syll, stress, say, image}.
    Разметка: '+' ПОСЛЕ ударной гласной ('коро+ва'). Односложные можно без '+'.
    Явные слоги — через '-' ('ко-ро+-ва'), иначе слогоделим автоматически."""
    if "-" in marked:
        m2 = marked.replace("-", "")
        sylls = marked.replace("+", "").split("-")
        word = "".join(sylls)
        sv = (m2.index("+") - 1) if "+" in m2 else _first_vowel(word)
    else:
        word = marked.replace("+", "")
        sylls = syllabify(word)
        sv = (marked.index("+") - 1) if "+" in marked else _first_vowel(word)
    stress = _syll_of(sylls, sv)
    if DEBUG:
        print("  ", word, "->", "-".join(sylls), "уд.", stress)
    return {"id": "w_" + word, "syll": sylls, "stress": stress, "say": word, "image": emoji}


def sent_entry(marked_words, emoji=""):
    """Предложение из размеченных слов -> item с words[] и полным say."""
    ws = [word_entry(m) for m in marked_words]
    say = " ".join(w["say"] for w in ws)
    return {"id": "s_" + say.replace(" ", "_"), "say": say, "image": emoji,
            "words": [{"syll": w["syll"], "stress": w["stress"]} for w in ws]}


# ======================= Элементы уроков =======================
def say_of(ch):
    if ch in ALL_VOWELS: return ch
    if ch == "ь": return "мягкий знак"
    if ch == "ъ": return "твёрдый знак"
    if ch == "й": return "й"
    return ch * 2 if ch in LONG else ch


def letter_item(ch):
    """Интро буквы. Гласная: поём звук + слово-пример. Согласная: ПОВТОРЯЕМ слово."""
    it = {"id": "L" + ch, "letter": ch.upper(), "kind": "letter", "say": say_of(ch)}
    if ch in ALL_VOWELS:                       # гласная — поём звук
        it["image"] = IMG.get(ch, "🔤")
        it["hint"] = f"Это гласная буква {ch.upper()}. Её можно петь: {ch}-{ch}-{ch}!"
        w = VOW_WORDS.get(ch)
        if w: it["example"] = w[0][0]
    else:                                      # согласная/й — повторяем СЛОВО, не букву
        w = CONS_WORDS.get(ch, [(EXAMPLE_FALLBACK, "🔤")])
        word, emoji = w[0]
        it["image"] = emoji
        it["example"] = word
        it["repeat"] = word                    # <-- ребёнок повторяет слово
        it["hint"] = f"Это буква {ch.upper()}."
    return it


EXAMPLE_FALLBACK = "дом"


def word_item(ch, word, emoji):
    """Доп. слово на ту же букву — ребёнок повторяет слово."""
    return {"id": "W_" + word, "kind": "word", "letter": ch.upper(),
            "say": word, "repeat": word, "image": emoji}


def info_item(ch):
    hint = ("Мягкий знак не звучит сам. Он делает звук перед собой мягким: как в слове «конь»."
            if ch == "ь" else
            "Твёрдый знак не звучит сам. Он разделяет буквы: как в слове «подъезд».")
    return {"id": "I" + ch, "kind": "info", "letter": ch.upper(), "image": "🤫", "hint": hint}


def choices3(target, pool):
    o = [c for c in pool if c != target]; random.shuffle(o)
    ch = [target.upper(), o[0].upper(), o[1].upper()]; random.shuffle(ch); return ch


def syl_vowels(c):
    if c in ("ч", "щ"): return ["а", "у", "и"]
    if c in ("ж", "ш"): return ["а", "о", "у", "и"]
    if c in ("к", "г", "х"): return ["а", "о", "у", "и"]
    if c == "ц": return ["а", "о", "у", "ы"]
    return ["а", "о", "у", "ы", "и"]


def pick_letter(c, pool): return {"say": say_of(c), "target": c.upper(), "choices": choices3(c, pool)}
def pick_syl(s, pool): return {"say": s, "target": s.upper(), "choices": choices3(s, pool)}
def syl_item(s): return {"id": "m" + s, "letters": [s[0].upper(), s[1].upper()], "say": s, "merge": [say_of(s[0]), s[1]]}
def chunk(lst, n): return [lst[i:i + n] for i in range(0, len(lst), n)]


def split_emoji(marked):
    """'ма+ма👩' -> ('ма+ма', '👩'). Слово — префикс из букв/+/-, остальное — эмодзи."""
    i = 0
    while i < len(marked) and (marked[i].isalpha() or marked[i] in "+-"):
        i += 1
    return marked[:i], marked[i:]


lessons = []
def add(lesson, chapter):
    lesson["chapter"] = chapter
    lessons.append(lesson)


# ================= Раздел 1: БУКВЫ =================
add({"id": "vowels1", "stage": 1, "type": "letters", "icon": "🎵", "title": "Гласные А О У",
     "intro": "Это гласные звуки. Их можно петь! Слушай и пой со мной.",
     "items": [letter_item(v) for v in ["а", "о", "у"]]}, 1)
add({"id": "vowels2", "stage": 1, "type": "letters", "icon": "🎶", "title": "Гласные Ы И Э",
     "intro": "Ещё гласные. Тяни звук как песенку.",
     "items": [letter_item(v) for v in ["ы", "и", "э"]]}, 1)
add({"id": "game_vowels", "stage": 1, "type": "game", "game": "pick", "icon": "🎯", "title": "Поймай гласную",
     "intro": "Игра! Нажми букву, которую услышишь.",
     "items": [pick_letter(v, VOWELS_SIMPLE) for v in VOWELS_SIMPLE] +
              [pick_letter(v, VOWELS_SIMPLE) for v in random.sample(VOWELS_SIMPLE, 4)]}, 1)
add({"id": "vowels_iot", "stage": 1, "type": "letters", "icon": "🎼", "title": "Хитрые гласные Е Ё Ю Я",
     "intro": "Эти гласные тоже поём: е, ё, ю, я.",
     "items": [letter_item(v) for v in VOWELS_IOT]}, 1)
ALLV = VOWELS_SIMPLE + VOWELS_IOT
add({"id": "game_vowels2", "stage": 1, "type": "game", "game": "pick", "icon": "🎯", "title": "Все гласные",
     "intro": "Нажми букву, которую услышишь.",
     "items": [pick_letter(v, ALLV) for v in random.sample(ALLV, 8)]}, 1)

learned = list(VOWELS_SIMPLE)
for idx, ch in enumerate(CONS_ORDER):
    words = CONS_WORDS[ch]
    # Урок буквы = интро (повтор 1-го слова) + остальные слова (по одному заданию).
    items = [letter_item(ch)] + [word_item(ch, w, e) for (w, e) in words[1:]]
    add({"id": f"let_{ch}", "stage": 1, "type": "letters", "icon": "🔤",
         "title": f"Буква {ch.upper()}",
         "intro": f"Новая буква {ch.upper()}. Слушай слова и повторяй за мной.",
         "items": items}, 1)
    learned.append(ch)
    # Игра «поймай букву» после каждой второй буквы (крупная — 6 раундов).
    if idx % 2 == 1 or idx == len(CONS_ORDER) - 1:
        pool = [c for c in learned if c not in ("ь", "ъ", "й")]
        rounds = random.sample(pool, min(6, len(pool)))
        add({"id": f"game_c{idx}", "stage": 1, "type": "game", "game": "pick", "icon": "🎯",
             "title": "Поймай букву", "intro": "Нажми букву, которую услышишь.",
             "items": [pick_letter(c, pool) for c in rounds]}, 1)
    # Большое повторение раз в ~7 букв.
    if idx in (6, 13, 20):
        pool = [c for c in learned if c not in ("ь", "ъ", "й")]
        add({"id": f"review_c{idx}", "stage": 1, "type": "game", "game": "pick", "icon": "🏅",
             "title": "Буквы вперемешку", "intro": "Повторяем буквы. Нажми, которую услышишь.",
             "items": [pick_letter(c, pool) for c in random.sample(pool, min(8, len(pool)))]}, 1)

add({"id": "signs", "stage": 1, "type": "letters", "icon": "🤫", "title": "Хитрые знаки Ь и Ъ",
     "intro": "Эти буквы не звучат, но очень важны. Послушай про них.",
     "items": [info_item(s) for s in SIGNS]}, 1)

# ================= Раздел 2: СЛОГИ =================
all_syl = []
for gi, group in enumerate(CONS_GROUPS):
    group_syl = []
    for c in group:
        if c == "й":
            continue
        vs = syl_vowels(c)
        items = [syl_item(c + v) for v in vs]
        group_syl += [c + v for v in vs]
        add({"id": f"syl_{c}", "stage": 1, "type": "syllables", "icon": "🧩",
             "title": f"Слоги с {c.upper()}",
             "intro": "Соединяем буквы в слог. Тяни первый звук и беги ко второму.",
             "items": items}, 2)
    all_syl += group_syl
    # Игра «поймай слог» — крупная (6 раундов).
    add({"id": f"game_s{gi}", "stage": 1, "type": "game", "game": "pick", "icon": "🎯",
         "title": "Поймай слог", "intro": "Нажми слог, который услышишь.",
         "items": [pick_syl(s, all_syl) for s in random.sample(group_syl, min(6, len(group_syl)))]}, 2)
    # Чтение слогов подряд — крупный лист (8 слогов).
    add({"id": f"mix_s{gi}", "stage": 1, "type": "syllables", "icon": "🔁",
         "title": "Читаем слоги", "intro": "Прочитай слоги подряд. Не спеши.",
         "items": [syl_item(s) for s in random.sample(all_syl, min(8, len(all_syl)))]}, 2)

# ================= Раздел 3: ЧИТАЕМ БЕГЛО =================
W2 = [
    "ма+ма👩", "па+па👨", "лиса+🦊", "ро+за🌹", "коза+🐐", "луна+🌙", "рука+✋", "шу+ба🧥",
    "ка+ша🍲", "ва+за🏺", "му+ха🪰", "нога+🦵", "вода+💧", "гора+⛰️", "пила+🪚", "ле+то☀️",
    "мо+ре🌊", "ры+ба🐟", "мы+ло🧼", "сова+🦉", "са+ни🛷", "ды+ня🍈", "зима+❄️", "но+ты🎵",
    "не+бо⛅", "окно+🪟", "кино+🎬", "нора+🕳️", "жа+ба🐸", "ко+ни🐴", "ра+ки🦞", "пе+ро🪶",
    "ту+ча☁️", "ды+мы💨", "ли+пы🌳", "ро+ты👄", "ва+та☁️", "де+ти🧒", "гу+бы👄",
    "ша+ры🎈", "цве+ты🌷", "пче+ла🐝", "весна+🌸", "страна+🌍", "лимо+н🍋", "ваго+н🚃",
    "пету+х🐓", "бато+н🥖", "гнездо+🪹", "ведро+🪣", "звезда+⭐", "грибы+🍄", "слоны+🐘",
    "ежи+🦔", "кусты+🌿", "ли+са🦊", "ко+сы💇", "ра+на🩹", "по+ле🌾",
]
W3 = [
    "мали+на🫐", "коро+на👑", "соро+ка🐦", "маши+на🚗", "соба+ка🐕", "коро+ва🐄", "воро+на🐦‍⬛",
    "я+года🍓", "молоко+🥛", "доро+га🛣️", "берё+за🌳", "ра+дуга🌈", "ба+бушка👵", "де+душка👴",
    "воро+та🚪", "боло+то🥾", "лопа+та🪏", "раке+та🚀", "колесо+🛞", "молото+к🔨", "кана+ва🕳️",
    "кури+ца🐔", "об+лако☁️", "сапоги+🥾", "кора+бль🚢", "воробе+й🐦",
    "помидо+р🍅", "огоро+д🌱", "парово+з🚂", "самова+р🫖", "бараба+н🥁", "карти+на🖼️",
    "коры+то🛁", "боти+нок🥾", "соба+ка🐕", "бере+т🧢", "воро+на🐦‍⬛", "кало+ша🥾",
]
flu_titles2 = ["Слова по слогам", "Читаем слова", "Больше слов", "Ещё слова", "Читаем сами"]
for i, ch in enumerate(chunk(W2, 8)):
    add({"id": f"flu2_{i}", "stage": 2, "type": "fluency", "icon": ["📖", "📗", "📘", "📓", "📔"][i % 5],
         "title": flu_titles2[i % len(flu_titles2)],
         "intro": "Читаем слова по слогам. Над ударным слогом — значок.",
         "items": [word_entry(*split_emoji(w)) for w in ch]}, 3)
    if i % 2 == 0:                               # между словами — игра «собери слово»
        build = random.sample(W2, 4)
        add({"id": f"game_build2_{i}", "stage": 2, "type": "game", "game": "build", "icon": "🧩",
             "title": "Собери слово", "intro": "Собери слово из слогов по порядку!",
             "items": [word_entry(*split_emoji(w)) for w in build]}, 3)
for i, ch in enumerate(chunk(W3, 7)):
    add({"id": f"flu3_{i}", "stage": 2, "type": "fluency", "icon": ["📙", "📕", "📒"][i % 3],
         "title": "Длинные слова", "intro": "Слова из трёх слогов. Читай по кусочкам.",
         "items": [word_entry(*split_emoji(w)) for w in ch]}, 3)
    build = random.sample(W3, 4)
    add({"id": f"game_build3_{i}", "stage": 2, "type": "game", "game": "build", "icon": "🧩",
         "title": "Собери длинное слово", "intro": "Собери слово из слогов по порядку!",
         "items": [word_entry(*split_emoji(w)) for w in build]}, 3)

SENTS = [
    (["ма+ма", "мы+ла", "ра+му"], "🪟"),
    (["у", "со+ни", "коса+"], "👧"),
    (["лиса+", "у", "но+ры"], "🦊"),
    (["ма+ма", "купи+ла", "мали+ну"], "🫐"),
    (["кот", "ла+кал", "молоко+"], "🥛"),
    (["раке+та", "лети+т", "на", "луну+"], "🚀"),
    (["у", "кота+", "у+сы"], "🐱"),
    (["коза+", "е+ла", "траву+"], "🐐"),
    (["сова+", "на", "сосне+"], "🦉"),
    (["ма+ма", "вари+ла", "ка+шу"], "🍲"),
    (["лиса+", "бежи+т", "по", "ле+су"], "🦊"),
    (["на", "лугу+", "пасла+сь", "коза+"], "🌾"),
    (["па+па", "чита+ет", "кни+гу"], "📖"),
    (["ко+шка", "пьёт", "молоко+"], "🐱"),
    (["ры+ба", "плывё+т", "в", "реке+"], "🐟"),
    (["де+ти", "игра+ют", "в", "мяч"], "⚽"),
    (["ко+шка", "пойма+ла", "мы+шку"], "🐭"),
    (["волк", "живё+т", "в", "лесу+"], "🐺"),
    (["ба+бочка", "се+ла", "на", "цвето+к"], "🦋"),
    (["ми+ша", "пьёт", "сок"], "🧃"),
    (["дождь", "идё+т", "весь", "день"], "🌧️"),
    (["ле+том", "о+чень", "жа+рко"], "🌞"),
    (["зимо+й", "бе+лый", "снег"], "❄️"),
    (["у", "нас", "но+вый", "дом"], "🏠"),
    (["гу+си", "ходи+ли", "на", "луг"], "🪿"),
    (["ко+ля", "ло+вит", "ры+бу"], "🎣"),
    (["са+ша", "ел", "ка+шу"], "🥣"),
    (["ту+чи", "закры+ли", "со+лнце"], "☁️"),
]
for i, ch in enumerate(chunk(SENTS, 4)):
    add({"id": f"sent_{i}", "stage": 2, "type": "fluency", "icon": "📚",
         "title": "Читаем предложения", "intro": "Читаем предложение по слогам, потом слитно.",
         "items": [sent_entry(w, e) for (w, e) in ch]}, 3)

# ================= Раздел 4: ЧИТАЮ САМ =================
# Сава НЕ проговаривает слово — ребёнок читает сам, микрофон проверяет.
R_WORDS = W2 + W3
for i, ch in enumerate(chunk(R_WORDS, 8)):
    items = [word_entry(*split_emoji(w)) for w in ch]
    for it in items:
        it["whole"] = True                       # показываем слово целиком, без черточек
    add({"id": f"read_w{i}", "stage": 3, "type": "read", "icon": "👁️",
         "title": "Читаю слова сам", "intro": "Прочитай слово сам, потом нажми микрофончик.",
         "items": items}, 4)
READ_SENTS = SENTS + [
    (["у", "ми+ши", "но+вый", "велосипе+д"], "🚲"),
    (["ба+бушка", "печё+т", "пироги+"], "🥧"),
    (["в", "лесу+", "расту+т", "грибы+"], "🍄"),
    (["со+лнце", "све+тит", "я+рко"], "☀️"),
    (["пти+цы", "улете+ли", "на", "ю+г"], "🐦"),
    (["мы", "идё+м", "гуля+ть", "в", "па+рк"], "🌳"),
    (["ко+шка", "спи+т", "на", "окне+"], "🐱"),
    (["па+па", "купи+л", "большо+й", "арбу+з"], "🍉"),
]
for i, ch in enumerate(chunk(READ_SENTS, 4)):
    add({"id": f"read_s{i}", "stage": 3, "type": "read", "icon": "📜",
         "title": "Читаю предложения сам", "intro": "Прочитай предложение сам, потом нажми микрофончик.",
         "items": [sent_entry(w, e) for (w, e) in ch]}, 4)


cur = {
    "_comment": "Сгенерировано tools/gen_curriculum.py. 4 раздела: 1 Буквы, 2 Слоги, 3 Бегло, 4 Читаю сам.",
    "voice": "silero-aidar",
    "chapters": {"1": "Буквы", "2": "Слоги", "3": "Читаем бегло", "4": "Читаю сам"},
    "lessons": lessons,
}
json.dump(cur, open(os.path.join(ROOT, "content", "curriculum.json"), "w", encoding="utf-8"),
          ensure_ascii=False, indent=1)
print("уроков:", len(lessons), "| по разделам:", dict(sorted(Counter(l["chapter"] for l in lessons).items())))
