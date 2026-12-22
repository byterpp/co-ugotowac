"""Robi src/kuchnia/ksiazka.json z „Książki kucharskiej” z Wikibooks (CC BY-SA 4.0). Uruchamiane ręcznie, rzadko.

    python narzedzia/ksiazka.py surowe.json      pobiera strony, jeśli pliku nie ma, i przerabia je na przepisy
"""

from __future__ import annotations

import html
import json
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from collections import Counter
from pathlib import Path

SITE = "https://pl.wikibooks.org"
PREFIX = "Książka kucharska/"
OUT = Path(__file__).parent.parent / "src" / "kuchnia" / "ksiazka.json"

# drinks, alcohol, and things that are not a dish; home canning is left out, because a mistake there is dangerous
SKIP = {"nalewki", "napoje zimne", "napoje gorące", "lemoniady", "przetwory", "półprodukty", "drinki", "koktajle alkoholowe", "alkohole",
        "napoje alkoholowe", "wina", "likiery", "kawa", "herbata", "piwa", "przyprawy", "marynaty", "konfitury", "soki", "syropy"}
MEALS = {  # volume of the book -> when to eat it
    "zupy": "zupa", "barszcze": "zupa", "chłodniki": "zupa", "sałatki i surówki": "sałatka", "sałatki": "sałatka", "surówki": "sałatka",
    "desery": "deser", "ciasta": "deser", "ciastka (wypieki)": "deser", "ciasta deserowe (wypieki)": "deser", "torty": "deser",
    "sałatki owocowe": "deser", "desery mleczne": "deser", "desery zestalane na zimno": "deser", "lody i desery lodowe": "deser",
    "sernik": "deser", "serniki": "deser", "mięsa": "obiad", "drób": "obiad", "ryby i owoce morza": "obiad", "kluski i makarony": "obiad",
    "wieprzowina": "obiad", "wołowina": "obiad", "cielęcina": "obiad", "schab": "obiad", "ryż i kasza": "obiad", "ryż": "obiad",
    "pizze i zapiekanki": "obiad", "pizze": "obiad", "ziemniaki": "obiad", "grill": "obiad", "jajka": "śniadanie",
    "grzanki i tosty": "śniadanie", "przystawki": "kolacja", "naleśniki": "obiad",
}
DRINK = re.compile(r"nalewk|likier|orszad|colada|drink|grzan(e|iec)|poncz|kompot|lemoniad|syrop|herbat|kawa\b|wino\b|ajerkoniak", re.I)
LIST = re.compile(r"sk[lł]ad(niki)?\b.*", re.I)
STEPS = re.compile(r"(sposób )?(przygotowani|przyrządz|wykonani)\w*.*", re.I)


def ask(**query) -> dict:
    url = f"{SITE}/w/api.php?" + urllib.parse.urlencode({"format": "json", "formatversion": 2, "maxlag": 5, **query})
    for _ in range(8):
        try:
            request = urllib.request.Request(url, headers={"User-Agent": "co-ugotowac/0.2 (recipe helper; generic client)"})
            with urllib.request.urlopen(request, timeout=60) as r:
                return json.load(r)
        except urllib.error.HTTPError as e:
            if e.code not in (429, 503):
                raise
            time.sleep(min(int(e.headers.get("Retry-After") or 20), 90) + 1)
    raise SystemExit("Wikibooks nie odpowiada, spróbuj później")


def download() -> list[dict]:
    pages, more = [], {}
    while True:
        got = ask(action="query", generator="allpages", gapprefix=PREFIX, gaplimit=50, gapfilterredir="nonredirects",
                  prop="revisions", rvprop="content|ids", rvslots="main", **more)
        pages += [{"title": p["title"], "rev": p["revisions"][0]["revid"], "text": p["revisions"][0]["slots"]["main"]["content"]}
                  for p in got["query"]["pages"] if p.get("revisions")]
        if "continue" not in got:
            return pages
        more = got["continue"]
        time.sleep(2)


def template(m: re.Match) -> str:
    name, *args = [x.strip() for x in m[1].split("|")]
    args = [a for a in args if not re.match(r"\w+\s*=", a)]
    if name in ("C", "c"):
        return f"{args[0] if args else ''}°C"
    if name.lower() in ("sr", "lpg", "lg", "lk", "lz", "lgu", "lhg", "lbg", "lr", "strong", "o") and args:
        return args[-1]
    if name.lower() == "br":
        return "\n"
    return ""


