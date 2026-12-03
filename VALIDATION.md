# Validation against Fly-in subject v3.1

## Functional checks

The `test_fly_in.py` suite includes an independent log replayer. It reads the
program's text output and checks, turn by turn, that each drone uses a declared
bidirectional connection, takes two turns to enter a restricted zone, arrives
on the mandatory next turn, never enters a blocked zone, and does not exceed
zone or connection capacity. It allows a new drone to use a hub or restricted
connection on the turn another drone frees it. It also verifies that every
drone is delivered and no delivered drone moves again.

The suite covers all ten supplied maps, parser failures, disconnected maps,
unlimited start/end occupancy, reversed connection names, visual output
separation, and 30 deterministic generated maps with mixed zone types,
capacities, extra paths, and cycles.

## Supplied map results

| Map | Measured | Subject optimum | Result |
| --- | ---: | ---: | --- |
| easy/01_linear_path.txt | 4 | 4 | Exact |
| easy/02_simple_fork.txt | 4 | 4 | Exact |
| easy/03_basic_capacity.txt | 4 | 4 | Exact |
| medium/01_dead_end_trap.txt | 8 | 8 | Exact |
| medium/02_circular_loop.txt | 10 | 10 | Exact |
| medium/03_priority_puzzle.txt | 6 | 6 | Exact |
| hard/01_maze_nightmare.txt | 13 | 13 | Exact |
| hard/02_capacity_hell.txt | 16 | 16 | Exact |
| hard/03_ultimate_challenge.txt | 26 | 26 | Exact |
| challenger/01_the_impossible_dream.txt | 43 | 43 | Exact |

## Development checks

- Python 3.14 on Windows: `flake8 .` and `mypy . --strict` passed.
- Python 3.12 on Linux: `make install`, `make lint`, and `make test`
  passed.
- Scale check: 1,000 drones on a capacity-one direct connection were delivered
  in 1,000 turns, with no hard-coded drone-count limit.

The planner guarantees a valid schedule for reachable maps, but sequential
planning does not mathematically guarantee the optimum on every unseen map.
The exact results above are measured against the supplied maps and the
optimum values printed in the subject.
