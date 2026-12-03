"""Convert routes into log lines and optional visual feedback."""

from __future__ import annotations

import sys
from collections import defaultdict
from typing import TextIO

from models import Network, Step


class Simulation:
    """Play a complete route schedule in discrete turns."""

    _colors = {
        "black": "30", "red": "31", "green": "32", "yellow": "33",
        "blue": "34", "magenta": "35", "cyan": "36", "white": "37",
        "orange": "33", "purple": "35", "brown": "33", "lime": "32",
        "gray": "90", "grey": "90", "gold": "33",
    }

    def __init__(self, network: Network,
                 routes: dict[int, list[Step]]) -> None:
        """Keep the parsed network and complete schedules."""
        self.network = network
        self.routes = routes

    def run(self, output: TextIO = sys.stdout,
            visual: bool = False, display: TextIO = sys.stderr) -> int:
        """Write exactly one movement line per turn and return turn count."""
        events: dict[int, list[tuple[int, str, str]]] = defaultdict(list)
        occupancy: dict[int, dict[str, list[int]]] = defaultdict(
            lambda: defaultdict(list))
        last = 0
        for drone, route in self.routes.items():
            last = max(last, route[-1].arrive)
            for step in route:
                if step.connection is None:
                    occupancy[step.arrive][step.target].append(drone)
                    continue
                if step.arrive - step.depart == 2:
                    edge = self.network.connections[step.connection]
                    events[step.depart + 1].append(
                        (drone, f"{edge.first}-{edge.second}",
                         step.target))
                events[step.arrive].append(
                    (drone, step.target, step.target))
                occupancy[step.arrive][step.target].append(drone)
        for turn in range(1, last + 1):
            movements = sorted(events[turn])
            print(" ".join(f"D{drone}-{target}"
                           for drone, target, _ in movements), file=output)
            if visual:
                self._show_turn(turn, occupancy[turn], movements, display)
        return last

    def _show_turn(self, turn: int, positions: dict[str, list[int]],
                   movements: list[tuple[int, str, str]],
                   display: TextIO) -> None:
        """Render a colored per-turn occupancy dashboard on stderr."""
        delivered = sum(1 for drone, route in self.routes.items()
                        if route[-1].arrive <= turn)
        print(f"Turn {turn} | delivered {delivered}/"
              f"{self.network.drone_count}", file=display)
        for name, zone in self.network.zones.items():
            if name == self.network.start or name == self.network.end:
                continue
            occupants = positions.get(name, [])
            shade = self._shade(zone.color)
            labels = ",".join(f"D{drone}" for drone in occupants) or "empty"
            print(f"  \033[{shade}m{name}\033[0m "
                  f"({zone.x},{zone.y}): {labels} "
                  f"({len(occupants)}/{zone.capacity})", file=display)
        if movements:
            colored = []
            for drone, target, destination in movements:
                shade = self._shade(self.network.zones[destination].color)
                colored.append(
                    f"\033[{shade}mD{drone}-{target}\033[0m")
            print("  Moves: " + " ".join(colored), file=display)

    def _shade(self, color: str) -> str:
        """Map any single-word map color to a stable ANSI foreground."""
        named = self._colors.get(color.lower())
        if named is not None:
            return named
        if color == "none":
            return "37"
        return str(91 + sum(ord(character) for character in color) % 6)
