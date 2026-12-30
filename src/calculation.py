"""Parallel calculation: processes search for schedules, a thread in the main process collects their messages."""
import multiprocessing
import os
import queue
import threading
import time
from datetime import datetime

from search import Stop, search, split

SAVE = 1000             # each process saves this many schedules, it only counts the rest (there can be billions)
log_lock = threading.Lock()


def write_log(file, who, text):
    """A log line that survives a program crash and a Windows restart."""
    with log_lock:
        with open(file, "a", encoding="utf-8") as f:
            f.write(f"{datetime.now()} {who}: {text}\n")
            f.flush()                      # from Python memory to Windows
            os.fsync(f.fileno())           # from Windows memory really to the disk


def worker(number, situation, tasks, limit, next_task, found, running, stop, messages, steps, activity):
    """The code of one computing process."""
    def step():
        steps[number] += 1
        if steps[number] % 100 == 1:       # doing it on every step would slow it down
            running.wait()                 # the process sleeps here when paused
            if stop.is_set():
                raise Stop()

    try:
        while True:
            with next_task.get_lock():     # only one process at a time takes a task number
                task = next_task.value
                next_task.value += 1
            if task >= len(tasks):
                break
            activity[number] = task + 1
            messages.put(("log", number, f"started task {task + 1}"))
            for schedule in search(situation, tasks[task], step):
                found[number] += 1
                if limit or found[number] <= SAVE:
                    messages.put(("schedule", number, schedule))
            messages.put(("log", number, f"finished task {task + 1}"))
    except (Stop, KeyboardInterrupt):
        messages.put(("log", number, "stopped"))
    activity[number] = 0
    messages.put(("end", number, None))


def table(situation, schedule):
    """The schedule as text for the doctors."""
    rows = []
    for i in range(0, len(schedule), 2):
        shift = situation["shifts"][i]
        rows.append(f"{shift['day']:3}. {shift['name']}   day: {', '.join(schedule[i]):30}"
                    f" night: {', '.join(schedule[i + 1])}")
    return "\n".join(rows)


class Calculation:
    def __init__(self, situation, limit, timeout, process_count, log, file):
        self.situation, self.limit, self.timeout = situation, limit, timeout
        self.log, self.file = log, file
        self.schedules = []
        self.time = 0
        self.state = "calculating"
        self.tasks = split(situation, process_count * 20)    # many small tasks, so nobody waits

        self.next_task = multiprocessing.Value("i", 0)   # number of the next free task
        self.running = multiprocessing.Event()           # off = paused
        self.running.set()
        self.stop = multiprocessing.Event()              # on = the processes have to end
        self.messages = multiprocessing.Queue(1000)      # from the processes to here
        # each process writes only to its own cell, so no lock is needed here and nothing slows down
        self.found = multiprocessing.Array("q", process_count, lock=False)
        self.steps = multiprocessing.Array("q", process_count, lock=False)
        self.activity = multiprocessing.Array("i", process_count, lock=False)   # task number or 0

        self.processes = []
        for i in range(process_count):
            self.processes.append(multiprocessing.Process(target=worker, daemon=True, args=(
                i, situation, self.tasks, limit, self.next_task, self.found, self.running, self.stop,
                self.messages, self.steps, self.activity)))
        write_log(log, "main", f"start {situation['name']}, limit {limit}, timeout {timeout}, "
                               f"processes {process_count}, tasks {len(self.tasks)}")
        self.collector = threading.Thread(target=self.collect, daemon=True)
        self.collector.start()
        # starting the processes can take several seconds, in a thread it does not block the console
        threading.Thread(target=self.launch, daemon=True).start()

    def launch(self):
        for i, p in enumerate(self.processes):
            if self.stop.is_set() or self.next_task.value >= len(self.tasks):
                self.messages.put(("end", i, None))      # there is nothing left to calculate
            else:
                p.start()

    def count(self):
        # with a limit the processes find a few extra schedules before they stop, those do not count
        return len(self.schedules) if self.limit else sum(self.found)

    def collect(self):
        """Runs in a thread until all processes report their end."""
        working = set(range(len(self.processes)))
        result = "finished, all possibilities were searched"
        last = time.time()
        with open(self.file, "w", encoding="utf-8") as f:
            while working and self.state == "calculating":
                try:
                    kind, who, data = self.messages.get(timeout=0.2)
                except queue.Empty:
                    kind = None
                    for i in list(working):              # did any process crash?
                        if self.processes[i].exitcode:
                            working.remove(i)
                            result = "INCOMPLETE, a process crashed"
                            write_log(self.log, f"worker {i + 1}", "CRASHED")

                if kind == "log":
                    write_log(self.log, f"worker {who + 1}", data)
                elif kind == "end":
                    working.remove(who)
                elif kind == "schedule" and len(self.schedules) != self.limit:
                    self.schedules.append(data)
                    f.write(f"Schedule {len(self.schedules)}\n{table(self.situation, data)}\n\n")
                    if len(self.schedules) == self.limit:
                        result = "the requested number was found"
                        self.stop.set()

                if self.running.is_set():                # a pause does not count into the time
                    self.time += time.time() - last
                last = time.time()
                if self.timeout and self.time > self.timeout and not self.stop.is_set():
                    result = "time is up, more schedules may exist"
                    self.stop.set()
        if self.state == "calculating":
            self.state = result
            write_log(self.log, "main", f"{result}, found {self.count()}")
            print(f"\nEnd of calculation: {result}. Found {self.count()}, "
                  f"time {self.time:.1f} s.\nThe schedules are in {self.file}\n> ", end="", flush=True)

    def kill(self):
        """Ends all processes immediately."""
        self.state = "cancelled"
        self.stop.set()                    # for a process that is just being started
        self.running.set()
        for p in self.processes:
            if p.pid:                      # a process that was not started cannot be ended
                p.terminate()
        write_log(self.log, "main", "calculation cancelled")
