"""Robi src/kuchnia/wartosci.txt z bazy USDA FoodData Central, SR Legacy 2018-04 (domena publiczna). Uruchamiane ręcznie.

    python narzedzia/wartosci.py FoodData_Central_sr_legacy_food_json_2018-04.zip

Wiersz: nazwa albo nazwa@odmiana | numer w bazie | g w 1 ml | ile gramów waży sztuka, ząbek, puszka... | jadalna część
Zamiast numeru może być pięć liczb: typowa etykieta produktu, którego w bazie nie ma. ~ na początku: bez podanej ilości
nie zmienia wyniku.
"""

import json
import sys
import zipfile
from pathlib import Path

OUT = Path(__file__).parent.parent / "src" / "kuchnia" / "wartosci.txt"
TABLE = """
sól | 2047 | 1.2
~pieprz | 2030 | 0.46
olej lub oliwa | 4582 | 0.92
cukier | 19335 | 0.85 | kostka 4
~papryka w proszku | 2028 | 0.46
~oregano | 2027 | 0.2
~majeranek | 2023 | 0.12
~liść laurowy | 2004 | 0.12 | szt 0.2, lisc 0.2
~ziele angielskie | 2001 | 0.4 | szt 0.1, ziarno 0.1
bulion | 6481 | 1 | kostka 0, szt 0
~bazylia | 2003 | 0.15
~bazylia@swiez | 2044 | 0.1 | lisc 0.5, peczek 25, galazka 2
~tymianek | 2042 | 0.2
~curry | 2015 | 0.4
~kumin | 2014 | 0.4
~kurkuma | 2043 | 0.6
~cynamon | 2010 | 0.52 | laska 3, szt 3
~gałka muszkatołowa | 2025 | 0.47
~chili | 2031 | 0.36 | szt 5
~ocet | 2053 | 1
musztarda | 2046 | 1
ketchup | 11935 | 1.1
majonez | 4025 | 0.93
sos sojowy | 16123 | 1.1
pesto | 6627 | 1
miód | 19296 | 1.4
sezam | 12023 | 0.6
mak | 2033 | 0.58
~rozmaryn | 2036 | 0.22 | galazka 0.5
~goździki | 2011 | 0.42 | szt 0.1
~kminek | 2005 | 0.44
~mięta | 2065 | 0.1 | lisc 0.3, galazka 2, peczek 25
~estragon | 2041 | 0.12
~szałwia | 2038 | 0.14 | lisc 0.3
~kolendra | 2013 | 0.35
~lubczyk | 11297 | 0.2
~cząber | 2039 | 0.28
~melisa | 2065 | 0.1
~zioła prowansalskie | 2042 | 0.2
~szafran | 2037 | 0.14
~kardamon | 2006 | 0.4 | szt 0.2
cukier waniliowy | 19335 | 0.85 | opakowanie 16, laska 3, szt 16
żelatyna | 19177 | 0.65 | opakowanie 20, listek 2
chrzan | 2055 | 1 | sloik 180
kapary | 2054 | 0.58 | sloik 60
przyprawa warzywna | 150 8 0.5 28 56 | 0.9 | kostka 10
sos worcestershire | 6971 | 1.1
tahini | 12698 | 1
smalec | 4002 | 0.87 | kostka 200
smalec@slonin | 10006 | 0.9
wino | 14106 | 1 | kieliszek 100, butelka 750
piwo | 14003 | 1 | butelka 500, puszka 500
mocny alkohol | 14051 | 0.95 | kieliszek 40
jajka | 1123 | 1 | szt 52
jajka@zolt | 1125 | 1 | szt 18
jajka@bial | 1124 | 1 | szt 34
mleko | 1079 | 1.03
masło | 1145 | 0.95 | kostka 200
masło@margaryn | 4610 | 0.95 | kostka 250
śmietana | 1056 | 1 | opakowanie 200, kubek 200
śmietanka | 1052 | 1 | opakowanie 200, kubek 200
jogurt naturalny | 1116 | 1.03 | opakowanie 180, kubek 180
kefir | 1289 | 1.03
ser żółty | 1022 | 0.45 | plaster 20
mozzarella | 1026 | 0.47 | szt 125, kulka 125, opakowanie 125
feta | 1019 | 0.6 | opakowanie 200, kostka 200
parmezan | 1033 | 0.4
ser pleśniowy | 1007 | 0.6 | opakowanie 120
twaróg | 133 18.7 4.7 3.7 0.1 | 0.9 | kostka 250, opakowanie 250
serek śmietankowy | 1017 | 0.97 | opakowanie 150
kurczak | 5006 | 1 | szt 900 | 0.7
kurczak z kością | 5006 | 1 | szt 95 | 0.68
pierś z kurczaka | 5062 | 1 | szt 200
indyk | 5219 | 1 | szt 1000
mięso mielone | 10219 | 1
wieprzowina | 10024 | 1 | plaster 120, szt 120
wieprzowina@karkow | 10070 | 1 | plaster 130, szt 130
wieprzowina@lopatk | 10070 | 1
wieprzowina@poledwic | 10060 | 1 | szt 400
wołowina | 23093 | 1 | plaster 120
cielęcina | 17107 | 1 | plaster 120
jagnięcina | 17017 | 1
królik | 17177 | 1 | szt 1100 | 0.8
kaczka | 5139 | 1 | szt 1300 | 0.6
gęś | 5146 | 1 | szt 2000 | 0.6
wątróbka | 5027 | 1
żeberka | 10070 | 1 | | 0.7
boczek | 10123 | 1 | plaster 15
kiełbasa | 7970 | 1 | szt 150, peto 300, plaster 10
szynka | 7029 | 1 | plaster 20
parówki | 7939 | 1 | szt 50
salami | 7072 | 1 | plaster 6
tuńczyk | 15126 | 1 | puszka 120
łosoś | 15236 | 1 | szt 150
łosoś@wedzon | 15077 | 1 | plaster 20
biała ryba | 15015 | 1 | szt 150
krewetki | 15149 | 1 | szt 10
śledź | 15039 | 1 | szt 80
śledź@solon | 210 14 17 0.5 4.5 | 1 | szt 80
śledź@olej | 260 13 23 0.5 4 | 1 | szt 80
śledź@mat | 210 14 17 0.5 4.5 | 1 | szt 80
pstrąg | 15240 | 1 | szt 180 | 0.6
karp | 15008 | 1 | szt 900 | 0.5
makrela | 15046 | 1 | szt 200 | 0.6
sardynki | 15088 | 1 | puszka 90, szt 12
anchois | 15002 | 1 | szt 4, puszka 45
owoce morza | 15164 | 1
cebula | 11282 | 0.65 | szt 110, plaster 14, peczek 80 | 0.9
~czosnek | 11215 | 0.6 | zabek 4, glowka 40, szt 4
marchew | 11124 | 0.45 | szt 80, peczek 400 | 0.85
pietruszka | 11298 | 0.5 | szt 60 | 0.85
~natka pietruszki | 11297 | 0.25 | peczek 40, galazka 1, garsc 10
seler | 11141 | 0.6 | szt 300, plaster 40 | 0.8
por | 11246 | 0.4 | szt 150 | 0.7
włoszczyzna | 11124 | 0.5 | peczek 500, opakowanie 450, szt 500, porcja 500 | 0.8
ziemniaki | 11352 | 0.65 | szt 130 | 0.85
pomidory | 11529 | 0.7 | szt 130, plaster 20
pomidory z puszki | 11885 | 1 | puszka 400, opakowanie 400, karton 500, sloik 500, szt 60
koncentrat pomidorowy | 11546 | 1.1 | sloik 190, puszka 70, opakowanie 190
suszone pomidory | 11956 | 0.45 | szt 6, sloik 170
ogórek | 11205 | 0.5 | szt 180, plaster 7
ogórki kiszone | 11941 | 0.6 | szt 70
papryka | 11821 | 0.4 | szt 160, strak 160
cukinia | 11477 | 0.5 | szt 280
bakłażan | 11209 | 0.35 | szt 300
brokuł | 11090 | 0.35 | szt 350, glowka 350 | 0.8
kalafior | 11135 | 0.45 | szt 600, glowka 600 | 0.7
kapusta | 11109 | 0.35 | szt 1200, glowka 1200, lisc 30 | 0.85
kapusta kiszona | 11439 | 0.6
kapusta pekińska | 11119 | 0.32 | szt 600, glowka 600
jarmuż | 11233 | 0.09 | garsc 30, peczek 200
szpinak | 11457 | 0.13 | garsc 30, opakowanie 200, peczek 200
sałata | 11252 | 0.2 | szt 250, glowka 250, lisc 10, garsc 25, opakowanie 100
pieczarki | 11260 | 0.35 | szt 18
burak | 11080 | 0.6 | szt 130, peczek 400 | 0.85
dynia | 11422 | 0.5 | | 0.75
kukurydza | 11908 | 0.85 | puszka 280, szt 100, kolba 100
groszek | 11312 | 0.57 | puszka 240, opakowanie 450
fasola | 16145 | 0.72 | puszka 240
fasola@such | 16049 | 0.8
fasolka szparagowa | 11052 | 0.42
ciecierzyca | 16359 | 0.65 | puszka 240
ciecierzyca@such | 16056 | 0.8
soczewica | 16069 | 0.8
groch | 16085 | 0.8
rzodkiewki | 11429 | 0.5 | szt 10, peczek 150
~szczypiorek | 11156 | 0.2 | peczek 25
~koperek | 2045 | 0.12 | peczek 25, galazka 1, garsc 8
~imbir | 11216 | 0.4 | szt 15, kawalek 10, plaster 2
awokado | 9037 | 0.6 | szt 140
oliwki | 9193 | 0.57 | szt 4, sloik 160, puszka 160
szparagi | 11011 | 0.55 | szt 16, peczek 400 | 0.8
kalarepa | 11241 | 0.55 | szt 200
~szczaw | 11457 | 0.13 | peczek 100, garsc 30
seler naciowy | 11143 | 0.45 | szt 40, lodyga 40, galazka 40
fenkuł | 11957 | 0.35 | szt 230
brukselka | 11098 | 0.37
kapusta czerwona | 11112 | 0.35 | szt 1000, glowka 1000 | 0.85
cykoria | 11151 | 0.4 | szt 100
rzepa | 11564 | 0.55 | szt 150
bób | 11088 | 0.6 | | 0.8
kiełki | 11043 | 0.4
grzyby leśne | 11239 | 0.3 | szt 30
grzyby suszone | 11268 | 0.2 | szt 4, garsc 10, opakowanie 20
~rzeżucha | 11591 | 0.14
jabłka | 9004 | 0.5 | szt 150 | 0.8
banany | 9040 | 0.6 | szt 115 | 0.65
~cytryna | 9152 | 1 | szt 45
owoce jagodowe | 9316 | 0.6 | garsc 60, szt 12
owoce jagodowe@borow | 9050 | 0.6 | garsc 60
owoce jagodowe@malin | 9302 | 0.5 | garsc 60
rodzynki | 9298 | 0.6 | garsc 25
orzechy | 12155 | 0.45 | garsc 25, szt 5
orzechy@migdal | 12061 | 0.55 | garsc 25, szt 1.2, opakowanie 100
orzechy@lask | 12120 | 0.5 | garsc 25
pomarańcza | 9200 | 0.75 | szt 140 | 0.7
pomarańcza@sok | 9206 | 1 | szt 80
grejpfrut | 9118 | 0.95 | szt 230 | 0.6
śliwki | 9279 | 0.68 | szt 35
suszone śliwki | 9291 | 0.7 | szt 9
gruszki | 9252 | 0.6 | szt 160 | 0.85
brzoskwinie | 9236 | 0.65 | szt 140, puszka 480 | 0.9
morele | 9021 | 0.65 | szt 35
suszone morele | 9032 | 0.55 | szt 7
winogrona | 9132 | 0.64 | szt 5, kisc 300
wiśnie | 9063 | 0.65 | szt 5 | 0.9
porzeczki | 9084 | 0.47
agrest | 9107 | 0.63
żurawina | 9078 | 0.42
ananas | 9266 | 0.7 | szt 900, plaster 80, puszka 340 | 0.55
kiwi | 9148 | 0.75 | szt 75
mango | 9176 | 0.7 | szt 220 | 0.7
melon | 9181 | 0.68 | szt 800 | 0.6
arbuz | 9326 | 0.64 | | 0.6
granat | 9286 | 0.7 | szt 170 | 0.55
figi | 9089 | 0.6 | szt 45
figi@susz | 9094 | 0.6 | szt 9
daktyle | 9087 | 0.6 | szt 8
rabarbar | 9307 | 0.5 | szt 60, lodyga 60
wiórki kokosowe | 12108 | 0.35 | opakowanie 100
pestki | 12036 | 0.58 | garsc 25
makaron | 20120 | 0.4 | opakowanie 400, garsc 40
makaron@ugotowan | 20121 | 0.55
ryż | 20044 | 0.78 | torebka 100, opakowanie 100
ryż@ugotowan | 20045 | 0.65
kasza gryczana | 20009 | 0.7 | torebka 100
kasza jęczmienna | 20005 | 0.8 | torebka 100
kasza jaglana | 20031 | 0.8 | torebka 100
kasza manna | 20066 | 0.7
kuskus | 20028 | 0.7
bulgur | 20012 | 0.65
płatki owsiane | 8402 | 0.4
mąka ziemniaczana | 20027 | 0.65
mąka | 20081 | 0.6
bułka tarta | 18079 | 0.5
chleb | 18060 | 0.3 | kromka 35, szt 35, bochenek 500, plaster 35
bułki | 18349 | 0.3 | szt 60
tortilla | 18970 | 1 | szt 60
ciasto francuskie | 18337 | 1 | opakowanie 275, plat 275, szt 275
drożdże | 18375 | 0.65 | opakowanie 7
drożdże@swiez | 18374 | 1 | kostka 100
proszek do pieczenia | 18369 | 0.9 | opakowanie 15
soda | 18372 | 0.9
kakao | 19165 | 0.36
czekolada | 19902 | 0.6 | tabliczka 100, szt 100, kostka 5
dżem | 19297 | 1.3 | sloik 280
masło orzechowe | 16098 | 1.05
mleko kokosowe | 12118 | 1 | puszka 400
gnocchi | 160 3.8 0.3 34 1.2 | 0.6 | opakowanie 500
pierogi | 190 6 5 30 1 | 1 | szt 30, opakowanie 400
kasza kukurydziana | 20022 | 0.65
mąka żytnia | 20064 | 0.45
mąka razowa | 20080 | 0.5
mąka gryczana | 20011 | 0.5
ciasto filo | 18338 | 1 | plat 19, opakowanie 250
biszkopty | 18423 | 0.3 | szt 7, opakowanie 120
herbatniki | 435 7 11 75 1 | 0.4 | szt 6, opakowanie 100
płatki kukurydziane | 370 7 1 84 1.3 | 0.12 | opakowanie 250
galaretka | 380 8 0 85 0.3 | 0.9 | opakowanie 75
budyń | 355 0.5 0.1 87 0.1 | 0.7 | opakowanie 40
mleko w proszku | 1212 | 0.5
mleko skondensowane | 1095 | 1.3 | puszka 530
~kawa | 14209 | 1
tofu | 16426 | 1 | kostka 180, opakowanie 180
"""
IDS = {1008: "kcal", 1003: "protein", 1004: "fat", 1005: "carbs", 1079: "fibre", 1093: "sodium"}


