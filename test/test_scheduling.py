"""Run from the project folder: python test/test_scheduling.py"""
import os
import sys
import tempfile
import unittest
from itertools import product

FOLDER = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(FOLDER, "src"))

from calculation import Calculation
from rules import load
from search import why_impossible


def situation(name):
    return load(os.path.join(FOLDER, "config", name + ".json"))


def calculate(name, limit=None, timeout=None):
    with tempfile.TemporaryDirectory() as t:
        c = Calculation(situation(name), limit, timeout, 4, os.path.join(t, "l"), os.path.join(t, "r"))
        c.collector.join()
    return c


def vt2_differently():
    """Number of VT2 solutions by a completely different method: day by day, without our rules and search."""
    states = {(None, 0, 0): 1}             # (who had the night, David's shifts, Eva's shifts) -> count
    for day in range(7):
        new = {}
        for (yesterday, david, eva), how_many in states.items():
            for d, n in product("ABCDE", repeat=2):
                if (d == n or d == yesterday or d == "C" or (day in (0, 2) and "A" in d + n)
                        or (day > 4 and "B" in d + n)):
                    continue
                key = (n, min(2, david + (d + n).count("D")), eva + (d + n).count("E"))
                if key[2] <= 3:
                    new[key] = new.get(key, 0) + how_many
        states = new
    return sum(how_many for (_, david, _), how_many in states.items() if david == 2)


class Tests(unittest.TestCase):
    def test_vo1_all_possibilities(self):
        schedules = calculate("vo1").schedules
        a, b = ("Adam",), ("Barbora",)
        self.assertEqual(sorted(schedules), sorted([[a, b, a, b], [a, b, b, a], [b, a, a, b], [b, a, b, a]]))

    def test_vt2_count(self):
        self.assertEqual(calculate("vt2").count(), vt2_differently())

    def test_vu3_ten_different(self):
        c = calculate("vu3", limit=10)
        self.assertEqual((len(c.schedules), c.count()), (10, 10))
        self.assertEqual(len({str([sorted(t) for t in s]) for s in c.schedules}), 10)
        for s in c.schedules:
            for i, team in enumerate(s):
                self.assertTrue({"Adam", "Barbora", "Cyril", "Gabriela"} & set(team))
                self.assertFalse({"Barbora", "Cyril"} <= set(team))
                self.assertTrue("David" not in team or {"Adam", "Gabriela"} & set(team))
                self.assertFalse("Hana" in team and i % 2 == 1)
                self.assertFalse("Eva" in team and i // 2 in (1, 3))
                self.assertFalse("Filip" in team and i // 2 > 4)
                self.assertFalse(i % 2 and i > 2 and "Gabriela" in team and "Gabriela" in s[i - 2])

    def test_o4v_one(self):
        s = calculate("o4v", limit=1).schedules[0]
        self.assertEqual([len(t) for t in s], ([3, 2] * 5 + [2, 2] * 2) * 4)
        self.assertFalse(any("Adam" in t for t in s[14:28]))
        self.assertFalse(any("Barbora" in t for d in (0, 7, 14) for t in s[2 * d:2 * d + 2]))
        self.assertFalse(any("Cyril" in t for t in s[1:28:2]))
        self.assertLessEqual(sum("David" in t for t in s), 8)
        for day in range(28):
            self.assertFalse(set(s[2 * day]) & set(s[2 * day + 1]))
            if day % 7 < 5:
                self.assertFalse(any({"Eva", "Filip"} <= set(t) for t in s[2 * day:2 * day + 2]))
        gabriela = "".join("x" if "Gabriela" in s[2 * d] + s[2 * d + 1] else "-" for d in range(28))
        self.assertNotIn("xxxx", gabriela)
        for week in range(4):
            self.assertTrue(any("Hana" in t for t in s[14 * week:14 * week + 14:2]))

    def test_r5x_impossible_and_why(self):
        c = calculate("r5x")
        self.assertEqual((c.count(), c.state[:8]), (0, "finished"))
        self.assertEqual([a for _, a in why_impossible(situation("r5x"))], ["YES", "no", "YES"])

    def test_timeout(self):
        c = calculate("o4v", timeout=2)
        self.assertTrue(c.state.startswith("time is up"))
        self.assertLess(c.time, 6)


if __name__ == "__main__":
    unittest.main()
