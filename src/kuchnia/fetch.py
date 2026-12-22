"""Takes a recipe from its link. Cooking sites describe recipes for search engines (schema.org Recipe)."""

from __future__ import annotations

import html
import json
import re
import urllib.error
import urllib.request
from urllib.parse import urlsplit

from .page import read

LIMIT = 6_000_000
TYPE = "Możesz też skopiować przepis ręcznie."


class FetchError(Exception):
    pass


def check_url(url: str) -> str:
    parts = urlsplit(url.strip())
    if parts.scheme not in ("http", "https") or not parts.hostname:
        raise FetchError("to nie wygląda na link do przepisu")
    return url.strip()


def fetch(url: str, opener=urllib.request.urlopen) -> dict:
    url = check_url(url)
    request = urllib.request.Request(url, headers={
        "User-Agent": "Mozilla/5.0 (compatible; co-ugotowac/0.1)", "Accept": "text/html", "Accept-Language": "pl,en;q=0.7"})
    try:
        with opener(request, timeout=20) as r:
            raw, charset = r.read(LIMIT), r.headers.get_content_charset() or "utf-8"
    except urllib.error.HTTPError as e:
        raise FetchError("tej strony już nie ma" if e.code in (404, 410) else
                         f"strona nie wpuściła programu (kod {e.code}). {TYPE}") from e
    except (OSError, ValueError) as e:
        raise FetchError(f"nie udało się otworzyć strony. {TYPE}") from e
    try:
        page = raw.decode(charset, "replace")
    except LookupError:
        page = raw.decode("utf-8", "replace")
    found = find_recipe(page) or read(page)
    if found is None:
        raise FetchError(f"nie znalazłem na tej stronie przepisu, który umiem odczytać. {TYPE}")
    return {**from_schema(found), "url": url}


def find_recipe(page: str) -> dict | None:
    for block in re.findall(r"<script[^>]*application/ld\+json[^>]*>(.*?)</script>", page, re.S | re.I):
        try:
            todo = [json.loads(block, strict=False)]
        except ValueError:
            continue
        while todo:
            x = todo.pop(0)
            if isinstance(x, list):
                todo += x
            elif isinstance(x, dict):
                kind = x.get("@type")
                if (kind == "Recipe" or isinstance(kind, list) and "Recipe" in kind) and x.get("recipeIngredient"):
                    return x
                todo += [v for v in x.values() if isinstance(v, (dict, list))]
    return None


def from_schema(r: dict) -> dict:
    ingredients = r.get("recipeIngredient")
    ingredients = ingredients if isinstance(ingredients, list) else str(ingredients).splitlines()
    minutes = _minutes(r.get("totalTime")) or _minutes(r.get("prepTime")) + _minutes(r.get("cookTime"))
    # '4', '4 porcje', 'dla 4 osób', but not '2200 g gulaszu' or '12 sztuk'
    amounts = r.get("recipeYield") if isinstance(r.get("recipeYield"), list) else [r.get("recipeYield")]
    servings = re.compile(r"\b(\d{1,2})\b(?=\s*(?:$|[-–]|porcj|os[oó]b|serving))")
    portions = next((m for a in amounts if (m := servings.search(str(a or "")))), None)
    title = _clean(r.get("name"))
    steps = [s for s in _steps(r.get("recipeInstructions")) if s != title]
    return {"title": title, "minutes": minutes, "portions": min(int(portions[1]), 50) if portions else 0,  # 0: not given
            "ingredients": "\n".join(filter(None, map(_clean, ingredients))), "steps": "\n".join(steps)}


def _clean(value) -> str:
    text = re.sub(r"<[^>]+>", " ", html.unescape(str(value or "")))
    return " ".join(html.unescape(text).split())


def _steps(value) -> list[str]:
    if isinstance(value, list):
        return [s for v in value for s in _steps(v)]
    if isinstance(value, dict):
        return _steps(value.get("itemListElement") or value.get("text") or value.get("name"))
    if not isinstance(value, str):
        return []
    parts = re.split(r"\n+|<br[^>]*>|</p>|</li>", html.unescape(value))
    return [s for s in map(_clean, parts) if s]


def _minutes(value) -> int:
    m = re.fullmatch(r"P(?:(\d+)D)?T?(?:(\d+)H)?(?:(\d+)M)?(?:\d+S)?", str(value or ""))
    return int(m[1] or 0) * 1440 + int(m[2] or 0) * 60 + int(m[3] or 0) if m else 0
