"""Command-line entry point for the Fly-in drone simulator."""

from __future__ import annotations

import argparse
import sys

from parser import MapError, MapParser
from router import RoutePlanner, RoutingError
from simulation import Simulation


class Application:
    """Connect parsing, planning, and output behind a small CLI."""

    def run(self, arguments: list[str] | None = None) -> int:
        """Run a simulation and return a process exit status."""
        command = argparse.ArgumentParser(
            description="Route drones through a capacity-limited network")
        command.add_argument("map", help="path to a Fly-in map")
        command.add_argument(
            "--visual", action="store_true",
            help="show colored hub occupancy on stderr")
        options = command.parse_args(arguments)
        try:
            network = MapParser().parse_file(options.map)
            routes = RoutePlanner(network).plan_all()
            Simulation(network, routes).run(visual=options.visual)
        except (MapError, RoutingError) as error:
            print(f"Error: {error}", file=sys.stderr)
            return 1
        return 0


if __name__ == "__main__":
    raise SystemExit(Application().run())
