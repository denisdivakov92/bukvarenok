"""Генератор букваря в 3 разделах (chapter): 1 Буквы, 2 Слоги, 3 Читаем бегло.
Все буквы (порядок ~Жуковой), короткие уроки, игры. Пишет content/curriculum.json.

Запуск: python tools/gen_curriculum.py
"""
from __future__ import annotations
import json, os, random
random.seed(7)
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

VOWELS_SIMPLE = ["а", "о", "у", "ы", "и", "э"]
VOWELS_IOT = ["е", "ё", "ю", "я"]
CONS_GROUPS = [["м", "с", "х"], ["р", "ш", "л"], ["н", "к", "т"],
               ["п", "з", "й"], ["г", "в", "д"], ["б", "ж", "ч"], ["ц", "ф", "щ"]]
SIGNS = ["ь", "ъ"]
LONG = set("мслнрзвфхжшщ")
ALL_VOWELS = set("аоуыиэеёюя")

IMG = {"а": "🍉", "о": "☁️", "у": "🦆", "ы": "🧀", "и": "🪡", "э": "🔊",
       "е": "🌲", "ё": "🦔", "ю": "🪀", "я": "🍏",
       "м": "👩", "с": "🧃", "х": "🍞", "р": "🐟", "ш": "🎈", "л": "🌙", "н": "👃",
       "к": "🐱", "т": "🎂", "п": "👨", "з": "☂️", "й": "🐦", "г": "🪿", "в": "🐺",
       "д": "🏠", "б": "🍌", "ж": "🪲", "ч": "⏰", "ц": "🌼", "ф": "🔦", "щ": "🪥",
       "ь": "🔇", "ъ": "🔇"}
EXAMPLE = {"а": "арбуз", "о": "облако", "у": "утка", "ы": "сыр", "и": "иголка", "э": "эхо",
           "е": "ель", "ё": "ёжик", "ю": "юла", "я": "яблоко",
           "м": "мама", "с": "сок", "х": "хлеб", "р": "рыба", "ш": "шар", "л": "луна", "н": "нос",
           "к": "кот", "т": "торт", "п": "папа", "з": "зонт", "й": "чайка", "г": "гусь", "в": "волк",
           "д": "дом", "б": "банан", "ж": "жук", "ч": "часы", "ц": "цветок", "ф": "фонарик", "щ": "щётка"}


def say_of(ch):
    if ch in ALL_VOWELS: return ch
    if ch == "ь": return "мягкий знак"
    if ch == "ъ": return "твёрдый знак"
    if ch == "й": return "й"
    return ch * 2 if ch in LONG else ch


def hint_of(ch):
    if ch in ALL_VOWELS: return f"Гласный звук. Его можно петь: {ch}-{ch}-{ch}!"
    if ch == "ь": return "Мягкий знак. Сам не звучит — делает звук мягким."
    if ch == "ъ": return "Твёрдый знак. Сам не звучит."
    if ch == "й": return "Звук Й — короткий, как в слове «мой»."
    if ch in LONG: return f"Тяни звук: {ch}-{ch}-{ch}…"
    return f"Короткий звук: {ch.upper()}!"


def letter_item(ch):
    it = {"id": "L" + ch, "letter": ch.upper(), "say": say_of(ch), "image": IMG.get(ch, "🔤"), "hint": hint_of(ch)}
    if ch in EXAMPLE: it["example"] = EXAMPLE[ch]
    # Согласные повторяем НЕ в одиночку (роняет чтение), а слогом с «а»: М → МА.
    if ch not in ALL_VOWELS and ch not in ("ь", "ъ", "й"):
        it["repeat"] = ch + "а"
        it["merge"] = [say_of(ch), "а"]
    return it


def choices3(target, pool):
    o = [c for c in pool if c != target]; random.shuffle(o)
    ch = [target.upper(), o[0].upper(), o[1].upper()]; random.shuffle(ch); return ch


