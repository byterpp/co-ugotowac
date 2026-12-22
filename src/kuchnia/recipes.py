"""Recipes: the built-in collection (przepisy.txt) and the user's own ones, typed or taken from a link."""

from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from urllib.parse import quote

from .food import Food, fold

BOOK = "https://pl.wikibooks.org/wiki/Ksi%C4%85%C5%BCka_kucharska/"
MEALS = ("śniadanie", "obiad", "zupa", "sałatka", "kolacja", "deser")


class RecipeError(ValueError):
    pass


@dataclass
class Need:
    options: list[str]  # one is enough; empty: an own recipe names something that isn't in the dictionary
    amount: str = ""
    optional: bool = False
    exact: bool = False  # nothing else will do
    line: str = ""  # own recipes and the book: the line as it was written
    text: str = ""  # the part of the line about this ingredient
    eaten: dict = field(default_factory=dict)  # option -> (its nutrition values, grams), see nutrition.prepare


@dataclass
class Recipe:
    key: str
    title: str
    meals: list[str]
    minutes: int
    portions: int
    needs: list[Need] = field(default_factory=list)
    steps: list[str] = field(default_factory=list)
    url: str = ""
    source: str = ""  # "": built in, own, book
    water: float = 0.0
    salt: float | None = 0.0
    guess: int = 1  # portions, when the author gave none


def load(text: str, food: Food) -> list[Recipe]:
    out: list[Recipe] = []
    for number, raw in enumerate(text.splitlines(), 1):
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        try:
            if line.startswith("="):
                title, meals, minutes, portions = (x.strip() for x in line[1:].split("|"))
                out.append(Recipe(re.sub(r"[^a-z]+", "-", fold(title)).strip("-"), title,
                                  [m.strip() for m in meals.split(",")], int(minutes), int(portions)))
            elif line.startswith("- "):
                out[-1].steps.append(line[2:])
            else:
                out[-1].needs = [_need(x.strip(), food) for x in line.split(";") if x.strip()]
        except (ValueError, IndexError) as e:
            raise RecipeError(f"przepisy, linia {number}: {e}") from e
    return out


def _need(text: str, food: Food) -> Need:
    names, _, amount = text.partition(":")
    amount = amount.strip()
    optional, exact = amount.endswith("?"), amount.endswith("!")
    options = [n.strip() for n in names.split("/")]
    for n in options:
        if n not in food.names:
            raise ValueError(f"nieznany składnik „{n}”")
    return Need(options, amount.rstrip("?! "), optional, exact)


# water, ice, a heading such as 'Na sos:', seasoning without a name, and remarks between ingredients
_NOTHING = re.compile(r"(?:.*\b)?(?:wod[aey]|wrzat\w+|lodu|lod)\b.*|.*:|"
                      r"(?:ulubione |inne |rozne )?przypraw\w*(?: do (?!zup).*| do smaku| \(.*)?|"
                      r"(?:zamiast|mozna|aby|danie dla|i rozne|dekoracja|przybranie)\b.*|(?:swieze |posiekane |suszone |ulubione )?ziola.*|"
                      r".*(?:foremk|patycz|wykalacz|papier do piecz|folia|czas przygot).*")
_OPTIONAL = re.compile(r"opcjonaln|do dekoracji|do podania|do przybrania|do posypania|ewentualnie|mozna pominac|wod\w+ lub|lub wod")


def own(row: dict, food: Food) -> Recipe:
    """A recipe typed by the user or taken from the book: one ingredient in a line, as people write them."""
    needs, water = [], 0.0
    for line in filter(None, (x.strip(" -•*\t") for x in row["ingredients"].splitlines())):
        folded = fold(line)
        spans = food.spans(line)
        outside = [s for s in spans if folded[:s[1]].count("(") <= folded[:s[1]].count(")") and not folded[:s[1]].endswith("bez ")]
        spans = outside or spans
        if stock := [s for s in spans if s[0] == "bulion"]:  # 'wywar z kury', 'bulion wołowy'
            spans = [s for s in spans if s == stock[0] or re.search(r"\blub\b|\balbo\b|,|\si\s", folded[stock[0][2]:s[1]] or ",")]
        if "deser" in row["meals"]:  # 'ser' in a cheesecake
            spans = [("twaróg" if n == "ser żółty" and "zolt" not in folded else n, a, b) for n, a, b in spans]
        optional = bool(_OPTIONAL.search(folded))
        if m := re.search(r"([\d.,/]+)\s*(l|litr\w*|ml|szklan\w*)\s+(?:\w+\s+)?(?:wody|wrzatku)", folded):
            size = {"l": 1000, "m": 1, "s": 250}[m[2][0]]
            top, _, bottom = m[1].replace(",", ".").partition("/")
            try:
                water += min(5000.0, float(top) / float(bottom or 1) * size)
            except (ValueError, ZeroDivisionError):
                pass
        if not spans or re.match(r"przypraw\w* do (?!zup)|zamiast\b", folded):
            if not _NOTHING.fullmatch(folded):
                needs.append(Need([], "", optional, line=line))
            continue
        # 'konfitura wiśniowa' is one thing: the second word only describes the first
        spans = [s for i, s in enumerate(spans)
                 if i == 0 or re.search(r"[,;:+/()]|\b(?:i|oraz|lub|albo|a)\b", folded[spans[i - 1][2]:s[1]])]
        groups = [[spans[0]]]
        for s in spans[1:]:
            if re.search(r"\b(?:lub|albo)\b|/", folded[groups[-1][-1][2]:s[1]]):
                groups[-1].append(s)
            else:
                groups.append([s])
        texts, start = [], 0  # 'mąka 200 g, 2 jajka': each ingredient with its own amount
        for g, after in zip(groups, [*groups[1:], None], strict=True):
            end = len(line)
            if after:
                cut = re.search(r"[,;+]|\s(?:i|oraz)\s", folded[g[-1][2]:after[0][1]])
                end = g[-1][2] + cut.start() if cut else after[0][1]
            texts.append(line[start:end])
            start = end
        needs += [Need(list(dict.fromkeys(_which(s[0], fold(text)) for s in g)), "", optional, line=line, text=text)
                  for g, text in zip(groups, texts, strict=True)]
    steps = [re.sub(r"^\s*(?:\d+[.)]|[-•*])\s*", "", s).strip() for s in row["steps"].splitlines()]
    return Recipe(f"w{row['id']}", row["title"], [m for m in row["meals"].split(",") if m], row["minutes"], row["portions"],
                  needs, [s for s in steps if s], row["url"], "own", water)