def main() -> None:
    with zipfile.ZipFile(sys.argv[1]) as z:
        data = json.loads(z.read(z.namelist()[0]))["SRLegacyFoods"]
    foods = {str(f["ndbNumber"]): f for f in data}
    out = ["# Zrobione przez narzedzia/wartosci.py, nie poprawiać ręcznie. W 100 g produktu surowego, część jadalna.",
           "# Węglowodany bez błonnika, jak na polskich etykietach. Sól to sód razy 2,5.",
           "# nazwa@odmiana | kcal białko tłuszcz węglowodany sól | g w 1 ml | waga sztuki i innych miar | część jadalna | źródło"]
    for line in TABLE.strip().splitlines():
        name, source, density, units, part = ([x.strip() for x in line.split("|")] + ["", ""])[:5]
        if source.isdigit():
            food = foods[source]
            v = {k: 0.0 for k in IDS.values()}
            v |= {IDS[n["nutrient"]["id"]]: n.get("amount") or 0 for n in food["foodNutrients"] if n["nutrient"]["id"] in IDS}
            values = [v["kcal"], v["protein"], v["fat"], max(0, v["carbs"] - v["fibre"]), v["sodium"] * 2.5 / 1000]
            origin = f"USDA {food['fdcId']}: {food['description']}"
        else:
            values, origin = [float(x) for x in source.split()], "typowa etykieta"
        out.append(" | ".join([name, " ".join(f"{x:.4g}" for x in values), density, units, part or "1", origin]))
    OUT.write_text("\n".join(out) + "\n", encoding="utf-8", newline="\n")


if __name__ == "__main__":
    main()
