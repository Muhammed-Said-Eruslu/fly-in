"""Independent contract checks for the parser and emitted simulation log."""

from __future__ import annotations

import io
import random
import unittest
from collections import Counter
from pathlib import Path

from models import Network
from parser import MapError, MapParser
from router import RoutePlanner, RoutingError
from simulation import Simulation


ROOT = Path(__file__).resolve().parent
TARGETS = {
    "easy/01_linear_path.txt": 4,
    "easy/02_simple_fork.txt": 4,
    "easy/03_basic_capacity.txt": 4,
    "medium/01_dead_end_trap.txt": 8,
    "medium/02_circular_loop.txt": 10,
    "medium/03_priority_puzzle.txt": 6,
    "hard/01_maze_nightmare.txt": 13,
    "hard/02_capacity_hell.txt": 16,
    "hard/03_ultimate_challenge.txt": 26,
}


class LogChecker:
    """Replay text output without trusting the router's reservation table."""

    def __init__(self, network: Network) -> None:
        """Record initial drone locations and undirected links."""
        self.network = network
        self.position: dict[int, str | tuple[str, str]] = {
            drone: network.start
            for drone in range(1, network.drone_count + 1)
        }
        self.links = {
            frozenset((edge.first, edge.second)): edge.capacity
            for edge in network.connections
        }

    def check(self, log: str) -> int:
        """Assert that every output turn obeys movement and capacity rules."""
        lines = log.splitlines()
        assert lines, "simulation emitted no turns"
        for turn, line in enumerate(lines, start=1):
            claims: dict[int, str] = {}
            for token in line.split():
                prefix, separator, destination = token.partition("-")
                assert separator and prefix.startswith("D"), (turn, token)
                assert prefix[1:].isdigit(), (turn, token)
                drone = int(prefix[1:])
                assert drone in self.position and drone not in claims
                claims[drone] = destination
            occupancy: Counter[str] = Counter()
            links: Counter[frozenset[str]] = Counter()
            next_position = self.position.copy()
            for drone, origin in self.position.items():
                claim = claims.get(drone)
                if origin == self.network.end:
                    assert claim is None, (turn, drone)
                    continue
                if isinstance(origin, tuple):
                    source, target = origin
                    assert claim == target, (turn, drone, "late arrival")
                    next_position[drone] = target
                    continue
                if claim is None:
                    next_position[drone] = origin
                    continue
                assert claim != origin, (turn, drone, "logged wait")
                if "-" in claim:
                    first, second = claim.split("-", 1)
                    assert origin in (first, second), (
                        turn, drone, "wrong flight connection")
                    target = second if first == origin else first
                    assert target in self.network.zones
                    assert self.network.zones[target].kind == "restricted"
                    assert frozenset((first, second)) in self.links
                    links[frozenset((first, second))] += 1
                    next_position[drone] = (origin, target)
                else:
                    assert claim in self.network.zones
                    assert self.network.zones[claim].kind not in (
                        "restricted", "blocked")
                    edge = frozenset((origin, claim))
                    assert edge in self.links, (
                        turn, drone, "nonadjacent move")
                    links[edge] += 1
                    next_position[drone] = claim
            for edge, count in links.items():
                assert count <= self.links[edge], (turn, edge, count)
            for position in next_position.values():
                if isinstance(position, str):
                    occupancy[position] += 1
            for zone, count in occupancy.items():
                if zone not in (self.network.start, self.network.end):
                    assert count <= self.network.zones[zone].capacity, (
                        turn, zone, count)
            self.position = next_position
        assert all(position == self.network.end
                   for position in self.position.values())
        return len(lines)


