# Dokumentace: Plánování směn v malé nemocnici

| | |
|---|---|
| Autor | Vít Bukovjan |
| Kontakt | vbukovjan@gmail.com |
| Repozitář | https://github.com/immortal-vit/nemocnice |
| Škola | SPŠE Ječná, předmět PV, 4. ročník |
| Datum | prosinec 2026 |
| Verze | 1.0 |

Jedná se o školní projekt.

## 1. Co program dělá

Konzolová aplikace hledá přípustné rozpisy služeb lékařů. Služba je denní nebo noční a trvá 12 hodin. Rozpis je přípustný, když je obsazená každá směna a není porušené žádné pravidlo.

| Požadavek | Jak je splněný |
|---|---|
| Fyzicky paralelní výpočet | hledá víc procesů najednou |
| Použití pro různé nemocnice | lékaři, směny a pravidla jsou v souboru JSON, kód se nemění |
| Tři režimy | `rezim bez`, `rezim limit N`, `rezim timeout X` |
| Výpočet nezačne sám | čeká na příkaz `start` |
| Ovládání za běhu | `stav`, `pauza`, `resume`, `restart`, `konec` |
| Záznam činnosti | deník `vysledky/denik.txt` |
| Práce se nedělá dvakrát | každý úkol si vezme právě jeden proces |
| Něco navíc | `proc` zjistí, které pravidlo brání existenci rozpisu |

```mermaid
flowchart LR
    U["Uživatel"] --> A["Načíst situaci"]
    U --> B["Nastavit režim a počet procesů"]
    U --> C["Spustit, pozastavit, obnovit, restartovat"]
    U --> D["Sledovat stav"]
    U --> E["Prohlédnout rozpis"]
    U --> F["Zjistit, proč rozpis neexistuje"]
```

## 2. Z čeho se skládá

| Soubor | Úkol |
|---|---|
| `src/main.py` | konzole, čte příkazy |
| `src/vypocet.py` | procesy, synchronizace, sběr výsledků, deník |
| `src/hledani.py` | hledání rozpisů, rozdělení na úkoly, rozbor neřešitelné situace |
| `src/pravidla.py` | načtení a kontrola JSONu, pravidla |
| `config/` | zadání nemocnic |
| `test/` | testy |
| `bin/spustit.bat` | spuštění bez vývojového prostředí |
| `vysledky/` | nalezené rozpisy a deník, složka vznikne sama |

```mermaid
flowchart TD
    subgraph H["Hlavní proces"]
        K["Vlákno konzole"]
        S["Vlákno sběrače"]
    end
    subgraph P["Výpočetní procesy"]
        P1["Pracovník 1"]
        P2["Pracovník 2"]
        PN["Pracovník N"]
    end
    J["config, soubor JSON"] --> K
    K -->|"Event: bezi, stop"| P
    D["Value se zámkem: číslo dalšího úkolu"] --> P
    P -->|"Queue: rozpisy a zprávy"| S
    S --> V["vysledky, rozpisy"]
    S --> L["vysledky, deník"]
    K --> L
```

**Použité postupy:** producent a konzument (procesy vyrábějí zprávy, sběrač je zpracovává), skupina pracovníků nad společným seznamem úkolů a backtracking (když směnu nejde obsadit, hledání se vrátí o krok zpět).

### Synchronizace

| Prostředek | K čemu slouží |
|---|---|
| `Value` a `get_lock` | číslo úkolu přečte a zvýší naráz jen jeden proces |
| `Event` `bezi` | pauza, zhasnutý procesy uspí |
| `Event` `stop` | ukončení po splnění limitu nebo vypršení času |
| `Queue(1000)` | předání výsledků, plná fronta procesy přibrzdí |
| `Array` bez zámku | každý proces píše jen do svého políčka |
| `threading.Lock` | do deníku píše naráz jen jedno vlákno |

## 3. Jak běží

```mermaid
stateDiagram-v2
    [*] --> Čeká
    Čeká --> Počítá: start
    Počítá --> Pozastaveno: pauza
    Pozastaveno --> Počítá: resume
    Počítá --> Počítá: restart
    Pozastaveno --> Počítá: restart
    Počítá --> Hotovo: dopočítáno
    Hotovo --> Počítá: start
    Čeká --> [*]: konec
    Počítá --> [*]: konec
    Pozastaveno --> [*]: konec
    Hotovo --> [*]: konec
```

```mermaid
sequenceDiagram
    actor U as Uživatel
    participant K as Konzole
    participant P as Pracovníci
    participant S as Sběrač
    U->>K: start
    K->>K: rozdělí hledání na úkoly
    K->>S: spustí sběrač
    K->>P: spustí procesy
    loop dokud jsou úkoly
        P->>P: vezme číslo úkolu pod zámkem
        P->>S: nalezené rozpisy
        S->>S: uloží do souboru
    end
    P->>S: konec
    S->>U: vypíše výsledek
```

Dopočítáno znamená, že se prošly všechny možnosti, našel se zadaný počet, nebo vypršel čas.

Úkol je začátek rozpisu. Žádné dva začátky nejsou stejné, proto dva procesy nemůžou najít stejný rozpis.

## 4. Spuštění a ovládání

Potřeba je Windows a Python 3. Nic se neinstaluje. Projekt stačí zkopírovat nebo rozbalit a spustit `bin/spustit.bat`.

Příkazy ukáže `napoveda`. Postup a převod vět na pravidla popisuje [NAVOD.md](../NAVOD.md).

