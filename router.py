"""Capacity-aware space-time A* planning for a fleet of drones."""

from __future__ import annotations

import heapq
from collections import defaultdict

from models import Network, Step


class RoutingError(RuntimeError):
    """The planner could not produce a valid schedule."""


class Reservations:
    """Track occupancy of hubs and undirected connections per turn."""

    def __init__(self, network: Network) -> None:
        """Create empty reservation tables for a network."""
        self.network = network
        self.zones: dict[tuple[str, int], int] = defaultdict(int)
        self.connections: dict[tuple[int, int], int] = defaultdict(int)

    def can_occupy(self, zone: str, time: int) -> bool:
        """Check remaining hub capacity at the end of a turn."""
        if zone == self.network.start or zone == self.network.end:
            return True
        return self.zones[(zone, time)] < self.network.zones[zone].capacity

    def can_traverse(self, edge: int, depart: int, arrive: int) -> bool:
        """Check link capacity until the turn before arrival."""
        capacity = self.network.connections[edge].capacity
        return self.connections[(edge, depart)] < capacity

    def add(self, route: list[Step]) -> None:
        """Reserve every occupied hub and in-flight connection in a route."""
        for step in route:
            if step.connection is None:
                self.zones[(step.target, step.arrive)] += 1
            else:
                self.connections[(step.connection, step.depart)] += 1
                self.zones[(step.target, step.arrive)] += 1


class RoutePlanner:
    """Plan each drone against complete reservations of earlier drones."""

    def __init__(self, network: Network) -> None:
        """Precompute a capacity-free lower bound to guide A*."""
        self.network = network
        self.reservations = Reservations(network)
        self.distance = self._distances_to_end()
        if network.start not in self.distance:
            raise RoutingError("End zone is unreachable from start zone")

    def plan_all(self) -> dict[int, list[Step]]:
        """Return a conflict-free schedule for every drone."""
        routes: dict[int, list[Step]] = {}
        latest_arrival = 0
        for drone in range(1, self.network.drone_count + 1):
            route = self._plan_one(latest_arrival)
            self.reservations.add(route)
            routes[drone] = route
            latest_arrival = max(latest_arrival, route[-1].arrive)
        return routes

    def _distances_to_end(self) -> dict[str, int]:
        """Compute exact shortest remaining costs without capacity limits."""
        result = {self.network.end: 0}
        queue: list[tuple[int, str]] = [(0, self.network.end)]
        while queue:
            distance, zone = heapq.heappop(queue)
            if distance != result[zone]:
                continue
            for edge_id in self.network.adjacency[zone]:
                neighbor = self.network.connections[edge_id].other(zone)
                if self.network.zones[neighbor].kind == "blocked":
                    continue
                candidate = distance + self.network.zones[zone].travel_time
                if candidate < result.get(neighbor, 1 << 60):
                    result[neighbor] = candidate
                    heapq.heappush(queue, (candidate, neighbor))
        return result

    def _plan_one(self, latest_arrival: int) -> list[Step]:
        """Find the earliest arrival using legal waits and traversals."""
        start = self.network.start
        end = self.network.end
        # After earlier drones finish, a simple route costs <= 2(V - 1).
        limit = latest_arrival + 2 * len(self.network.zones) + 2
        queue: list[tuple[int, int, int, int, str]] = []
        heapq.heappush(queue, (self.distance[start], 0, 0, 0, start))
        best: dict[tuple[str, int], int] = {(start, 0): 0}
        parent: dict[tuple[str, int],
                     tuple[tuple[str, int], Step]] = {}
        serial = 0
        while queue:
            _, time, penalty, _, zone = heapq.heappop(queue)
            state = (zone, time)
            if penalty != best.get(state):
                continue
            if zone == end:
                return self._reconstruct(parent, state)
            if time >= limit:
                continue
            for edge_id in self.network.adjacency[zone]:
                edge = self.network.connections[edge_id]
                target = edge.other(zone)
                if target not in self.distance:
                    continue
                arrive = time + self.network.zones[target].travel_time
                if (arrive > limit or
                        not self.reservations.can_traverse(
                            edge_id, time, arrive) or
                        not self.reservations.can_occupy(target, arrive)):
                    continue
                next_penalty = penalty + (0 if self.network.zones[
                    target].kind == "priority" else 1)
                next_state = (target, arrive)
                if next_penalty >= best.get(next_state, 1 << 60):
                    continue
                best[next_state] = next_penalty
                parent[next_state] = (state, Step(
                    zone, target, time, arrive, edge_id))
                serial += 1
                heapq.heappush(queue, (
                    arrive + self.distance[target], arrive,
                    next_penalty, serial, target))
            next_time = time + 1
            next_state = (zone, next_time)
            if (self.reservations.can_occupy(zone, next_time) and
                    penalty < best.get(next_state, 1 << 60)):
                best[next_state] = penalty
                parent[next_state] = (state, Step(
                    zone, zone, time, next_time))
                serial += 1
                heapq.heappush(queue, (
                    next_time + self.distance[zone], next_time,
                    penalty, serial, zone))
        raise RoutingError("No capacity-safe schedule found")

    def _reconstruct(
            self, parent: dict[tuple[str, int],
                               tuple[tuple[str, int], Step]],
            end: tuple[str, int]) -> list[Step]:
        """Recover a route from A* predecessor links."""
        steps: list[Step] = []
        state = end
        while state in parent:
            previous, step = parent[state]
            steps.append(step)
            state = previous
        steps.reverse()
        return steps
