"""Compares recipes with what is in the kitchen. Only presence counts, not amounts."""

from __future__ import annotations

import re
from datetime import date

from .food import Food, fold
from .recipes import Need, Recipe

HAVE, INSTEAD, CHECK, MISSING, UNKNOWN = "have", "instead", "check", "missing", "unknown"
_ORDER = [HAVE, CHECK, INSTEAD, MISSING, UNKNOWN]


def judge(need: Need, have: set[str], food: Food) -> tuple[str, str]:
    """(state, the thing in the kitchen that decided)"""
    if not need.options:
        return UNKNOWN, ""
    found = []
    for name in need.options:
        if name in have:
            found.append((HAVE, name))
        elif kind := next((k for k in sorted(have) if food.kinds.get(k) == name), None):
            found.append((HAVE, kind))  # they ask for chicken, there is a chicken breast
        elif food.kinds.get(name) in have:
            found.append((CHECK, food.kinds[name]))  # they ask for a breast, there is 'chicken'
        elif not need.exact and (other := next((x for x in food.instead.get(name, []) if x in have), None)):
            found.append((INSTEAD, other))
    return min(found, key=lambda f: _ORDER.index(f[0]), default=(MISSING, ""))


def look(recipe: Recipe, have: set[str], pantry: dict[str, bool], food: Food) -> dict:
    """`have` is everything at hand, `pantry` only what the user listed: name -> has to be used soon.
    `buy` goes with `missing`: the things that would each settle it."""
    out = {"missing": [], "buy": [], "instead": [], "check": [], "unknown": 0, "soon": [], "uses": 0}
    for need in recipe.needs:
        state, thing = judge(need, have, food)
        if pantry.get(thing) and thing not in out["soon"]:
            out["soon"].append(thing)
        out["uses"] += thing in pantry
        if need.optional:
            continue
        name = " lub ".join(need.options)
        if state == MISSING:
            if name not in out["missing"]:  # yolks and whites are two lines, but one thing to buy
                out["missing"].append(name)
                ways = [*need.options, *(k for k, kind in food.kinds.items() if kind in need.options)]
                if not need.exact:
                    ways += [x for o in need.options for x in food.instead.get(o, [])]
                out["buy"].append(list(dict.fromkeys(ways)))
        elif state in (INSTEAD, CHECK):
            out[state].append([name, thing])
        elif state == UNKNOWN:
            out["unknown"] += 1
    return out


_FROM_ANIMALS = {"smalec", "żelatyna", "galaretka"}
_MEATY = re.compile(r"\b(?:mies|drob(?:iu|iow)|kur[ya]\b|kurcz|indy|wolow|wieprz|ciele|zeber|kosc|ryb|kacz)")
_FORGOTTEN = re.compile(r"\b(?:slonin|bocz(?:ek|k)|kielbas|szynk|skwark|smalc)")  # in the steps, but not on the list


def meatless(recipe: Recipe, food: Food) -> bool:
    """Every necessary thing has a version without meat, fish, lard and gelatine. A recipe with an unread line is not promised;
    stocks, the title and the steps of the book are read for meat too."""
    def animal(name: str) -> bool:
        return food.is_meat(name) or name in _FROM_ANIMALS

    for n in recipe.needs:
        if n.optional:
            continue
        line = fold(n.text or n.line)
        if all(animal(o) for o in n.options):
            return False
        if n.options == ["bulion"] and _MEATY.search(line) and "warzywn" not in line:
            return False
    if recipe.source == "book" and _FORGOTTEN.search(fold(" ".join(recipe.steps))):
        return False
    title = fold(recipe.title)
    return " do " in title or not any(food.is_meat(name) for name in food.find(title))


def ranked(recipes: list[Recipe], have: set[str], pantry: dict[str, bool], food: Food, last: dict[str, str],
           today: date) -> list[dict]:
    """Fewest missing things first, then what uses up food that will not last, then what wasn't eaten lately,
    then what uses more of the things on the list."""
    out = []
    for r in recipes:
        seen = look(r, have, pantry, food)
        ago = (today - date.fromisoformat(last[r.key])).days if r.key in last else None
        out.append({"key": r.key, "title": r.title, "meals": r.meals, "minutes": r.minutes, "source": r.source, "ago": ago,
                    "meatless": meatless(r, food), **seen})
    out.sort(key=lambda x: (len(x["missing"]) + x["unknown"], -len(x["soon"]), x["ago"] is not None and x["ago"] < 5, -x["uses"],
                            len(x["instead"]) + len(x["check"]), x["minutes"], x["title"]))
    return out
