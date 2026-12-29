"""Načtení situace z JSONu a pravidla. Rozpis je seznam: na pozici i je skupina lékařů směny i."""
import json

DNY = ["po", "ut", "st", "ct", "pa", "so", "ne"]
KLICE = {"typ", "popis", "lekari", "s", "min", "max", "za", "min_hodin", "kvalifikace",
         "pocet", "dny", "tydny", "cisla", "krome", "smeny"}


# Každé pravidlo je funkce: smí skupina "tym" na směnu i, když předchozí směny určuje rozpis?

def zakaz(p, situace, rozpis, i, tym):
    return not any(lekar in tym for lekar in p["lekari"])


def ne_spolu(p, situace, rozpis, i, tym):
    return sum(lekar in tym for lekar in p["lekari"]) <= 1


def jen_s(p, situace, rozpis, i, tym):
    return zakaz(p, situace, rozpis, i, tym) or any(lekar in tym for lekar in p["s"])


def kvalifikace(p, situace, rozpis, i, tym):
    return sum(p["kvalifikace"] in situace["lekari"][lekar] for lekar in tym) >= p["min"]


def pocet(p, situace, rozpis, i, tym):
    smeny = situace["smeny"]
    # směny, které se počítají dohromady: stejný den, stejný týden nebo celé období
    okno = [j for j in p["kde"] if smeny[j][p["za"]] == smeny[i][p["za"]]]
    zbyva = sum(j > i for j in okno)
    for lekar in p["lekari"]:
        ma = sum(lekar in rozpis[j] for j in okno if j < i) + (lekar in tym)
        # na minimum se lékař musí ještě stihnout dostat ve zbylých směnách
        if ma > p.get("max", ma) or ma + zbyva < p.get("min", 0):
            return False
    return True


def po_sobe(p, situace, rozpis, i, tym):
    for lekar in p["lekari"]:
        if lekar in tym:
            dny = {j // 2 for j in p["kde"] if j < i and lekar in rozpis[j]}
            v_rade = 1
            while i // 2 - v_rade in dny:
                v_rade += 1
            if v_rade > p["max"]:
                return False
    return True


def odpocinek(p, situace, rozpis, i, tym):
    # mezi směnami j a i leží i-j-1 volných směn po 12 hodinách
    return not any(lekar in tym and lekar in rozpis[j] and (i - j - 1) * 12 < p["min_hodin"]
                   for j in range(i) for lekar in p["lekari"])


# typ v JSONu -> (funkce, co musí být v zápisu vyplněné)
TYPY = {"zakaz": (zakaz, {"lekari"}), "ne_spolu": (ne_spolu, {"lekari"}),
        "jen_s": (jen_s, {"lekari", "s"}), "kvalifikace": (kvalifikace, {"kvalifikace", "min"}),
        "pocet": (pocet, {"za"}), "po_sobe": (po_sobe, {"max"}),
        "odpocinek": (odpocinek, {"min_hodin"})}


def plati(zapis, smena):
    """Týká se zápis této směny? Co v zápisu není, to neomezuje."""
    return (smena["nazev"] in zapis.get("dny", DNY)
            and smena["tyden"] in zapis.get("tydny", [smena["tyden"]])
            and smena["den"] in zapis.get("cisla", [smena["den"]])
            and smena["den"] not in zapis.get("krome", [])
            and smena["typ"] in zapis.get("smeny", [smena["typ"]]))


def zkontroluj(zapis, lekari):
    """Překlep musí skončit chybou, jinak by pravidlo tiše neplatilo."""
    nezname = set(zapis) - KLICE
    nezname |= set(zapis.get("lekari", []) + zapis.get("s", [])) - set(lekari)
    nezname |= set(zapis.get("dny", [])) - set(DNY)
    nezname |= set(zapis.get("smeny", [])) - {"den", "noc"}
    if nezname or zapis.get("za", "den") not in ("den", "tyden", "obdobi"):
        raise ValueError(f"Překlep v {zapis}, neznámé: {nezname or zapis['za']}")


def nacti(cesta):
    with open(cesta, "r", encoding="utf-8") as f:
        situace = json.load(f)

    # směna 0 = první den, 1 = první noc, 2 = druhý den, ...
    prvni = DNY.index(situace["prvni_den"])
    situace["smeny"] = [{"den": i // 2 + 1, "tyden": i // 14 + 1, "obdobi": 1,
                         "nazev": DNY[(prvni + i // 2) % 7], "typ": ["den", "noc"][i % 2]}
                        for i in range(situace["dnu"] * 2)]

    # kolik lékařů je potřeba na každé směně, pozdější řádek přepíše dřívější
    situace["pocty"] = [0] * len(situace["smeny"])
    for radek in situace["obsazeni"]:
        zkontroluj(radek, situace["lekari"])
        for i, smena in enumerate(situace["smeny"]):
            if plati(radek, smena):
                situace["pocty"][i] = radek["pocet"]

    for p in situace["pravidla"]:
        zkontroluj(p, situace["lekari"])
        if p.get("typ") not in TYPY or not TYPY[p["typ"]][1] <= set(p):
            raise ValueError(f"Neznámý typ nebo chybí údaj v pravidle: {p}")
        p.setdefault("lekari", list(situace["lekari"]))      # bez jmen platí pro všechny
        p["kde"] = [i for i, smena in enumerate(situace["smeny"]) if plati(p, smena)]
        if not p["kde"]:
            raise ValueError(f"Pravidlo se netýká žádné směny: {p}")
    return situace