def W(sylls, stress, say, img): return {"id": say, "syll": sylls, "stress": stress, "say": say, "image": img}
def S(words, say, img): return {"id": say.replace(" ", "_"), "words": [{"syll": s, "stress": st} for s, st in words], "say": say, "image": img}

def syl_vowels(c):
    """Какие гласные ставим в слог к согласному (орфографически корректно)."""
    if c in ("ч", "щ"): return ["а", "у", "и"]
    if c in ("ж", "ш"): return ["а", "о", "у", "и"]
    if c in ("к", "г", "х"): return ["а", "о", "у", "и"]
    if c == "ц": return ["а", "о", "у", "ы"]
    return ["а", "о", "у", "ы", "и"]

def pick_letter(c, pool): return {"say": say_of(c), "target": c.upper(), "choices": choices3(c, pool)}
def pick_syl(s, pool): return {"say": s, "target": s.upper(), "choices": choices3(s, pool)}
def syl_item(s): return {"id": "m" + s, "letters": [s[0].upper(), s[1].upper()], "say": s, "merge": [say_of(s[0]), s[1]]}
def chunk(lst, n): return [lst[i:i + n] for i in range(0, len(lst), n)]

lessons = []
def add(lesson, chapter): lesson["chapter"] = chapter; lessons.append(lesson)

# ================= Раздел 1: БУКВЫ =================
add({"id": "vowels1", "stage": 1, "type": "letters", "icon": "🎵", "title": "Гласные",
     "intro": "Это гласные звуки. Их можно петь! Слушай и повторяй.",
     "items": [letter_item(v) for v in VOWELS_SIMPLE]}, 1)
add({"id": "game_vowels", "stage": 1, "type": "game", "game": "pick", "icon": "🎯", "title": "Поймай гласную",
     "intro": "Игра! Нажми букву, которую услышишь.",
     "items": [pick_letter(v, VOWELS_SIMPLE) for v in VOWELS_SIMPLE]}, 1)
add({"id": "vowels2", "stage": 1, "type": "letters", "icon": "🎶", "title": "Хитрые гласные",
     "intro": "Эти гласные тоже поём: е, ё, ю, я.",
     "items": [letter_item(v) for v in VOWELS_IOT]}, 1)
ALLV = VOWELS_SIMPLE + VOWELS_IOT
add({"id": "game_vowels2", "stage": 1, "type": "game", "game": "pick", "icon": "🎯", "title": "Все гласные",
     "intro": "Нажми букву, которую услышишь.",
     "items": [pick_letter(v, ALLV) for v in random.sample(ALLV, 6)]}, 1)
learned = list(VOWELS_SIMPLE)
for gi, group in enumerate(CONS_GROUPS):
    add({"id": f"cons{gi}", "stage": 1, "type": "letters", "icon": "🔤",
         "title": "Буквы " + ", ".join(c.upper() for c in group),
         "intro": f"Новые звуки: {', '.join(c.upper() for c in group)}. Сава покажет и попросит повторить.",
         "items": [letter_item(c) for c in group]}, 1)
    learned += group
    pool = [c for c in learned if c not in ("ь", "ъ", "й")]
    review = [c for c in pool if c not in group]
    gitems = [pick_letter(c, pool) for c in group if c != "й"]
    if review:                                   # добавляем повторение ранее выученного
        gitems += [pick_letter(c, pool) for c in random.sample(review, min(2, len(review)))]
    add({"id": f"game_c{gi}", "stage": 1, "type": "game", "game": "pick", "icon": "🎯", "title": "Поймай букву",
         "intro": "Нажми букву, которую услышишь.", "items": gitems}, 1)
    if gi in (1, 3, 5) and len(pool) >= 5:       # раз в две группы — большое повторение
        add({"id": f"review_c{gi}", "stage": 1, "type": "game", "game": "pick", "icon": "🏅", "title": "Буквы вперемешку",
             "intro": "Повторяем буквы. Нажми, которую услышишь.",
             "items": [pick_letter(c, pool) for c in random.sample(pool, 5)]}, 1)
