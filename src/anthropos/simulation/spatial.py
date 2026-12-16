"""Deterministic spatial occupancy and neighborhood queries."""

from __future__ import annotations

from anthropos.simulation.agents import Agent
from anthropos.simulation.world import World

_MANHATTAN_OFFSETS: dict[int, tuple[tuple[int, int], ...]] = {}


def manhattan_offsets(radius: int) -> tuple[tuple[int, int], ...]:
    """Relative (dx, dy) pairs with |dx|+|dy| <= radius, deterministic order."""
    if radius in _MANHATTAN_OFFSETS:
        return _MANHATTAN_OFFSETS[radius]
    pairs: list[tuple[int, int]] = []
    for dy in range(-radius, radius + 1):
        dx_max = radius - abs(dy)
        for dx in range(-dx_max, dx_max + 1):
            pairs.append((dx, dy))
    tup = tuple(pairs)
    _MANHATTAN_OFFSETS[radius] = tup
    return tup


class OccupancyGrid:
    """Exclusive living-agent occupancy: at most one agent per cell."""

    def __init__(self, world: World) -> None:
        self.world = world
        self.width = world.width
        self.height = world.height
        self._occupant: dict[tuple[int, int], int] = {}
        self._agent_pos: dict[int, tuple[int, int]] = {}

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
        self._agent_pos[agent_id] = (x, y)

    def remove(self, x: int, y: int, agent_id: int | None = None) -> None:
        cur = self._occupant.get((x, y))
        if cur is None:
            return
        if agent_id is not None and cur != agent_id:
            return
        del self._occupant[(x, y)]
        if agent_id is not None:
            self._agent_pos.pop(agent_id, None)
        elif cur is not None:
            self._agent_pos.pop(cur, None)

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
        self._agent_pos[agent_id] = (tx, ty)
        return True

    def agent_position(self, agent_id: int) -> tuple[int, int] | None:
        return self._agent_pos.get(agent_id)

    def living_ids_in_manhattan_radius(self, x: int, y: int, radius: int) -> list[int]:
        """Living occupant IDs within Manhattan distance (sorted ascending)."""
        found: set[int] = set()
        for dx, dy in manhattan_offsets(radius):
            aid = self._occupant.get((x + dx, y + dy))
            if aid is not None:
                found.add(aid)
        return sorted(found)

    def empty_passable_neighbors(self, x: int, y: int) -> list[tuple[int, int]]:
        out: list[tuple[int, int]] = []
        for nx, ny in self.world.passable_neighbors(x, y):
            if not self.is_occupied(nx, ny):
                out.append((nx, ny))
        out.sort(key=lambda p: (abs(p[0] - x) + abs(p[1] - y), p[1], p[0]))
        return out

    def birth_sites_near(self, x: int, y: int, radius: int = 2) -> list[tuple[int, int]]:
        sites: list[tuple[int, int, int]] = []
        for dy in range(-radius, radius + 1):
            for dx in range(-radius, radius + 1):
                nx, ny = x + dx, y + dy
                cell = self.world.get_cell(nx, ny)
                if cell is None or not cell.passable:
                    continue
                if not self.is_occupied(nx, ny):
                    dist = abs(dx) + abs(dy)
                    sites.append((dist, ny, nx))
        sites.sort(key=lambda t: (t[0], t[1], t[2]))
        return [(s[2], s[1]) for s in sites]

    def living_in_radius(
        self, x: int, y: int, radius: int, positions: dict[int, tuple[int, int]]
    ) -> list[int]:
        found: list[int] = []
        for aid, (ax, ay) in positions.items():
            if abs(ax - x) + abs(ay - y) <= radius:
                found.append(aid)
        return sorted(found)


def nearby_agents_reference(
    agents: dict[int, Agent], agent: Agent, radius: int
) -> list[Agent]:
    """Original O(population) neighborhood scan (correctness reference)."""
    out: list[Agent] = []
    ax, ay = agent.x, agent.y
    for other in agents.values():
        if not other.alive:
            continue
        if abs(other.x - ax) + abs(other.y - ay) <= radius:
            out.append(other)
    return sorted(out, key=lambda a: a.id)


def nearby_agents_indexed(
    agents: dict[int, Agent],
    agent: Agent,
    radius: int,
    occupancy: OccupancyGrid,
) -> list[Agent]:
    ids = occupancy.living_ids_in_manhattan_radius(agent.x, agent.y, radius)
    return [agents[i] for i in ids if agents[i].alive]