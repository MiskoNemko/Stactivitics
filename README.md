# Športová analytika

Lokálna Streamlit aplikácia na import Strava Bulk Exportu, porovnanie rokov a zobrazenie GPS heatmáp. Používateľské rozhranie a databáza sú na jednom počítači. Server počúva iba na `127.0.0.1:8501`.

## Inštalácia a spustenie

Odporúčaný Python je 3.12. Projekt bol pri vývoji skúšaný aj s Python 3.11.9.

Python stiahnite z [oficiálnej stránky verzie 3.12.10](https://www.python.org/downloads/release/python-31210/). Na Windows v časti **Files** vyberte **Windows installer (64-bit)**, spustite ho a dokončite inštaláciu. Ponechajte zapnutú inštaláciu nástroja **Python Launcher** (`py`); odporúčame tiež zaškrtnúť **Add python.exe to PATH**. Na macOS vyberte **macOS 64-bit universal2 installer**. Na Linuxe nainštalujte Python 3.12 cez správcu balíkov svojej distribúcie.

Po inštalácii otvorte nový terminál a skontrolujte verziu: na Windows príkazom `py -3.12 --version`, na macOS a Linuxe príkazom `python3.12 --version`. Potom v priečinku projektu na Windows v PowerShelli spustite:

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\run.ps1
```

Ak nemáte Python 3.12, použite `py -3.11`. Na Linuxe/macOS:

```bash
python3.12 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
sh run.sh
```

Otvorte `http://localhost:8501`. Aplikácia funguje aj s prázdnou databázou. Konfiguráciu upravte skopírovaním `config.example.yaml` do `config.yaml`. Premenné `SPORT_DATABASE` a `SPORT_TIMEZONE` majú prednosť.

## Ako stiahnuť export zo Stravy

Kompletný archív aktivít sa vyžiada na webe Stravy (nie v mobilnej aplikácii):

1. Prihláste sa na [strava.com](https://www.strava.com/) do účtu, ktorého aktivity chcete importovať.
2. Vpravo hore otvorte ponuku profilu, vyberte **Settings / Nastavenia** a potom **My Account / Môj účet**.
3. V časti **Download your account / Stiahnuť účet** kliknite na **Get Started / Začať** a na ďalšej stránke na **Request download / Požiadať o stiahnutie**.
4. Strava pošle na e-mail priradený k účtu odkaz na stiahnutie archívu; príprava môže trvať niekoľko hodín.
5. Stiahnutý ZIP môžete premenovať na `export.zip` a uložiť do priečinka projektu. Nerozbaľujte ho; na stránke **Import** zadajte jeho lokálnu cestu, najprv spustite **Inspect** a potom **Importovať**. Súbory `.zip` projekt ignoruje v Gite.

Postup vychádza z [oficiálnej nápovedy Stravy k hromadnému exportu](https://support.strava.com/en-us/articles/15401919-how-do-i-export-my-strava-data).

## Import

Na stránke Import zadajte lokálnu cestu k ZIP exportu, rozbalenému adresáru alebo samostatnému FIT/GPX/TCX súboru. Podporované sú aj ich `.gz` varianty. Najprv použite Inspect; tento krok nič nezapisuje. Rovnaká logika je dostupná z CLI:

```powershell
.\.venv\Scripts\python.exe -m sport_analytics.cli inspect --source C:\cesta\export.zip
.\.venv\Scripts\python.exe -m sport_analytics.cli import --source C:\cesta\export.zip
.\.venv\Scripts\python.exe -m sport_analytics.cli validate
.\.venv\Scripts\python.exe -m sport_analytics.cli rebuild-heatmaps
```

Import opakovaného exportu spája aktivity podľa Strava ID a hashu dekomprimovaného originálu. Manuálne úpravy športu, účelu, príznakov a tagov zostávajú v samostatných tabuľkách. Poškodené záznamy sa hlásia v reporte. Originálne zdroje zostávajú nedotknuté. Dátum aktivity sa pri štatistikách priraďuje celý k lokálnemu dátumu začiatku.

**Overenie jednotiek:** `csv_distance_unit: auto` rozpozná overený profil dostupného exportu: druhý stĺpec `Distance` (pozícia 17) je v metroch. Pre tento profil sa zároveň použije šport z pozície 3, elapsed time z pozície 5, commute z pozície 9 a názov výbavy z pozície 11. Pri inom CSV je predvolená vzdialenosť v km; `config.yaml` môže nastaviť `m`, `km`, `mi` alebo explicitné `csv_columns`. `Moving Time` a `Elapsed Time` sa interpretujú ako sekundy, `Elevation Gain` ako metre. Inspect ukáže použité mapovanie a jednotku. CSV bez jednoznačného Activity ID sa odmietne.

## Senzory a radar

Prehľad zobrazuje pokrytie hlavných senzorových metrík. Stránka **Senzory** používa tie isté filtre ako prehľad a mapy. Zobrazuje pokrytie, priemer dostupných aktivít, vývoj podľa roku a export senzorových súhrnov. Kliknutie na bunku „Najvyššia hodnota“ ukáže aktivitu, z ktorej maximum pochádza, a pri dostupnom Strava ID aj odkaz na ňu. V detaile aktivity sú časové grafy výkonu, tepu, kadencie, teploty a radaru. Pri FIT súboroch sa ukladá aj senzorový záznam bez GPS, napríklad pri indoor aktivite.

CSV súhrny zahŕňajú priemerný a maximálny výkon, vážený priemer výkonu, tep, kadenciu, teplotu, celkovú prácu a tréningovú záťaž. CSV má pri rovnakej metrike prednosť pred FIT session údajom; zdroj sa zobrazuje v tabuľke. Výkon zo Strava CSV môže byť odhad a aplikácia ho neoznačuje automaticky ako meranie wattmetrom. FIT súhrny navyše zahŕňajú `normalized_power` a `radar_total`.

Na stránke **Aktivity** je zoznam iba na čítanie. Zobrazuje názov, dátum vo formáte `dd.mm.rrrr`, šport, kilometre na dve desatinné miesta a čas v pohybe `HH:MM:SS`. Červené podfarbenie označuje preteky, sivé commute; preteky majú prednosť, ak platia oba príznaky. `⚠️` pri názve označuje chýbajúcu GPS trasu. Kliknutie na riadok otvorí detail trasy a senzorov. Pod tabuľkou možno zvoliť počet záznamov na stránku a prejsť na prvú, predchádzajúcu, vybranú, nasledujúcu alebo poslednú stránku. Úpravy aktivít sa robia v Strave a prejavia sa po opätovnom importe exportu.

Na stránke **Porovnanie rokov** pohyb kurzora v kumulatívnom grafe zobrazí zvislú vodiacu čiaru a tabuľku kilometrov k danému dňu. Tabuľka uvádza rozdiel oproti predchádzajúcemu kalendárnemu roku vo výbere a deltu voči najvyššej hodnote vybraných rokov v tom istom dni. Hodnoty km v informačnom okienku používajú slovenský formát; dátum je len v jeho hlavičke. Chýbajúce porovnanie označuje pomlčka. Tlačidlo vpravo hore pri ovládaní grafu rozbalí graf a celú tabuľku pod ním na celú obrazovku. Pri väčšom počte rokov možno obsah posúvať. Režim sa zatvára tým istým tlačidlom alebo klávesom Esc.

Stránka **Heatmapa** zobrazuje intenzitu návštevnosti aj tenké spojité GPS trasy, ktoré možno vypnúť. Vykreslenie línií je obmedzené na 20 000 bodov, aby mapa zostala svižná; pri skrátení je zobrazené upozornenie a agregovaná heatmapa zostáva úplná. Režimy H3 bunky a Trasy sú na tej istej stránke.

Všetky zobrazované tabuľky majú slovenské názvy stĺpcov, dátumy `dd.mm.rrrr` a číselné hodnoty s desatinnou čiarkou, najviac dvoma desatinnými miestami a medzerami medzi tisíckami. Nulová desatinná časť sa nezobrazuje; roky sú bez medzery. Trvanie aj časové filtre používajú `HH:MM:SS`. V prehľade **Senzorové metriky** aj na stránke Senzory je pri každej metrike uvedený priemer a najvyššia hodnota z vybraných aktivít. Projektové pravidlá formátovania sú v `.agents/skills/stactivitics-tables/SKILL.md`.

Rovnaké slovenské názvy a formátovanie čísel a dátumov používajú aj informačné okienka grafov vrátane senzorov a radaru.

FIT radarové polia sa ukladajú ako pôvodné hodnoty. `radar_speeds` predstavuje relatívnu rýchlosť približovania vozidla v m/s a `radar_ranges` vzdialenosť v metroch podľa [vysvetlenia autora MyBikeTraffic](https://mybiketraffic.substack.com/p/fast-car). Pre približnú rýchlosť vozidla voči ceste treba k relatívnej rýchlosti pripočítať rýchlosť cyklistu v m/s a výsledok vynásobiť 3,6. Nulové prvky osemprvkových polí môžu byť prázdne pozície; `radar_current` zatiaľ ostáva zdrojovou hodnotou bez potvrdeného významu. FIT `field_description` pri týchto developer fields neuvádza jednotky; štandardné radarové `event` polia v [Garmin FIT profile](https://github.com/garmin/fit-cpp-sdk/blob/main/src/fit_event_mesg.hpp) sú iný typ záznamu. `radar_total` je zdrojová FIT hodnota a aplikácia z počtu radarových záznamov neodvodzuje počet unikátnych vozidiel.

Nové databázové tabuľky sú `activity_metrics`, `activity_sensor_records` a `activity_sensor_sources` (migrácia verzie 2). Opakovaný import staršieho FIT súboru doplní senzory aj v databáze vytvorenej pred rozšírením; rovnaké dáta sa nezdvojujú. Pôvodný ZIP si ponechajte, pretože DB neobsahuje binárnu kópiu FIT súborov.

## Údaje a zálohovanie

Databáza je predvolene `data/database/sports.duckdb`. Originálny ZIP si ponechajte osobitne. Adresár `data/`, originálne trasy a ZIP sú ignorované Gitom. Pre bezpečnú zálohu ukončite aplikáciu aj CLI import a skopírujte súbor databázy do `data/backups/`. Obnova: pri vypnutej aplikácii nahraďte DB súbor zálohou. Súčasný CLI a Streamlit zápis do tej istej databázy nespúšťajte.

Pri tisícoch aktivít si pred importom overte voľné miesto; hrubý odhad pre stredný archív je približne 20 GB rezervy. Výkon závisí od počtu GPS bodov. Limit jedného dekomprimovaného súboru je predvolene 200 MB, limit ZIP členov 50 000. Nastavujú sa v `config.yaml`.

## Testy

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
.\.venv\Scripts\python.exe -m pytest -q
.\.venv\Scripts\ruff.exe check .
```

Testy používajú len syntetické dáta. Referenčný scenár kontroluje ročné súčty, filtre, GPS, tagy, senzorové metriky, migráciu a opakovaný import. Reálne FIT súbory nie sú súčasťou repozitára.

## Obmedzenia

- Import používa dávky cez DuckDB a Python namiesto navrhovaného Polars; výkon pri 20 000 aktivitách a miliónoch GPS bodov ešte nebol zmeraný.
- FIT parser nemá end-to-end fixture s platným syntetickým FIT súborom; integračné testy používajú mock.
- Jednotky času a prevýšenia Strava CSV sa môžu líšiť; zatiaľ sú pevne dané.
- Samostatné trasy bez CSV nemajú spoľahlivo odvodené súhrnné metriky a lokálny dátum; slúžia primárne na mapu.
- Zobrazenie trás je limitované na 20 000 GPS bodov. Pri prekročení sa zobrazí upozornenie.
- Zálohovanie je manuálne; test obnovy syntetickej databázy je súčasťou testov.
- Heatmapa je dostupná bez mapového podkladu. Streamlit a Pydeck môžu pri prvom načítaní frontendových zdrojov potrebovať internet. Režim s online podkladom nie je zapnutý.
- Stránka Aktivity neponúka lokálne úpravy kategorizácie ani tagov; zmeny sa robia v Strave a následne sa importuje nový export.
