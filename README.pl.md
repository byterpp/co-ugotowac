# Co ugotować

[English](README.md)

Wpisujesz, co masz w kuchni, a program pokazuje, co z tego zrobisz i czego ewentualnie brakuje. Działa na Twoim komputerze,
w przeglądarce, bez konta i bez instalowania czegokolwiek poza Pythonem 3.11 lub nowszym.

## Uruchomienie

Kliknij dwa razy `Co ugotowac.cmd`. Otworzy się strona http://127.0.0.1:8775. Program wyłączasz przyciskiem „Zamknij program”.

## Co potrafi

- rozumie zwykły zapis („2 duże jajka, resztka sera, pierś z kurczaka”) i podpowiada przy literówkach,
- pokazuje dania, które zrobisz od razu, i te, do których trzeba dokupić jedną, dwie albo trzy rzeczy (sam wybierasz ile),
- podpowiada, jakie zakupy dadzą najwięcej nowych dań, i podaje zamienniki,
- wyżej pokazuje dania, które zużyją rzeczy zaznaczone jako „zużyj najpierw”,
- pokazuje kalorie, białko, tłuszcz, węglowodany i sól na porcję i dla każdego składnika,
- filtruje i układa przepisy według kalorii, białka i soli,
- przelicza porcje, pamięta, co było niedawno gotowane, i po gotowaniu pyta, co się skończyło,
- przyjmuje własne przepisy, także z linku.

## Skąd przepisy

- 116 podstawowych, napisanych na potrzeby tego programu,
- 872 z „Książki kucharskiej” z polskich Wikibooks. Piszą ją ochotnicy, więc poziom jest różny, a część przepisów nie podaje czasu
  ani liczby porcji. Każdy ma odnośnik do oryginału.

## Jak liczone są kalorie i sól

Program zamienia zapis („pół szklanki”, „2 duże cebule”) na gramy i mnoży przez wartości produktów, głównie z bazy USDA.
To szacunek: konkretny ser czy kiełbasa może mieć inne wartości niż typowe, a jajko inną wagę.

- Gdy ilości czegoś nie da się ustalić, program pisze „co najmniej” i wymienia, czego nie policzył.
- Gdy przepis mówi tylko „sól”, przyjmuje 1 g na porcję. Zmienisz to przy przepisie.
- Gdy autor nie podał liczby porcji, program ją zgaduje z wagi składników, mówi o tym i pozwala poprawić.
- Tłuszcz do głębokiego smażenia nie jest liczony, bo większość zostaje na patelni.

## Czego nie robi

- Sprawdza tylko, czy coś masz, a nie ile tego masz.
- Nie ostrzega przed alergenami i nie zastępuje porady dietetyka. „Bez mięsa” oznacza bez mięsa, ryb,
  smalcu, żelatyny i mięsnych wywarów wśród koniecznych składników; w przepisie z książki warto to jeszcze sprawdzić.
- Odczyt przepisu z linku nie zadziała na każdej stronie. Wynik zawsze widać przed zapisaniem.
- Nie używa sztucznej inteligencji. Łączy listę składników z listą przepisów według stałych zasad.

Internet jest potrzebny tylko do odczytania przepisu z linku. Twoje dane są w folderze `dane`.

## Licencje

Kod i podstawowe przepisy: plik `LICENSE`. Przepisy w `src/kuchnia/ksiazka.json` pochodzą z
[Książki kucharskiej](https://pl.wikibooks.org/wiki/Ksi%C4%85%C5%BCka_kucharska), ich autorami są autorzy Wikibooks, a licencją
[CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/deed.pl). Zmieniony jest układ: przepisy podzielono na składniki
i kroki, bez zdjęć i dodatkowych opisów. Wartości odżywcze: USDA FoodData Central, SR Legacy (domena publiczna).

## Dla programistów

Bez zewnętrznych bibliotek. Składniki i przepisy to zwykłe pliki tekstowe: `src/kuchnia/skladniki.txt` i `src/kuchnia/przepisy.txt`.
Testy (`python -m pytest`) sprawdzają też same przepisy: czy kroki używają tego, co jest na liście składników, i niczego więcej.
`narzedzia/ksiazka.py` i `narzedzia/wartosci.py` tworzą od nowa plik z książką i tabelę wartości.
