# Documentation: Shift scheduling in a small hospital

| | |
|---|---|
| Author | Vít Bukovjan |
| Contact | vbukovjan@gmail.com |
| Repository | https://github.com/immortal-vit/nemocnice |
| School | SPŠE Ječná, subject PV, 4th year |
| Date | December 2026 |
| Version | 1.1 |

This is a school project.

## 1. What the program does

The console application searches for valid schedules of doctors' shifts. A shift is a day or a night shift and lasts 12 hours. A schedule is valid when every shift is filled and no rule is broken.

| Requirement | How it is met |
|---|---|
| Physically parallel calculation | several processes search at the same time |
| Usable for different hospitals | doctors, shifts and rules are in a JSON file, the code does not change |
| Three modes | `mode all`, `mode limit N`, `mode timeout X` |
| The calculation does not start by itself | it waits for the command `start` |
| Control while running | `status`, `pause`, `resume`, `restart`, `exit` |
| Record of activity | the log `results/log.txt` |
| No work is done twice | each task is taken by exactly one process |
| Something extra | `why` finds out which rule prevents a schedule from existing |

```mermaid
flowchart LR
    U["User"] --> A["Load a situation"]
    U --> B["Set the mode and number of processes"]
    U --> C["Start, pause, resume, restart"]
    U --> D["Watch the status"]
    U --> E["View a schedule"]
    U --> F["Find out why no schedule exists"]
```

## 2. What it consists of

| File | Task |
|---|---|
| `src/main.py` | console, reads commands |
| `src/calculation.py` | processes, synchronization, collecting results, log |
| `src/search.py` | search for schedules, splitting into tasks, analysis of an unsolvable situation |
| `src/rules.py` | loading and checking the JSON, rules |
| `config/` | situations of hospitals |
| `test/` | tests |
| `bin/run.bat` | start without a development environment |
| `results/` | found schedules and the log, the folder is created automatically |

```mermaid
flowchart TD
    subgraph H["Main process"]
        K["Console thread"]
        S["Collector thread"]
    end
    subgraph P["Computing processes"]
        P1["Worker 1"]
        P2["Worker 2"]
        PN["Worker N"]
    end
    J["config, JSON file"] --> K
    K -->|"Event: running, stop"| P
    D["Value with a lock: next task number"] --> P
    P -->|"Queue: schedules and messages"| S
    S --> V["results, schedules"]
    S --> L["results, log"]
    K --> L
```

**Patterns used:** producer and consumer (the processes produce messages, the collector handles them), a group of workers over a shared list of tasks, and backtracking (when a shift cannot be filled, the search goes one step back).

### Synchronization

| Tool | What it is for |
|---|---|
| `Value` and `get_lock` | only one process at a time reads and increases the task number |
| `Event` `running` | pause, when it is off the processes sleep |
| `Event` `stop` | the end after the limit is reached or the time is up |
| `Queue(1000)` | passing the results, a full queue slows the processes down |
| `Array` without a lock | each process writes only to its own cell |
| `threading.Lock` | only one thread at a time writes to the log |

## 3. How it runs

```mermaid
stateDiagram-v2
    [*] --> Waiting
    Waiting --> Calculating: start
    Calculating --> Paused: pause
    Paused --> Calculating: resume
    Calculating --> Calculating: restart
    Paused --> Calculating: restart
    Calculating --> Finished: done
    Finished --> Calculating: start
    Waiting --> [*]: exit
    Calculating --> [*]: exit
    Paused --> [*]: exit
    Finished --> [*]: exit
```

Done means that all possibilities were searched, the requested number was found, or the time is up.

```mermaid
sequenceDiagram
    actor U as User
    participant K as Console
    participant P as Workers
    participant S as Collector
    U->>K: start
    K->>K: splits the search into tasks
    K->>S: starts the collector
    K->>P: starts the processes
    loop while there are tasks
        P->>P: takes a task number under the lock
        P->>S: found schedules
        S->>S: saves them to a file
    end
    P->>S: end
    S->>U: prints the result
```

A task is the beginning of a schedule. No two beginnings are the same, so two processes cannot find the same schedule.

## 4. Starting and controlling

Windows and Python 3 are needed. Nothing is installed. Just copy or unpack the project and run `bin/run.bat`.

The command `help` shows the commands. The procedure and how to turn sentences into rules are described in [README.md](../README.md).

