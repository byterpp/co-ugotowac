"""Calories, macros and salt. Amounts are written for people ('pół szklanki', '2-3 duże cebule'), so grams are an estimate."""

from __future__ import annotations

import math
import re
from dataclasses import dataclass, field

from .food import fold
from .recipes import Need, Recipe

FIELDS = ("kcal", "protein", "fat", "carbs", "salt")
_WORDS = {"pol": "0.5", "poltora": "1.5", "poltorej": "1.5", "cwierc": "0.25", "jeden": "1", "jedna": "1", "jedno": "1", "dwa": "2",
          "dwie": "2", "dwoch": "2", "trzy": "3", "cztery": "4", "kilka": "3", "kilkanascie": "15", "kilogram": "1 kg", "kilo": "1 kg"}
_SIGNS = {"½": " 1/2", "¼": " 1/4", "¾": " 3/4", "⅓": " 1/3", "⅔": " 2/3"}
_ONE = r"\d+(?:[.,]\d+)?(?:\s*/\s*\d+)?"
_NUM = rf"((?:\d+\s+(?:i\s+)?(?:\d/\d|0\.\d+))|{_ONE})(?:\s*-\s*({_ONE}))?"
_ADJ = r"(?:[a-z]+(?:a|e|y|i|ych|ej)\s+){0,2}?"  # '2 kopiaste łyżki'
_WEIGHT = [(r"(?:kg|kilogram\w*|kilo)\b", 1000.0), (r"(?:dag|dkg|deka\w*)\b", 10.0), (r"(?:g|gr|gram\w*)\b", 1.0)]
_VOLUME = [(r"ml\b", 1.0), (r"cl\b", 10.0), (r"(?:l|litr\w*)\b", 1000.0)]
_SPOONS = [(r"lyzecz\w+", 5.0), (r"lyz\w+", 15.0), (r"szkl\w*", 250.0), (r"filizan\w+", 200.0), (r"kubk\w+|kubek", 250.0)]
_UNITS = {"zabek": "zab", "plaster": "plast", "kromka": "krom", "puszka": "pusz", "peczek": "pecz", "garsc": "gars", "glowka": "glow",
          "lisc": "(?:lisc|listk|listek)", "kostka": "kost", "opakowanie": "(?:opakow|paczk|paczek|paczusz|toreb)", "sloik": "sloi",
          "galazka": "galaz", "kawalek": "kawal", "laska": "lask", "butelka": "butel", "kieliszek": "kielis", "strak": "strak",
          "lodyga": "lodyg", "tabliczka": "tablicz", "bochenek": "boche", "plat": "plat", "kisc": "kis[cz]", "karton": "karton",
          "kulka": "kulk", "peto": "pet[oa]", "ziarno": "ziar", "torebka": "toreb", "kubek": "kub", "porcja": "porcj", "kolba": "kolb"}
_SINGLE = re.compile(r"\b(?:cebul(?:a|ka)|szalotka|marchew(?:ka)?|pietruszka|por|seler|burak|ogorek|papryka|cytryna|limonka|jablko|banan|"
                     r"pomidor|jajko|jajo|awokado|cukinia|baklazan|kalafior|brokul|pomarancza|gruszka|zoltko|bialko|bulka|kajzerka|"
                     r"kurczak|kaczka|kapusta|salata|fenkul|cykoria|kalarepa|brzoskwinia|ananas|mango|grejpfrut|wloszczyzna)\b")


@dataclass
class Values:
    per100: tuple[float, ...]
    density: float
    units: dict[str, float] = field(default_factory=dict)
    part: float = 1.0
    minor: bool = False  # herbs and spices: no amount, no difference


class Table:
    def __init__(self, text: str):
        self.rows: dict[str, list[tuple[str, Values]]] = {}
        for line in text.splitlines():
            if not line or line.startswith("#"):
                continue
            name, values, density, units, part, _ = (x.strip() for x in line.split("|", 5))
            minor, name = name.startswith("~"), name.lstrip("~")
            name, _, kind = name.partition("@")
            weights = {k: float(v) for k, v in (u.split() for u in units.split(",") if u.strip())}
            row = Values(tuple(float(x) for x in values.split()), float(density), weights, float(part), minor)
            self.rows.setdefault(name, []).append((kind, row))

    def values(self, name: str, text: str = "", dry: bool = False) -> Values:
        """'2 żółtka' are eggs, but not whole ones; beans that get soaked are dry."""
        folded = fold(text)
        for kind, row in self.rows[name][1:]:
            if kind in folded or kind == "such" and dry and not re.search(r"pusz|konserw|gotowan", folded):
                return row
        return self.rows[name][0][1]

    def grams(self, name: str, text: str, dry: bool = False) -> float | None:
        """How much of it is eaten; None: the text doesn't say."""
        row, text = self.values(name, text, dry), re.sub(r"\bna \d.*|\(str[^)]*\)", "", _plain(text))
        grams = self._grams(row, text)
        if name in ("olej lub oliwa", "smalec") and "smaz" in text and (grams or 0) > 60:
            return None  # most of the oil for deep frying stays in the pan
        return grams

    @staticmethod
    def _grams(row: Values, text: str) -> float | None:
        for unit, size in _WEIGHT:
            if m := re.search(rf"{_NUM}\s*{unit}", text):
                times = re.search(rf"{_NUM}\s+[a-z ]{{2,25}}\(?\s*(?:po|a)\s+(?:ok\.?\s*|okolo\s+)?$", text[:m.start()])
                return _value(m) * size * row.part * (_value(times) if times else 1)
        for unit, size in _VOLUME:
            if m := re.search(rf"{_NUM}\s*{unit}", text):
                return _value(m) * size * row.density
        if re.search(r"\blitr\b", text):
            return 1000 * row.density
        if re.search(r"\bszczypt|\bodrobin|\bnoza\b", text):
            return 0.4
        for unit, size in _SPOONS:
            if unit.startswith("kubk") and "kubek" in row.units:
                continue
            if m := re.search(rf"(?:{_NUM}\s*{_ADJ})?\b(?:{unit})", text):
                return _value(m) * size * row.density
        for unit, stem in _UNITS.items():
            if unit in row.units and (m := re.search(rf"(?:{_NUM}\s*{_ADJ})?\b{stem}", text)):
                return _value(m) * row.units[unit]
        if any(re.search(rf"\b{stem}", text) for stem in _UNITS.values() if stem not in ("plat", "kost", "pet[oa]", "kub", "lask")):
            return None  # a jar of something whose jar isn't known
        if "szt" in row.units:
            size = 1.3 if re.search(r"\bduz", text) else 0.7 if re.search(r"\b(?:mal[aey]|malych|malutk\w+|niewielk\w+)\b", text) else 1.0
            if m := re.search(rf"{_NUM}(?!\s*(?:cm|mm|min|stop|%|godz|x\b))", text):
                return _value(m) * row.units["szt"] * size
            if _SINGLE.search(text):
                return row.units["szt"] * size
        return None


