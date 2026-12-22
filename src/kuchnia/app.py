"""What the page can ask for. No HTTP here: requests come as a path and a dict, answers leave as a dict."""

from __future__ import annotations

from functools import cache
from pathlib import Path

from . import fetch, match, nutrition, recipes
from .food import Food
from .store import Store

HERE = Path(__file__).parent


class Problem(Exception):
    """Something the user can fix. The text is shown on the page."""


@cache
def shipped() -> tuple[Food, nutrition.Table, list[recipes.Recipe]]:
    """Files that come with the program; reading the whole book takes about a second."""
    def text(name: str) -> str:
        return (HERE / name).read_text(encoding="utf-8")

    food, table = Food.load(text("skladniki.txt")), nutrition.Table(text("wartosci.txt"))
    found = [*recipes.load(text("przepisy.txt"), food), *recipes.book(text("ksiazka.json"), food)]
    for r in found:
        nutrition.prepare(r, table)
    return food, table, found


class App:
    def __init__(self, store: Store, on_quit=lambda: None, get=fetch.fetch):
        self.store, self.on_quit, self.get = store, on_quit, get
        self.food, self.table, self.built_in = shipped()

    def recipes(self) -> list[recipes.Recipe]:
        mine = [recipes.own(r, self.food) for r in self.store.rows("SELECT * FROM recipes ORDER BY id")]
        for r in mine:
            nutrition.prepare(r, self.table)
        return [*mine, *self.built_in]

    def _kitchen(self) -> tuple[dict[str, bool], list[str], set[str]]:
        pantry = {n: soon for n, soon in self.store.pantry().items() if n in self.food.names}
        basics = [n for n in self.store.basics(self.food.basics) if n in self.food.names]
        return pantry, basics, {*pantry, *basics}

    def state(self) -> dict:
        pantry, basics, have = self._kitchen()
        hidden = self.store.hidden()
        every, salt = {r.key: r for r in self.recipes()}, self.store.salt()
        results = match.ranked(list(every.values()), have, pantry, self.food, self.store.last_cooked(), self.store.today())
        shown = [r for r in results if r["key"] not in hidden]
        for r in shown:
            n = nutrition.count(every[r["key"]], have, salt)
            r["n"] = {k: n[k] for k in ("kcal", "protein", "salt", "known")} | {"rough": bool(n["left_out"])}
        sections: dict[str, list[str]] = {}
        for name, section in self.food.names.items():
            sections.setdefault(section, []).append(name)
        return {"pantry": [[n, pantry[n]] for n in self.food.names if n in pantry], "basics": basics, "sections": sections,
                "recipes": shown, "hidden": [[r["key"], r["title"]] for r in results if r["key"] in hidden],
                "meals": recipes.MEALS}

    def show(self, key: str, portions: int = 0) -> dict:
        recipe = self._recipe(key)
        pantry, basics, have = self._kitchen()
        portions = min(portions, 50) or recipe.portions or recipe.guess
        factor = 1.0 if recipe.source else portions / recipe.portions  # amounts inside sentences are left as they are
        needs = []
        for n in recipe.needs:
            state, thing = match.judge(n, have, self.food)
            amount = recipes.scale(n.amount, factor)
            needs.append({"name": n.line or " lub ".join(n.options), "amount": amount,
                          "optional": n.optional, "state": state, "thing": thing})
        if recipe.source:  # 'sól i pieprz' is one line but two needs; the worst of them is shown
            order = [match.HAVE, match.CHECK, match.INSTEAD, match.UNKNOWN, match.MISSING]
            lines: dict[str, dict] = {}
            for n in needs:
                if n["name"] not in lines or order.index(n["state"]) > order.index(lines[n["name"]]["state"]):
                    lines[n["name"]] = n
            needs = list(lines.values())
        used = {match.judge(n, have, self.food)[1] for n in recipe.needs}
        shown = {k: getattr(recipe, k) for k in ("key", "title", "meals", "minutes", "portions", "steps", "url", "source")}
        eaten = nutrition.count(recipe, have, self.store.salt(), portions if recipe.source else recipe.portions)
        return {**shown, "needs": needs, "cook_for": portions, "used": [n for n in pantry if n in used], "nutrition": eaten,
                "salt_each": self.store.salt()}

    def _recipe(self, key: str) -> recipes.Recipe:
        found = next((r for r in self.recipes() if r.key == key), None)
        if found is None:
            raise Problem("nie ma już takiego przepisu")
        return found

    def post(self, path: str, body: dict) -> dict:
        name, on = _text(body, "name", 100), body.get("on") is True
        match path.strip("/").split("/"):
            case ["pantry", "add"]:
                found, unknown = self.food.read_list(_text(body, "text", 5000))
                if not found and not unknown:
                    raise Problem("wpisz, co masz, np. jajka, ryż, cebula")
                basics = self.store.basics(self.food.basics)
                self.store.put([n for n in found if n not in basics])
                return {"found": found, "unknown": unknown}
            case ["pantry", "remove"]:
                self.store.take([name])
            case ["pantry", "soon"]:
                self.store.soon(name, on)
            case ["pantry", "clear"]:
                self.store.take(list(self.store.pantry()))
            case ["basics"]:
                if name not in self.food.names:
                    raise Problem("nie znam takiego składnika")
                rest = [n for n in self.store.basics(self.food.basics) if n != name]
                self.store.set_basics([*rest, name] if on else rest)
                if on:
                    self.store.take([name])
            case ["salt"]:
                grams = body.get("grams")
                if not isinstance(grams, (int, float)) or not 0 <= grams <= 5:
                    raise Problem("dosalanie może mieć od 0 do 5 g na porcję")
                self.store.set_salt(round(grams * 2) / 2)
            case ["recipes", "read"]:
                try:
                    return self.get(_text(body, "url", 2000))
                except fetch.FetchError as e:
                    raise Problem(str(e)) from e
            case ["recipes", "add"]:
                return {"key": f"w{self.store.add_recipe(self._own(body))}"}
            case ["recipes", "remove"]:
                key = _text(body, "key", 100)
                if self._recipe(key).source != "own":
                    raise Problem("wbudowanego przepisu nie da się usunąć, ale można go ukryć")
                self.store.remove_recipe(int(key[1:]))
            case ["recipes", "hide"]:
                self.store.hide(self._recipe(_text(body, "key", 100)).key, on)
            case ["recipes", "cooked"]:
                self.store.cook(self._recipe(_text(body, "key", 100)).key)
                gone = body.get("gone")
                self.store.take([n for n in gone if isinstance(n, str)] if isinstance(gone, list) else [])
            case ["quit"]:
                self.on_quit()
            case _:
                raise LookupError
        return {}

    def _own(self, body: dict) -> dict:
        limits = {"title": 200, "ingredients": 10_000, "steps": 30_000, "url": 2000}
        r = {name: _text(body, name, limit) for name, limit in limits.items()}
        r |= {"minutes": _number(body, "minutes", 1440), "portions": _number(body, "portions", 50)}
        meals = body.get("meals")
        r["meals"] = ",".join(m for m in recipes.MEALS if isinstance(meals, list) and m in meals)
        if not r["title"] or not r["ingredients"]:
            raise Problem("wpisz nazwę i składniki")
        if not r["minutes"] or not r["portions"]:
            raise Problem("wpisz czas i liczbę porcji")
        if r["url"]:
            try:
                r["url"] = fetch.check_url(r["url"])
            except fetch.FetchError as e:
                raise Problem(str(e)) from e
        return r


def _text(body: dict, name: str, limit: int) -> str:
    value = body.get(name)
    return value.strip()[:limit] if isinstance(value, str) else ""


def _number(body: dict, name: str, most: int) -> int:
    try:
        return max(0, min(most, int(body.get(name) or 0)))
    except (TypeError, ValueError):
        return 0
