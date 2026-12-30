"""Loads a situation from JSON, defines the rules. A schedule is a list: position i holds the team of shift i."""
import json

DAYS = ["mon", "tue", "wed", "thu", "fri", "sat", "sun"]
KEYS = {"type", "text", "doctors", "with", "min", "max", "per", "min_hours", "qualification",
        "count", "days", "weeks", "day_numbers", "except", "shifts"}


# Each rule is a function: may "team" work shift i, when "schedule" holds the previous shifts?

def forbidden(p, situation, schedule, i, team):
    return not any(doctor in team for doctor in p["doctors"])


def not_together(p, situation, schedule, i, team):
    return sum(doctor in team for doctor in p["doctors"]) <= 1


def only_with(p, situation, schedule, i, team):
    return forbidden(p, situation, schedule, i, team) or any(doctor in team for doctor in p["with"])


def qualification(p, situation, schedule, i, team):
    return sum(p["qualification"] in situation["doctors"][doctor] for doctor in team) >= p["min"]


def count(p, situation, schedule, i, team):
    shifts = situation["shifts"]
    # shifts counted together: the same day, the same week or the whole period
    window = [j for j in p["where"] if shifts[j][p["per"]] == shifts[i][p["per"]]]
    left = sum(j > i for j in window)
    for doctor in p["doctors"]:
        has = sum(doctor in schedule[j] for j in window if j < i) + (doctor in team)
        # the doctor must still be able to reach the minimum in the shifts that are left
        if has > p.get("max", has) or has + left < p.get("min", 0):
            return False
    return True


def in_a_row(p, situation, schedule, i, team):
    for doctor in p["doctors"]:
        if doctor in team:
            days = {j // 2 for j in p["where"] if j < i and doctor in schedule[j]}
            row = 1
            while i // 2 - row in days:
                row += 1
            if row > p["max"]:
                return False
    return True


def rest(p, situation, schedule, i, team):
    # there are i-j-1 free shifts of 12 hours between shifts j and i
    return not any(doctor in team and doctor in schedule[j] and (i - j - 1) * 12 < p["min_hours"]
                   for j in range(i) for doctor in p["doctors"])


# type in JSON -> (function, keys that must be filled in)
TYPES = {"forbidden": (forbidden, {"doctors"}), "not_together": (not_together, {"doctors"}),
         "only_with": (only_with, {"doctors", "with"}),
         "qualification": (qualification, {"qualification", "min"}),
         "count": (count, {"per"}), "in_a_row": (in_a_row, {"max"}),
         "rest": (rest, {"min_hours"})}


def applies(entry, shift):
    """Does the entry concern this shift? A key that is missing does not limit anything."""
    return (shift["name"] in entry.get("days", DAYS)
            and shift["week"] in entry.get("weeks", [shift["week"]])
            and shift["day"] in entry.get("day_numbers", [shift["day"]])
            and shift["day"] not in entry.get("except", [])
            and shift["type"] in entry.get("shifts", [shift["type"]]))


def check(entry, doctors):
    """A typo must end with an error, otherwise the rule would silently not apply."""
    unknown = set(entry) - KEYS
    unknown |= set(entry.get("doctors", []) + entry.get("with", [])) - set(doctors)
    unknown |= set(entry.get("days", [])) - set(DAYS)
    unknown |= set(entry.get("shifts", [])) - {"day", "night"}
    if unknown or entry.get("per", "day") not in ("day", "week", "period"):
        raise ValueError(f"Typo in {entry}, unknown: {unknown or entry['per']}")


def load(path):
    with open(path, "r", encoding="utf-8") as f:
        situation = json.load(f)

    # shift 0 = first day, 1 = first night, 2 = second day, ...
    first = DAYS.index(situation["first_day"])
    situation["shifts"] = [{"day": i // 2 + 1, "week": i // 14 + 1, "period": 1,
                            "name": DAYS[(first + i // 2) % 7], "type": ["day", "night"][i % 2]}
                           for i in range(situation["number_of_days"] * 2)]

    # how many doctors each shift needs, a later row overrides an earlier one
    situation["needed"] = [0] * len(situation["shifts"])
    for row in situation["staffing"]:
        check(row, situation["doctors"])
        for i, shift in enumerate(situation["shifts"]):
            if applies(row, shift):
                situation["needed"][i] = row["count"]

    for p in situation["rules"]:
        check(p, situation["doctors"])
        if p.get("type") not in TYPES or not TYPES[p["type"]][1] <= set(p):
            raise ValueError(f"Unknown type or missing key in rule: {p}")
        p.setdefault("doctors", list(situation["doctors"]))      # without names it applies to everyone
        p["where"] = [i for i, shift in enumerate(situation["shifts"]) if applies(p, shift)]
        if not p["where"]:
            raise ValueError(f"The rule does not concern any shift: {p}")
    return situation
