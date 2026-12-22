from datetime import date

from test_recipes import FOOD, RECIPES

from kuchnia import match
from kuchnia.recipes import Need, Recipe

TODAY = date(2026, 12, 22)


def recipe(key, *needs, minutes=10):
    return Recipe(key, key, ["obiad"], minutes, 2, list(needs))


def test_states():
    def judge(need, *have):
        return match.judge(need, set(have), FOOD)

    breast = Need(["pierś z kurczaka"])
    assert judge(breast, "pierś z kurczaka") == ("have", "pierś z kurczaka")
    assert judge(breast, "kurczak") == ("check", "kurczak")
    assert judge(Need(["kurczak"]), "pierś z kurczaka") == ("have", "pierś z kurczaka")
    assert judge(breast, "indyk") == ("instead", "indyk")
    assert judge(Need(["śmietana"], exact=True), "jogurt naturalny") == ("missing", "")
    assert judge(Need(["mleko", "kefir"]), "jogurt naturalny", "mleko") == ("have", "mleko")
    assert judge(Need([]), "mleko") == ("unknown", "")
    assert judge(Need(["kurczak z kością"]), "pierś z kurczaka") == ("missing", "")


def test_ranking():
    recipes = [
        recipe("brak", Need(["ryż"])),
        recipe("zwykłe", Need(["jajka"])),
        recipe("pilne", Need(["szpinak"]), minutes=50),
        recipe("wczoraj", Need(["jajka"]), minutes=5),
        recipe("dodatek", Need(["jajka"]), Need(["ryż"], optional=True), minutes=11),
    ]
    got = match.ranked(recipes, {"jajka", "szpinak"}, {"jajka": False, "szpinak": True}, FOOD, {"wczoraj": "2026-12-21"}, TODAY)
    assert [r["key"] for r in got] == ["pilne", "zwykłe", "dodatek", "wczoraj", "brak"]
    assert got[0]["soon"] == ["szpinak"] and got[3]["ago"] == 1 and got[4]["missing"] == ["ryż"]


def test_what_to_buy():
    r = recipe("x", Need(["kurczak"]), Need(["jajka"]), Need(["jajka"]), Need(["ryż", "kasza gryczana"]),
               Need(["natka pietruszki"], optional=True))
    seen = match.look(r, {"mleko"}, {}, FOOD)
    assert seen["missing"] == ["kurczak", "jajka", "ryż lub kasza gryczana"]  # eggs listed twice are bought once
    assert "pierś z kurczaka" in seen["buy"][0] and seen["buy"][1] == ["jajka"] and seen["buy"][2][:2] == ["ryż", "kasza gryczana"]
    for i, ways in enumerate(seen["buy"]):  # every one of them really settles it
        for x in ways:
            assert seen["missing"][i] not in match.look(r, {x}, {}, FOOD)["missing"], x
    assert match.look(r, {"kurczak", "jajka", "ryż"}, {}, FOOD)["buy"] == []


def test_meatless():
    by_key = {r.key: r for r in RECIPES}
    assert match.meatless(by_key["leczo"], FOOD) and match.meatless(by_key["szakszuka"], FOOD)
    assert not match.meatless(by_key["gulasz-wolowy"], FOOD) and not match.meatless(by_key["pasta-z-tunczyka"], FOOD)
    assert not match.meatless(recipe("x", Need([])), FOOD)


def test_more_of_what_is_at_home_goes_first():
    recipes = [recipe("jedno", Need(["jajka"]), minutes=5), recipe("dwa", Need(["jajka"]), Need(["ser żółty"]), minutes=30)]
    have = {"jajka", "ser żółty"}
    assert [r["key"] for r in match.ranked(recipes, have, dict.fromkeys(have, False), FOOD, {}, TODAY)] == ["dwa", "jedno"]
