"""Typed domain objects for a turn-based drone network."""

from __future__ import annotations

from dataclasses import dataclass, field


@dataclass(frozen=True)
class Zone:
    """A hub and its occupancy and movement properties."""

    name: str
    x: int
    y: int
    kind: str = "normal"
    color: str = "none"
    capacity: int = 1

    @property
    def travel_time(self) -> int:
        """Return the number of turns needed to enter this zone."""
        return 2 if self.kind == "restricted" else 1


@dataclass(frozen=True)
class Connection:
    """An undirected connection shared by traffic in both directions."""

    first: str
    second: str
    capacity: int = 1

    def other(self, name: str) -> str:
        """Return the endpoint opposite to *name*."""
        return self.second if name == self.first else self.first


@dataclass
class Network:
    """A parsed map with adjacency lists for efficient routing."""

    drone_count: int
    zones: dict[str, Zone]
    connections: list[Connection]
    start: str
    end: str
    adjacency: dict[str, list[int]] = field(default_factory=dict)

    def __post_init__(self) -> None:
        """Build adjacency lists once after the parser validates the graph."""
        self.adjacency = {name: [] for name in self.zones}
        for index, connection in enumerate(self.connections):
            self.adjacency[connection.first].append(index)
            self.adjacency[connection.second].append(index)


@dataclass(frozen=True)
class Step:
    """One planned wait or traversal from a hub at a given time."""

    source: str
    target: str
    depart: int
    arrive: int
    connection: int | None = None

    @property
    def is_wait(self) -> bool:
        """Return whether this step keeps the drone at its current hub."""
        return self.connection is None
