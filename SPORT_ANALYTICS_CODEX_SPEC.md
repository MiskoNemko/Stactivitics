# Sport Analytics — implementačná špecifikácia pre Codex

> Účel dokumentu: kompletné zadanie na vytvorenie lokálnej osobnej analytickej aplikácie nad exportom aktivít zo Stravy. Dokument je určený pre Codex v desktopovej aplikácii a má slúžiť ako zdroj požiadaviek, architektonických rozhodnutí a akceptačných kritérií.

## 0. Inštrukcie pre Codex

Si implementačný agent v lokálnom repozitári. Na základe tohto dokumentu vytvor funkčnú aplikáciu, nie iba návrh architektúry alebo ukážky kódu.

1. Najprv preskúmaj aktuálny pracovný adresár, existujúce súbory, dostupné nástroje a prípadný `AGENTS.md`. Zachovaj existujúcu prácu používateľa.
2. Ak je repozitár prázdny, inicializuj projekt podľa tejto špecifikácie. Ak nie je prázdny, prispôsob návrh existujúcej štruktúre bez zbytočného prepisovania.
3. Ak je dostupný export Stravy, najskôr lokálne preskúmaj jeho štruktúru, hlavičky CSV, formáty, počty a veľkosti súborov. Nevypisuj do logov osobné GPS súradnice, názvy súkromných aktivít ani celý obsah exportu. Ak export ešte nie je dostupný, implementuj a testuj s umelými dátami.
4. Rozdeľ implementáciu na malé overiteľné etapy. Po každej etape spusti relevantné testy, oprav chyby a aktualizuj dokumentáciu.
5. Pokračuj až k funkčnému MVP, pokiaľ to prostredie dovoľuje. Nezastav sa po vytvorení plánu alebo scaffoldingu. Ak niečo blokuje pokračovanie, zdokumentuj konkrétny problém a dokonči ostatné nezávislé časti.
6. Bez výslovného súhlasu používateľa nemaž ani nemodifikuj originálne exportované súbory, neodosielaj osobné dáta na externé služby, nezverejňuj aplikáciu do internetu a nevykonávaj deštruktívne operácie nad existujúcou databázou.
7. Používaj jednoduché, udržiavateľné riešenia. Nepridávaj mikroservisy, zbytočné abstrakcie ani ďalšie technológie mimo zadania bez zdôvodnenia.
8. Všetky nové súbory, príkazy na spustenie, zmeny schémy, testy a známe obmedzenia uveď v `README.md`. Pri odchýlkach od špecifikácie vysvetli dôvod.
9. Zdrojový kód, názvy symbolov a technická dokumentácia môžu byť v angličtine. Používateľské rozhranie preferuj v slovenčine, s bežnými anglickými technickými výrazmi tam, kde to dáva zmysel.
10. Nevyžaduj Strava API kľúč, platené služby ani reálne osobné údaje na spustenie testov.

## 1. Kontext a cieľ projektu

Používateľ je IT developer, má históriu športových aktivít v Strave a chce si vytvoriť vlastnú alternatívu k osobným štatistikám a heatmapám Stravy.

Hlavné požiadavky:

- Import celej histórie zo Strava Bulk Export (ZIP, CSV a originálne FIT/GPX/TCX súbory).
- Interaktívne osobné heatmapy, zobrazovanie trás a filtrovanie mapy podľa športu, obdobia a účelu aktivity.
- Medziročné porovnania počtu aktivít, prejdených/nabehaných kilometrov, času a nastúpaných metrov.
- Porovnanie rovnakých častí rokov (Year to Date, YTD) a kumulatívny priebeh počas roka.
- Filtrovanie jednotlivých športov a podtypov, napr. cestná cyklistika, MTB, gravel, virtuálna cyklistika, beh, trail run, turistika, chôdza, lyžovanie a ostatné športy.
- Možnosť zahrnúť alebo vylúčiť preteky, tréningy, commute (dochádzanie), bežné jazdy a ďalšie vlastné kategórie.
- Možnosť upraviť kategorizáciu, pridávať vlastné tagy a hromadne označovať aktivity.
- Jednotné filtre pre mapy, grafy, tabuľky a exporty výsledkov.
- Pridávanie ďalších aktivít bez duplicít a bez straty používateľských úprav.
- Lokálna prevádzka a kontrola nad vlastnými dátami bez predplatného, plateného cloudu či povinného napojenia na Strava API.

Aktuálne sa nevyžaduje analýza tepu, výkonu, FTP, TSS ani ďalších pokročilých tréningových metrík. Ak sú tieto údaje v exporte, originálne súbory zachovaj, aby sa dali spracovať v budúcnosti. Pre MVP sú prioritou GPS trasy, súhrnné metadáta, kategorizácia a štatistiky.

## 2. Výsledný produkt a spôsob prevádzky

Výsledkom bude **lokálna webová aplikácia v Pythone**, nie natívna desktopová aplikácia. Spustí sa na PC a používateľ ju otvorí v bežnom prehliadači na `http://localhost:8501`.

- V MVP sa server viaže výhradne na loopback (`127.0.0.1`). Aplikácia nie je verejne dostupná.
- Python server, databáza a originálne súbory sú na jednom počítači. Prehliadač nemusí pristupovať k FIT súborom priamo.
- Originály sa spracúvajú pri importe. Pri zobrazovaní grafov a máp sa číta spracovaná databáza, nie všetky súbory odznova.
- Aplikácia musí fungovať bez Strava API. Štatistiky a vlastné dáta musia byť dostupné aj bez internetu. Online mapový podklad môže vyžadovať internet.
- V budúcnosti musí byť možné presunúť aplikáciu a dáta na NAS alebo mini PC. Prístup z iných zariadení bude samostatná etapa s autentifikáciou alebo VPN; nezapínaj ho automaticky.
- Nepotrebujeme Docker, PostgreSQL, React, Node.js ani Java/Spring Boot pre prvú verziu.

## 3. Technologický stack

| Vrstva | Technológia | Účel |
|---|---|---|
| Runtime | Python 3.12 | Preferovaná verzia; over kompatibilitu závislostí |
| UI | Streamlit | Lokálna multipage webová aplikácia |
| Grafy | Plotly | Interaktívne grafy, hover, legendy |
| Mapy | Pydeck / deck.gl | HeatmapLayer, PathLayer, prípadne PolygonLayer |
| Geografický index | H3 | Agregácie návštevnosti geografických buniek |
| Databáza | DuckDB | Lokálna perzistentná analytická databáza, SQL |
| Spracovanie | Polars, prípadne PyArrow | Typované tabuľky, dávkový import |
| FIT | fitdecode | Čítanie FIT vrátane record/session/lap správ podľa potreby |
| GPX | gpxpy | Čítanie trackov a segmentov |
| TCX | lxml alebo bezpečný XML parser | Čítanie trackpointov, lapov a metadát |
| Konfigurácia | YAML + environment variables | Cesty, timezone, mapový podklad, limity |
| Testy | pytest | Unit a integračné testy |
| Kvalita kódu | Ruff | Lint a formátovanie |
| Verzovanie | Git | Iba zdrojový kód a syntetické fixtures |

DuckDB je primárny zdroj pravdy pre spracované dáta. Parquet používaj ako voliteľný export alebo účelovú cache, nie ako povinnú duplicitnú kópiu celej databázy. Nevytváraj PostgreSQL server ani ORM, ak stačí jednoduchá repository vrstva s parametrizovaným SQL.

Závislosti vyber v kompatibilných verziách, zaznamenaj otestované verzie a priprav reprodukovateľný spôsob inštalácie (napr. `pyproject.toml` a uzamknutý súbor závislostí alebo pinovaný `requirements.txt`). Nevyberaj konkrétne verzie len na základe tejto špecifikácie; over ich v prostredí.

## 4. Príprava prostredia pre používateľa

### Čo potrebuje používateľ

- Python 3.12: https://www.python.org/downloads/
- Git: https://git-scm.com/downloads
- Visual Studio Code alebo Codex desktop s prístupom k lokálnemu projektu.
- Kompletný ZIP export zo Stravy: https://www.strava.com/account
- Oficiálny návod na export: https://support.strava.com/hc/en-us/articles/216918437-Exporting-your-Data-and-Bulk-Export
- Odporúčaná rezerva približne 20 GB SSD pre niekoľko tisíc aktivít, bez veľkého archívu fotiek a offline máp. Pri väčšej histórii alebo médiách môže byť potrebných 30–50 GB alebo viac.

Preferované prostredie: Windows, ale kód má fungovať aj na Linuxe a macOS. Používaj `pathlib`, UTF-8 a platformovo nezávislé cesty.