## 5. Configuration

A situation is a JSON file in UTF-8 in the folder `config`.

| Key | Required | Meaning |
|---|---|---|
| `name` | yes | name of the situation |
| `first_day` | yes | `mon`, `tue`, `wed`, `thu`, `fri`, `sat`, `sun` |
| `number_of_days` | yes | length of the period, a positive whole number |
| `doctors` | yes | name and a list of qualifications |
| `staffing` | yes | number of doctors on shifts, a later row overrides an earlier one |
| `rules` | yes | list of rules, may be empty |

| Rule type | Required keys | Meaning |
|---|---|---|
| `forbidden` | `doctors` | the doctor must not work these shifts |
| `not_together` | `doctors` | at most one of them on a shift |
| `only_with` | `doctors`, `with` | works only with somebody from the list `with` |
| `qualification` | `qualification`, `min` | at least this many doctors with the qualification |
| `count` | `per` (`day`, `week`, `period`) | `min` or `max` number of shifts |
| `in_a_row` | `max` | the most days in a row |
| `rest` | `min_hours` | free time between shifts |

The optional keys `days`, `weeks`, `day_numbers`, `except` and `shifts` say when a rule applies. Without `doctors` it applies to everyone. `text` is a description for the user.

The mode and the number of processes (1 to 60, by default the number of cores) are set in the console.

**Output:** a text file in `results` for each calculation. Without a limit, the first 1000 schedules from each process are saved, the others are only counted.

## 6. Dependencies and licence

The program uses no third-party library, database, network or external service. From the Python standard library it uses `json`, `itertools`, `multiprocessing`, `threading`, `queue`, `os`, `time`, `datetime`, and in the tests `unittest`, `tempfile` and `sys`.

The project was made for education and has no licence for further distribution. The code was created with the help of an AI tool (Claude). The scheduling rules are only a model, the program is not meant for the real operation of a hospital.

## 7. Error states

| Message | Cause | Solution |
|---|---|---|
| `Python was not found` | there is no Python 3 on the computer | install Python |
| `The program is already running, or it crashed last time` | the file `running.lock` exists | if no other program is running, type `yes` |
| `Typo in ...` | unknown name, day or key | correct the JSON and use `load` or `restart` again |
| `Unknown type or missing key in rule` | wrong type or a required key is missing | compare with chapter 5 |
| `The rule does not concern any shift` | for example week 5 in a four-week plan | correct when the rule applies |
| `Error in the command or in the file` | the file does not exist, is not valid JSON, or a command value is missing | the detail is at the end of the message |
| `This is not possible now` | the command does not fit now, for example `resume` without a calculation | check `status` and `help` |
| `INCOMPLETE, a process crashed` | a process ended with an error | start again, details are in the log |

When there is an error in the file during `restart`, the original calculation goes on.

## 8. Testing

Run: `python test/test_scheduling.py`, it takes about a minute. Last run on 30 December 2026 on Windows 11 and Python 3.12.3, all 6 tests passed.

| Test | What it checks | Result |
|---|---|---|
| VO1 | exactly the 4 expected schedules were found | passed |
| VT2 | the count 4,066,278 matches a calculation by a different method that does not use the program code | passed |
| VU3 | 10 different schedules, the rules are checked separately | passed |
| O4V | 1 schedule for 4 weeks, the rules are checked separately | passed |
| R5X | no schedule exists and `why` finds the cause | passed |
| Timeout | the calculation ends after the given time | passed |

The commands `status`, `pause`, `resume`, `restart` and `exit` were tried by hand in a console window during a calculation. No process was left running after the exit. VT2 took about 18 seconds on 16 processes.

A real Windows restart in the middle of a calculation was not tried.

**Evaluation:** the requirements from chapter 1 are met, the limitations are described in chapter 9.

## 9. Versions and known limitations

| Version | Date | Change |
|---|---|---|
| 1.1 | December 2026 | everything translated into English |
| 1.0 | December 2026 | first version |

- Doctors' wishes that are not binding are not taken into account.
- When no schedule exists because of rules combined over several days, the proof can take very long.
- Week 2 means days 8 to 14 of the plan, not a calendar week.
- Without the rule `rest` the program only warns that a doctor may work a day shift right after a night shift.
- With many processes, starting them takes several seconds.
