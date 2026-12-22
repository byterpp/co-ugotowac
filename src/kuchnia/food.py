"""The dictionary of ingredients (skladniki.txt): finds them in a text, knows what is a kind of what and what replaces what."""

from __future__ import annotations

import difflib
import re
import unicodedata
from dataclasses import dataclass, field

_SPECIAL = str.maketrans({"ł": "l", "Ł": "L", "–": "-", "\u00a0": " "})
MEAT = ("mięso", "ryby")
# Words around ingredients in what people type: '2 duże jajka', 'pół kostki masła', 'trochę mleka'
_FILLER = set(("i oraz a z ze w na do mam jest sa pol cwierc troche resztka resztki kilka pare duzo malo szt sztuk sztuka "
               "sztuki g dag kg ml l litr litra gram gramow opakowanie opakowania paczka paczke kostka kostke kostki "
               "puszka puszke puszki sloik sloika sloiki szklanka szklanki lyzka lyzki lyzek lyzeczka lyzeczki lyzeczek "
               "zabek zabki garsc peczek plaster plastry plasterki glowka glowki duzy duza duze duzych maly mala male "
               "malych sredni srednia srednie swiezy swieza swieze swiezych mrozony mrozona mrozone mrozonych jeden jedna "
               "jedno dwa dwie trzy cztery piec czerwony czerwona czerwone zielony zielona zielone zolty zolta zolte "
               "bialy biala biale mlody mloda mlode gotowany gotowana gotowane ugotowany ugotowana ugotowane surowy "
               "surowa surowe").split())


def fold(text: str) -> str:
    """No diacritics, lower case, same length: positions found in the result are valid in the original."""
    out = "".join(unicodedata.normalize("NFD", c)[0] for c in text.translate(_SPECIAL))
    return "".join(c.lower() if len(c.lower()) == 1 else c for c in out)


@dataclass
class Food:
    names: dict[str, str] = field(default_factory=dict)  # name -> its section
    kinds: dict[str, str] = field(default_factory=dict)  # pierś z kurczaka -> kurczak
    instead: dict[str, list[str]] = field(default_factory=dict)
    basics: list[str] = field(default_factory=list)  # what nearly every kitchen has
    forms: list[tuple[str, re.Pattern]] = field(default_factory=list)

    @classmethod
    def load(cls, text: str) -> Food:
        new, section = cls(), ""
        for number, raw in enumerate(text.splitlines(), 1):
            line = raw.strip()
            if not line or line.startswith("#"):
                continue
            if line.startswith("["):
                section = line.strip("[]")
                continue
            left, colon, right = line.partition(":")
            if not colon:
                raise ValueError(f"składniki, linia {number}: brakuje dwukropka")
            values = [v.strip() for v in right.split(",") if v.strip()]
            if line.startswith("~"):
                new.instead[left[1:].strip()] = values
                continue
            name, _, kind = left.lstrip("*").partition(" > ")
            new.names[name] = section
            if kind:
                new.kinds[name] = kind.strip()
            if left.startswith("*"):
                new.basics.append(name)
            new.forms.append((name, re.compile("|".join(_pattern(v) for v in sorted([name, *values], key=len, reverse=True)))))
        for name in [*new.kinds.values(), *new.instead, *(v for vs in new.instead.values() for v in vs)]:
            if name not in new.names:
                raise ValueError(f"składniki: „{name}” nie ma własnej linii")
        return new

    def spans(self, text: str) -> list[tuple[str, int, int]]:
        """Ingredients in the order of the text. In 'papryka w proszku' only the longer name counts."""
        folded = fold(text)
        hits = [(name, m.start(), m.end()) for name, pattern in self.forms for m in pattern.finditer(folded)]
        hits.sort(key=lambda h: (h[1] - h[2], h[1]))
        kept: list[tuple[str, int, int]] = []
        for h in hits:
            if all(h[2] <= k[1] or h[1] >= k[2] for k in kept):
                kept.append(h)
        return sorted(kept, key=lambda h: h[1])

    def find(self, text: str) -> list[str]:
        return list(dict.fromkeys(name for name, _, _ in self.spans(text)))

    def read_list(self, text: str) -> tuple[list[str], list[dict]]:
        """What the user typed: the ingredients, and the words that mean nothing here with the closest known name."""
        found, unknown = [], []
        for part in re.split(r"[,;\n]+", text):
            spans = self.spans(part)
            found += [s[0] for s in spans]
            rest = fold(part)
            for _, a, b in spans:
                rest = rest[:a] + " " * (b - a) + rest[b:]
            words = [(m.start(), m.end()) for m in re.finditer(r"[a-z-]{2,}", rest) if m[0] not in _FILLER]
            if words and not spans:
                word = part[words[0][0]:words[-1][1]].strip()
                unknown.append({"word": word, "maybe": self.closest(word)})
        return list(dict.fromkeys(found)), unknown

    def closest(self, word: str) -> str:
        names = {fold(n): n for n in self.names}
        close = difflib.get_close_matches(fold(word), names, 1, 0.7)
        return names[close[0]] if close else ""

    def is_meat(self, name: str) -> bool:
        return self.names.get(name) in MEAT


def _pattern(form: str) -> str:
    if form.startswith("="):
        return rf"\A[\s\d,.]*(?:(?:g|dag|kg)\s+)?{re.escape(fold(form[1:]))}\s*\Z"
    body = "".join(r"[a-z]*" if c == "*" else r"\s+" if c == " " else re.escape(c) for c in fold(form))
    return rf"(?<![\w]){body}(?![\w])"
