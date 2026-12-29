"""Spuštění ze složky projektu: python -m unittest discover test"""
import os
import sys
import tempfile
import unittest
from itertools import product

SLOZKA = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(SLOZKA, "src"))

from hledani import hledej, proc_to_nejde
from pravidla import nacti
from vypocet import Vypocet


def situace(jmeno):
    return nacti(os.path.join(SLOZKA, "config", jmeno + ".json"))


def spocitej(jmeno, limit=None, timeout=None):
    with tempfile.TemporaryDirectory() as t:
        v = Vypocet(situace(jmeno), limit, timeout, 4, os.path.join(t, "d"), os.path.join(t, "v"))
        v.sberac.join()
    return v


def vt2_jinak():
    """Počet řešení VT2 úplně jiným postupem: den po dni, bez našich pravidel a hledání."""
    stavy = {(None, 0, 0): 1}              # (kdo měl noc, služby Davida, služby Evy) -> počet
    for den in range(7):
        nove = {}
        for (vcera, david, eva), kolik in stavy.items():
            for d, n in product("ABCDE", repeat=2):
                if (d == n or d == vcera or d == "C" or (den in (0, 2) and "A" in d + n)
                        or (den > 4 and "B" in d + n)):
                    continue
                klic = (n, min(2, david + (d + n).count("D")), eva + (d + n).count("E"))
                if klic[2] <= 3:
                    nove[klic] = nove.get(klic, 0) + kolik
        stavy = nove
    return sum(kolik for (_, david, _), kolik in stavy.items() if david == 2)


class Testy(unittest.TestCase):
    def test_vo1_vsechny_moznosti(self):
        rozpisy = [r for r in spocitej("vo1").rozpisy]
        a, b = ("Adam",), ("Barbora",)
        self.assertEqual(sorted(rozpisy), sorted([[a, b, a, b], [a, b, b, a], [b, a, a, b], [b, a, b, a]]))

    def test_vt2_pocet(self):
        self.assertEqual(spocitej("vt2").pocet(), vt2_jinak())

    def test_vu3_deset_ruznych(self):
        v = spocitej("vu3", limit=10)
        self.assertEqual((len(v.rozpisy), v.pocet()), (10, 10))
        self.assertEqual(len({str([sorted(t) for t in r]) for r in v.rozpisy}), 10)
        for r in v.rozpisy:
            for i, tym in enumerate(r):
                self.assertTrue({"Adam", "Barbora", "Cyril", "Gabriela"} & set(tym))
                self.assertFalse({"Barbora", "Cyril"} <= set(tym))
                self.assertTrue("David" not in tym or {"Adam", "Gabriela"} & set(tym))
                self.assertFalse("Hana" in tym and i % 2 == 1)
                self.assertFalse("Eva" in tym and i // 2 in (1, 3))
                self.assertFalse("Filip" in tym and i // 2 > 4)
                self.assertFalse(i % 2 and i > 2 and "Gabriela" in tym and "Gabriela" in r[i - 2])

    def test_o4v_jeden(self):
        r = spocitej("o4v", limit=1).rozpisy[0]
        self.assertEqual([len(t) for t in r], ([3, 2] * 5 + [2, 2] * 2) * 4)
        self.assertFalse(any("Adam" in t for t in r[14:28]))
        self.assertFalse(any("Barbora" in t for d in (0, 7, 14) for t in r[2 * d:2 * d + 2]))
        self.assertFalse(any("Cyril" in t for t in r[1:28:2]))
        self.assertLessEqual(sum("David" in t for t in r), 8)
        for den in range(28):
            self.assertFalse(set(r[2 * den]) & set(r[2 * den + 1]))
            if den % 7 < 5:
                self.assertFalse(any({"Eva", "Filip"} <= set(t) for t in r[2 * den:2 * den + 2]))
        gabriela = "".join("x" if "Gabriela" in r[2 * d] + r[2 * d + 1] else "-" for d in range(28))
        self.assertNotIn("xxxx", gabriela)
        for tyden in range(4):
            self.assertTrue(any("Hana" in t for t in r[14 * tyden:14 * tyden + 14:2]))

    def test_r5x_nejde_a_proc(self):
        v = spocitej("r5x")
        self.assertEqual((v.pocet(), v.stav[:6]), (0, "hotovo"))
        self.assertEqual([o for _, o in proc_to_nejde(situace("r5x"))], ["ANO", "ne", "ANO"])

    def test_timeout(self):
        v = spocitej("o4v", timeout=2)
        self.assertTrue(v.stav.startswith("vypršel čas"))
        self.assertLess(v.cas, 6)


if __name__ == "__main__":
    unittest.main()