## 5. Konfigurace

Situace je soubor JSON v kódování UTF-8 ve složce `config`.

| Klíč | Povinný | Význam |
|---|---|---|
| `nazev` | ano | název situace |
| `prvni_den` | ano | `po`, `ut`, `st`, `ct`, `pa`, `so`, `ne` |
| `dnu` | ano | délka období, celé kladné číslo |
| `lekari` | ano | jméno a seznam kvalifikací |
| `obsazeni` | ano | počet lékařů na směnách, pozdější řádek přepíše dřívější |
| `pravidla` | ano | seznam pravidel, může být prázdný |

| Typ pravidla | Povinné údaje | Význam |
|---|---|---|
| `zakaz` | `lekari` | lékař tyto směny nesmí sloužit |
| `ne_spolu` | `lekari` | nejvýše jeden z nich na směně |
| `jen_s` | `lekari`, `s` | slouží jen s někým ze seznamu `s` |
| `kvalifikace` | `kvalifikace`, `min` | nejméně tolik lékařů s kvalifikací |
| `pocet` | `za` (`den`, `tyden`, `obdobi`) | `min` nebo `max` služeb |
| `po_sobe` | `max` | nejvíc dnů za sebou |
| `odpocinek` | `min_hodin` | volno mezi službami |

Kdy pravidlo platí, určují nepovinné klíče `dny`, `tydny`, `cisla`, `krome` a `smeny`. Bez `lekari` platí pro všechny. `popis` je text pro uživatele.

V konzoli se nastavuje režim a počet procesů (1 až 60, na začátku podle počtu jader).

**Výstup:** textový soubor ve `vysledky` pro každý výpočet. Bez limitu se ukládá prvních 1000 rozpisů z každého procesu, další se jen počítají.

## 6. Závislosti a licence

Program nepoužívá žádnou knihovnu třetí strany, databázi, síť ani externí službu. Ze standardní knihovny Pythonu používá `json`, `itertools`, `multiprocessing`, `threading`, `queue`, `os`, `time`, `datetime` a v testech `unittest`, `tempfile` a `sys`.

Projekt vznikl pro výuku a nemá licenci pro další šíření. Kód byl vytvořen s pomocí nástroje AI (Claude). Pravidla plánování jsou modelová, program není určený pro skutečný provoz nemocnice.

## 7. Chybové stavy

| Hlášení | Příčina | Řešení |
|---|---|---|
| `Python nebyl nalezen` | na počítači není Python 3 | nainstalovat Python |
| `Program už běží, nebo minule spadl` | existuje soubor `bezi.lock` | když jiný program neběží, napsat `ano` |
| `Překlep v ...` | neznámé jméno, den nebo klíč | opravit JSON a znovu `nacti` nebo `restart` |
| `Neznámý typ nebo chybí údaj v pravidle` | špatný typ nebo chybí povinný údaj | porovnat s kapitolou 5 |
| `Pravidlo se netýká žádné směny` | třeba týden 5 u čtyřtýdenního plánu | opravit, kdy pravidlo platí |
| `Chyba v příkazu nebo v souboru` | soubor neexistuje, není platný JSON, chybí hodnota u příkazu | podrobnost je na konci hlášení |
| `Tohle teď nejde` | příkaz se teď nehodí, třeba `resume` bez výpočtu | zkontrolovat `stav` a `napoveda` |
| `NEÚPLNÉ, některý proces spadl` | proces skončil chybou | spustit znovu, podrobnosti jsou v deníku |

Když je chyba v souboru při `restart`, původní výpočet běží dál.

## 8. Testování

Spuštění: `python test/test_planovani.py`, trvá asi minutu. Naposledy 29. 12. 2026 na Windows 11 a Pythonu 3.12.3, všech 6 testů prošlo.

| Test | Co ověřuje | Výsledek |
|---|---|---|
| VO1 | našly se přesně 4 očekávané rozpisy | prošel |
| VT2 | počet 4 066 278 souhlasí s výpočtem jiným postupem, který nepoužívá kód programu | prošel |
| VU3 | 10 různých rozpisů, splněná pravidla se kontrolují zvlášť | prošel |
| O4V | 1 rozpis na 4 týdny, splněná pravidla se kontrolují zvlášť | prošel |
| R5X | rozpis neexistuje a `proc` najde příčinu | prošel |
| Timeout | výpočet skončí po zadaném čase | prošel |

Ručně v konzolovém okně byly vyzkoušené příkazy `stav`, `pauza`, `resume`, `restart` a `konec` během výpočtu. Po ukončení nezůstal běžet žádný proces. VT2 trval na 16 procesech asi 18 sekund.

Nebyl vyzkoušený skutečný restart Windows uprostřed výpočtu.

**Zhodnocení:** požadavky z kapitoly 1 jsou splněné, omezení popisuje kapitola 9.

## 9. Verze a známá omezení

| Verze | Datum | Změna |
|---|---|---|
| 1.0 | prosinec 2026 | první verze |

- Nezávazná přání lékařů program nezohledňuje.
- Když rozpis neexistuje kvůli souhře pravidel přes víc dnů, může důkaz trvat velmi dlouho.
- Týden 2 znamená 8. až 14. den plánu, ne kalendářní týden.
- Bez pravidla `odpocinek` program jen upozorní, že lékař může jít po noční hned na denní.
- Při velkém počtu procesů trvá jejich spuštění několik sekund.
