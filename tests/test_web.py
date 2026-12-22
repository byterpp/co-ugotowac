import json
import threading
import urllib.error
import urllib.request

import pytest

from kuchnia.app import App
from kuchnia.store import Store
from kuchnia.web import Server


@pytest.fixture
def ask(tmp_path):
    store = Store(tmp_path / "x.sqlite")
    app = App(store)
    server = Server(0, app)
    app.on_quit = lambda: threading.Thread(target=server.shutdown).start()
    thread = threading.Thread(target=server.serve_forever)
    thread.start()

    def ask(path, body=None, **headers):
        data = None if body is None else json.dumps(body).encode()
        headers = {"Content-Type": "application/json", **{k.replace("_", "-"): v for k, v in headers.items()}}
        request = urllib.request.Request(f"http://127.0.0.1:{server.server_port}{path}", data, headers)
        try:
            with urllib.request.urlopen(request, timeout=10) as r:
                raw = r.read().decode()
                return r.status, json.loads(raw) if "json" in r.headers["Content-Type"] else raw
        except urllib.error.HTTPError as e:
            return e.code, json.loads(e.read())

    ask.thread = thread
    yield ask
    server.shutdown()
    server.server_close()
    store.close()


def ready(ask):
    return [r["key"] for r in ask("/api/state")[1]["recipes"] if not r["missing"] and not r["unknown"]]


def test_from_fridge_to_plate(ask):
    assert ask("/api/pantry/add", {"text": "jajka, masło, sól, smok"})[1]["unknown"][0]["word"] == "smok"
    _, state = ask("/api/state")
    assert state["pantry"] == [["jajka", False], ["masło", False]]  # salt is among the things always at home
    assert "jajecznica-na-masle" in ready(ask)
    ask("/api/pantry/soon", {"name": "jajka", "on": True})
    assert ask("/api/state")[1]["recipes"][0]["soon"] == ["jajka"]
    _, shown = ask("/api/recipes/jajecznica-na-masle/2")
    assert shown["needs"][0] == {"name": "jajka", "amount": "6 szt.", "optional": False, "state": "have", "thing": "jajka"}
    assert shown["used"] == ["jajka", "masło"]
    ask("/api/recipes/cooked", {"key": "jajecznica-na-masle", "gone": ["jajka"]})
    _, state = ask("/api/state")
    assert state["pantry"] == [["masło", False]]
    assert next(r for r in state["recipes"] if r["key"] == "jajecznica-na-masle")["ago"] == 0


def test_basics_and_hiding(ask):
    ask("/api/pantry/add", {"text": "jajka, masło"})
    ask("/api/basics", {"name": "sól", "on": False})
    assert "jajecznica-na-masle" not in ready(ask)
    ask("/api/basics", {"name": "sól", "on": True})
    ask("/api/recipes/hide", {"key": "jajecznica-na-masle", "on": True})
    _, state = ask("/api/state")
    assert state["hidden"] == [["jajecznica-na-masle", "Jajecznica na maśle"]] and "jajecznica-na-masle" not in ready(ask)


def test_own_recipe(ask):
    _, new = ask(
        "/api/recipes/add",
        {
            "title": "Moje",
            "ingredients": "2 jajka\nsól i pieprz\nkarmel",
            "steps": "Zrób",
            "meals": ["obiad", "x"],
            "minutes": 20,
            "portions": 3,
        },
    )
    _, shown = ask(f"/api/recipes/{new['key']}")
    assert [(n["name"], n["state"]) for n in shown["needs"]] == [
        ("2 jajka", "missing"),
        ("sól i pieprz", "have"),
        ("karmel", "unknown"),
    ]
    assert shown["meals"] == ["obiad"] and shown["portions"] == 3
    assert ask("/api/recipes/add", {"title": "x", "ingredients": "sól", "minutes": "abc", "portions": 2})[1]["error"].startswith(
        "wpisz czas"
    )
    assert ask("/api/recipes/remove", {"key": "leczo"})[0] == 400
    assert ask("/api/recipes/remove", {"key": new["key"]})[0] == 200
    assert ask(f"/api/recipes/{new['key']}")[0] == 400
    assert (
        ask("/api/recipes/add", {"title": "x", "ingredients": "sól", "url": "javascript:alert(1)", "minutes": 5, "portions": 1})[
            0
        ]
        == 400
    )


def test_other_websites_are_refused(ask):
    assert ask("/")[0] == 200 and ask("/nic")[0] == 404 and ask("/api/nic", {})[0] == 404
    assert ask("/api/state", Host="zla-strona.example")[0] == 403
    assert ask("/api/state", Sec_Fetch_Site="cross-site")[0] == 403
    assert ask("/api/pantry/clear", {}, Content_Type="text/plain")[0] == 403


def test_quit(ask):
    assert ask("/api/quit", {})[0] == 200
    ask.thread.join(5)
    assert not ask.thread.is_alive()


def test_salt_setting_and_book_recipe(ask):
    _, state = ask("/api/state")
    row = next(r for r in state["recipes"] if r["key"] == "k-kapusta-z-grzybami")
    assert row["source"] == "book" and row["n"]["known"]
    before = ask(f"/api/recipes/{row['key']}/2")[1]["nutrition"]
    assert ask("/api/salt", {"grams": 2})[0] == 200
    shown = ask(f"/api/recipes/{row['key']}/1")[1]
    assert shown["cook_for"] == 1 and shown["salt_each"] == shown["nutrition"]["added_salt"] == 2
    assert shown["nutrition"]["kcal"] == pytest.approx(2 * before["kcal"], abs=0.2)
    assert ask("/api/salt", {"grams": 9})[0] == 400 and ask("/api/salt", {"grams": "x"})[0] == 400
