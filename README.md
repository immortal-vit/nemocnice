# Shift scheduling in a small hospital

Detailed documentation: [doc/documentation.md](doc/documentation.md)

Start without a development environment: double-click `bin/run.bat`. It needs only Python 3, no extra libraries.

Usual procedure: `load vt2` → `mode limit 10` → `start` → `status` → `result 1`.
Changing the situation while running: edit and save the file in `config` (Notepad) and type `restart`.

## How to turn a sentence into a rule

Copy one of the files in `config` and edit it. Doctors are written as `"Name": ["qualification"]`.

| Sentence | Entry |
|---|---|
| Adam cannot work on Monday | `{"type": "forbidden", "doctors": ["Adam"], "days": ["mon"]}` |
| Cyril can work only at night (= not during the day) | `{"type": "forbidden", "doctors": ["Cyril"], "shifts": ["day"]}` |
| Adam is on holiday in week 2 | `{"type": "forbidden", "doctors": ["Adam"], "weeks": [2]}` |
| Barbora not on Mondays, except day 22 | `{"type": "forbidden", "doctors": ["Barbora"], "days": ["mon"], "except": [22]}` |
| Nobody works more than one shift a day | `{"type": "count", "max": 1, "per": "day"}` |
| David at least 2 shifts a week | `{"type": "count", "doctors": ["David"], "min": 2, "per": "week"}` |
| David at most 8 shifts in total | `{"type": "count", "doctors": ["David"], "max": 8, "per": "period"}` |
| No day shift right after a night shift | `{"type": "rest", "min_hours": 12}` |
| Gabriela at most 3 days in a row | `{"type": "in_a_row", "doctors": ["Gabriela"], "max": 3}` |
| Gabriela not two nights in a row | `{"type": "in_a_row", "doctors": ["Gabriela"], "shifts": ["night"], "max": 1}` |
| At least 1 surgeon on each shift | `{"type": "qualification", "qualification": "surgery", "min": 1}` |
| Barbora and Cyril not together | `{"type": "not_together", "doctors": ["Barbora", "Cyril"]}` |
| David only with Adam or Gabriela | `{"type": "only_with", "doctors": ["David"], "with": ["Adam", "Gabriela"]}` |

- Every rule can say when it applies: `days`, `weeks`, `day_numbers`, `except` (day numbers), `shifts`. A missing key does not limit anything.
- `"text"` is the description shown in the program.
- Number of doctors: `"staffing": [{"count": 2}, {"days": ["sat", "sun"], "count": 1}]`. A later row overrides an earlier one.

## How it works

1. `split` creates the beginnings of schedules. Each beginning is one task and no two are the same.
2. Each process takes the number of the next task and finds all its completions (`search`).
3. It sends the schedules through a queue to the main process, where a thread saves them to the `results` folder.

| What | Why it is there | What would happen without it |
|---|---|---|
| `Process` instead of `Thread` | because of the GIL, threads do not calculate physically in parallel | only one core would work |
| `Value` + `get_lock` (`next_task`) | only one process at a time takes a task number | two processes would do the same task, the same schedules would be there twice |
| `Event` (`running`) | pause, `wait` puts the process to sleep | it would have to keep asking and load the CPU |
| `Event` (`stop`) | the end after a limit or a timeout | the processes would go on calculating |
| `Queue` | processes do not share memory, results must be sent | schedules would stay in the process that found them |
| `Queue(1000)` has a limit | fast processes wait for the writing | the memory would fill up |
| `Array` without a lock | each process writes only to its own cell | with a shared lock they would wait for each other |
| `threading.Lock` for the log | both the console and the collector write to it | lines could get mixed up |
| `terminate` | `exit` has to be immediate | we would wait for the work to finish |
| `if __name__ == "__main__"` | on Windows a new process loads the file again | starting the processes would fail |

## How the correctness is checked

`python test/test_scheduling.py` (about a minute) goes through all five examples from the assignment. The VT2 count (4,066,278)
is compared with a calculation by a completely different method. Completeness: each schedule has exactly one beginning, so it belongs to exactly one task.

## Limitations

- Wishes that are not binding (Ivan prefers nights) are not taken into account.
- Without a limit, the first 1000 schedules from each process are saved, the others are only counted.
- When no schedule exists because of rules combined over several days, the proof can take very long. The timeout mode helps.
- Week 2 means days 8 to 14 of the plan.
- After a crash the file `running.lock` stays there. The program asks, just type `yes`. What happened is in `results/log.txt`.
