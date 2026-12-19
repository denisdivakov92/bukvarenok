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

lessons = []
def add(lesson, chapter): lesson["chapter"] = chapter; lessons.append(lesson)

# ================= Раздел 1: БУКВЫ =================
add({"id": "vowels1", "stage": 1, "type": "letters", "icon": "🎵", "title": "Гласные",
     "intro": "Это гласные звуки. Их можно петь! Слушай и повторяй.",
     "items": [letter_item(v) for v in VOWELS_SIMPLE]}, 1)
add({"id": "vowels2", "stage": 1, "type": "letters", "icon": "🎶", "title": "Хитрые гласные",
     "intro": "Эти гласные тоже поём: е, ё, ю, я.",
     "items": [letter_item(v) for v in VOWELS_IOT]}, 1)
add({"id": "game_vowels", "stage": 1, "type": "game", "game": "pick", "icon": "🎯", "title": "Поймай гласную",
     "intro": "Игра! Нажми букву, которую услышишь.",
     "items": [{"say": say_of(v), "target": v.upper(), "choices": choices3(v, VOWELS_SIMPLE)} for v in VOWELS_SIMPLE]}, 1)
learned = list(VOWELS_SIMPLE)
for gi, group in enumerate(CONS_GROUPS):
    add({"id": f"cons{gi}", "stage": 1, "type": "letters", "icon": "🔤",
         "title": "Буквы " + ", ".join(c.upper() for c in group),
         "intro": f"Новые звуки: {', '.join(c.upper() for c in group)}. Сава покажет и попросит повторить.",
         "items": [letter_item(c) for c in group]}, 1)
    learned += group
    pool = [c for c in learned if c not in ("ь", "ъ", "й")]
    add({"id": f"game_c{gi}", "stage": 1, "type": "game", "game": "pick", "icon": "🎯", "title": "Поймай букву",
         "intro": "Нажми букву, которую услышишь.",
         "items": [{"say": say_of(c), "target": c.upper(), "choices": choices3(c, pool)} for c in group if c != "й"]}, 1)
add({"id": "signs", "stage": 1, "type": "letters", "icon": "🤫", "title": "Хитрые знаки Ь и Ъ",
     "intro": "Эти буквы не звучат, но важны.",
     "items": [letter_item(s) for s in SIGNS]}, 1)

# ================= Раздел 2: СЛОГИ =================
all_syl = []   # копим слоги для игр
for gi, group in enumerate(CONS_GROUPS):
    group_syl = []
    for c in group:
        if c == "й": continue
        items = [{"id": c + v, "letters": [c.upper(), v.upper()], "say": c + v, "merge": [say_of(c), v]} for v in ("а", "о", "у")]
        group_syl += [c + v for v in ("а", "о", "у")]
        add({"id": f"syl_{c}", "stage": 1, "type": "syllables", "icon": "🧩", "title": f"Слоги с {c.upper()}",
             "intro": "Соединяем в слог. Тяни первый звук и беги ко второму.",
             "items": items}, 2)
    all_syl += group_syl
    # игра «поймай слог» по группе
    add({"id": f"game_s{gi}", "stage": 1, "type": "game", "game": "pick", "icon": "🎯", "title": "Поймай слог",
         "intro": "Нажми слог, который услышишь.",
         "items": [{"say": s, "target": s.upper(), "choices": choices3(s, all_syl)} for s in group_syl[:3]]}, 2)

# ================= Раздел 3: ЧИТАЕМ БЕГЛО =================
add({"id": "flu1", "stage": 2, "type": "fluency", "icon": "📖", "title": "Слова по слогам",
     "intro": "Читаем слова по слогам. Над ударным слогом — значок.",
     "items": [W(["ма","ма"],0,"мама","👩"), W(["па","па"],0,"папа","👨"), W(["ли","са"],1,"лиса","🦊"),
               W(["ро","за"],0,"роза","🌹"), W(["ко","за"],1,"коза","🐐"), W(["лу","на"],1,"луна","🌙")]}, 3)
add({"id": "game_build", "stage": 2, "type": "game", "game": "build", "icon": "🧩", "title": "Собери слово",
     "intro": "Собери слово из слогов по порядку!",
     "items": [W(["ма","ма"],0,"мама","👩"), W(["лу","на"],0,"луна","🌙"), W(["ли","са"],0,"лиса","🦊"), W(["ру","ка"],0,"рука","✋")]}, 3)
add({"id": "flu2", "stage": 2, "type": "fluency", "icon": "📗", "title": "Больше слов",
     "intro": "Новые слова. Не спеши, тяни слоги.",
     "items": [W(["ру","ка"],1,"рука","✋"), W(["шу","ба"],1,"шуба","🧥"), W(["ка","ша"],0,"каша","🍲"),
               W(["лу","жа"],0,"лужа","💧"), W(["ва","за"],0,"ваза","🏺"), W(["му","ха"],0,"муха","🪰")]}, 3)
add({"id": "flu3", "stage": 2, "type": "fluency", "icon": "📙", "title": "Длинные слова",
     "intro": "Слова из трёх слогов. Читай по кусочкам.",
     "items": [W(["ма","ли","на"],1,"малина","🫐"), W(["ко","ро","на"],1,"корона","👑"),
               W(["со","ро","ка"],1,"сорока","🐦"), W(["ма","ши","на"],1,"машина","🚗"),
               W(["со","ба","ка"],1,"собака","🐕"), W(["ко","ро","ва"],1,"корова","🐄")]}, 3)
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

cur = {
    "_comment": "Сгенерировано tools/gen_curriculum.py. 3 раздела (chapter): 1 Буквы, 2 Слоги, 3 Бегло.",
    "voice": "silero-baya",
    "chapters": {"1": "Буквы", "2": "Слоги", "3": "Читаем бегло"},
    "lessons": lessons,
}
json.dump(cur, open(os.path.join(ROOT, "content", "curriculum.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
from collections import Counter
print("уроков:", len(lessons), "| по разделам:", dict(Counter(l["chapter"] for l in lessons)))
