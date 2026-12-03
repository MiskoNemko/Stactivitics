---
name: stactivitics-tables
description: Maintain Slovak table labels and local date and number formatting when changing the Stactivitics project UI.
---

# Tabuľky v Stactivitics

Pri vytváraní alebo úprave tabuľky v tomto projekte používaj ľudské slovenské názvy stĺpcov. Technické názvy databázových polí nechaj v databáze a analytickej vrstve.

- Dátum zobraz ako `dd.mm.rrrr`; dátum s časom ako `dd.mm.rrrr HH:MM:SS`. Trvanie zobraz ako `HH:MM:SS`, aj pri viac než 24 hodinách. Časové filtre prijímajú rovnaký formát.
- Číselné hodnoty v tabuľkách zaokrúhli na dve desatinné miesta, použi desatinnú čiarku a medzeru medzi tisícmi a miliónmi, napríklad `12 345,67`. Ak je zaokrúhlená desatinná časť `,00`, nezobraz ju: `12 345`. Rok zobraz bez medzery, napríklad `2026`; mesiac zostáva celé číslo. Počty v súvislom texte používajú medzery medzi tisícmi.
- Jednotku uveď v nadpise stĺpca alebo v samostatnom stĺpci. Chýbajúcu hodnotu odlišuj od nuly.
- Používaj spoločné funkcie v `sport_analytics/display.py`; nevytváraj rozdielne lokálne formátovače pre jednotlivé stránky.
- Pri zmene zobrazenia zachovaj pôvodné numerické a dátumové hodnoty v databáze, výpočtoch a grafoch. Výpočet maxima senzora rob nad pôvodnými hodnotami z aktuálne vybraných aktivít.
- Keď zmeníš špecifikáciu alebo jej implementáciu, aktualizuj `SPORT_ANALYTICS_CODEX_SPEC.md`. Nemeň ani neformátuj riadky kódu, ktorých sa zmena netýka.
