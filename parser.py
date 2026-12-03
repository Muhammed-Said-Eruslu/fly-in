"""Strict, line-aware parser for the Fly-in map format."""

from __future__ import annotations

import re
from pathlib import Path

from models import Connection, Network, Zone


class MapError(ValueError):
    """A map error that includes its source line and cause."""


class MapParser:
    """Parse a map without allowing malformed or ambiguous declarations."""

    _number = re.compile(r"[0-9]+\Z")
    _integer = re.compile(r"[+-]?[0-9]+\Z")
    _kinds = {"normal", "blocked", "restricted", "priority"}

    def parse_file(self, path: str | Path) -> Network:
        """Read and validate a map file, reporting file errors cleanly."""
        try:
            with Path(path).open(encoding="utf-8") as stream:
                return self.parse(stream.read())
        except OSError as error:
            raise MapError(f"Cannot read map: {error}") from error
        except UnicodeError as error:
            raise MapError(f"Cannot decode map: {error}") from error

    def parse(self, source: str) -> Network:
        """Build a network from map text or raise a line-aware error."""
        zones: dict[str, Zone] = {}
        connections: list[Connection] = []
        seen_connections: set[frozenset[str]] = set()
        drone_count: int | None = None
        start: str | None = None
        end: str | None = None
        first_declaration = True
        for number, original in enumerate(source.splitlines(), start=1):
            line = original.split("#", 1)[0].strip()
            if not line:
                continue
            prefix, separator, body = line.partition(":")
            if not separator:
                raise MapError(f"Line {number}: missing declaration colon")
            body = body.strip()
            if first_declaration and prefix != "nb_drones":
                raise MapError(
                    f"Line {number}: first declaration must be nb_drones")
            first_declaration = False
            if prefix == "nb_drones":
                if drone_count is not None:
                    raise MapError(f"Line {number}: duplicate nb_drones")
                drone_count = self._positive(body, number, "nb_drones")
            elif prefix in ("start_hub", "end_hub", "hub"):
                zone = self._zone(body, number, prefix != "hub")
                if zone.name in zones:
                    raise MapError(
                        f"Line {number}: duplicate zone '{zone.name}'")
                if prefix == "start_hub":
                    if start is not None:
                        raise MapError(f"Line {number}: duplicate start_hub")
                    start = zone.name
                elif prefix == "end_hub":
                    if end is not None:
                        raise MapError(f"Line {number}: duplicate end_hub")
                    end = zone.name
                zones[zone.name] = zone
            elif prefix == "connection":
                connection = self._connection(body, number, zones)
                key = frozenset((connection.first, connection.second))
                if key in seen_connections:
                    raise MapError(f"Line {number}: duplicate connection")
                seen_connections.add(key)
                connections.append(connection)
            else:
                raise MapError(f"Line {number}: unknown prefix '{prefix}'")
        final_line = max(1, len(source.splitlines()))
        if drone_count is None:
            raise MapError("Line 1: missing nb_drones")
        if start is None or end is None:
            raise MapError(
                f"Line {final_line}: map requires one start_hub "
                "and one end_hub")
        if zones[start].kind == "blocked" or zones[end].kind == "blocked":
            raise MapError(
                f"Line {final_line}: start and end must be traversable")
        return Network(drone_count, zones, connections, start, end)

    def _positive(self, value: str, line: int, field: str) -> int:
        """Parse a strictly positive decimal integer."""
        if not self._number.fullmatch(value):
            raise MapError(f"Line {line}: {field} must be a positive integer")
        try:
            result = int(value)
        except ValueError as error:
            raise MapError(
                f"Line {line}: {field} exceeds integer limits") from error
        if result < 1:
            raise MapError(f"Line {line}: {field} must be a positive integer")
        return result

    def _metadata(self, body: str, line: int,
                  allowed: set[str]) -> tuple[str, dict[str, str]]:
        """Split a declaration into content and validated optional metadata."""
        if "[" not in body and "]" not in body:
            return body, {}
        match = re.fullmatch(r"(.*?)\s*\[([^\[\]]+)\]\s*", body)
        if match is None:
            raise MapError(f"Line {line}: malformed metadata block")
        content = match.group(1).strip()
        values: dict[str, str] = {}
        for token in match.group(2).split():
            if token.count("=") != 1:
                raise MapError(f"Line {line}: malformed metadata '{token}'")
            key, value = token.split("=", 1)
            if key not in allowed or key in values or not value:
                raise MapError(f"Line {line}: invalid metadata '{token}'")
            values[key] = value
        return content, values

    def _zone(self, body: str, line: int, unbounded: bool) -> Zone:
        """Parse a zone definition and its optional properties."""
        content, values = self._metadata(
            body, line, {"zone", "color", "max_drones"})
        parts = content.split()
        if len(parts) != 3:
            raise MapError(f"Line {line}: expected zone name and coordinates")
        name, x_text, y_text = parts
        if "-" in name or not name:
            raise MapError(f"Line {line}: zone names cannot contain dashes")
        if (self._integer.fullmatch(x_text) is None or
                self._integer.fullmatch(y_text) is None):
            raise MapError(f"Line {line}: coordinates must be integers")
        try:
            x = int(x_text)
            y = int(y_text)
        except ValueError as error:
            raise MapError(
                f"Line {line}: coordinates exceed integer limits") from error
        kind = values.get("zone", "normal")
        if kind not in self._kinds:
            raise MapError(f"Line {line}: invalid zone type '{kind}'")
        capacity = 0 if unbounded else self._positive(
            values.get("max_drones", "1"), line, "max_drones")
        return Zone(name, x, y, kind,
                    values.get("color", "none"), capacity)

    def _connection(self, body: str, line: int,
                    zones: dict[str, Zone]) -> Connection:
        """Parse a connection between two previously declared zones."""
        content, values = self._metadata(
            body, line, {"max_link_capacity"})
        if content.count("-") != 1 or any(char.isspace() for char in content):
            raise MapError(f"Line {line}: invalid connection endpoints")
        first, second = content.split("-", 1)
        if not first or not second or first == second:
            raise MapError(f"Line {line}: connection needs distinct zones")
        if first not in zones or second not in zones:
            raise MapError(f"Line {line}: connection uses undefined zone")
        capacity = self._positive(values.get("max_link_capacity", "1"),
                                  line, "max_link_capacity")
        return Connection(first, second, capacity)