add({"id": "signs", "stage": 1, "type": "letters", "icon": "🤫", "title": "Хитрые знаки Ь и Ъ",
     "intro": "Эти буквы не звучат, но важны.",
     "items": [letter_item(s) for s in SIGNS]}, 1)
allc = [c for c in learned if c not in ("ь", "ъ", "й")]
add({"id": "review_all", "stage": 1, "type": "game", "game": "pick", "icon": "🏆", "title": "Все буквы",
     "intro": "Ты знаешь много букв! Нажми, которую услышишь.",
     "items": [pick_letter(c, allc) for c in random.sample(allc, 6)]}, 1)

# ================= Раздел 2: СЛОГИ =================
all_syl = []   # копим слоги для игр и повторения
for gi, group in enumerate(CONS_GROUPS):
    group_syl = []
    for c in group:
        if c == "й": continue
        vs = syl_vowels(c)
        items = [{"id": c + v, "letters": [c.upper(), v.upper()], "say": c + v, "merge": [say_of(c), v]} for v in vs]
        group_syl += [c + v for v in vs]
        add({"id": f"syl_{c}", "stage": 1, "type": "syllables", "icon": "🧩", "title": f"Слоги с {c.upper()}",
             "intro": "Соединяем в слог. Тяни первый звук и беги ко второму.",
             "items": items}, 2)
    all_syl += group_syl
    add({"id": f"game_s{gi}", "stage": 1, "type": "game", "game": "pick", "icon": "🎯", "title": "Поймай слог",
         "intro": "Нажми слог, который услышишь.",
         "items": [pick_syl(s, all_syl) for s in group_syl[:5]]}, 2)
    add({"id": f"mix_s{gi}", "stage": 1, "type": "syllables", "icon": "🔁", "title": "Читаем слоги",
         "intro": "Прочитай слоги подряд. Тяни первый звук и беги ко второму.",
         "items": [syl_item(s) for s in random.sample(all_syl, min(4, len(all_syl)))]}, 2)

# ================= Раздел 3: ЧИТАЕМ БЕГЛО =================
WORDS2 = [
    (["ма","ма"],0,"мама","👩"), (["па","па"],0,"папа","👨"), (["ли","са"],1,"лиса","🦊"),
    (["ро","за"],0,"роза","🌹"), (["ко","за"],1,"коза","🐐"), (["лу","на"],1,"луна","🌙"),
    (["ру","ка"],1,"рука","✋"), (["шу","ба"],1,"шуба","🧥"), (["ка","ша"],0,"каша","🍲"),
    (["ва","за"],0,"ваза","🏺"), (["му","ха"],0,"муха","🪰"), (["но","га"],1,"нога","🦵"),
    (["во","да"],1,"вода","💧"), (["го","ра"],1,"гора","⛰️"), (["пи","ла"],1,"пила","🪚"),
    (["ле","то"],0,"лето","☀️"), (["мо","ре"],0,"море","🌊"), (["ры","ба"],0,"рыба","🐟"),
    (["мы","ло"],0,"мыло","🧼"), (["со","ва"],1,"сова","🦉"), (["са","ни"],0,"сани","🛷"),
    (["ды","ня"],0,"дыня","🍈"),
]
WORDS3 = [
    (["ма","ли","на"],1,"малина","🫐"), (["ко","ро","на"],1,"корона","👑"), (["со","ро","ка"],1,"сорока","🐦"),
    (["ма","ши","на"],1,"машина","🚗"), (["со","ба","ка"],1,"собака","🐕"), (["ко","ро","ва"],1,"корова","🐄"),
    (["во","ро","на"],1,"ворона","🦅"), (["я","го","да"],0,"ягода","🍓"), (["мо","ло","ко"],2,"молоко","🥛"),
    (["до","ро","га"],1,"дорога","🛣️"), (["бе","рё","за"],1,"берёза","🌳"), (["ра","ду","га"],0,"радуга","🌈"),
]
flu_titles = ["Слова по слогам", "Читаем слова", "Больше слов", "Ещё слова"]
for i, ch in enumerate(chunk(WORDS2, 6)):
    add({"id": f"flu2_{i}", "stage": 2, "type": "fluency", "icon": ["📖","📗","📘","📓"][i % 4],
         "title": flu_titles[i % len(flu_titles)],
         "intro": "Читаем слова по слогам. Над ударным слогом — значок.",
         "items": [W(*w) for w in ch]}, 3)
    if i == 0 or i == 2:                         # между словами — игры «собери слово»
        build = random.sample(WORDS2, 4)
        add({"id": f"game_build{i}", "stage": 2, "type": "game", "game": "build", "icon": "🧩", "title": "Собери слово",
             "intro": "Собери слово из слогов по порядку!",
             "items": [W(s, 0, say, img) for (s, st, say, img) in build]}, 3)