Príklad vytvorenia virtuálneho prostredia vo Windows PowerShell:

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install --upgrade pip
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m streamlit run app.py --server.address 127.0.0.1
```

Linux/macOS:

```bash
python3.12 -m venv .venv
.venv/bin/python -m pip install --upgrade pip
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python -m streamlit run app.py --server.address 127.0.0.1
```

Ak sa zvolí odlišný spôsob balíčkovania, aktualizuj príkazy tak, aby zodpovedali implementácii. Priprav aj jednoduchý `run.ps1` a podľa možnosti `run.sh`, ktoré spustia lokálnu aplikáciu bez nutnosti manuálneho aktivovania venv.

## 5. Štruktúra repozitára

Navrhovaná štruktúra (názvy môžeš rozumne upraviť, zachovaj oddelenie UI a aplikačnej logiky):

```text
sport-analytics/
├── app.py                         # Streamlit entry point
├── pages/                         # Prezentačná vrstva
│   ├── dashboard.py
│   ├── yearly_comparison.py
│   ├── heatmaps.py
│   ├── activities.py
│   ├── import_data.py
│   └── settings.py
├── sport_analytics/               # Aplikačný Python package
│   ├── config.py
│   ├── models.py
│   ├── db/
│   │   ├── connection.py
│   │   ├── migrations/
│   │   └── repositories.py
│   ├── importer/
│   │   ├── strava_export.py
│   │   ├── csv_parser.py
│   │   ├── fit_parser.py
│   │   ├── gpx_parser.py
│   │   ├── tcx_parser.py
│   │   ├── normalization.py
│   │   └── pipeline.py
│   ├── analytics/
│   │   ├── filters.py
│   │   ├── statistics.py
│   │   ├── yearly.py
│   │   ├── heatmaps.py
│   │   └── geospatial.py
│   └── ui/
│       ├── filter_widgets.py
│       ├── charts.py
│       └── map_widgets.py
├── tests/
│   ├── fixtures/                  # Výlučne syntetické / povolené testovacie dáta
│   ├── unit/
│   └── integration/
├── data/                          # Lokálne osobné dáta, ignorované Gitom
│   ├── backups/
│   ├── raw/
│   ├── database/
│   │   └── sports.duckdb
│   ├── cache/
│   └── exports/
├── config.example.yaml
├── .streamlit/
│   └── config.toml
├── requirements.txt
├── requirements-dev.txt
├── pyproject.toml
├── run.ps1
├── run.sh
├── .gitignore
├── README.md
└── SPORT_ANALYTICS_CODEX_SPEC.md
```

Ak použiješ `st.navigation` alebo iný routing namiesto automatického Streamlit multipage mechanizmu, uisti sa, že globálne filtre prežijú prechody medzi stránkami a UI funguje v zvolenej verzii Streamlitu.

`data/` nesmie byť commitnutý. Ignoruj aj `.venv/`, `__pycache__/`, `.env`, lokálnu konfiguráciu, databázové a WAL súbory, reálne FIT/GPX/TCX exporty, ZIP archívy a výstupy s osobnými dátami. Prípadné malé syntetické fixtures explicitne povoľ v testovacom adresári. Nepoužívaj globálne ignorovanie všetkých CSV súborov, ak by tým zmizli testovacie fixtures.

## 6. Vstupné dáta a import

### 6.1 Strava Bulk Export

Typický, nie garantovaný obsah exportu:

```text
strava_export.zip
├── activities.csv
├── activities/
│   ├── 123456.fit.gz
│   ├── 123457.fit
│   ├── 123458.gpx
│   ├── 123459.tcx
│   └── ...
├── gear.csv                       # Ak je dostupný
├── bikes.csv                      # Ak je dostupný
├── photos/                        # Pre MVP ignorovať
└── ...
```

CSV môže obsahovať ID aktivity, dátum, názov, druh športu, vzdialenosť, moving/elapsed time, prevýšenie, commute, typ tréningu, výbavu a cestu k originálnemu súboru. Presné hlavičky, dostupnosť polí, jednotky a formáty sa môžu líšiť. Niektoré stĺpce môžu mať rovnaký názov.

**Nevymýšľaj schému skutočného exportu.** Najskôr implementuj bezpečný inspection krok, ktorý vypíše hlavičky s pozíciami, dostupné formáty, počet záznamov, súhrn veľkostí, chýbajúce súbory a mapovanie polí. Pri nejednoznačných stĺpcoch nevyberaj náhodnú verziu; používaj zdokumentované mapovanie, diagnostiku a konfigurovateľné prepisy. Rešpektuj quoted CSV polia, BOM, Unicode a prípadné prázdne hodnoty.

### 6.2 Spôsoby importu

Podporuj:

- Cestu k lokálnemu ZIP archívu alebo rozbalenému Strava exportu.
- Samostatný FIT, GPX alebo TCX súbor, prípadne adresár s ďalšími aktivitami.
- Gzip kompresiu vrátane `.fit.gz`, `.gpx.gz`, `.tcx.gz`, pokiaľ je formát podporovaný.
- Import iba CSV metadát, ak originálne GPS súbory chýbajú.

Pri veľkých ZIP súboroch preferuj zadanie lokálnej cesty pred uploadom celého archívu do pamäte Streamlitu. Upload jednotlivých súborov môže byť doplnková funkcia. ZIP nemusíš celý rozbaľovať; ak ho rozbaľuješ, iba do vyhradeného adresára a iba relevantné súbory.

Priprav CLI (názvy príkazov môžeš zmeniť a zdokumentovať):

```bash
python -m sport_analytics.cli inspect --source /path/to/strava-export.zip
python -m sport_analytics.cli import --source /path/to/strava-export.zip
python -m sport_analytics.cli import --source /path/to/new-activities/
python -m sport_analytics.cli rebuild-heatmaps
python -m sport_analytics.cli validate
```

CLI a UI musia používať rovnakú importnú logiku. Inspection režim nesmie zapisovať do databázy ani meniť zdrojové súbory. Voliteľný dry-run nech ukáže predpokladaný počet nových, existujúcich a problematických aktivít.

### 6.3 Normalizácia a pravidlá zdrojov

- Strava CSV je preferovaným zdrojom súhrnných metrík, názvu, typu športu a kategorizácie, ak je hodnota dostupná a validná. Tým sa minimalizujú rozdiely oproti štatistikám v Strave.
- Originálny FIT/GPX/TCX je preferovaný zdroj GPS geometrie a časových záznamov. Chýbajúce súhrnné metriky dopĺňaj z originálnych session údajov alebo odvodzuj z trasy iba vtedy, keď je to spoľahlivo možné.
- Ukladaj pôvodné hodnoty alebo relevantné raw metadáta a informáciu o pôvode/odvodení metrík. Chýbajúca hodnota je `NULL`, nie automaticky nula.
- Jednotky interne: vzdialenosť metre, čas sekundy, prevýšenie metre, súradnice WGS84 v stupňoch. V UI kilometre, hodiny/minúty a metre. Normalizáciu jednotiek otestuj na fixtures a over na reálnom CSV; rôzne stĺpce exportu môžu používať rôzne jednotky.
- Pre FIT správne konvertuj Garmin semicircles na stupne, ak ich knižnica už nekonvertovala. Neprekonvertuj hodnoty dvakrát. Rieš chýbajúce a neplatné polia.
- U GPX zachovaj hranice trackov a track segmentov, u TCX hranice trackov/lapov, u FIT relevantné pauzy alebo diskontinuity. Nespájaj neprepojené časti trasy priamkou.
- Čas: preferuj čas s jednoznačnou timezone. Ukladaj UTC timestamp, ak je známy, aj lokálny dátum aktivity pre kalendárne štatistiky. Predvolená používateľská timezone je `Europe/Bratislava`. Pri exporte s naivným dátumom over význam formátu a použi explicitnú konfigurovanú timezone, prípadne označ neistotu; nepovažuj bez overenia každý dátum za UTC. Zohľadni letný čas.
- Štatistiky priraďujú celú aktivitu k jej lokálnemu dátumu začiatku (aj ak prešla cez polnoc). Zdokumentuj toto pravidlo.
- Aktivita bez GPS (Zwift, indoor, plávanie v bazéne, posilňovanie) sa normálne započítava do štatistík, ale neprispieva do geografickej heatmapy. Nevykresľuj fiktívne virtuálne súradnice na reálnej mape; virtuálne športy v MVP defaultne vynechaj z geografickej vrstvy.

### 6.4 Deduplikácia a opakovaný import

- Stabilné interné ID aktivity nezávislé od názvu súboru.
- Pri Strava exporte je primárnym externým identifikátorom Strava Activity ID.
- Pri samostatných súboroch vypočítaj SHA-256 z dekomprimovaného obsahu, aby ten istý súbor v `.fit` a `.fit.gz` forme nebol importovaný dvakrát.
- Pri neskoršom Strava exporte zlúč existujúcu aktivitu z rovnakého súboru, ak je zhoda jednoznačná. Nezlučuj rôzne Strava ID automaticky len preto, že majú rovnaký názov alebo dátum; konflikt reportuj.
- Podobné aktivity s odlišným hashom možno označiť ako potenciálne duplicity (čas, vzdialenosť, šport, trasa), nie automaticky zmazať.
- Opätovný import aktualizuje zdrojové metadáta a zmenené GPS dáta bez vytvorenia duplicitných záznamov a bez straty používateľských tagov alebo override hodnôt.
- Absencia aktivity v ďalšom exporte neznamená automatické odstránenie.
- Transakčne spracuj jednu aktivitu alebo bezpečnú dávku. Po páde musí byť možné pokračovať opätovným importom.
- Chybný súbor nesmie zablokovať všetky ostatné aktivity. Ak sa dajú importovať CSV metadáta, zachovaj ich a označ stav GPS importu.

### 6.5 Importný report

Zobraz počet CSV riadkov, podporované súbory, nové/aktualizované/preskočené aktivity, potenciálne duplicity, úspešne spracované GPS trasy, aktivity bez GPS, neznáme športy, chýbajúce súbory, chyby a varovania. Ukáž trvanie a odhad alebo skutočný nárast databázy. Pri opätovnom importe identických dát očakávaj nula nových aktivít a nezmenené štatistiky.

## 7. Databázový model

Použi verziované SQL migrácie, napr. tabuľku `schema_migrations`. Nasledujúci model je logická schéma, nie príkaz na slepé kopírovanie SQL. Typy a obmedzenia implementuj podľa aktuálnych možností DuckDB a otestuj upsert a foreign keys. Preferuj UUID alebo iné stabilné interné ID; externé ID uchovávaj ako reťazce, aby nevznikli problémy s presnosťou veľkých čísel.

### `activities`

Jeden záznam na aktivitu:

| Pole | Typ / význam |
|---|---|
| `id` | Interný primárny kľúč |
| `strava_activity_id` | Nullable unique VARCHAR |
| `name` | Názov zo zdroja |
| `description` | Voliteľný pôvodný popis |
| `sport_type_raw` | Pôvodný šport |
| `sport_type` | Normalizovaný podtyp športu |
| `sport_group` | Normalizovaná skupina športov |
| `start_time_utc` | TIMESTAMPTZ, ak je známy |
| `local_start_date` | DATE pre kalendárnu analytiku |
| `start_timezone` | Známá alebo predpokladaná timezone |
| `distance_m` | DOUBLE, nullable |
| `moving_time_s` | DOUBLE, nullable |
| `elapsed_time_s` | DOUBLE, nullable |
| `elevation_gain_m` | DOUBLE, nullable |
| `gear_name` / `gear_id` | Voliteľná výbava |
| `is_commute_source` | BOOLEAN, nullable |
| `is_race_source` | BOOLEAN, nullable |
| `workout_type_raw` | Pôvodná hodnota |
| `purpose_source` | Odvodený účel, ak je spoľahlivý |
| `has_gps` | BOOLEAN, indikátor použiteľných reálnych GPS dát |
| `gps_status` | imported / missing / unsupported / error / virtual |
| `source_metadata` | JSON alebo text s raw metadátami a pôvodom údajov |
| `created_at`, `updated_at` | Čas spracovania |

### `source_files`

- `id`, `activity_id`, `source_kind`, relatívna cesta alebo identifikátor ZIP + member path, formát, hash dekomprimovaného obsahu, veľkosť, stav, import run ID, timestamps.
- Jedna aktivita môže mať viac zdrojových súborov, ale pre analytiku zvoľ jednu kanonickú GPS trasu. Nezdvojuj body pri opätovnom importe alternatívneho formátu.
- CSV-only aktivita nemusí mať žiadny originálny súbor.

### `activity_points`

- `activity_id`, `segment_id`, `point_index` (spoločne identifikujú poradie), `timestamp_utc` (nullable), `latitude`, `longitude`, `altitude_m` (nullable).
- Voliteľne `distance_m` ako kumulatívna vzdialenosť z originálu. Ďalšie senzorové polia nie sú súčasťou MVP.
- Ukladaj iba validné body s geograficky prípustnými súradnicami. `(0,0)` neposudzuj ako vždy neplatné; pri podozrivých dátach použij kontext a diagnostiku.
- Zachovaj pôvodné poradie a segmenty aj bez timestampov.

### `activity_heatmap_cells`

- `activity_id`, `resolution`, `cell_id` (H3 string), `distance_m` (voliteľné), `pass_count` (iba ak sa korektne implementuje), verzia algoritmu.
- Unikátny kľúč `(activity_id, resolution, cell_id)` pre základnú metriku návštevnosti.
- Jeden riadok reprezentuje, že aktivita danú bunku navštívila. Umožňuje rýchle prepočítanie heatmapy pre ľubovoľný výber aktivít.
- H3 hodnoty neukladaj ako nepresné floating-point čísla.

### `activity_overrides`

- `activity_id` (PK), `sport_type_override`, `sport_group_override`, `purpose_override`, `is_commute_override`, `is_race_override`, voliteľná používateľská poznámka, `updated_at`.
- Nullable override znamená „použi zdrojovú hodnotu“. Explicitné `false` je platný override, nie chýbajúca hodnota.
- Zmena kategorizácie nemení originálny zdrojový záznam. Umožni reset na pôvodné hodnoty.

### `tags` a `activity_tags`

- `tags`: ID, názov, voliteľná farba, popis, timestamp. Názov má byť unikátny po normalizácii veľkosti písmen a whitespace.
- `activity_tags`: `activity_id`, `tag_id`, composite PK.
- Voliteľne pôvod priradenia (manual / rule) pre budúce pravidlá.

### `import_runs`

História importov: začiatok, koniec, zdroj, stav, počty, diagnostika a verzia importéra. Podľa potreby samostatná tabuľka `import_errors`.

### Analytická vrstva

Vytvor view alebo repository query `effective_activities`, ktorá spája zdrojové údaje a manuálne úpravy. Všetky štatistiky, filter API a mapy používajú efektívne hodnoty.

DuckDB prevádzkuj ako lokálny single-process serverový model. Koordinuj všetky zápisy (import, tagovanie, migrácie) pomocou jedného vlastníka zápisu a vhodného zámku v rámci aplikácie. Nespúšťaj súčasne CLI writer a Streamlit writer proti rovnakému DB súboru; pri konflikte zobraz zrozumiteľnú chybu. Nepoužívaj zdieľané globálne connection objekty bez overenia thread safety. Otváraj a zatváraj spojenia kontrolovane.

## 8. Športy, účely, preteky, commute a vlastné tagy

**Šport a účel aktivity sú nezávislé dimenzie.** Napríklad MTB môže byť pretek, tréning aj commute. Nepoužívaj jeden enum, ktorý by miešal šport s účelom.

Navrhované skupiny a podtypy:

| Skupina | Príklady podtypov |
|---|---|
| Cycling | Ride / Road Ride, Mountain Bike Ride, Gravel Ride, E-Bike Ride, Virtual Ride, ďalšie |
| Running | Run, Trail Run, Virtual Run |
| Walking | Walk |
| Hiking | Hike |
| Winter Sports | Alpine Ski, Nordic Ski, Backcountry Ski, Snowboard, ďalšie |
| Swimming | Swim |
| Other | Workout, Weight Training, Yoga, ďalšie neznáme športy |

Mapovanie založ na reálnych exportovaných hodnotách. Ak Strava export obsahuje iba `Ride`, neodvodzuj bez dôkazu, že ide o cestný bicykel. Neznámy šport zachovaj v raw hodnote a umožni manuálne preklasifikovanie. Virtuálna jazda môže patriť do Cycling skupiny a súčasne mať vlastný podtyp.

Účel aktivity (`purpose`): navrhované hodnoty `regular`, `training`, `race`, `commute`, `trip`, `other`, `unknown`. Používateľ môže doplniť kategórie cez nastavenia (alebo použiť vlastné tagy v MVP, ak je custom purpose editor mimo základného rozsahu).

Commute a race ukladaj ako samostatné nullable booleany, pretože ich možno nezávisle zahrnúť/vylúčiť a zdrojové metadáta nemusia byť úplné. `workout_type` mapuj len podľa overených významov pre konkrétny šport a export. Ak zdroj jasne označuje commute alebo race, použije sa aj pri určení predvoleného purpose; pri konfliktoch zdokumentuj pravidlo (napr. race má prednosť pred commute pri zobrazovaní jedného purpose, oba príznaky však ostávajú zachované).

Pri manuálnej zmene purpose na race/commute ponúkni synchronizované nastavenie príslušného príznaku; používateľ musí vidieť výsledné efektívne hodnoty. Neprepisuj iný nezávislý príznak bez explicitného dôvodu. Testuj konzistenciu pri resetovaní override.

Príklady:

| Názov | Šport | Účel | Commute | Race | Tagy |
|---|---|---|---|---|---|
| Ranná cesta do práce | Ride | commute | true | false | Práca |
| MTB maratón | Mountain Bike Ride | race | false | true | Maratón |
| Nedeľná jazda | Ride | regular | false | false | Kopce |
| Intervalový beh | Run | training | false | false | Intervaly |
| Výlet do Tatier | Hike | trip | false | false | Tatry |
| Zwift | Virtual Ride | training | false | false | Indoor |

Tieto riadky sú syntetické príklady, nie údaje používateľa.

Hromadné úpravy: umožni označiť vyfiltrované alebo vybrané aktivity a pridať/odobrať tag alebo nastaviť účel. Pred potvrdením ukáž počet dotknutých aktivít. Automatické pravidlá podľa názvu, výbavy alebo trasy sú rozšírenie; ak ich implementuješ, najskôr preview/dry-run a nikdy neprepisuj manuálne override bez súhlasu.

## 9. Spoločný filtrovací mechanizmus

Implementuj jeden typovaný objekt `ActivityFilter` a jednu spoločnú query builder/repository funkciu, napr. `get_filtered_activity_ids(filters)`. Nepíš samostatnú odlišnú interpretáciu filtrov pre každý graf.

Požadované filtre:

- Rozsah dátumov alebo vybrané roky.
- Skupina športov a konkrétny podtyp športu (multi-select).
- Účel aktivity (multi-select vrátane unknown).
- Commute: všetky / iba commute / bez commute.
- Race: všetky / iba preteky / bez pretekov.
- Vlastné tagy: zahrnuté, vylúčené; režim match any / match all.
- Rozsah vzdialenosti, voliteľne rozsah trvania a prevýšenia.
- Výbava, ak je dostupná.
- Textové vyhľadávanie názvu v tabuľke aktivít; ak je globálnym filtrom, musí ovplyvňovať aj ostatné výstupy.

Semantika:

- V rámci jednej dimenzie multi-select používa OR; medzi nezávislými dimenziami AND.
- Všetky hodnoty sú defaultne zahrnuté, vrátane neznámych. Odlišuj „všetky“ od „žiadny výber“, ktorý znamená nula výsledkov. UI musí tieto stavy jasne rozlišovať.
- „Iba commute/race“ = explicitne true. „Bez commute/race“ = vylúč explicitne true, ponechaj false aj unknown; UI vysvetlí, že neznáme hodnoty zostávajú zahrnuté. Ak treba, pridaj samostatný filter neznámych.
- Pri tagoch používaj `EXISTS` / `NOT EXISTS` alebo ekvivalent, aby viac tagov nespôsobilo násobenie kilometrov a počtu aktivít.
- Rozsah lokálnych dátumov je inkluzívny na oboch hraniciach.
- Ak sa vzdialenostný alebo časový filter nepoužíva, zahŕňaj aj aktivity bez danej metriky. Pri aktívnom rozsahu NULL hodnoty vylúč a zdokumentuj.
- Mapy používajú rovnaký výber aktivít, ale ďalej vyžadujú použiteľnú reálnu GPS trasu. Zobraz „Vybraných N aktivít, z toho M s GPS na mape“.
- Globálny filter ulož do Streamlit session state a zabezpeč jeho konzistentnosť medzi stránkami. Pridaj tlačidlo „Reset filtrov“.
- Výnimka: porovnávacia stránka môže mať vlastné ovládanie porovnávaných rokov. Musí byť explicitné, či prepisuje globálny dátumový filter alebo používa jeho prienik. Ostatné dimenzie ostávajú spoločné.
- Všetky hodnoty v SQL parametrizuj; dynamické názvy stĺpcov a zoradenie povoľ len z whitelistu.

## 10. Stránky aplikácie a UX

Používaj široký layout, jednoduchú navigáciu, čitateľné KPI, jednotné formátovanie metrík a konzistentné farby športov. Pre MVP nemusí byť aplikácia vizuálnym klonom Stravy. Priorita: funkčnosť, rýchlosť a presnosť.

### 10.1 Dashboard

- KPI: počet aktivít, celková vzdialenosť, moving time, nastúpané metre.
- Rozdelenie podľa športu a účelu.
- Ročné a mesačné objemy, vývoj v čase, stacked grafy podľa športu.
- Tabuľka ročných súčtov, prípadne posledné aktivity.
- Zobraz aktuálne aktívne filtre a informáciu o pokrytí metrík. Vzdialenosť alebo prevýšenie nesčítavaj ako nulu, ak všetky hodnoty chýbajú; zobraz „nedostupné“.

### 10.2 Medziročné porovnanie

- Výber aspoň dvoch rokov a ľubovoľnej skupiny/podtypu športu.
- Ročné súčty: vzdialenosť, čas, počet aktivít, prevýšenie.
- Mesačné porovnanie vybraných rokov, grouped/stacked stĺpcový graf a tabuľka.
- Kumulatívny graf od 1. januára po koniec roka; pre prebiehajúci rok zastav čiaru na dnešnom lokálnom dátume, nevykresľuj budúce mesiace ako reálne nulové hodnoty.
- Režim celý rok vs. YTD (rovnaký kalendárny deň a mesiac každého porovnávaného roka; umožni zvoliť referenčný dátum pre historické porovnanie).
- Absolútny rozdiel a percentuálna zmena medzi rokmi; pri nulovej alebo chýbajúcej základni percentuálnu zmenu zobraz ako nedostupnú, nie nekonečno.
- Pri porovnávaní 29. februára v nepriestupnom roku použi 28. február; pri dennom kumulatívnom grafe zosúlaď kalendárny mesiac/deň, explicitne ošetri 29. február a neporovnávaj slepo day-of-year.
- Umožni export vyfiltrovaných agregácií do CSV.

### 10.3 Heatmaps / Mapy

- Interaktívny pan/zoom, vhodný počiatočný viewport z vybraných dát (alebo bezpečný predvolený viewport pri prázdnom výbere).
- Prepínač zobrazenia: heatmapa, presné/zjednodušené trasy, prípadne H3 bunky.
- Výber intenzity, opacity a farebnej škály. Legenda jasne definuje jednotku intenzity.
- Globálne filtre rokov, športov, účelov, commute, race a tagov.
- Pri výbere iba pretekov zobraz výlučne ich trasy; pri vylúčení commute sa commute nepripočíta.
- Porovnávanie rokov: MVP podporuje zmenu roku rovnakým filtrom. Voliteľne dve mapy vedľa seba s rovnakou farebnou škálou, spoločným viewportom, alebo prekrytie farebne odlíšených trás. Nezavádzaj neporovnateľnou automatickou škálou.
- Detail jednej aktivity z tabuľky: mapa konkrétnej trasy a základné metadáta.

### 10.4 Activities

- Filtrovateľná, zoraditeľná a stránkovaná tabuľka (dátum, názov, šport, účel, vzdialenosť, čas, prevýšenie, commute, race, výbava, tagy, GPS stav).
- Detail aktivity, úprava športu, účelu, príznakov a tagov, reset na pôvodné hodnoty.
- Hromadné tagovanie/kategorizácia s preview.
- Export vybraných aktivít do CSV. GPS export je samostatná explicitná akcia, nie predvolené zdieľanie.

### 10.5 Import

- Zadanie cesty k ZIP/rozbalenému exportu alebo k súborom.
- Inspection/preview, spustenie importu, progress podľa počtu spracovaných súborov, záverečný report.
- Zrozumiteľný stav pri chýbajúcich, poškodených alebo nepodporovaných súboroch.
- História importov a možnosť bezpečne zopakovať import.

### 10.6 Settings

- Timezone a lokálne adresáre, jednotky (default km/m/h), informácia o veľkosti databázy a počte aktivít/GPS bodov.
- Správa vlastných tagov a prípadne kategórií.
- Nastavenie mapového podkladu, H3 rozlíšenia/cache a možnosti regenerácie heatmapových agregácií.
- Zálohovanie: inštrukcie alebo bezpečná funkcia exportu databázy po ukončení zápisov. Originálne dáta nemení.

## 11. Technický návrh heatmáp

Heatmapa je jedna z hlavných požiadaviek, nie kozmetický doplnok. Musí byť vizuálne použiteľná aj pri tisícoch aktivít a nesmie byť založená na opakovanom načítavaní všetkých raw súborov.

### 11.1 Čistenie trás

1. Pri importe validuj súradnice, uchovaj poradie bodov a hranice segmentov.
2. Deteguj nepravdepodobné skoky (napr. vzdialenosť v kombinácii s časovým odstupom a športom). Používaj konfigurovateľné pravidlá, nie univerzálnu hranicu, ktorá by rozbíjala legitímne rýchle športy. Pri chýbajúcich časoch buď konzervatívny.
3. Neinterpoluj cez pauzy, chýbajúce úseky, rôzne segmenty alebo podozrivé skoky. Pri neistote uprednostni vynechanie spojnice a zaznamenaj diagnostiku.
4. Pre line overlay generuj zjednodušenú geometriu podľa potreby, ale zachovaj originálne validné body v DB. Vizuálne zjednodušenie nesmie meniť uložené súhrnné metriky.

### 11.2 Predvolená metrika intenzity

**Počet rôznych aktivít, ktoré navštívili danú geografickú bunku.** Nejde o počet GPS meraní ani nevyhnutne počet prejazdov. Aktivita, ktorá strávila desať minút na križovatke, nemá preto výrazne zvýšiť intenzitu iba v dôsledku veľkého množstva GPS bodov.

Navrhovaný postup:

- Pre každý súvislý segment vzorkuj/interpoluj po vzdialenosti (napr. po 10–25 m, konfigurovateľne podľa cieľového H3 rozlíšenia), aby sa do buniek dostali aj úseky medzi GPS bodmi. Pri krátkych alebo riedkych trasách testuj pokrytie a zachovaj konzervatívne pravidlá medzier.
- Transformuj validné vzorky na H3 bunky, deduplikuj v rámci jednej aktivity a jedného rozlíšenia.
- Predpočítaj typicky H3 rozlíšenie 10/11 pre detail a nižšie rozlíšenie pre širší pohľad (konkrétne hodnoty a sampling over na testoch a podľa veľkosti datasetu).
- Pri agregácii na rodičovské bunky znova deduplikuj `(activity_id, parent_cell_id)`, aby sa jedna aktivita nepočítala viackrát len kvôli návšteve viacerých podbuniek.
- Join s vyfiltrovanými activity IDs a agreguj počet aktivít na bunku. Až výsledok prenášaj do prehliadača.
- Vybrané rozlíšenie a algoritmus ulož v cache metadata, aby bolo možné po zmene pravidiel agregácie prepočítať.

Ilustračný SQL (filtrované ID sú CTE/relation, nie interpolovaný reťazec):

```sql
SELECT h.cell_id, COUNT(DISTINCT h.activity_id) AS activity_count
FROM activity_heatmap_cells h
JOIN filtered_activities f ON f.id = h.activity_id
WHERE h.resolution = ?
GROUP BY h.cell_id;
```

Pri unikátnej štruktúre tabuľky a unikátnom filtrovanom ID môže stačiť `COUNT(*)`. Testuj, že viac tagov ani rodičovské agregácie hodnotu nenásobia.

### 11.3 Vykresľovanie

- Základná heatmapa: Pydeck `HeatmapLayer` s centrami H3 buniek a váhou `activity_count`. Pri legendách vysvetli, že vizuálne vyhladenie nie je presný počet aktivít v ľubovoľnom bode.
- H3 režim: `PolygonLayer` alebo kompatibilná H3 vrstva s tooltipom obsahujúcim presný počet aktivít na bunku.
- Trasy: `PathLayer`, samostatná polyline pre každý segment, farebne podľa športu alebo roku. Pydeck očakáva súradnice `[longitude, latitude]` v bežných geo vrstvách; H3 API používa poradie latitude/longitude podľa konkrétnej metódy. Otestuj zámenu súradníc.
- Zvoľ vhodné rozlíšenie a limit počtu objektov. Pri veľkom výbere použi agregácie, zjednodušenie alebo viewport filter. Ak sa niektoré trasy nezobrazia kvôli limitu, upozorni na to; nesmie sa to tváriť ako kompletný výber.
- Neposielaj do frontendu milióny pôvodných GPS bodov. Výsledok heatmapy cacheuj podľa normalizovaných filtrov, rozlíšenia a verzie dát.
- Pri importe, zmene športu, purpose alebo tagov invaliduj relevantnú cache. Zmena tagu sama osebe nemusí prepočítať H3 bunky; mení iba výber aktivít.
- Režim „počet prejazdov“ je voliteľná pokročilá metrika; implementuj ho len s definovaným pravidlom oddelených návratov do bunky. Nenazývaj počet aktivít počtom prejazdov.

### 11.4 Explorer a unikátne trasy (rozšírenie)

Neskôr pridaj počet navštívených geografických buniek, nové bunky v danom roku, celoživotné pokrytie a porovnanie rokov. H3 bunky nie sú totožné s VeloViewer Explorer Tiles; nepoužívaj názov konkrétnej služby pre nekompatibilný grid. Ak sa implementujú štvorcové explorer tiles, zdokumentuj projekciu a zoom.

Presné unikátne kilometre sú zložitejší problém (map matching, tolerancia paralelných ciest). Nezamieňaj počet buniek × priemer bunky za presnú unikátnu vzdialenosť. Prípadný odhad jasne označ.

## 12. Definície štatistík a príklad dotazu

- `activity_count`: počet unikátnych filtrovaných aktivít, vrátane indoor a aktivít bez GPS.
- `distance_km`: súčet validných `distance_m` / 1000.
- `moving_hours`: súčet validných `moving_time_s` / 3600. Elapsed time zobraz samostatne; pri chýbajúcom moving time ho potichu nenahrádzaj elapsed time.
- `elevation_gain_m`: súčet zdrojového alebo spoľahlivo vypočítaného prevýšenia.
- Priemery počítaj z relevantného počtu neprázdnych hodnôt; uvádzaj pokrytie, ak chýbajú dáta.
- Ročné a mesačné agregácie používajú `local_start_date`, nie implicitnú timezone databázovej session.
- Výsledky zaokrúhľuj až na prezentačnej vrstve, nie pred súčtom. Nezapočítavaj rovnakú aktivitu dvakrát pri zoskupení do hierarchie športov.
- Mesačné/kumulatívne grafy dopĺňajú kalendárne obdobia bez aktivít nulou, ale odlišujú budúce obdobia a metriky, ktoré nie sú dostupné.

Ilustračný SQL:

```sql
SELECT
    EXTRACT(YEAR FROM local_start_date)::INTEGER AS year,
    sport_group,
    COUNT(*) AS activity_count,
    SUM(distance_m) / 1000.0 AS distance_km,
    SUM(moving_time_s) / 3600.0 AS moving_hours,
    SUM(elevation_gain_m) AS elevation_gain_m,
    COUNT(distance_m) AS distance_coverage_count