class FlyInTests(unittest.TestCase):
    """Cover supplied maps, edge cases, parser failures, and log semantics."""

    def simulate(self, text: str) -> tuple[Network, str]:
        """Parse and simulate a small inline map."""
        network = MapParser().parse(text)
        output = io.StringIO()
        Simulation(network, RoutePlanner(network).plan_all()).run(output)
        return network, output.getvalue()

    def test_supplied_maps_and_targets(self) -> None:
        """Check all mandatory benchmarks with an independent log replay."""
        for name, target in TARGETS.items():
            with self.subTest(map=name):
                network = MapParser().parse_file(ROOT / "maps" / name)
                output = io.StringIO()
                Simulation(network, RoutePlanner(network).plan_all()).run(
                    output)
                turns = LogChecker(network).check(output.getvalue())
                self.assertEqual(turns, target)

    def test_challenger_map(self) -> None:
        """Check the optional difficult map without making it a grade gate."""
        network = MapParser().parse_file(
            ROOT / "maps/challenger/01_the_impossible_dream.txt")
        output = io.StringIO()
        Simulation(network, RoutePlanner(network).plan_all()).run(output)
        self.assertEqual(LogChecker(network).check(output.getvalue()), 43)

    def test_restricted_arrival_and_shared_link_capacity(self) -> None:
        """Two-turn flights must arrive next turn and share link capacity."""
        network, log = self.simulate("""nb_drones: 3
start_hub: s 0 0
hub: r 1 0 [zone=restricted max_drones=1]
end_hub: e 2 0
connection: s-r [max_link_capacity=1]
connection: r-e
""")
        self.assertIn("D1-s-r", log)
        self.assertIn("D1-r", log)
        self.assertIn("D1-r D2-s-r", log)
        self.assertEqual(LogChecker(network).check(log), 5)

    def test_simultaneous_departure_frees_a_zone(self) -> None:
        """An arriving drone may use space freed in the same turn."""
        network, log = self.simulate("""nb_drones: 3
start_hub: s 0 0
hub: middle 1 0
end_hub: e 2 0
connection: s-middle
connection: middle-e
""")
        self.assertEqual(LogChecker(network).check(log), 4)

    def test_restricted_log_uses_declared_connection_name(self) -> None:
        """A reversed declaration keeps its map name in the flight log."""
        network, log = self.simulate("""nb_drones: 1
start_hub: s 0 0
hub: r 1 0 [zone=restricted]
end_hub: e 2 0
connection: r-s
connection: r-e
""")
        self.assertEqual(log.splitlines()[0], "D1-r-s")
        self.assertEqual(LogChecker(network).check(log), 3)

    def test_invalid_maps_report_line_and_cause(self) -> None:
        """Reject malformed metadata and graph references cleanly."""
        prefix = "nb_drones: 1\nstart_hub: s 0 0\nend_hub: e 1 0\n"
        cases = (
            ("hub: x 1 1 [zone=unknown]\n", "Line 4"),
            ("hub: x 1 1 [max_drones=0]\n", "Line 4"),
            ("connection: s-missing\n", "Line 4"),
            ("connection: s-e\nconnection: e-s\n", "Line 5"),
            ("hub: x 1 1 [color=red color=blue]\n", "Line 4"),
            ("hub: x 1.1 1\n", "Line 4"),
        )
        for suffix, message in cases:
            with self.subTest(suffix=suffix):
                with self.assertRaisesRegex(MapError, message):
                    MapParser().parse(prefix + suffix)

    def test_disconnected_map_fails(self) -> None:
        """Do not spin forever when the goal has no route."""
        network = MapParser().parse("""nb_drones: 1
start_hub: s 0 0
end_hub: e 2 0
hub: x 1 0 [zone=blocked]
connection: s-x
connection: x-e
""")
        with self.assertRaisesRegex(RoutingError, "unreachable"):
            RoutePlanner(network).plan_all()

    def test_start_and_end_ignore_capacity_metadata(self) -> None:
        """Endpoint capacities stay unlimited despite metadata."""
        network, log = self.simulate("""nb_drones: 2
start_hub: s 0 0 [max_drones=0]
end_hub: e 1 0 [max_drones=invalid]
connection: s-e [max_link_capacity=2]
""")
        self.assertEqual(LogChecker(network).check(log), 1)

    def test_visual_mode_keeps_stdout_machine_readable(self) -> None:
        """ANSI feedback must stay separate from the required movement log."""
        network = MapParser().parse("""nb_drones: 1
start_hub: s 0 0
hub: a 1 0 [color=lavender]
end_hub: e 2 0
connection: s-a
connection: a-e
""")
        output = io.StringIO()
        display = io.StringIO()
        Simulation(network, RoutePlanner(network).plan_all()).run(
            output, visual=True, display=display)
        self.assertEqual(LogChecker(network).check(output.getvalue()), 2)
        self.assertNotIn("\033[", output.getvalue())
        self.assertIn("\033[", display.getvalue())
        self.assertIn("(1,0): D1", display.getvalue())

    def test_generated_connected_maps(self) -> None:
        """Replay unseen maps with cycles and mixed capacities."""
        generator = random.Random(422)
        names = ("s", "a", "b", "c", "e")
        extra = (("s", "b"), ("s", "c"), ("a", "c"),
                 ("a", "e"), ("b", "e"))
        for case in range(30):
            lines = [f"nb_drones: {generator.randint(1, 7)}",
                     "start_hub: s 0 0", "end_hub: e 4 0"]
            for index, name in enumerate(names[1:-1], start=1):
                kind = generator.choice(
                    ("normal", "normal", "restricted", "priority"))
                capacity = generator.randint(1, 2)
                lines.append(
                    f"hub: {name} {index} 0 "
                    f"[zone={kind} max_drones={capacity}]")
            pairs = list(zip(names, names[1:]))
            pairs.extend(pair for pair in extra
                         if generator.choice((True, False)))
            for first, second in pairs:
                if generator.choice((True, False)):
                    first, second = second, first
                lines.append(
                    f"connection: {first}-{second} "
                    f"[max_link_capacity={generator.randint(1, 2)}]")
            with self.subTest(case=case):
                network = MapParser().parse("\n".join(lines))
                output = io.StringIO()
                Simulation(network, RoutePlanner(network).plan_all()).run(
                    output)
                LogChecker(network).check(output.getvalue())


if __name__ == "__main__":
    unittest.main()
