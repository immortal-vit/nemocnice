"""Konzole. Počítají jiné procesy, proto reaguje na příkazy i během výpočtu."""
import multiprocessing
import os
import threading
from datetime import datetime

from hledani import nemozne_dny, proc_to_nejde
from pravidla import nacti
from vypocet import Vypocet, tabulka, zapis

DENIK = "vysledky/denik.txt"
ZAMEK = "bezi.lock"
NAPOVEDA = """
  nacti vo1          načte situaci config/vo1.json
  rezim bez          najde všechny rozpisy
  rezim limit 10     najde 10 rozpisů a skončí
  rezim timeout 30   hledá nejvýš 30 sekund
  procesy 4          počet výpočetních procesů
  start              zahájí hledání
  stav               průběh výpočtu a činnost pracovníků
  pauza, resume      pozastaví a obnoví výpočet
  restart            načte soubor znovu a začne od začátku
  vysledek 1         ukáže 1. nalezený rozpis
  proc               zjistí, které pravidlo brání tomu, aby rozpis existoval
  napoveda           tento seznam
  konec              okamžitě ukončí program i všechny procesy
"""


class Konzole:
    def __init__(self):
        self.jmeno = None
        self.situace = None
        self.vypocet = None
        self.limit = None
        self.timeout = None
        self.procesu = multiprocessing.cpu_count()

    def pocita(self):
        return self.vypocet is not None and self.vypocet.stav == "počítá"

    def nacti(self, jmeno):
        self.situace = nacti(f"config/{jmeno}.json")
        self.jmeno = jmeno
        print(self.situace["nazev"], "- lékaři:", ", ".join(self.situace["lekari"]))
        for p in self.situace["pravidla"]:
            print("  -", p.get("popis", p["typ"]))
        if not any(p["typ"] == "odpocinek" for p in self.situace["pravidla"]):
            print("  POZOR: není zadaný odpočinek, lékař může jít po noční hned na denní.")

    def start(self):
        soubor = datetime.now().strftime("vysledky/%Y-%m-%d_%H-%M-%S.txt")
        self.vypocet = Vypocet(self.situace, self.limit, self.timeout, self.procesu, DENIK, soubor)
        print("Výpočet běží.")

    def stav(self):
        v = self.vypocet
        print(v.stav if v.bezi.is_set() else "POZASTAVENO", f"- čas {v.cas:.1f} s,",
              f"rozdáno úkolů {min(v.dalsi.value, len(v.ukoly))} z {len(v.ukoly)},",
              f"nalezeno {v.pocet()}")
        for i in range(len(v.procesy)):
            print(f"  pracovník {i + 1}: úkol {v.cinnost[i] or '-'}, kroků {v.kroky[i]}")

    def proc(self):
        print("  Dny, které nejde obsadit:", nemozne_dny(self.situace) or "každý zvlášť jde")
        for popis, odpoved in proc_to_nejde(self.situace):
            print(f"  Existoval by rozpis bez pravidla \"{popis}\"? {odpoved}")
        print("> ", end="", flush=True)

    def proved(self, prikaz, hodnoty):
        if prikaz == "napoveda":
            print(NAPOVEDA)
        elif prikaz == "nacti" and not self.pocita():
            self.nacti(hodnoty[0])
        elif prikaz == "rezim" and hodnoty[0] in ("bez", "limit", "timeout"):
            cislo = 0 if hodnoty[0] == "bez" else int(hodnoty[1])
            self.limit = cislo if hodnoty[0] == "limit" else None
            self.timeout = cislo if hodnoty[0] == "timeout" else None
            print("Nastaveno, platí od dalšího startu.")
        elif prikaz == "procesy" and 1 <= int(hodnoty[0]) <= 60:
            self.procesu = int(hodnoty[0])
            print("Nastaveno, platí od dalšího startu.")
        elif prikaz == "start" and self.situace and not self.pocita():
            self.start()
        elif prikaz == "restart" and self.situace:
            self.nacti(self.jmeno)         # při chybě v souboru starý výpočet běží dál
            if self.pocita():
                self.vypocet.ukonci()
            self.start()
        elif prikaz == "stav" and self.vypocet:
            self.stav()
        elif prikaz == "pauza" and self.pocita():
            self.vypocet.bezi.clear()
            zapis(DENIK, "hlavní", "pauza")
            print("Pozastaveno.")
        elif prikaz == "resume" and self.pocita():
            self.vypocet.bezi.set()
            zapis(DENIK, "hlavní", "resume")
            print("Pokračuje.")
        elif prikaz == "vysledek" and self.vypocet and self.vypocet.rozpisy:
            print(tabulka(self.vypocet.situace, self.vypocet.rozpisy[int(hodnoty[0]) - 1]))
        elif prikaz == "proc" and self.situace and not self.pocita():
            threading.Thread(target=self.proc, daemon=True).start()
        else:
            print("Tohle teď nejde, nebo je příkaz špatně. Seznam příkazů: napoveda")


def main():
    os.chdir(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    os.makedirs("vysledky", exist_ok=True)
    try:
        open(ZAMEK, "x").close()           # "x" selže, když soubor už existuje
    except FileExistsError:
        if input("Program už běží, nebo minule spadl. Přesto spustit? (ano/ne) ") != "ano":
            return
    zapis(DENIK, "hlavní", "program spuštěn")
    konzole = Konzole()
    print(NAPOVEDA)
    try:
        while True:
            slova = input("> ").split()
            if slova == ["konec"]:
                break
            try:
                if slova:
                    konzole.proved(slova[0], slova[1:])
            except (ValueError, KeyError, IndexError, TypeError, OSError) as chyba:
                print("Chyba v příkazu nebo v souboru:", repr(chyba))
    except (KeyboardInterrupt, EOFError):
        pass                               # Ctrl+C je taky konec
    if konzole.pocita():
        konzole.vypocet.ukonci()
    zapis(DENIK, "hlavní", "program ukončen")
    os.remove(ZAMEK)


if __name__ == "__main__":                 # nové procesy si tento soubor načtou znovu
    main()
