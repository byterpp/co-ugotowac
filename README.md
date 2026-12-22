# co-ugotowac

[Polski](README.pl.md)

"What can I cook?" Type what you have in the kitchen and see what you can make right now, what becomes possible after buying
one, two or three things, and roughly how many calories, macros and how much salt a portion has.

Everything runs on your own computer, in plain Python 3.11+: no libraries, no accounts, no AI model. The interface and the
recipes are in Polish.

## Run

On Windows double-click **Co ugotowac.cmd**. Elsewhere (not tested): `PYTHONPATH=src python -m kuchnia`, then open
`http://127.0.0.1:8775`.

## What it does

- Reads ingredients the way people write them ("2 duże jajka, resztka sera") and suggests corrections for typos.
- Groups dishes by how many things are missing, and works out which single purchase, or pair, makes the most new dishes possible.
- Knows substitutes, puts food that has to be used soon first, and remembers what was cooked lately.
- Filters and sorts by calories, protein, salt, time, meal and "no meat".
- Takes your own recipes, also from a link.

## How it works

```
"pół szklanki mąki" ─► ingredient (dictionary with Polish word forms) ─► grams ─► kcal, protein, fat, carbs, salt
pantry + basics ─────► every recipe: have / substitute / missing / unknown ─► groups and shopping suggestions
```

| Module | What it does |
|---|---|
| `skladniki.txt`, `food.py` | 221 ingredients with their Polish forms, kinds ("chicken breast is chicken") and one-way substitutes |
| `recipes.py` | the recipe format, and free-text ingredient lines split into needs, alternatives and optional extras |
| `match.py` | what is there, what can stand in for it, what is missing, and whether a dish is meat-free |
| `nutrition.py`, `wartosci.txt` | Polish kitchen measures to grams, then values per ingredient and per portion |
| `fetch.py`, `page.py` | reads a recipe from a link: schema.org data first, then the layout of the page |
| `web.py`, `static/index.html` | local server that refuses requests from other websites, and one plain HTML/JS page |

There are 988 recipes: 116 written for this program and 872 converted from the Polish Wikibooks cookbook. `narzedzia/`
holds the scripts that build the cookbook file and the nutrition table.

## Limits

- Nutrition is an estimate from typical values. If an amount is unclear, the result says "at least" and names what was left
  out; for 91 cookbook recipes too little is known to show a number in the list.
- Most cookbook authors give no number of portions. The program then guesses it from the weight, says so, and lets you change it.
- "Salt" without an amount counts as 1 g per portion, which you can change. Fat for deep frying is not counted.
- It checks whether you have something, not how much of it.
- No allergen warnings, and no dietary advice. Nobody has test-cooked the recipes.

## Tests

```
pip install -e ".[dev]"
pytest
```

217 tests. They also check the data: that the steps of the 116 built-in recipes use what is on the ingredient list and nothing
else, that every ingredient has nutrition values, and that its energy agrees with its macros.

## Licences

The code and the 116 built-in recipes are under the MIT licence. The recipes in `src/kuchnia/ksiazka.json` come from
[Książka kucharska](https://pl.wikibooks.org/wiki/Ksi%C4%85%C5%BCka_kucharska) by Wikibooks authors and are under
[CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/). They were changed: split into ingredients and steps, without
pictures and extra descriptions. Nutrition values: USDA FoodData Central, SR Legacy (public domain).