def _which(name: str, text: str) -> str:
    """'Łyżeczka papryki' is a spice, 'pęczek pietruszki' is the leaves."""
    fresh = re.search(r"swiez|posiekan|konserw|marynow|stracz|strak", text) or re.match(r"\d(?!.*(?:lyz|szczypt|mielon|proszk))", text)
    if name == "papryka" and not fresh and re.search(r"lyz|szczypt|mielon|\bslodk|\bostr", text):
        return "papryka w proszku"
    if name == "pietruszka" and re.search(r"pecz|galaz|posiekan|zielon|list|lyz|gars|siekan", text):
        return "natka pietruszki"
    return name


def book(text: str, food: Food) -> list[Recipe]:
    """'Książka kucharska' from Wikibooks, made by narzedzia/ksiazka.py. 0 minutes or portions: the author gave none."""
    out, used = [], set()
    for row in json.loads(text):
        recipe = own({**row, "id": 0, "meals": ",".join(row["meals"]), "ingredients": "\n".join(row["ingredients"]),
                      "steps": "\n".join(row["steps"]), "url": BOOK + quote(row["title"].replace(" ", "_"))}, food)
        if sum(bool(n.options) for n in recipe.needs) < 2:
            continue
        key = "k-" + re.sub(r"[^a-z0-9]+", "-", fold(row["title"])).strip("-")[:80]
        while key in used:
            key += "-2"
        used.add(key)
        recipe.key, recipe.source = key, "book"
        out.append(recipe)
    return out


_NUMBER = re.compile(r"\d+(?:,\d+)?(?:/\d+)?")
_FRACTIONS = {0.25: "1/4", 0.33: "1/3", 0.5: "1/2", 0.67: "2/3", 0.75: "3/4"}


# 1 łyżka, 2 łyżki, 5 łyżek, pół łyżki
_UNITS = [u.split() for u in (
    "łyżka łyżki łyżek łyżki", "łyżeczka łyżeczki łyżeczek łyżeczki", "ząbek ząbki ząbków ząbka", "puszka puszki puszek puszki",
    "kromka kromki kromek kromki", "plaster plastry plastrów plastra", "opakowanie opakowania opakowań opakowania",
    "pęczek pęczki pęczków pęczka", "garść garście garści garści", "główka główki główek główki", "liść liście liści liścia",
    "szklanka szklanki szklanek szklanki", "pasek paski pasków paska",
    "udo uda ud uda", "podudzie podudzia podudzi podudzia")]
_COUNTED = re.compile(r"((?:\d+ )?\d+(?:[/,]\d+)?) (" + "|".join({f for u in _UNITS for f in u}) + r")\b")


def _decline(m: re.Match) -> str:
    unit = next(u for u in _UNITS if m[2] in u)
    if not m[1].isdigit():
        form = 3  # '1/2' and '1 1/2' take the genitive
    else:
        n = int(m[1])
        form = 0 if n == 1 else 1 if n % 10 in (2, 3, 4) and n % 100 not in (12, 13, 14) else 2
    return f"{m[1]} {unit[form]}"


def scale(amount: str, factor: float) -> str:
    """'250 g' for one portion instead of two is '125 g'. Every number changes: '7 g suchych lub 20 g świeżych'."""
    if factor == 1:
        return amount

    def new(m: re.Match) -> str:
        top, _, bottom = m[0].partition("/")
        value = float(top.replace(",", ".")) / (float(bottom) if bottom else 1) * factor
        if value >= 20:
            return str(round(value / 5) * 5)
        if "," in m[0]:  # '1,2 l' stays a decimal number
            return f"{value:.1f}".removesuffix(".0").replace(".", ",")
        whole = int(value)
        part = min([0, *_FRACTIONS, 1], key=lambda f: abs(f - (value - whole)))
        if value > 5:  # nobody measures 7 1/3 of anything
            return str(round(value))
        if whole + part == 0:
            return "1/4"
        return f"{whole + 1}" if part == 1 else " ".join(filter(None, [str(whole) if whole else "", _FRACTIONS.get(part, "")]))

    # '20 x 20 cm' and '2 puszki' are fine; what must not change is a percent
    changed = _NUMBER.sub(lambda m: m[0] if amount[m.end():].lstrip().startswith("%") else new(m), amount)
    return _COUNTED.sub(_decline, changed)
