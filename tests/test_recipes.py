"""The collection itself is checked too: a recipe that uses something it doesn't list would mislead the user."""

from pathlib import Path

import pytest

import kuchnia
from kuchnia.food import Food
from kuchnia.recipes import MEALS, RecipeError, load, own, scale

HERE = Path(kuchnia.__file__).parent
FOOD = Food.load((HERE / "skladniki.txt").read_text(encoding="utf-8"))
RECIPES = load((HERE / "przepisy.txt").read_text(encoding="utf-8"), FOOD)


def family(name):
    return {name, FOOD.kinds.get(name, name)} | {k for k, v in FOOD.kinds.items() if v == name}


@pytest.mark.parametrize("r", RECIPES, ids=lambda r: r.key)
def test_ingredients_and_steps_agree(r):
    said = set(FOOD.find(" ".join(r.steps)))
    listed = {o for n in r.needs for o in n.options}
    general = {"fasolka szparagowa": {"fasola"}, "kapusta kiszona": {"kapusta"}, "ciasto francuskie": set()}  # 'polej fasolkę'
    allowed = listed | {x for o in listed for x in family(o) | general.get(o, set())}
    assert said <= allowed, "steps use something that isn't listed"
    for n in r.needs:
        if not {"sól", "pieprz"} & set(n.options):
            assert any(family(o) & said for o in n.options), f"{n.options} is never used"
    assert r.steps and r.needs and set(r.meals) <= set(MEALS) and 5 <= r.minutes <= 180 and r.portions


def test_minced_meat_and_poultry_say_when_they_are_ready():
    for r in RECIPES:
        needed = {o for n in r.needs if not n.optional for o in n.options}
        if needed & {"kurczak", "kurczak z kością", "pierś z kurczaka", "indyk", "mięso mielone"} and r.key != "rosol":
            text = " ".join(r.steps)
            assert any(w in text for w in ("różow", "biał", "ścięte")), r.title


def test_titles_are_unique():
    assert len({r.key for r in RECIPES}) == len(RECIPES) > 100


@pytest.mark.parametrize(
    "amount, factor, wanted",
    [
        ("250 g", 0.5, "125 g"),
        ("3 szt.", 2, "6 szt."),
        ("1 szt.", 0.5, "1/2 szt."),
        ("1/2 łyżeczki", 2, "1 łyżeczka"),
        ("1,2 l", 2, "2,4 l"),
        ("7 g suchych lub 20 g świeżych", 2, "14 g suchych lub 40 g świeżych"),
        ("szczypta", 3, "szczypta"),
        ("3 szt.", 1, "3 szt."),
        ("1 szt.", 0.1, "1/4 szt."),
        ("2 łyżki", 1.5, "3 łyżki"),
        ("3 łyżki", 2, "6 łyżek"),
        ("1 ząbek", 2, "2 ząbki"),
        ("1 łyżka soku", 1.5, "1 1/2 łyżki soku"),
        ("4 kromki", 0.25, "1 kromka"),
        ("6 podudzi lub 3 uda", 2, "12 podudzi lub 6 ud"),
    ],
)
def test_scaling(amount, factor, wanted):
    assert scale(amount, factor) == wanted


def test_own_recipe_as_people_write_it():
    row = {
        "id": 5,
        "title": "Test",
        "meals": "obiad",
        "minutes": 20,
        "portions": 2,
        "url": "",
        "steps": "1. Zrób\n\n2) Zjedz",
        "ingredients": "- 2 duże jajka\nsól i pieprz\n100 g masła lub oleju\nłyżka karmelu\nNa sos:\n"
        "szklanka wody\nnatka do dekoracji",
    }
    r = own(row, FOOD)
    assert [(n.options, n.optional) for n in r.needs] == [
        (["jajka"], False),
        (["sól"], False),
        (["pieprz"], False),
        (["masło", "olej lub oliwa"], False),
        ([], False),
        (["natka pietruszki"], True),
    ]
    assert r.steps == ["Zrób", "Zjedz"] and r.key == "w5"


def test_mistakes_are_named():
    with pytest.raises(RecipeError, match="linia 2.*smok"):
        load("= A | obiad | 10 | 1\nsmok: 1 szt.", FOOD)
    with pytest.raises(ValueError, match="linia 1"):
        Food.load("bez dwukropka")
