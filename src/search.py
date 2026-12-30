"""Search for valid schedules."""
import time
from itertools import combinations

from rules import TYPES


class Stop(Exception):
    """The search has to end before it went through all possibilities."""


def teams(situation, schedule):
    """All valid groups of doctors for the first shift that is not filled yet."""
    i = len(schedule)
    # doctors who worked the least are tried first, the schedules are fairer then
    doctors = sorted(situation["doctors"], key=lambda doctor: sum(doctor in team for team in schedule))
    for team in combinations(doctors, situation["needed"][i]):
        if all(TYPES[p["type"]][0](p, situation, schedule, i, team)
               for p in situation["rules"] if i in p["where"]):
            yield team


def search(situation, schedule, step):
    """Generator of all completions of a schedule. Where no team fits, it goes back."""
    step()
    if len(schedule) == len(situation["shifts"]):
        yield list(schedule)
        return
    for team in teams(situation, schedule):
        schedule.append(team)
        yield from search(situation, schedule, step)
        schedule.pop()


def impossible_days(situation):
    """Days that cannot be filled even if nobody worked before. Then the rest is pointless."""
    # minimum counts are left out, they cannot be judged with an empty past
    no_minimums = dict(situation, rules=[p for p in situation["rules"]
                                         if p["type"] != "count" or "min" not in p])
    days = []
    for day in range(situation["number_of_days"]):
        past = [()] * (2 * day)
        if not any(True for team in teams(no_minimums, past)
                   for night in teams(no_minimums, past + [team])):
            days.append(day + 1)
    return days


def split(situation, how_many):
    """Splits the work into tasks. A task is the beginning of a schedule and each one is different."""
    if impossible_days(situation):
        return []
    tasks = [[]]
    while tasks and len(tasks) < how_many and len(tasks[0]) < len(situation["shifts"]):
        beginning = tasks.pop(0)
        tasks += [beginning + [team] for team in teams(situation, beginning)]
    return tasks


def why_impossible(situation, seconds=5):
    """Leaves out each rule in turn and says without which one a schedule would exist."""
    for left_out in situation["rules"]:
        attempt = dict(situation, rules=[p for p in situation["rules"] if p is not left_out])
        end = time.time() + seconds

        def step():
            if time.time() > end:
                raise Stop()
        if impossible_days(attempt):
            yield left_out.get("text", left_out["type"]), "no"
            continue
        try:
            answer = "YES" if next(search(attempt, [], step), None) else "no"
        except Stop:
            answer = f"not found out in {seconds} s"
        yield left_out.get("text", left_out["type"]), answer
