"""Wrong numbers look just like right ones, so known dishes and every kind of amount are checked."""

import pytest

from kuchnia import nutrition
from kuchnia.app import shipped
from kuchnia.match import meatless
from kuchnia.recipes import own

FOOD, TABLE, RECIPES = shipped()
BY_TITLE = {r.title: r for r in RECIPES if not r.source}
BOOK = [r for r in RECIPES if r.source == "book"]


def recipe(ingredients, steps="", portions=1, meals="obiad"):
    r = own({"id": 1, "title": "x", "meals": meals, "minutes": 0, "portions": portions, "url": "", "ingredients": ingredients,
             "steps": steps}, FOOD)
    nutrition.prepare(r, TABLE)
    return r


@pytest.mark.parametrize(("name", "text", "grams"), [
    ("mąka", "pół szklanki mąki", 75), ("mąka", "1 i pół szklanki mąki", 225), ("mąka", "20-30 dag mąki", 250),
    ("mąka", "1 kg mąki", 1000), ("mąka", "2 kopiaste łyżki mąki", 18), ("jajka", "2 jajka", 104), ("jajka", "2 żółtka", 36),
    ("jajka", "6 żółtek", 108), ("jajka", "jajko", 52), ("jajka", "jajka", None), ("cukier", "½ łyżeczki cukru", 2.1),
    ("mleko", "3/4 litra mleka", 772), ("mleko", "litr mleka", 1030), ("mleko", "1 1/2 szklanki mleka", 386),
    ("tuńczyk", "2 puszki tuńczyka po 170 g", 340), ("ziemniaki", "pół kilograma ziemniaków", 425), ("sól", "szczypta soli", 0.4),
    ("czosnek", "4 ząbki na 1 kg pomidorów", 16), ("olej lub oliwa", "olej do smażenia", None),
    ("olej lub oliwa", "2 szklanki oleju do smażenia", None), ("cebula", "duża cebula", 143), ("cebula", "2 cebule", 220),
])
def test_grams(name, text, grams):
    assert TABLE.grams(name, text) == (None if grams is None else pytest.approx(grams, rel=0.03))


def test_every_ingredient_has_values():
    assert set(FOOD.names) == set(TABLE.rows)
    for name, rows in TABLE.rows.items():
        for _, v in rows:
            kcal, protein, fat, carbs, salt = v.per100
            assert min(v.per100) >= 0 and protein + fat + carbs <= 101 and salt <= 100, name
            # energy has to agree with what it comes from; alcohol, acids, minerals and fibre explain the rest
            if name not in ("mocny alkohol", "wino", "piwo", "ocet", "proszek do pieczenia", "kakao") and not v.minor:
                assert abs(kcal - 4 * protein - 9 * fat - 4 * carbs) <= max(35, 0.25 * kcal), name


@pytest.mark.parametrize(("title", "low", "high"), [
    ("Jajecznica na maśle", 250, 400), ("Naleśniki", 400, 650), ("Spaghetti carbonara", 650, 900), ("Kotlet schabowy", 450, 650),
])
def test_known_dishes(title, low, high):
    assert low < nutrition.count(BY_TITLE[title], set(), 1.0)["kcal"] < high


def test_built_in_recipes_are_plausible():
    for r in BY_TITLE.values():
        n = nutrition.count(r, set(), 1.0)
        assert n["known"] and 60 < n["kcal"] < 1000 and n["salt"] < 8, r.title


def test_salt():
    assert nutrition.count(recipe("200 g ryżu\nsól"), set(), 1.5)["added_salt"] == 1.5
    assert nutrition.count(recipe("200 g ryżu\nsól", "Dodaj szczyptę soli."), set(), 1.5)["added_salt"] == 0.4
    given = nutrition.count(recipe("1 kg ryżu\nłyżeczka soli", portions=2), set(), 1.5)
    assert given["added_salt"] == 3 and not given["to_taste"]
    crust = nutrition.count(recipe("1 kg ziemniaków\n1 kg soli"), set(), 1.0)
    assert crust["to_taste"] and crust["salt"] < 2
    assert nutrition.count(recipe("200 g ryżu"), set(), 1.5)["added_salt"] == 0


def test_what_is_at_home_is_counted():
    r = recipe("100 g masła lub oleju\n100 g orzechów (opcjonalnie)")
    butter, oil = (nutrition.count(r, have, 0)["kcal"] for have in (set(), {"olej lub oliwa"}))
    assert butter < 760 < 870 < oil
    assert nutrition.count(r, {"masło", "orzechy"}, 0)["kcal"] > butter + 500


def test_unknown_amounts_are_named():
    n = nutrition.count(recipe("500 g makaronu\nser żółty\n2 łyżki karmelu\npieprz"), set(), 0)
    assert n["left_out"] == ["ser żółty", "2 łyżki karmelu"] and not n["known"]


def test_portions_only_divide():
    r = recipe("1 kg ryżu", portions=0)
    assert r.guess > 1
    one, two = (nutrition.count(r, set(), 0, p)["kcal"] for p in (1, 2))
    assert one == pytest.approx(2 * two, abs=0.2)


def test_book():
    assert len(BOOK) > 800 and len({r.key for r in RECIPES}) == len(RECIPES)
    for r in BOOK:
        assert r.url.startswith("https://pl.wikibooks.org/wiki/") and r.steps and 1 <= r.guess <= 50, r.title
        n = nutrition.count(r, set(), 1.0)
        assert not n["known"] or 20 < n["kcal"] < 1500, r.title


@pytest.mark.parametrize(("line", "options"), [
    ("2 szklanki maślanki", ["kefir"]), ("łyżeczka ostrej papryki", ["papryka w proszku"]), ("2 papryki", ["papryka"]),
    ("250 ml wywaru z kury (str. 77)", ["bulion"]), ("pęczek pietruszki", ["natka pietruszki"]), ("mielony cynamon", ["cynamon"]),
    ("słoik konfitury wiśniowej", ["dżem"]), ("0,5 kg kapusty kwaszonej", ["kapusta kiszona"]),
    ("porcja włoszczyzny bez kapusty", ["włoszczyzna"]),
])
def test_lines_as_the_book_writes_them(line, options):
    assert [n.options for n in recipe(line).needs] == [options]


@pytest.mark.parametrize(("lines", "expected"), [
    ("2 jajka\n100 g masła lub smalcu", True), ("2 jajka\n100 g smalcu", False), ("mleko\n6 płatków żelatyny", False),
    ("ryż\n1 l wywaru z żeberek", False), ("ryż\n1 l bulionu drobiowego lub warzywnego", True), ("ryż\n1 l bulionu", True),
    ("ryż\n80 dag kaszanki", False), ("ryż\n4 filety z dorsza", False), ("ryż\nboczek (opcjonalnie)", True),
])
def test_meatless(lines, expected):
    assert meatless(recipe(lines), FOOD) is expected


def test_parts_add_up():
    for r in RECIPES[::7]:
        n = nutrition.count(r, set(), 1.0)
        assert sum(p["kcal"] for p in n["parts"]) == pytest.approx(n["whole"]["kcal"], abs=1), r.title
        assert n["whole"]["kcal"] == pytest.approx(n["kcal"] * n["portions"], abs=0.06 * n["portions"] + 0.1), r.title