def clean(text: str) -> str:
    text = re.sub(r"<ref[^>/]*/>|<ref.*?</ref>|<!--.*?-->|<gallery.*?</gallery>|<noinclude>.*?</noinclude>", "", text, flags=re.S)
    text = re.sub(r"\[\[(?:Plik|File|Grafika|Image):(?:[^\[\]]|\[\[[^\]]*\]\])*\]\]", "", text)
    for _ in range(4):
        text = re.sub(r"\{\{([^{}]*)\}\}", template, text)
    text = re.sub(r"\{\|.*?\|\}", "", text, flags=re.S)
    text = re.sub(r"\[\[(?:[^\]|]*\|)?([^\]]*)\]\]", r"\1", text)
    text = re.sub(r"\[https?://\S+ ?([^\]]*)\]", r"\1", text)
    text = re.sub(r"<br[^>]*>", "\n", text)
    text = re.sub(r"<[^>]+>|'{2,}", "", text)
    return html.unescape(text).replace("\u00a0", " ")


def number(text: str, pattern: str) -> int:
    m = re.search(pattern, text, re.I)
    words = {"jedn": 1, "dwóch": 2, "dwie": 2, "trz": 3, "czter": 4, "pięci": 5, "sześci": 6, "ośmi": 8}
    if not m:
        return 0
    return int(m[1]) if m[1].isdigit() else next((n for w, n in words.items() if m[1].lower().startswith(w)), 0)


def minutes(text: str) -> int:
    m = re.search(r"czas (?:przygotowania|przyrządzania|wykonania|gotowania)[^:\n]{0,20}: *([^\n]{1,60})", text, re.I)
    if not m or re.search(r"dni|dob|\+|plus|pieczeni", m[1]):
        return 0
    hours = re.search(r"(\d+(?:[.,]\d+)?) *(?:h\b|godz)", m[1])
    mins = re.findall(r"(\d+) *(?:min|m\b)", m[1])
    return round((float(hours[1].replace(",", ".")) * 60 if hours else 0) + (int(mins[-1]) if mins else 0))


def recipe(page: dict) -> tuple[dict | None, str]:
    raw, title = page["text"], page["title"].removeprefix(PREFIX)
    volumes = [w.strip().lower() for m in re.findall(r"\{\{SortKuchWolumin\|([^}]*)", raw) for w in m.split("|")]
    if SKIP & set(volumes) or DRINK.search(title):
        return None, "napój, alkohol albo przetwory"
    text = clean(raw)
    heads = [h.strip(" :") for h in re.findall(r"^=+ *(.*?) *=+ *$", text, re.M)]
    if sum(bool(LIST.fullmatch(h)) for h in heads) != 1 or any(re.match(r"(wersja|wariant) ", h, re.I) for h in heads):
        return None, "nie jeden przepis na stronie"
    mode, ingredients, steps, intro = "", [], [], []
    for line in map(str.strip, text.splitlines()):
        if head := re.fullmatch(r"=+ *(.*?) *=+", line):
            name = head[1].strip(" :")
            was = mode
            mode = "list" if LIST.fullmatch(name) else "steps" if STEPS.fullmatch(name) else ""
            if not mode and was in ("list", "steps") and head[0].startswith("==="):
                mode = was  # a part of the list, such as 'Farsz'
            continue
        if not line or line in "-*#:;":
            continue
        if mode == "list":
            if line[0] in "*#:-":
                ingredients.append(line.lstrip("*#:;- ").rstrip(" ,;."))
            intro.append(line)
        elif mode == "steps":
            steps.append(line.lstrip("*#:; ").strip())
        else:
            intro.append(line)
    about = "\n".join(intro)
    if len(ingredients) < 2 or not steps:
        return None, "brak listy składników albo kroków"
    serves = number(about, r"(?:liczba porcji|porcje|porcji|ilość porcji)[^\d\n:]{0,12}: *(\d{1,2})\b") or number(
        about, r"(?:\bdla|\bna|\() *(?:około |ok\.? *)?(\d{1,2}|\w+)(?: *[-–] *\d+)? (?:porcj|os[oó]b)") or number(
        about, r"os[oó]b: *(\d{1,2})\b")
    meals = list(dict.fromkeys(MEALS[v] for v in volumes if v in MEALS))
    if "deser" in meals or "zupa" in meals:
        meals = [m for m in meals if m in ("deser", "zupa")]
    return {"title": title, "rev": page["rev"], "meals": meals, "minutes": minutes(about + "\n" + "\n".join(steps)),
            "portions": serves if serves <= 20 else 0, "ingredients": [i for i in ingredients if i], "steps": steps}, ""


def main() -> None:
    cache = Path(sys.argv[1])
    if not cache.exists():
        cache.write_text(json.dumps(download(), ensure_ascii=False), encoding="utf-8")
    done, left_out = [], Counter()
    for page in json.loads(cache.read_text(encoding="utf-8")):
        got, why = recipe(page)
        if got:
            done.append(got)
        else:
            left_out[why] += 1
    lines = ",\n".join(json.dumps(r, ensure_ascii=False) for r in sorted(done, key=lambda r: r["title"]))
    OUT.write_text(f"[\n{lines}\n]\n", encoding="utf-8", newline="\n")
    print(len(done), "przepisów, pominięte:", dict(left_out))


if __name__ == "__main__":
    main()
