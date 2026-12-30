# Plánování směn v malé nemocnici

Podrobná dokumentace: [doc/dokumentace.md](doc/dokumentace.md)

Spuštění bez vývojového prostředí: dvojklik na `bin/spustit.bat`. Potřebuje jen Python 3, žádné knihovny navíc.

Běžný postup: `nacti vt2` → `rezim limit 10` → `start` → `stav` → `vysledek 1`.
Změna zadání za běhu: uprav a ulož soubor v `config` (Poznámkový blok) a napiš `restart`.

## Jak přepsat větu do pravidla

Zkopíruj některý soubor v `config` a uprav ho. Lékaři se píšou jako `"Jméno": ["kvalifikace"]`.

| Věta | Zápis |
|---|---|
| Adam nemůže v pondělí | `{"typ": "zakaz", "lekari": ["Adam"], "dny": ["po"]}` |
| Cyril může jen v noci (= nesmí ve dne) | `{"typ": "zakaz", "lekari": ["Cyril"], "smeny": ["den"]}` |
| Adam má 2. týden dovolenou | `{"typ": "zakaz", "lekari": ["Adam"], "tydny": [2]}` |
| Barbora ne v pondělí, kromě 22. dne | `{"typ": "zakaz", "lekari": ["Barbora"], "dny": ["po"], "krome": [22]}` |
| Nikdo víc než jednu službu denně | `{"typ": "pocet", "max": 1, "za": "den"}` |
| David aspoň 2 služby týdně | `{"typ": "pocet", "lekari": ["David"], "min": 2, "za": "tyden"}` |
| David nejvýš 8 služeb celkem | `{"typ": "pocet", "lekari": ["David"], "max": 8, "za": "obdobi"}` |
| Po noční ne hned na denní | `{"typ": "odpocinek", "min_hodin": 12}` |
| Gabriela nejvýš 3 dny za sebou | `{"typ": "po_sobe", "lekari": ["Gabriela"], "max": 3}` |
| Gabriela ne dvě noci po sobě | `{"typ": "po_sobe", "lekari": ["Gabriela"], "smeny": ["noc"], "max": 1}` |
| Na směně aspoň 1 chirurg | `{"typ": "kvalifikace", "kvalifikace": "chirurgie", "min": 1}` |
| Barbora a Cyril ne spolu | `{"typ": "ne_spolu", "lekari": ["Barbora", "Cyril"]}` |
| David jen s Adamem nebo Gabrielou | `{"typ": "jen_s", "lekari": ["David"], "s": ["Adam", "Gabriela"]}` |

- Ke každému pravidlu jde přidat, kdy platí: `dny`, `tydny`, `cisla` (čísla dnů), `krome` (čísla dnů), `smeny`. Co chybí, neomezuje.
- `"popis"` je text, který se ukazuje v programu.
- Počet lékařů: `"obsazeni": [{"pocet": 2}, {"dny": ["so", "ne"], "pocet": 1}]`. Pozdější řádek přepíše dřívější.

## Jak to funguje

1. `rozdel` udělá začátky rozpisů. Každý začátek je jeden úkol a žádné dva nejsou stejné.
2. Každý proces si bere číslo dalšího úkolu a dohledá všechna jeho dokončení (`hledej`).
3. Nalezené rozpisy posílá frontou hlavnímu procesu, kde je vlákno ukládá do složky `vysledky`.

| Co | Proč tam je | Co by se stalo bez toho |
|---|---|---|
| `Process` místo `Thread` | vlákna kvůli GIL nepočítají fyzicky paralelně | pracovalo by jen jedno jádro |
| `Value` + `get_lock` (`dalsi`) | číslo úkolu si bere vždy jen jeden proces | dva procesy by udělaly stejný úkol, stejné rozpisy by byly dvakrát |
| `Event` (`bezi`) | pauza, `wait` proces uspí | musel by se ptát pořád dokola a zatěžoval by procesor |
| `Event` (`stop`) | konec při limitu nebo timeoutu | procesy by počítaly dál |
| `Queue` | procesy nemají společnou paměť, výsledky je nutné poslat | rozpisy by zůstaly v procesu, který je našel |
| `Queue(1000)` má strop | rychlé procesy počkají na zápis | plnila by se paměť |
| `Array` bez zámku | každý proces píše jen do svého políčka | se společným zámkem by na sebe čekaly |
| `threading.Lock` u deníku | píše do něj konzole i sběrač | řádky by se mohly pomíchat |
| `terminate` | `konec` má být okamžitý | čekalo by se na dokončení |
| `if __name__ == "__main__"` | nový proces si na Windows soubor načte znovu | spouštění procesů by selhalo |

## Jak je ověřená správnost

`python test/test_planovani.py` (asi minuta) projde všech pět ukázek ze zadání. Počet u VT2 (4 066 278) se porovnává
s výpočtem úplně jiným postupem. Úplnost: každý rozpis má právě jeden začátek, takže patří právě do jednoho úkolu.

## Omezení

- Přání, která nejsou závazná (Ivan má radši noci), program nezohledňuje.
- Bez limitu se ukládá prvních 1000 rozpisů z každého procesu, ostatní se jen spočítají.
- Když rozpis neexistuje kvůli souhře pravidel přes víc dnů, může důkaz trvat velmi dlouho. Pomůže režim timeout.
- Týden 2 znamená 8. až 14. den plánu.
- Po pádu zůstane soubor `bezi.lock`. Program se zeptá, stačí napsat `ano`. Co se dělo, je ve `vysledky/denik.txt`.