def _plain(text: str) -> str:
    for sign, plain in _SIGNS.items():
        text = text.replace(sign, plain)
    text = re.sub(r"[a-z]+", lambda m: _WORDS.get(m[0], m[0]), fold(text))
    text = re.sub(r"\b(\d+) i 0\.5\b", r"\1.5", text)
    return re.sub(r"\b(\d*\.?\d+) 1 kg\b", r"\1 kg", text)


def _value(m: re.Match) -> float:
    if not m[1]:
        return 1.0
    values = [_one(x) for x in (m[1], m[2]) if x]
    return sum(values) / len(values)


def _one(text: str) -> float:
    total = 0.0
    for part in re.sub(r"\s*/\s*", "/", text.replace(",", ".")).replace(" i ", " ").split():
        top, _, bottom = part.partition("/")
        total += float(top) / (float(bottom) or 1 if bottom else 1)
    return total


def prepare(recipe: Recipe, table: Table) -> None:
    """Grams don't depend on what is at home, so they are worked out once."""
    dry = bool(re.search(r"namocz|moczy|namacz", fold(" ".join(recipe.steps))))
    weight = recipe.water
    for need in recipe.needs:
        parts = re.split(r"\s(?:lub|albo)\s", need.text or need.amount)
        for i, name in enumerate(need.options):
            text = parts[i] if len(parts) == len(need.options) > 1 else parts[0] if need.amount else need.text
            grams = table.grams(name, text, dry)
            if grams is None and len(parts) > 1:
                grams = table.grams(name, parts[0], dry)
            need.eaten[name] = (table.values(name, need.text or need.amount, dry), grams)
        if need.options and not need.optional:
            weight += need.eaten[need.options[0]][1] or 0
    recipe.salt = _salt(recipe, weight)
    meal = recipe.meals[0] if recipe.meals else ""
    # the author gave no number of portions: a guess from the weight, always shown as a guess
    by_weight = round(weight / {"zupa": 420, "deser": 130, "sałatka": 250, "śniadanie": 250}.get(meal, 380))
    recipe.guess = 1
    kcal = count(recipe, set(), 0.0, 1)["kcal"]  # mayonnaise and pastry: light, but nobody eats it all
    recipe.guess = max(1, min(50, max(by_weight, math.ceil(kcal / 800))))


def _salt(recipe: Recipe, weight: float) -> float | None:
    """Grams in the whole dish; 0: no salt; None: 'to taste'."""
    need: Need | None = next((n for n in recipe.needs if "sól" in n.options), None)
    if need is None:
        return 0.0
    grams = need.eaten["sól"][1]
    if grams is None and re.search(r"szczypt\w+ soli", fold(" ".join(recipe.steps))):
        return 0.4
    # more than 2.5% of the dish is salt for water or a crust, nobody eats it
    return grams if grams is not None and grams <= 0.025 * weight else None


def count(recipe: Recipe, have: set[str], salt_each: float, portions: int = 0) -> dict:
    """For one portion. Things that can be left out count only when they are at home."""
    portions = portions or recipe.portions or recipe.guess
    total, left_out, counted, parts = [0.0] * len(FIELDS), [], 0, []
    for need in recipe.needs:
        if "sól" in need.options:
            continue
        name = next((o for o in need.options if o in have), "")
        if need.optional and not name:
            continue
        name = name or next(iter(need.options), "")
        if not name:
            left_out.append(need.line)
            continue
        row, grams = need.eaten[name]
        if grams is None:
            if not row.minor:
                left_out.append(name)
            continue
        counted += not row.minor
        eaten = [value * grams / 100 for value in row.per100]
        total = [a + b for a, b in zip(total, eaten, strict=True)]
        parts.append({"name": name, "grams": round(grams), **{f: round(v, 1) for f, v in zip(FIELDS, eaten, strict=True)}})
    added = salt_each * portions if recipe.salt is None else recipe.salt
    total[FIELDS.index("salt")] += added
    out = {name: round(value / portions, 1) for name, value in zip(FIELDS, total, strict=True)}
    return {**out, "added_salt": round(added / portions, 1), "to_taste": recipe.salt is None, "left_out": list(dict.fromkeys(left_out)),
            "parts": parts,
            "whole": {name: round(value, 1) for name, value in zip(FIELDS, total, strict=True)},
            "known": counted > 0 and out["kcal"] < 1500 and len(left_out) * 2 <= counted, "portions": portions}
