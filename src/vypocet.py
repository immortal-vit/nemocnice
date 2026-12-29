"""Paralelní výpočet: procesy hledají rozpisy, vlákno v hlavním procesu sbírá jejich zprávy."""
import multiprocessing
import os
import queue
import threading
import time
from datetime import datetime

from hledani import Stop, hledej, rozdel

ULOZIT = 1000           # tolik rozpisů uloží každý proces, další jen počítá (můžou jich být miliardy)
zamek_deniku = threading.Lock()


def zapis(soubor, kdo, text):
    """Řádek do deníku, který přežije pád programu i restart Windows."""
    with zamek_deniku:
        with open(soubor, "a", encoding="utf-8") as f:
            f.write(f"{datetime.now()} {kdo}: {text}\n")
            f.flush()                      # z paměti Pythonu do Windows
            os.fsync(f.fileno())           # z paměti Windows opravdu na disk


def pracovnik(cislo, situace, ukoly, limit, dalsi, nalezeno, bezi, stop, zpravy, kroky, cinnost):
    """Kód jednoho výpočetního procesu."""
    def krok():
        kroky[cislo] += 1
        if kroky[cislo] % 100 == 1:        # při každém kroku by to zdržovalo
            bezi.wait()                    # při pauze tady proces spí
            if stop.is_set():
                raise Stop()

    try:
        while True:
            with dalsi.get_lock():         # číslo úkolu si naráz bere jen jeden proces
                ukol = dalsi.value
                dalsi.value += 1
            if ukol >= len(ukoly):
                break
            cinnost[cislo] = ukol + 1
            zpravy.put(("denik", cislo, f"začal úkol {ukol + 1}"))
            for rozpis in hledej(situace, ukoly[ukol], krok):
                nalezeno[cislo] += 1
                if limit or nalezeno[cislo] <= ULOZIT:
                    zpravy.put(("rozpis", cislo, rozpis))
            zpravy.put(("denik", cislo, f"dokončil úkol {ukol + 1}"))
    except (Stop, KeyboardInterrupt):
        zpravy.put(("denik", cislo, "zastaven"))
    cinnost[cislo] = 0
    zpravy.put(("konec", cislo, None))


def tabulka(situace, rozpis):
    """Rozpis jako text pro lékaře."""
    radky = []
    for i in range(0, len(rozpis), 2):
        smena = situace["smeny"][i]
        radky.append(f"{smena['den']:3}. {smena['nazev']}   ve dne: {', '.join(rozpis[i]):30}"
                     f" v noci: {', '.join(rozpis[i + 1])}")
    return "\n".join(radky)


class Vypocet:
    def __init__(self, situace, limit, timeout, procesu, denik, soubor):
        self.situace, self.limit, self.timeout = situace, limit, timeout
        self.denik, self.soubor = denik, soubor
        self.rozpisy = []
        self.cas = 0
        self.stav = "počítá"
        self.ukoly = rozdel(situace, procesu * 20)       # hodně malých úkolů, ať nikdo nečeká

        self.dalsi = multiprocessing.Value("i", 0)       # číslo dalšího volného úkolu
        self.bezi = multiprocessing.Event()              # zhasnuto = pauza
        self.bezi.set()
        self.stop = multiprocessing.Event()              # rozsvíceno = procesy mají skončit
        self.zpravy = multiprocessing.Queue(1000)        # od procesů sem
        # každý proces píše jen do svého políčka, proto tu zámek není potřeba a nezdržuje
        self.nalezeno = multiprocessing.Array("q", procesu, lock=False)
        self.kroky = multiprocessing.Array("q", procesu, lock=False)
        self.cinnost = multiprocessing.Array("i", procesu, lock=False)   # číslo úkolu nebo 0

        self.procesy = []
        for i in range(procesu):
            self.procesy.append(multiprocessing.Process(target=pracovnik, daemon=True, args=(
                i, situace, self.ukoly, limit, self.dalsi, self.nalezeno, self.bezi, self.stop,
                self.zpravy, self.kroky, self.cinnost)))
        zapis(denik, "hlavní", f"start {situace['nazev']}, limit {limit}, timeout {timeout}, "
                               f"procesů {procesu}, úkolů {len(self.ukoly)}")
        self.sberac = threading.Thread(target=self.sbirej, daemon=True)
        self.sberac.start()
        # start procesů trvá i několik sekund, ve vlákně nezdržuje konzoli
        threading.Thread(target=self.spust, daemon=True).start()

    def spust(self):
        for i, p in enumerate(self.procesy):
            if self.stop.is_set() or self.dalsi.value >= len(self.ukoly):
                self.zpravy.put(("konec", i, None))      # už není co počítat
            else:
                p.start()

    def pocet(self):
        # s limitem procesy najdou i pár rozpisů navíc, než se zastaví, ty se nepočítají
        return len(self.rozpisy) if self.limit else sum(self.nalezeno)

    def sbirej(self):
        """Běží ve vlákně, dokud všechny procesy neohlásí konec."""
        pracuji = set(range(len(self.procesy)))
        vysledek = "hotovo, prošly se všechny možnosti"
        naposledy = time.time()
        with open(self.soubor, "w", encoding="utf-8") as f:
            while pracuji and self.stav == "počítá":
                try:
                    druh, kdo, data = self.zpravy.get(timeout=0.2)
                except queue.Empty:
                    druh = None
                    for i in list(pracuji):              # nespadl některý proces?
                        if self.procesy[i].exitcode:
                            pracuji.remove(i)
                            vysledek = "NEÚPLNÉ, některý proces spadl"
                            zapis(self.denik, f"pracovník {i + 1}", "SPADL")

                if druh == "denik":
                    zapis(self.denik, f"pracovník {kdo + 1}", data)
                elif druh == "konec":
                    pracuji.remove(kdo)
                elif druh == "rozpis" and len(self.rozpisy) != self.limit:
                    self.rozpisy.append(data)
                    f.write(f"Rozpis {len(self.rozpisy)}\n{tabulka(self.situace, data)}\n\n")
                    if len(self.rozpisy) == self.limit:
                        vysledek = "nalezen požadovaný počet"
                        self.stop.set()

                if self.bezi.is_set():                   # pauza se do času nepočítá
                    self.cas += time.time() - naposledy
                naposledy = time.time()
                if self.timeout and self.cas > self.timeout and not self.stop.is_set():
                    vysledek = "vypršel čas, další rozpisy můžou existovat"
                    self.stop.set()
        if self.stav == "počítá":
            self.stav = vysledek
            zapis(self.denik, "hlavní", f"{vysledek}, nalezeno {self.pocet()}")
            print(f"\nKonec výpočtu: {vysledek}. Nalezeno {self.pocet()}, "
                  f"čas {self.cas:.1f} s.\nRozpisy jsou v {self.soubor}\n> ", end="", flush=True)

    def ukonci(self):
        """Okamžitě ukončí všechny procesy."""
        self.stav = "zrušeno"
        self.stop.set()                    # pro proces, který se zrovna teprve spouští
        self.bezi.set()
        for p in self.procesy:
            if p.pid:                      # nespuštěný proces ukončit nejde
                p.terminate()
        zapis(self.denik, "hlavní", "výpočet zrušen")