FROM filtered_activities
GROUP BY 1, 2
ORDER BY 1, 2;
```

Namiesto pevného SQL s fiktívnou tabuľkou `filtered_activities` vytvor reusable CTE/view/repository mechanizmus z kapitoly 9.

## 13. Výkon, disk, zálohy a spoľahlivosť

Cieľový rozsah pre osobné použitie: približne 500 až 20 000 aktivít, potenciálne milióny až desiatky miliónov GPS bodov. Presný objem závisí od dĺžky a frekvencie záznamu.

Orientačné plánovanie disku (bez médií a offline mapových podkladov):

| Aktivity | Originálne súbory | Spracované dáta (hrubý odhad) |
|---:|---:|---:|
| 500 | 50–250 MB | 50–250 MB |
| 1 000 | 100–500 MB | 100–500 MB |
| 5 000 | 0,5–2,5 GB | 0,5–2,5 GB |
| 10 000 | 1–5 GB | 1–5 GB |
| 20 000 | 2–10 GB | 2–10 GB |

Tieto čísla nie sú merania. Niektoré GPX súbory, dlhé aktivity a podrobné H3 agregácie môžu uvedené rozsahy výrazne prekročiť. Celkový disk zahŕňa tiež originálny ZIP, prípadnú extrakciu, Python závislosti, DB WAL/cache a dočasné súbory. Odporúčané minimum pre vývoj: 16 GB RAM, bežné viacjadrové CPU, SSD, približne 20 GB voľného miesta pre stredný dataset. 8 GB RAM môže postačiť pri dávkovom spracovaní menšieho datasetu.

- Pred prvým veľkým importom ukáž dostupné miesto a reálnu veľkosť zdroja. Umožni pilotný import do samostatnej testovacej DB (napr. prvých 100 alebo 500 aktivít), zmeraj veľkosť a extrapoluj s rezervou.
- Parsuj po súboroch a zapisuj body po dávkach cez Arrow/Polars alebo efektívne SQL bulk insert. Vyhni sa Python insertu po jednom bode a načítaniu celej histórie do RAM.
- Preferuj SQL agregácie a limitované dátové sady pre UI. Cacheuj drahé read-only výsledky, nie otvorenú DB connection ako nekontrolovaný globálny objekt.
- Udržuj verziu dát, aby sa po importe a tagovaní refreshli štatistiky.
- Výkonnostné ciele sú orientačné: bežné prepočítanie ročných štatistík ideálne do 1–2 s, agregovaná mapa ideálne do niekoľkých sekúnd pri tisícoch aktivít na bežnom SSD. Zmeraj na dostupnom hardvéri a označ, ak cieľ nie je dosiahnutý. Nevyhlasuj neotestované benchmarky za výsledky.
- Prvý import môže trvať dlhšie; zobraz reálny progress, počet spracovaných a chýb. Nevyžaduj okamžité ukončenie.
- Originálny ZIP uchovaj ako nezmenenú zálohu. Fotky a videá nekopíruj do spracovaného úložiska.
- Zálohuj aj DuckDB, pretože obsahuje používateľské úpravy, ktoré nie sú v Strava exporte. DB súbor kopíruj len pri bezpečne ukončených zápisoch a po checkpoint/close podľa možností DuckDB. Dokumentuj obnovu a testuj ju na syntetickej databáze.

## 14. Bezpečnosť a súkromie

GPS trasy sú citlivé osobné dáta a môžu odhaľovať domov, pracovisko a pravidelné návyky.

- Defaultný bind `127.0.0.1`, nezapínaj verejný tunel, vzdialený prístup alebo `0.0.0.0` bez súhlasu.
- Zachovaj Streamlit ochrany XSRF/CORS; nevypínaj ich ako rýchle riešenie problémov.
- V `.streamlit/config.toml` vypni voliteľný Streamlit usage statistics (`browser.gatherUsageStats = false`) a over podporu zvolenou verziou.
- Žiadne posielanie GPS dát do analytických služieb, LLM, map matching API alebo cloudového úložiska.
- Online mapový podklad môže odhaliť poskytovateľovi IP adresu a geografickú oblasť viewportu, aj keď neposielaš samotné trasy. Jasne to uveď v README a nastaveniach. Vyber podklad s vhodnými licenčnými podmienkami a atribúciou; nepredpokladaj neobmedzené bezplatné používanie verejných tile serverov. Aplikácia má mať použiteľný režim bez podkladu/offline pre vlastné geometrie, ak sa online podklad nedá načítať. Over, či zvolený frontend načítava externé JS/fonty a zdokumentuj offline obmedzenia.
- Nepoužívaj externú službu na geocoding alebo reverzný geocoding bez výslovného opt-in.
- Bezpečné ZIP spracovanie: odmietni traversal (`../`, absolútne cesty), symlinky a extrémne veľké dekomprimované vstupy; kontroluj limity veľkosti, počet členov a dostupný disk. Podobné limity použi pri GZIP a XML. Nevytváraj súbory mimo vyhradenej cesty.
- Bezpečné parsovanie TCX/GPX XML: bez externých entít, DTD a sieťových načítaní; pri použití gpxpy over bezpečnosť parsera alebo pred spracovaním použi bezpečné parsovanie. Chybné dáta reportuj.
- Nikdy nevykonávaj obsah importovaných súborov ako kód. Texty z CSV používaj ako dáta, nie príkazy alebo neescapovaný HTML.
- Pri CSV exporte ošetri formula injection v používateľských textových poliach, ak sa súbor môže otvárať v Exceli alebo inom tabuľkovom editore.
- Logy a test fixtures nesmú obsahovať reálne GPS súradnice ani osobné údaje používateľa. Prípadné debug logovanie s osobnými dátami iba explicitne lokálne na požiadanie.

## 15. Testovanie

Priprav deterministické syntetické testovacie dáta. Ideálne malý export obsahujúci CSV, GPX, TCX, jeden skutočne validný syntetický FIT (vygenerovaný alebo z licenčne vhodnej testovacej vzorky bez osobných dát), gzip súbor, poškodený súbor a aktivitu bez GPS. Ak validný FIT fixture nevieš zabezpečiť, implementuj testovanie parsera cez mock a otvorene označ chýbajúci end-to-end FIT test; neprezentuj ho ako úspešne overený.

### Unit testy

- CSV normalizácia, duplicitné hlavičky, Unicode, quoted polia, chýbajúce hodnoty, jednotky a boolean mapovanie.
- FIT súradnice a gzip, GPX segmenty, TCX track/lap hranice, validácia zemepisných súradníc.
- Časové pásma, prechod cez polnoc, letný čas, priestupný rok.
- Mapovanie športov a účelov, zachovanie unknown a explicitné false override.
- Filter kombinácie AND/OR, prázdny výber, include/exclude tags, NULL semantika.
- H3 deduplikácia, interpolácia a segment boundaries, viacnásobné body pri státí, rodičovská agregácia.
- Percentuálne zmeny pri nule a missing values, YTD hranice, správne agregácie.
- Bezpečné ZIP/GZIP/XML spracovanie.

### Integračné testy

- Import do dočasnej DuckDB databázy vytvorí očakávané aktivity a GPS body.
- Opakovaný identický import nevytvorí duplicity a nezmení agregácie.
- Samostatný súbor a jeho neskorší Strava export sa pri jednoznačnej zhode správne prepoja.
- Manuálne kategórie/tagy prežijú reimport a reset na zdroj funguje.
- Chybný originál nezruší import ostatných aktivít; CSV metadáta ostanú použiteľné.
- Viac tagov jednej aktivity nenásobí sumy ani počet aktivít.
- Rovnaké filtre vrátia rovnakú množinu ID pre štatistiky, export a mapovú vrstvu (mapa navyše odfiltruje aktivity bez reálneho GPS).
- Backup/restore zachová kategorizáciu a súhrny.
- Prázdna databáza a prázdny filter nespôsobia chybu UI.

### Referenčný scenár pre akceptáciu

Vytvor syntetický dataset s nasledujúcimi aktivitami (všetky vzdialenosti známe):

| Rok | Šport | Účel | Commute | Race | km | Reálne GPS |
|---|---|---|---|---|---:|---|
| 2024 | Ride | regular | false | false | 100 | áno |
| 2024 | Ride | commute | true | false | 20 | áno |
| 2024 | Ride | race | false | true | 80 | áno |
| 2024 | Run | regular | false | false | 10 | áno |
| 2025 | Ride | regular | false | false | 120 | áno |
| 2025 | Ride | commute | true | false | 30 | áno |
| 2025 | Ride | race | false | true | 90 | áno |
| 2025 | Run | training | false | false | 15 | áno |
| 2025 | Virtual Ride | training | false | false | 40 | nie |
| 2025 | Hike | trip | false | false | 12 | áno |

Očakávané výsledky:

- Všetky aktivity: 2024 = 210 km (4 aktivity), 2025 = 307 km (6 aktivít).
- Skupina Cycling vrátane Virtual Ride: 2024 = 200 km, 2025 = 280 km.
- Cycling bez commute a bez virtuálnych jázd: 2024 = 180 km, 2025 = 210 km.
- Iba race: 2024 = 80 km, 2025 = 90 km.
- Iba commute: 2024 = 20 km, 2025 = 30 km.
- Všetky aktivity bez commute: 2024 = 190 km, 2025 = 277 km.
- Mapa pri výbere všetkých aktivít za 2025: 6 vybraných aktivít, 5 s reálnym GPS.
- Ak sa dve aktivity nachádzajú v rovnakej H3 bunke, jej activity_count je 2 bez ohľadu na počet záznamov alebo tagov každej z nich.

Doplň timestampy, segmenty, tagy a GPS súradnice podľa potreby testov; dataset neobsahuje reálne údaje používateľa.

## 16. Implementačný plán a definícia hotového MVP

### Etapa A — základ projektu a inspection

- Vytvor prostredie, závislosti, Git ignore, konfiguráciu, README a prázdnu multipage aplikáciu.
- Zabezpeč migrácie, dočasnú DB pre testy a príkaz inspect pre export.
- Priprav syntetický dataset. Aplikácia sa musí spustiť aj bez reálneho exportu a vysvetliť ďalší postup.

### Etapa B — import metadát

- Implementuj CSV, normalizáciu, športy, zdrojové príznaky, import report a deduplikáciu.
- CLI aj UI import.
- Over ročné sumy na syntetickom datasete a prípadne na malej vzorke reálneho exportu.

### Etapa C — GPS import

- Implementuj FIT/GPX/TCX a gzip, kanonické trasy, segmenty, diagnostiku, ukladanie po dávkach.
- Zachovaj aktivity bez GPS v analytike.
- Zobraz detail vybranej aktivity s trasou.

### Etapa D — filtre a štatistiky

- Implementuj `ActivityFilter`, effective activities, jednotnú query vrstvu.
- Dashboard, medziročné a YTD porovnania, kumulatívny graf, export CSV.
- Otestuj presné referenčné súčty a semantiku filtrov.

### Etapa E — heatmapy

- H3 predspracovanie, agregácia podľa filtrovaných ID, Pydeck heatmapa, H3/line režim podľa dostupnosti.
- Testuj počet rôznych aktivít, nie GPS bodov; cache invalidáciu, segmenty a veľké výbery.
- Zabezpeč zobrazenie aj pri nedostupnom podklade, v rozsahu podporovanom zvolenými komponentmi.

### Etapa F — správa aktivít a hardening

- Tagy, manuálne override, hromadné úpravy a reset.
- Bezpečnosť importu, konfigurácia, backup/restore, optimalizácia, chybové stavy.
- Spusti kompletný test suite a lint. Over reálny štart UI, klikateľnosť stránok, filtrov a základných tokov dostupným lokálnym nástrojom.

### MVP je hotové, keď

- [ ] Používateľ nainštaluje závislosti podľa README a spustí aplikáciu na localhost.
- [ ] Aplikácia bezpečne importuje Strava ZIP/adresár, CSV, FIT, GPX, TCX a gzip varianty podľa podporovaných formátov.
- [ ] Import funguje aj bez reálneho GPS pri niektorých aktivitách; problémy sú viditeľné v reporte.
- [ ] Opätovný import nevytvorí duplicity ani nestratí manuálnu kategorizáciu.
- [ ] Dashboard zobrazuje správne ročné/mesačné štatistiky podľa športu a účelu.
- [ ] Medziročné porovnania fungujú pre celý rok aj YTD.
- [ ] Interaktívna heatmapa umožňuje filtrovať športy, roky, commute, race a vlastné tagy.
- [ ] Rovnaký výber aktivít riadi všetky relevantné grafy a mapy.
- [ ] Používateľ môže prezerať aktivity, upravovať kategorizáciu a pridávať/odoberať tagy aj hromadne.
- [ ] Štatistiky sa dajú exportovať do CSV.
- [ ] Reálne dáta nie sú commitnuté do Gitu ani odoslané na externé služby.
- [ ] Testy referenčného scenára prechádzajú; neoverené prípady sú jasne označené.
- [ ] README dokumentuje spustenie, import, konfiguráciu, diskové nároky, zálohu, obnovu a známe obmedzenia.

## 17. Rozšírenia po MVP (neblokujú prvú verziu)

- Explorer Tiles / nové navštívené oblasti a porovnanie geografického pokrytia rokov.
- Porovnanie dvoch heatmáp vedľa seba so spoločnou mierkou a viewportom.
- Preset filtrov (napr. „Cyklistika bez commute“, „Preteky“, „Outdoor aktivity“).
- Štatistiky výbavy, najdlhších aktivít, aktívnych dní, kalendár aktivity.
- Automatické kategorizovanie podľa názvu, trasy a výbavy s preview.
- Inkrementálny import zo sledovaného lokálneho adresára.
- Voliteľná Strava API synchronizácia až po overení podmienok a s výslovným súhlasom používateľa.
- Offline mapové podklady, napr. lokálne vektorové tiles, s vyhodnotením licencie a diskových nárokov.
- Presun na NAS/mini PC, autentifikácia a prístup cez VPN.
- Pokročilé senzorové metriky (tep, výkon, kadencia, FTP, tréningová záťaž) z originálnych FIT súborov.
- FastAPI alebo iný frontend v budúcnosti; analytické služby už majú byť oddelené od Streamlitu.

## 18. Záverečný výstup Codexu

Po implementácii uveď:

1. Čo bolo vytvorené a ktoré etapy sú dokončené.
2. Presné príkazy na inštaláciu, spustenie, inspection, import a testy pre aktuálny projekt.
3. Výsledky skutočne vykonaných testov a lintovania (počet úspešných/neúspešných, ak je dostupný).
4. Či bol dostupný reálny Strava export, alebo bola implementácia overená iba na syntetických dátach.
5. Aký databázový súbor sa používa a kde sú lokálne dáta.
6. Zmerané nároky na disk/výkon, ak boli zmerané; inak ich označ ako odhady.
7. Známe obmedzenia, neimplementované rozšírenia a rozhodnutia, ktoré sa odchýlili od zadania.

**Najdôležitejší výsledok:** súkromná, lokálne spustiteľná Python aplikácia, v ktorej sa dajú porovnať športové aktivity medzi rokmi a interaktívne zobraziť heatmapy s presne tým istým filtrovaním podľa športu, typu aktivity, pretekov, commute a vlastných tagov.

## 19. Rozšírenie: senzorové metriky a radar (2026-12-02)

Používateľ požaduje pridať výkon, tep, kadenciu, teplotu a údaje z cyklistického radaru do tej istej lokálnej aplikácie. Táto sekcia rozširuje predchádzajúci rozsah MVP. Každú ďalšiu zmenu tejto špecifikácie a implementácie treba zapísať aj do tohto súboru.

### Pozorovaný export

Podporovaný export `export.zip` môže obsahovať CSV aktivity a súbory FIT či GPX. Názvy aktivít, súradnice ani hodnoty jednotlivých meraní nepatria do testov či diagnostických logov. CSV môže obsahovať duplicitné hlavičky `Distance`, `Elapsed Time`, `Commute` a dve športové hlavičky. Pre podporovaný profil sú overené pozície (od nuly): šport 3, čas 5 v sekundách, vzdialenosť 17 v metroch, commute 9, názov výbavy 11. CSV môže mať priemerný/maximálny výkon, vážený priemer výkonu, tep, kadenciu, teplotu, prácu a tréningovú záťaž. Dostupnosť polí sa líši podľa aktivity.

Vo FIT správach `record` sa môžu vyskytnúť `power`, `heart_rate`, `cadence`, `temperature` a radarové `radar_current`, `radar_ranges`, `radar_speeds`. Súhrn `radar_total` sa môže vyskytnúť v správe `session`. Radarové polia nemajú vo fitdecode definované jednotky; ich význam sa preto overuje podľa pôvodného dátového poľa MyBikeTraffic. `radar_total` a `radar_current` neprezentuj ako nezávisle overený počet vozidiel.

### Požadovaná implementácia

- Verziovanou, nedestruktívnou migráciou pridaj per-activity senzorové súhrny so zdrojom (`csv` alebo `fit_session`) a časový rad FIT `record` údajov. Chýbajúce hodnoty ostávajú `NULL`/bez riadku. CSV má prednosť pri platnej hodnote, FIT session dopĺňa chýbajúce súhrny.
- Pri FIT importe spracuj GPS a senzory v jednom priechode. Ulož timestamp, výkon (W), tep (bpm), kadenciu (rpm), teplotu (°C), radar_current a pôvodné radar_ranges/radar_speeds ako číselné polia. Zodpovedajúce session súhrny ukladaj oddelene.
- Radarový graf označuje `radar_speeds` ako relatívnu rýchlosť približovania v m/s a `radar_ranges` ako vzdialenosť v m podľa vysvetlenia autora MyBikeTraffic; uložené polia ostávajú bez prevodu. Nulové pozície polí nemusia byť stojace autá. Neodvodzuj počet unikátnych áut z počtu record správ. `radar_total` prezentuj ako zdrojovú hodnotu, nie vlastný výpočet.
- Prehľad a detail aktivity zobrazujú dostupné senzorové súhrny a časové grafy, s pokrytím a rozlíšením CSV vs FIT pôvodu. Pri výbere aktivít používaj rovnaký `ActivityFilter` ako pri ostatných častiach aplikácie. Senzorové hodnoty z CSV sa nesmú označovať ako určite namerané wattmetrom.
- Opätovný import identického súboru nevytvorí duplicitné záznamy. Chybný nový FIT nesmie zmazať už importované senzory ani GPS. Import bez GPS môže stále obsahovať senzorové údaje.
- Pridaj syntetické integračné testy pre CSV metriky, FIT record/session dáta, radarové polia, opakovaný import a migráciu existujúcej databázy. Reálny FIT používaj iba na lokálne overenie polí a štruktúry, nie ako test fixture v repozitári.
- Originálny ZIP nemeň, neodosielaj osobné údaje na externé služby a neimportuj ho do produkčnej databázy bez samostatného výslovného pokynu.

### Implementačný stav

- Migrácia verzie 2 vytvára `activity_metrics`, `activity_sensor_records` a `activity_sensor_sources`; pôvodné aktivity a používateľské úpravy nemení. Pri opakovanom importe vie doplniť senzory k už známemu FIT hashu.
- Import FIT číta `record` a `session` v jednom priechode. GPS body a senzorové záznamy sa ukladajú dávkovo cez PyArrow/DuckDB. CSV súhrny a FIT session súhrny sa uchovávajú oddelene podľa zdroja a analytická vrstva vyberá platnú CSV hodnotu pred FIT hodnotou.
- Identifikovaný CSV profil sa rozpozná podľa presných hlavičiek na overených pozíciách. Pri `csv_distance_unit: auto` používa vzdialenosť zo stĺpca 17 v metroch; iné exporty majú predvolený predpoklad km a umožňujú explicitné mapovanie v konfigurácii.
- Prehľad zobrazuje pokrytie hlavných senzorových metrík. Stránka Senzory zobrazuje pokrytie, medziročný trend a export podľa spoločných filtrov. Detail aktivity má časové grafy senzorov a radarové surové hodnoty. Zdrojový ZIP nie je súčasťou repozitára.
- Syntetické testy pokrývajú migráciu, zdrojovú prioritu metrík, FIT mock, radarové polia, opakovaný import a zachovanie starších dát pri chybnom FIT.

### Overenie Garmin FIT SDK a radaru Varia (2026-12-02)

- [Oficiálny Garmin FIT SDK](https://developer.garmin.com/fit/) opisuje všeobecný formát a profil; nie je to samostatná špecifikácia zariadenia RTL515. [Garmin manuál RTL515](https://www8.garmin.com/manuals/webhelp/GUID-C41F445D-457F-447D-88C8-FE286BF157E9/EN-US/GUID-61CEC398-A031-4909-972D-CB20D968ACBC.html) opisuje radarové zobrazenie na Edge zariadení.
- [Oficiálny FIT profil EventMesg](https://github.com/garmin/fit-cpp-sdk/blob/main/src/fit_event_mesg.hpp) definuje všeobecné `radar_threat_alert`, `radar_threat_count`, `radar_threat_avg_approach_speed` a `radar_threat_max_approach_speed`. Rýchlosti týchto štandardných event polí sú v m/s. [Garmin návod na dekódovanie](https://developer.garmin.com/fit/articles/cookbook/decoding_activity_files.html) uvádza radarom detegované vozidlá medzi príkladmi FIT udalostí.
- Radarové `radar_ranges`, `radar_speeds`, `radar_current` sa môžu nachádzať v `record` správach ako developer fields. Príslušné `field_description` správy nemusia obsahovať jednotky; štandardné radarové `event` polia sú odlišný typ záznamu.
- Jednotky m/s pri developer fields potvrdzuje [autor MyBikeTraffic na príklade priamo z FIT](https://mybiketraffic.substack.com/p/fast-car), nie všeobecné štandardné `event` polia. Autor vysvetľuje, že ide o relatívnu rýchlosť a pre absolútnu rýchlosť auta sa pripočíta rýchlosť cyklistu. Ak budú pridané štandardné radarové eventy, parsuj ich ako samostatný typ záznamu s vlastnými jednotkami a testami.

### Význam `radar_speeds` a `radar_ranges` (2026-12-02)

- Podľa [autora MyBikeTraffic](https://mybiketraffic.substack.com/p/fast-car) `radar_speeds` ukladá relatívnu rýchlosť vozidla v m/s. Pre približnú rýchlosť vozidla voči ceste sa pripočíta rýchlosť cyklistu.
- `radar_ranges` udáva vzdialenosť v metroch podľa [autora MyBikeTraffic](https://mybiketraffic.substack.com/p/time-of-day-analysis-for-mybiketrafficcom). Nulové položky v poliach nepovažuj automaticky za vozidlo s nulovou rýchlosťou.

### Zrozumiteľnosť aktívneho výberu (2026-12-02)

- Súhrn na stránke Senzory sa riadi spoločnými filtrami. Pri zúženom výbere zobrazuj počet vybraných z celkového počtu a výslovný odkaz na reset filtrov, aby sa pokrytie metrík neplietlo s počtom v celom importe.

## 20. Zoznam aktivít iba na čítanie (2026-12-03)

Táto požiadavka nahrádza staršie časti špecifikácie, ktoré predpisovali manuálne a hromadné úpravy športu, účelu, príznakov a tagov v aplikácii. Používateľ bude aktivity meniť iba v zdrojovej Strave; lokálna aplikácia slúži na prezeranie a analýzu. Existujúce databázové tabuľky a importné pravidlá sa nemenia, aby sa zachovali uložené údaje.

- Stránka Aktivity nemá formulár „Aktivita na úpravu“ ani hromadné zmeny tagov a účelu. Kliknutím na riadok sa otvorí iba detail trasy a senzorových údajov.
- Tabuľka zobrazuje v tomto poradí názov aktivity, lokálny dátum `dd.mm.rrrr`, šport, vzdialenosť v km s najviac dvoma desatinnými miestami a čas v pohybe `HH:MM:SS`. Nezobrazuje ID, purpose, is_race, is_commute ani gps_status ako samostatné stĺpce. Chýbajúce hodnoty ostávajú prázdne.
- Preteky (`is_race=true`) podfarbi červenou; commute (`is_commute=true`) sivou. Ak platia oba príznaky, červená má prednosť. `gps_status=missing` označ oranžovou výstražnou ikonou `⚠️` za názvom aktivity. Farby a ikonu vysvetli pri tabuľke.
- CSV export stránky zodpovedá viditeľným stĺpcom a bezpečne escapuje text začínajúci znakmi, ktoré tabuľkové procesory môžu interpretovať ako vzorce.

## 21. Jednotný slovenský formát tabuliek (2026-12-03)

- Všetky prezentačné tabuľky majú zrozumiteľné slovenské hlavičky. Dátumy zobrazuj ako `dd.mm.rrrr`, dátumy s časom ako `dd.mm.rrrr HH:MM:SS`.
- Číselné hodnoty v tabuľkách zaokrúhli na dve desatinné miesta, použi desatinnú čiarku a medzery medzi tisíckami a miliónmi, napríklad `1 234 567,89`. Ak je zaokrúhlená desatinná časť `,00`, vynechaj ju. Rok zobraz bez medzery (`2026`); mesiac zostáva celé číslo. Počty v texte môžu byť celé, ale používajú medzery medzi tisíckami. Chýbajúca hodnota nie je nula.
- Trvanie vo všetkých tabuľkách, KPI a časových filtroch zobrazuj alebo prijímaj ako `HH:MM:SS`. Hodiny môžu presiahnuť 24. Dátum s časom používa `dd.mm.rrrr HH:MM:SS`. Výpočty naďalej používajú sekundy alebo hodiny podľa existujúcej analytickej vrstvy.
- Rovnaké pravidlá platia pre prehľad rokov, porovnanie rokov a mesiacov, prehľad a stránku senzorov, detail aktivity, zoznam aktivít a históriu importov. Výpočty, databázové hodnoty a grafy používajú pôvodné numerické a dátumové dáta.
- V tabuľke **Senzorové metriky** zobraz aj najvyššiu hodnotu každej metriky medzi aktuálne vybranými aktivitami. Pri priemernej metrike ide o najvyšší priemer aktivity, nie o okamžitý rekord z časového radu. Rovnaký stĺpec je aj na stránke Senzory.
- Pravidlá pre ďalšie úpravy projektu sú v `.agents/skills/stactivitics-tables/SKILL.md`; `AGENTS.md` odkazuje na tento projektový skill.

## 22. Súkromie repozitára (2026-12-03)

- Lokálny export sa volá `export.zip` a zostáva ignorovaný Gitom spolu s databázou, FIT/GPX súbormi, virtuálnym prostredím a lokálnou konfiguráciou.
- Verejná dokumentácia a testy používajú generické príklady. Nezapisuj do nich identifikátory zo súkromných exportov, osobné názvy alebo trasy aktivít ani agregované výsledky konkrétneho používateľa. Technické pravidlá formátu a syntetické testy môžu zostať.

## 23. Detail kumulatívnych kilometrov pri kurzore (2026-12-03)

- Graf na stránke Porovnanie rokov zachová informačné okienko. Pri pohybe kurzora v ploche grafu ukáže zvislú vodiacu čiaru k príslušnému kalendárnemu dňu a pod grafom priebežne aktualizovanú tabuľku pre vybrané roky. Dátum v okienku je iba v spoločnej hlavičke, riadok `deň=` sa nezobrazuje; kilometre majú slovenský formát.
- Tabuľka zobrazuje rok, kumulatívne kilometre k dňu, absolútnu deltu oproti predchádzajúcemu kalendárnemu roku a deltu voči maximu kilometrov zo všetkých vybraných rokov v rovnakom dni. Absolútne maximum sa v samostatnom stĺpci nezobrazuje. Delta je aktuálny rok mínus porovnávacia hodnota; kladné hodnoty majú znamienko `+`. Predchádzajúci rok sa porovná iba vtedy, ak je vo výbere a má pre daný deň hodnotu.
- Dni sa párujú podľa kalendárneho dňa a mesiaca. Pre 29. február v nepriestupnom roku nie je denná hodnota a v tabuľke je pomlčka; existujúce pravidlo pre koncový dátum YTD zostáva zachované. Pre prebiehajúci rok sa po dnešnom lokálnom dátume hodnoty nevykreslia ani neporovnávajú.
- Tabuľka má slovenské hlavičky, roky bez medzery a kilometre s desatinnou čiarkou, najviac dvoma desatinnými miestami a medzerami medzi tisíckami. Chýbajúca hodnota nie je nula. Os X zobrazuje čitateľné mesačné značky a farebné čiary sú viditeľné na tmavom pozadí.

## 24. Stránkovanie zoznamu aktivít (2026-12-03)

- Pod stránkovanou tabuľkou Aktivity zobraz výber počtu záznamov na stránku (25, 50, 100 alebo 200; predvolene 100) a ovládanie v poradí prvá stránka `|<`, predchádzajúca `<`, číslo stránky, nasledujúca `›`, posledná `›|`. Pravé tlačidlá musia mať viditeľné symboly, ktoré vykresľovanie Markdownu neodstráni.
- Číslo stránky sa vyberá bez tlačidiel `+` a `-`. Tlačidlá na hranici rozsahu sú neaktívne. Zobraz rozsah aktuálne viditeľných záznamov a celkový počet vo filtrovanom výbere.
- Zmena počtu záznamov vráti zoznam na prvú stránku. Po zmene filtrov číslo stránky obmedz na platný rozsah, aby tabuľka nezostala prázdna pre neplatnú stránku. Export CSV na stránke Aktivity naďalej obsahuje iba viditeľnú stránku.

## 25. Informačné okienka grafov (2026-12-04)

- Všetky grafy s hover okienkom zobrazujú zrozumiteľné slovenské názvy veličín namiesto názvov polí ako `distance_km`, `value`, `source`, `record_index` či `sport_group`. Hodnoty z CSV a FIT majú zrozumiteľne označený pôvod.
- Číselné hodnoty v okienkach používajú pravidlá tabuliek: medzery medzi tisíckami, desatinnú čiarku, najviac dve desatinné miesta a bez nulovej desatinnej časti. Roky sú bez medzery. Dátumy sú `dd.mm.rrrr`, časové značky `dd.mm.rrrr HH:MM:SS` s označením UTC pri FIT čase. Vzdialenosť a senzorové hodnoty majú uvedenú jednotku.
- Pravidlá platia pre ročné a mesačné kilometre, kumulatívne kilometre, senzorové body a ročný trend, časové rady v detaile aktivity, radarové grafy a počet aktivít v informačnom okienku H3 bunky. Numerické dáta grafov a databázy zostávajú pôvodné; formátujú sa iba zobrazované texty.

## 26. Celá obrazovka kumulatívneho grafu (2026-12-04)

- Graf Kumulatívne kilometre má viditeľné tlačidlo „Celá obrazovka“. Rozbalí graf spolu s tabuľkou hodnôt pod ním, nie iba samotnú čiaru grafu.
- V režime celej obrazovky sa graf prispôsobí dostupnej šírke a výške; tabuľka, hover okienko a vodiaca čiara zostávajú funkčné. Návrat umožňuje tlačidlo „Zavrieť celú obrazovku“ a štandardný kláves Esc. Po návrate sa obnoví pôvodná výška grafu.
- Tlačidlo je zarovnané vpravo hore s ovládaním grafu a používa rovnako nenápadný ikonový štýl ako ostatné fullscreen ovládače. Nezaberá samostatný riadok nad grafom.
- Tabuľka vo fullscreene zachová celú svoju výšku. Graf využije priestor, ktorý po tabuľke zostane; pri príliš veľkom počte rokov sa posúva celá fullscreen plocha, aby žiadny riadok tabuľky nebol skrytý v zmenšenom paneli.
- Graf a tabuľka sú v jednom vnútornom bloku v skutočnom poradí zhora nadol. Obal grafu musí pri vstupe do fullscreenu aj pri návrate meniť výšku spolu s grafom Plotly, aby zväčšený graf neprekryl tabuľku. Oba prvky majú plnú šírku. Výška grafu je obmedzená na 68 % výšky okna a zároveň ponecháva miesto tabuľke; pri väčšom počte rokov sa posúva celá fullscreen plocha.

## 27. Spojité trasy na heatmape (2026-12-04)

- Stránka v navigácii sa volá „Heatmapa“; režimy „Heatmapa“, „H3 bunky“ a „Trasy“ zostávajú v prepínači zobrazenia.
- V režime Heatmapa je predvolene zapnutá možnosť „Spojiť GPS body do trás“. Nad vrstvou intenzity zobraz tenké línie podľa skutočného poradia GPS bodov v jednotlivých segmentoch. Nespájaj rôzne aktivity ani segmenty a nevytváraj spojenia iba zo susednosti H3 buniek.
- Spojité línie používajú existujúci limit najviac 20 000 GPS bodov na vykreslenie. Pri skrátení zobraz vysvetlenie, že línie pokrývajú len časť výberu, zatiaľ čo agregovaná heatmapa zostáva úplná. Používateľ môže línie vypnúť bez zmeny výberu aktivít.

## 28. Pôvod senzorového maxima (2026-12-04)

- Stĺpec „Najvyššia hodnota“ na stránke Senzory je maximum zo súhrnov aktuálne vybraných aktivít po uplatnení spoločných filtrov a priority CSV pred FIT pri rovnakej metrike aktivity. Pri metrike „Priemerný výkon“ znamená najvyšší priemer aktivity, nie okamžitý výkon zo všetkých FIT záznamov.
- Kliknutie na bunku v tomto stĺpci zobrazí názov aktivity, lokálny dátum, hodnotu v slovenskom formáte vypočítanú z pôvodnej numerickej hodnoty a zdroj údaja. Ak má rovnaké maximum viac aktivít, zvoľ najnovšiu a zhodu oznám.
- Ak má aktivita číselné Strava ID, ponúkni odkaz na jej stránku v Strave. Odkaz sa otvorí až po kliknutí používateľa; pri chýbajúcom ID zostane viditeľný lokálny detail.
