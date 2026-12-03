*This project has been created as part of the 42 curriculum by mueruslu.*

# Fly-in

## Description

Fly-in routes a fleet of drones from one start hub to one end hub through a
network of zones. Every turn respects zone occupancy, bidirectional connection
capacity, blocked zones, and the two-turn arrival rule for restricted zones.
The goal is to deliver every drone in as few turns as possible. The project is
written in Python 3.10+ using only the standard library at runtime.

## Instructions

Create and activate a Python 3.10+ virtual environment, then run:

```sh
make install
make run MAP=maps/easy/01_linear_path.txt
make run MAP=maps/medium/02_circular_loop.txt ARGS=--visual
make test
make lint
make debug MAP=maps/easy/01_linear_path.txt
make clean
```

Alternatively, run `python3 main.py path/to/map.txt [--visual]`. The required
turn-by-turn movement log goes to standard output. Parser or routing errors
go to standard error with a nonzero exit code. `--visual` adds a colored zone
occupancy dashboard on standard error, leaving the machine-readable log on
standard output unchanged.

The `test_fly_in.py` file is included at the repository root so tests are
available during development and peer evaluation. It checks all ten supplied
maps and independently replays each output log to detect illegal movements,
late restricted arrivals, and capacity violations.

## Map format and example

```text
nb_drones: 2
start_hub: s 0 0
hub: a 1 0 [color=blue]
end_hub: e 2 0
connection: s-a
connection: a-e
```

Running `python3 main.py example.txt` prints:

```text
D1-a
D1-e D2-a
D2-e
```

Each line is one turn. A token `D1-a` means drone 1 arrived at zone `a`.
For a restricted destination, the first turn is logged as
`D1-connectionName` (in flight on the connection, using its declared map
name); the next turn is
`D1-destination` (arrival). Silent drones wait or have already been delivered.

## Algorithm and implementation strategy

`MapParser` reads declarations in order, validates names, integers, metadata,
duplicate edges, and references, and reports the source line for syntax
errors. A disconnected but syntactically valid map is accepted by the parser;
`RoutePlanner` reports it as unsolvable before simulation.

`RoutePlanner` computes reverse shortest travel times with a hand-built
adjacency representation and the standard-library heap. This is a lower bound
for a space-time A* search. It plans one drone at a time, reserving each hub
at the end of its occupied turns and each connection on the turn a traversal
starts. The next drone searches over `(zone, turn)` states, considering both
movement and waiting. It can enter a hub vacated that same turn. A drone
entering a restricted hub spends its first turn on the connection and arrives
the next turn; the connection is available for a new departure on the arrival
turn. Connection reservations are shared across both travel directions.
When two routes arrive at the same time, the search prefers routes through
priority zones. Blocked zones never enter the search.

Each drone's route is the earliest arrival given earlier reservations. This
sequential method guarantees a valid, terminating schedule for reachable maps,
but it is not a proof of global minimum turns on arbitrary maps. On every map
supplied with this subject, it reaches the stated optimum.

The reverse distance cache uses `O(V + E)` space and is computed once in
`O((V + E) log V)` time. For `D` drones and a planning horizon of `T` turns,
the worst-case planning cost is `O(D T (V + E) log(T V))`, with
`O(T V + D T)` peak state and reservation storage. The A* lower bound
usually prunes most of these states. `Simulation` converts the completed
schedule to the exact one-line-per-turn output contract.

## Visual representation

Use `--visual` to see a colored per-turn dashboard with the turn number,
delivery count, occupied zones, capacity usage, and movement tokens. Known
color names from the maps receive ANSI terminal colors. The dashboard goes
to standard error so standard output remains suitable for an evaluator or
independent checker. It makes queueing and bottlenecks visible while leaving
the canonical simulation log intact.

## Supplied-map results

| Map | Turns | Subject optimum |
| --- | ---: | ---: |
| Easy: linear path | 4 | 4 |
| Easy: simple fork | 4 | 4 |
| Easy: basic capacity | 4 | 4 |
| Medium: dead end trap | 8 | 8 |
| Medium: circular loop | 10 | 10 |
| Medium: priority puzzle | 6 | 6 |
| Hard: maze nightmare | 13 | 13 |
| Hard: capacity hell | 16 | 16 |
| Hard: ultimate challenge | 26 | 26 |
| Optional challenger | 43 | 43 |

## Resources

- Fly-in subject v3.1 supplied with this project: map grammar, movement
  rules, output contract, and reference optimum turn counts.
- Python documentation: [`heapq`](https://docs.python.org/3/library/heapq.html),
  [`dataclasses`](https://docs.python.org/3/library/dataclasses.html), and
  [`unittest`](https://docs.python.org/3/library/unittest.html).
- Hart, Nilsson, and Raphael, *A Formal Basis for the Heuristic
  Determination of Minimum Cost Paths* (1968): A* search background.
- AI assistance was used to draft the parser, routing strategy, simulator,
  documentation, and independent tests. The supplied subject and maps were
  checked against the implementation, and the included tests were run to
  verify behavior. Review and understand the code before the defense.
