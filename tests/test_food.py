import pytest
from test_recipes import FOOD


@pytest.mark.parametrize(
    "text, wanted",
    [
        ("2 duże jajka, pół kostki masła", ["jajka", "masło"]),
        ("papryka w proszku i papryka", ["papryka w proszku", "papryka"]),
        ("śmietankę, śmietanę", ["śmietanka", "śmietana"]),
        ("ser biały, ser feta, ser", ["twaróg", "feta", "ser żółty"]),
        ("bułka tarta; bułki", ["bułka tarta", "bułki"]),
        ("masło orzechowe", ["masło orzechowe"]),
        ("pierś z kurczaka", ["pierś z kurczaka"]),
        ("ogórki kiszone, ogórek", ["ogórki kiszone", "ogórek"]),
        ("MAKARON\nRyżu", ["makaron", "ryż"]),
        ("makaron", ["makaron"]),
        ("koncentratem pomidorowym", ["koncentrat pomidorowy"]),
        ("krojone pomidory w puszce", ["pomidory z puszki"]),
        ("mąka ziemniaczana, mąka", ["mąka ziemniaczana", "mąka"]),
    ],
)
def test_reading_what_people_type(text, wanted):
    assert FOOD.read_list(text) == (wanted, [])


def test_unknown_words_get_a_suggestion():
    found, unknown = FOOD.read_list("jajka, brokół, smocze mięso, 200 g")
    assert found == ["jajka"] and unknown[0] == {"word": "brokół", "maybe": "brokuł"} and unknown[1]["word"] == "smocze mięso"
