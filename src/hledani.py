"""Hledání přípustných rozpisů."""
import time
from itertools import combinations

from pravidla import TYPY


class Stop(Exception):
    """Hledání má skončit dřív, než prošlo všechny možnosti."""


def tymy(situace, rozpis):
    """Všechny přípustné skupiny lékařů na první neobsazenou směnu."""
    i = len(rozpis)
    # napřed zkoušíme ty, kdo sloužili nejméně, rozpisy jsou pak spravedlivější
    lekari = sorted(situace["lekari"], key=lambda lekar: sum(lekar in tym for tym in rozpis))
    for tym in combinations(lekari, situace["pocty"][i]):
        if all(TYPY[p["typ"]][0](p, situace, rozpis, i, tym)
               for p in situace["pravidla"] if i in p["kde"]):
            yield tym


def hledej(situace, rozpis, krok):
    """Generátor všech dokončení rozpisu. Kde žádná skupina nevyhoví, tam se vrací zpět."""
    krok()
    if len(rozpis) == len(situace["smeny"]):
        yield list(rozpis)
        return
    for tym in tymy(situace, rozpis):
        rozpis.append(tym)
        yield from hledej(situace, rozpis, krok)
        rozpis.pop()


def nemozne_dny(situace):
    """Dny, které nejde obsadit, ani kdyby předtím nikdo nesloužil. Pak je zbytek zbytečný."""
    # minimální počty služeb vynecháme, ty se s prázdnou minulostí posoudit nedají
    bez_minim = dict(situace, pravidla=[p for p in situace["pravidla"]
                                        if p["typ"] != "pocet" or "min" not in p])
    dny = []
    for den in range(situace["dnu"]):
        minulost = [()] * (2 * den)
        if not any(True for tym in tymy(bez_minim, minulost)
                   for noc in tymy(bez_minim, minulost + [tym])):
            dny.append(den + 1)
    return dny


def rozdel(situace, kolik):
    """Rozdělí práci na úkoly. Úkol je začátek rozpisu a každý je jiný."""
    if nemozne_dny(situace):
        return []
    ukoly = [[]]
    while ukoly and len(ukoly) < kolik and len(ukoly[0]) < len(situace["smeny"]):
        zacatek = ukoly.pop(0)
        ukoly += [zacatek + [tym] for tym in tymy(situace, zacatek)]
    return ukoly


def proc_to_nejde(situace, sekund=5):
    """Zkusí postupně vynechat každé pravidlo a řekne, bez kterého by rozpis existoval."""
    for vynechane in situace["pravidla"]:
        zkouska = dict(situace, pravidla=[p for p in situace["pravidla"] if p is not vynechane])
        konec = time.time() + sekund

        def krok():
            if time.time() > konec:
                raise Stop()
        if nemozne_dny(zkouska):
            yield vynechane.get("popis", vynechane["typ"]), "ne"
            continue
        try:
            odpoved = "ANO" if next(hledej(zkouska, [], krok), None) else "ne"
        except Stop:
            odpoved = f"za {sekund} s se to nezjistilo"
        yield vynechane.get("popis", vynechane["typ"]), odpoved
