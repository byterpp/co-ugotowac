import io
import json
import urllib.error
from email.message import Message

import pytest

from kuchnia.fetch import FetchError, fetch

RECIPE = {
    "@type": ["Recipe"],
    "name": "Zupa &amp; coś",
    "totalTime": "PT1H15M",
    "recipeYield": ["4", "4 porcje"],
    "recipeIngredient": ["2 jajka", " 200 g&nbsp;mąki "],
    "recipeInstructions": [
        {"@type": "HowToSection", "itemListElement": [{"@type": "HowToStep", "text": "<p>Raz</p>"}]},
        "Dwa<br>Trzy",
    ],
}


def opener(text):
    def open_(request, timeout):
        reply = io.BytesIO(text.encode())
        reply.headers = Message()
        return reply

    return open_


def test_recipe_from_a_link():
    page = f'<script type="application/ld+json">{json.dumps({"@graph": [{"@type": "WebPage"}, RECIPE]})}</script>'
    assert fetch("https://kuchnia.example/zupa", opener(page)) == {
        "title": "Zupa & coś",
        "minutes": 75,
        "portions": 4,
        "ingredients": "2 jajka\n200 g mąki",
        "steps": "Raz\nDwa\nTrzy",
        "url": "https://kuchnia.example/zupa",
    }


def test_problems_are_explained():
    def refused(request, timeout):
        raise urllib.error.HTTPError(request.full_url, 403, "", None, None)

    for open_, message in [(refused, "nie wpuściła"), (opener("<p>nic</p>"), "nie znalazłem")]:
        with pytest.raises(FetchError, match=message):
            fetch("https://kuchnia.example/", open_)
    for url in ("file:///C:/x", "javascript:alert(1)", "zupa"):
        with pytest.raises(FetchError, match="link"):
            fetch(url, opener(""))


MARKS = """<title>Zupa - Strona</title><h1>Strona</h1><h2>Zupa</h2><meta itemprop="totalTime" content="PT20M">
<meta itemprop="recipeYield" content="2200 g zupy"><ul>
<li itemprop="recipeIngredient"><span><b>jajka</b><i> 2 szt.</i></span></li>
<li itemprop="recipeIngredient">sól</li></ul><div itemprop="recipeInstructions"><div>Ugotuj</div><p>Zjedz</p></div>"""
LAYOUT = """<h1>Placek</h1><script>var x = "<li>5 kg zlota</li>"</script><p>Składniki:</p><p>bez cukru</p><p>4 porcje</p>
<h3>Składniki na placek:</h3><ul><li>2 jajka</li><li>300 g mąki</li></ul><p>Na wierzch:</p><ul><li>50 g masła</li></ul>
<h3>Przygotowanie</h3><p>Wymieszaj.</p><p>Upiecz.</p><h3>Komentarze</h3><p>Pycha</p>"""
UNTITLED = """<h1>Placek</h1><p>Składniki</p><ul><li>2 jajka</li><li>300 g mąki</li></ul>
<p>Wszystko razem długo mieszaj w misce, aż będzie gładkie.</p><ul><li>menu</li><li>kontakt</li></ul>"""


@pytest.mark.parametrize(
    "page, wanted",
    [
        (MARKS, ("Zupa", 20, 0, "jajka 2 szt.\nsól", "Ugotuj\nZjedz")),
        (LAYOUT, ("Placek", 0, 4, "2 jajka\n300 g mąki\n50 g masła", "Wymieszaj.\nUpiecz.")),
        (UNTITLED, ("Placek", 0, 0, "2 jajka\n300 g mąki", "Wszystko razem długo mieszaj w misce, aż będzie gładkie.")),
    ],
)
def test_sites_without_a_description_for_search_engines(page, wanted):
    r = fetch("https://kuchnia.example/x", opener(page))
    assert (r["title"], r["minutes"], r["portions"], r["ingredients"], r["steps"]) == wanted
