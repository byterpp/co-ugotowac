"""Reads a recipe from the page itself, for sites without a ready description for search engines.

First the marks inside HTML (itemprop="recipeIngredient"), then the plain layout most sites share: a line that says
'Składniki' with a list under it, and a line that says 'Przygotowanie' with the steps. The second way is a guess,
so the user always sees the result before it is saved.
"""

from __future__ import annotations

import html
import re
from html.parser import HTMLParser

_VOID = {"area", "base", "br", "col", "embed", "hr", "img", "input", "link", "meta", "source", "track", "wbr"}
_INLINE = {"a", "abbr", "b", "bdi", "em", "font", "i", "label", "mark", "small", "span", "strong", "sub", "sup", "time", "u"}
_SKIP = {"script", "style", "noscript", "template", "svg", "button", "select", "nav", "footer", "form"}
_HEADING = re.compile(r"h[1-6]")
_LIST = re.compile(r"(.{0,80}[–-] ?)?(lista )?składnik(i|ów)\b.{0,80}", re.I)
_STEPS = re.compile(r"(sposób )?(przygotowani[ea]|wykonani[ea])\b.{0,40}|jak (zrobić|przygotować)\b.{0,60}|"
                    r"przepis krok po kroku.{0,40}|.{0,80}[–-] ?(przepis|przygotowanie|wykonanie):?", re.I)


class _Reader(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.lines: list[tuple[str, str]] = []  # (li / heading / p, text)
        self.props: dict[str, list[str]] = {}
        self._text: list[str] = []
        self._kind, self._skip, self._skip_depth = "p", "", 0
        self._open: list[list] = []  # [itemprop, tag, how deep in the same tag, index of its first line]

    def _flush(self) -> None:
        text = " ".join("".join(self._text).split())
        if text:
            self.lines.append((self._kind, text))
        self._text = []

    def handle_starttag(self, tag, attrs):
        if self._skip:
            self._skip_depth += tag == self._skip
            return
        if tag in _SKIP:
            self._skip, self._skip_depth = tag, 1
            return
        if tag not in _INLINE:
            self._flush()
            if tag == "li" or _HEADING.fullmatch(tag):
                self._kind = "li" if tag == "li" else "h"
        attrs = dict(attrs)
        for entry in self._open:
            entry[2] += tag == entry[1]
        for prop in (attrs.get("itemprop") or "").split():
            if attrs.get("content"):
                self.props.setdefault(prop, []).append(attrs["content"])
            elif tag not in _VOID and prop in ("recipeIngredient", "ingredients", "recipeInstructions"):
                self._flush()
                self._open.append([prop, tag, 1, len(self.lines)])

    def handle_endtag(self, tag):
        if self._skip:
            self._skip_depth -= tag == self._skip
            if not self._skip_depth:
                self._skip = ""
            return
        for entry in self._open:
            entry[2] -= tag == entry[1]
        if tag not in _INLINE or any(not e[2] for e in self._open):
            self._flush()
        for entry in [e for e in self._open if not e[2]]:
            self._open.remove(entry)
            texts = [text for _, text in self.lines[entry[3]:]]
            self.props.setdefault(entry[0], []).extend([" ".join(texts)] if entry[0] != "recipeInstructions" else texts)
        if tag == "li" or _HEADING.fullmatch(tag):
            self._kind = "p"

    def handle_data(self, data):
        if not self._skip:
            self._text.append(data)


def read(page: str) -> dict | None:
    """The same shape as a schema.org Recipe, or None."""
    reader = _Reader()
    reader.feed(page)
    reader.close()
    reader._flush()
    props = reader.props
    title = next((text for kind, text in reader.lines if kind == "h"), "")
    headings = [re.sub(r"<[^>]+>", " ", x).strip() for x in re.findall(r"<h1[^>]*>(.*?)</h1>", page, re.S | re.I)]
    named = html.unescape(next(iter(re.findall(r"<title[^>]*>([^<]+)", page, re.I)), "")).strip().lower()
    # the first h1 can be the name of the site; the name of the dish opens the window title
    alike = [text for kind, text in reader.lines if kind == "h" and named.startswith(text.lower())]
    title = next(filter(None, alike + headings), title)
    marked = props.get("recipeIngredient") or props.get("ingredients") or []
    result = {"name": title, **{k: props[k][0] for k in ("totalTime", "prepTime", "cookTime", "recipeYield") if k in props}}
    if len(marked) > 1 and props.get("recipeInstructions"):
        return {**result, "recipeIngredient": marked, "recipeInstructions": props["recipeInstructions"]}
    ingredients, steps = _under_headings(reader.lines)
    if servings := next((t for _, t in reader.lines if re.fullmatch(r"(\d+ ?[-–] ?)?\d+ (porcj\w+|os[oó]b\w*)", t)), None):
        result.setdefault("recipeYield", servings)
    return {**result, "recipeIngredient": ingredients, "recipeInstructions": steps} if len(ingredients) > 1 else None


def _under_headings(lines: list[tuple[str, str]]) -> tuple[list[str], list[str]]:
    best, result = 1, ([], [])
    for i, (kind, text) in enumerate(lines):
        if kind == "li" or not _LIST.fullmatch(text):
            continue
        at, found = i + 1, []
        while at < len(lines) and not _STEPS.fullmatch(lines[at][1]):
            kind, text = lines[at]
            in_list = lines[i + 1][0] == "li" or any(k == "li" for k, _ in lines[i + 1:at])
            if len(text) > 200 or in_list and kind != "li" and len(text) > 40 and not text.endswith(":"):
                break  # sentences: the list is over
            if kind != "h":
                found.append((kind, text.lstrip("•·–- ")))
            at += 1
        in_list = [text for kind, text in found if kind == "li"]
        ingredients = in_list if len(in_list) > 1 else [text for _, text in found]
        # other things called 'Składniki' on a page (tags, menus, a calculator) have few amounts or none
        amounts = sum(bool(re.search(r"\d.*[^\W\d]{3}", x)) for x in ingredients)
        if len(ingredients) > 60 or amounts <= best:
            continue
        best = amounts
        titled = at < len(lines) and _STEPS.fullmatch(lines[at][1])
        steps = []
        for kind, text in lines[at + bool(titled):][:40]:
            if (kind == "h" and (steps or not titled)) or _LIST.fullmatch(text):
                break
            if kind != "h":
                steps.append((kind, text))
        listed = [text for kind, text in steps if kind == "li"]
        prose = [text for kind, text in steps if kind != "li" and (titled or len(text) > 40)]
        result = ingredients, listed if len(listed) > 1 and len("".join(listed)) > len("".join(prose)) else prose
    return result
