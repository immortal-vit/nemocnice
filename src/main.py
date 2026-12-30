"""Console. Other processes do the calculation, so it reacts to commands at any time."""
import multiprocessing
import os
import threading
from datetime import datetime

from calculation import Calculation, table, write_log
from rules import load
from search import impossible_days, why_impossible

LOG = "results/log.txt"
LOCK = "running.lock"
HELP = """
  load vo1           loads the situation config/vo1.json
  mode all           finds all schedules
  mode limit 10      finds 10 schedules and ends
  mode timeout 30    searches for 30 seconds at most
  processes 4        number of computing processes
  start              starts the search
  status             progress of the calculation and activity of the workers
  pause, resume      pauses and resumes the calculation
  restart            loads the file again and starts from the beginning
  result 1           shows the 1st schedule found
  why                finds out which rule prevents a schedule from existing
  help               this list
  exit               immediately ends the program and all processes
"""


class Console:
    def __init__(self):
        self.name = None
        self.situation = None
        self.calculation = None
        self.limit = None
        self.timeout = None
        self.process_count = multiprocessing.cpu_count()

    def is_calculating(self):
        return self.calculation is not None and self.calculation.state == "calculating"

    def load(self, name):
        self.situation = load(f"config/{name}.json")
        self.name = name
        print(self.situation["name"], "- doctors:", ", ".join(self.situation["doctors"]))
        for p in self.situation["rules"]:
            print("  -", p.get("text", p["type"]))
        if not any(p["type"] == "rest" for p in self.situation["rules"]):
            print("  WARNING: no rest is set, a doctor may work a day shift right after a night shift.")

    def start(self):
        file = datetime.now().strftime("results/%Y-%m-%d_%H-%M-%S.txt")
        self.calculation = Calculation(self.situation, self.limit, self.timeout, self.process_count, LOG, file)
        print("The calculation is running.")

    def status(self):
        c = self.calculation
        print(c.state if c.running.is_set() else "PAUSED", f"- time {c.time:.1f} s,",
              f"tasks given out {min(c.next_task.value, len(c.tasks))} of {len(c.tasks)},",
              f"found {c.count()}")
        for i in range(len(c.processes)):
            print(f"  worker {i + 1}: task {c.activity[i] or '-'}, steps {c.steps[i]}")

    def why(self):
        print("  Days that cannot be filled:", impossible_days(self.situation) or "each one alone can be")
        for text, answer in why_impossible(self.situation):
            print(f"  Would a schedule exist without the rule \"{text}\"? {answer}")
        print("> ", end="", flush=True)

    def execute(self, command, values):
        if command == "help":
            print(HELP)
        elif command == "load" and not self.is_calculating():
            self.load(values[0])
        elif command == "mode" and values[0] in ("all", "limit", "timeout"):
            number = 0 if values[0] == "all" else int(values[1])
            self.limit = number if values[0] == "limit" else None
            self.timeout = number if values[0] == "timeout" else None
            print("Set, valid from the next start.")
        elif command == "processes" and 1 <= int(values[0]) <= 60:
            self.process_count = int(values[0])
            print("Set, valid from the next start.")
        elif command == "start" and self.situation and not self.is_calculating():
            self.start()
        elif command == "restart" and self.situation:
            self.load(self.name)           # if the file has an error, the old calculation goes on
            if self.is_calculating():
                self.calculation.kill()
            self.start()
        elif command == "status" and self.calculation:
            self.status()
        elif command == "pause" and self.is_calculating():
            self.calculation.running.clear()
            write_log(LOG, "main", "pause")
            print("Paused.")
        elif command == "resume" and self.is_calculating():
            self.calculation.running.set()
            write_log(LOG, "main", "resume")
            print("Resumed.")
        elif command == "result" and self.calculation and self.calculation.schedules:
            print(table(self.calculation.situation, self.calculation.schedules[int(values[0]) - 1]))
        elif command == "why" and self.situation and not self.is_calculating():
            threading.Thread(target=self.why, daemon=True).start()
        else:
            print("This is not possible now, or the command is wrong. List of commands: help")


def main():
    os.chdir(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    os.makedirs("results", exist_ok=True)
    try:
        open(LOCK, "x").close()            # "x" fails when the file already exists
    except FileExistsError:
        if input("The program is already running, or it crashed last time. Start anyway? (yes/no) ") != "yes":
            return
    write_log(LOG, "main", "program started")
    console = Console()
    print(HELP)
    try:
        while True:
            words = input("> ").split()
            if words == ["exit"]:
                break
            try:
                if words:
                    console.execute(words[0], words[1:])
            except (ValueError, KeyError, IndexError, TypeError, OSError) as error:
                print("Error in the command or in the file:", repr(error))
    except (KeyboardInterrupt, EOFError):
        pass                               # Ctrl+C is also an exit
    if console.is_calculating():
        console.calculation.kill()
    write_log(LOG, "main", "program ended")
    os.remove(LOCK)


if __name__ == "__main__":                 # new processes load this file again
    main()