for i, ch in enumerate(chunk(WORDS3, 6)):
    add({"id": f"flu3_{i}", "stage": 2, "type": "fluency", "icon": ["📙","📕"][i % 2], "title": "Длинные слова",
         "intro": "Слова из трёх слогов. Читай по кусочкам.",
         "items": [W(*w) for w in ch]}, 3)
add({"id": "sent1", "stage": 2, "type": "fluency", "icon": "📚", "title": "Первые предложения",
     "intro": "Читаем предложение по слогам.",
     "items": [S([(["ма","ма"],0),(["мы","ла"],0),(["ра","му"],0)],"мама мыла раму","🪟"),
               S([(["у"],0),(["со","ни"],0),(["ко","са"],1)],"у сони коса","👧"),
               S([(["ли","са"],1),(["у"],0),(["но","ры"],0)],"лиса у норы","🦊")]}, 3)
add({"id": "sent2", "stage": 2, "type": "fluency", "icon": "📕", "title": "Читаем дальше",
     "intro": "Ещё предложения. Читай по слогам, потом слитно.",
     "items": [S([(["ма","ма"],0),(["ку","пи","ла"],1),(["ма","ли","ну"],1)],"мама купила малину","🫐"),
               S([(["кот"],0),(["ла","кал"],1),(["мо","ло","ко"],2)],"кот лакал молоко","🥛"),
               S([(["ра","ке","та"],1),(["ле","тит"],1),(["на"],0),(["лу","ну"],1)],"ракета летит на луну","🚀")]}, 3)
add({"id": "sent3", "stage": 2, "type": "fluency", "icon": "📔", "title": "Про зверей",
     "intro": "Читаем про зверей. Не спеши.",
     "items": [S([(["у"],0),(["ко","та"],1),(["у","сы"],1)],"у кота усы","🐱"),
               S([(["ко","за"],1),(["е","ла"],0),(["тра","ву"],1)],"коза ела траву","🐐"),
               S([(["со","ва"],1),(["на"],0),(["со","сне"],1)],"сова на сосне","🦉")]}, 3)
add({"id": "sent4", "stage": 2, "type": "fluency", "icon": "📒", "title": "Читаем слитно",
     "intro": "Прочитай по слогам, а потом попробуй слитно.",
     "items": [S([(["ма","ма"],0),(["ва","ри","ла"],1),(["ка","шу"],0)],"мама варила кашу","🍲"),
               S([(["ли","са"],1),(["бе","жит"],1),(["по"],0),(["ле","су"],1)],"лиса бежит по лесу","🦊"),
               S([(["на"],0),(["лу","гу"],1),(["па","слась"],1),(["ко","за"],1)],"на лугу паслась коза","🌾")]}, 3)

cur = {
    "_comment": "Сгенерировано tools/gen_curriculum.py. 3 раздела (chapter): 1 Буквы, 2 Слоги, 3 Бегло.",
    "voice": "silero-baya",
    "chapters": {"1": "Буквы", "2": "Слоги", "3": "Читаем бегло"},
    "lessons": lessons,
}
json.dump(cur, open(os.path.join(ROOT, "content", "curriculum.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
from collections import Counter
print("уроков:", len(lessons), "| по разделам:", dict(Counter(l["chapter"] for l in lessons)))
