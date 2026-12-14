"""Deterministic spatial occupancy and neighborhood queries."""

from __future__ import annotations

from anthropos.simulation.world import World


class OccupancyGrid:
    """Exclusive living-agent occupancy: at most one agent per cell."""

    def __init__(self, world: World) -> None:
        self.world = world
        self.width = world.width
        self.height = world.height
        self._occupant: dict[tuple[int, int], int] = {}

    def occupant_at(self, x: int, y: int) -> int | None:
        return self._occupant.get((x, y))

    def is_occupied(self, x: int, y: int) -> bool:
        return (x, y) in self._occupant

    def place(self, agent_id: int, x: int, y: int) -> None:
        if self.is_occupied(x, y):
            msg = f"cell ({x},{y}) already occupied by {self._occupant[(x, y)]}"
            raise ValueError(msg)
        cell = self.world.get_cell(x, y)
        if cell is None or not cell.passable:
            msg = f"cell ({x},{y}) not passable"
            raise ValueError(msg)
        self._occupant[(x, y)] = agent_id

    def remove(self, x: int, y: int, agent_id: int | None = None) -> None:
        cur = self._occupant.get((x, y))
        if cur is None:
            return
        if agent_id is not None and cur != agent_id:
            return
        del self._occupant[(x, y)]

    def move(self, agent_id: int, fx: int, fy: int, tx: int, ty: int) -> bool:
        if self._occupant.get((fx, fy)) != agent_id:
            return False
        if self.is_occupied(tx, ty):
            return False
        cell = self.world.get_cell(tx, ty)
        if cell is None or not cell.passable:
            return False
        del self._occupant[(fx, fy)]
        self._occupant[(tx, ty)] = agent_id
        return True

    def agent_position(self, agent_id: int) -> tuple[int, int] | None:
        for pos, aid in self._occupant.items():
            if aid == agent_id:
                return pos
        return None

    def empty_passable_neighbors(self, x: int, y: int) -> list[tuple[int, int]]:
        out: list[tuple[int, int]] = []
        for nx, ny in self.world.passable_neighbors(x, y):
            if not self.is_occupied(nx, ny):
                out.append((nx, ny))
        out.sort(key=lambda p: (abs(p[0] - x) + abs(p[1] - y), p[1], p[0]))
        return out

    def birth_sites_near(self, x: int, y: int, radius: int = 2) -> list[tuple[int, int]]:
        sites: list[tuple[int, int]] = []
        for dy in range(-radius, radius + 1):
            for dx in range(-radius, radius + 1):
                nx, ny = x + dx, y + dy
                cell = self.world.get_cell(nx, ny)
                if cell is None or not cell.passable:
                    continue
                if not self.is_occupied(nx, ny):
                    dist = abs(dx) + abs(dy)
                    sites.append((dist, ny, nx, nx, ny))
        sites.sort(key=lambda t: (t[0], t[1], t[2]))
        return [(s[3], s[4]) for s in sites]

    def living_in_radius(
        self, x: int, y: int, radius: int, positions: dict[int, tuple[int, int]]
    ) -> list[int]:
        found: list[int] = []
        for aid, (ax, ay) in positions.items():
            if abs(ax - x) + abs(ay - y) <= radius:
                found.append(aid)
        return sorted(found)