"""Two-dimensional grid world with terrain and cell resources."""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
from numpy.random import Generator

from anthropos.models.config import DEFAULT_TERRAIN, TerrainParams, TerrainType, WorldConfig


@dataclass
class Cell:
    x: int
    y: int
    terrain: TerrainType
    food: int
    food_capacity: int
    food_regen: int
    fuel: int
    fuel_capacity: int
    fuel_regen: int

    @property
    def passable(self) -> bool:
        return DEFAULT_TERRAIN[self.terrain].passable

    @property
    def movement_cost(self) -> int:
        return DEFAULT_TERRAIN[self.terrain].movement_cost


def _smooth_noise(rng: Generator, w: int, h: int, scale: float) -> np.ndarray:
    coarse_w = max(2, int(w / scale) + 1)
    coarse_h = max(2, int(h / scale) + 1)
    values = rng.random((coarse_h, coarse_w))
    grid = np.zeros((h, w), dtype=np.float64)
    for y in range(h):
        for x in range(w):
            fx = x / max(w - 1, 1) * (coarse_w - 1)
            fy = y / max(h - 1, 1) * (coarse_h - 1)
            x0, y0 = int(fx), int(fy)
            x1 = min(x0 + 1, coarse_w - 1)
            y1 = min(y0 + 1, coarse_h - 1)
            tx, ty = fx - x0, fy - y0
            v00, v10 = values[y0, x0], values[y0, x1]
            v01, v11 = values[y1, x0], values[y1, x1]
            grid[y, x] = (
                v00 * (1 - tx) * (1 - ty)
                + v10 * tx * (1 - ty)
                + v01 * (1 - tx) * ty
                + v11 * tx * ty
            )
    return grid


class World:
    """Bounded square grid; regeneration runs at tick boundary before agent activation."""

    def __init__(self, config: WorldConfig, rng: Generator) -> None:
        self.config = config
        self.width = config.width
        self.height = config.height
        self.cells: list[list[Cell]] = []
        self._terrain_grid: np.ndarray
        self._build(rng)

    def _terrain_params(self, terrain: TerrainType) -> TerrainParams:
        return DEFAULT_TERRAIN[terrain]

    def _build(self, rng: Generator) -> None:
        w, h = self.width, self.height
        moisture = _smooth_noise(rng, w, h, 8.0)
        elevation = _smooth_noise(rng, w, h, 6.0)
        water_bias = self.config.fragmentation * 0.35
        abundance = self.config.resource_abundance
        regen_mult = self.config.resource_regen_multiplier

        self._terrain_grid = np.empty((h, w), dtype=object)
        self.cells = [[None] * w for _ in range(h)]  # type: ignore[list-item]

        for y in range(h):
            for x in range(w):
                m, e = moisture[y, x], elevation[y, x]
                water_score = m * 0.55 + (1.0 - e) * 0.35 + water_bias
                if water_score > 0.62 + water_bias * 0.2:
                    terrain = TerrainType.WATER
                elif e > 0.68:
                    terrain = TerrainType.ROCKY
                elif m > 0.52:
                    terrain = TerrainType.FOREST
                else:
                    terrain = TerrainType.GRASSLAND

                params = self._terrain_params(terrain)
                cap_food = int(params.food_capacity * abundance)
                cap_fuel = int(params.fuel_capacity * abundance)
                regen_food = max(0, int(params.food_regen * regen_mult))
                regen_fuel = max(0, int(params.fuel_regen * regen_mult))
                if terrain != TerrainType.WATER:
                    food = int(cap_food * (0.6 + 0.4 * rng.random()))
                    fuel = int(cap_fuel * (0.5 + 0.5 * rng.random()))
                else:
                    food, fuel = 0, 0

                cell = Cell(
                    x=x,
                    y=y,
                    terrain=terrain,
                    food=min(food, cap_food),
                    food_capacity=cap_food,
                    food_regen=regen_food,
                    fuel=min(fuel, cap_fuel),
                    fuel_capacity=cap_fuel,
                    fuel_regen=regen_fuel,
                )
                self.cells[y][x] = cell
                self._terrain_grid[y, x] = terrain

    def in_bounds(self, x: int, y: int) -> bool:
        return 0 <= x < self.width and 0 <= y < self.height

    def get_cell(self, x: int, y: int) -> Cell | None:
        if not self.in_bounds(x, y):
            return None
        return self.cells[y][x]

    def neighbors(self, x: int, y: int, radius: int = 1) -> list[Cell]:
        out: list[Cell] = []
        for dy in range(-radius, radius + 1):
            for dx in range(-radius, radius + 1):
                if dx == 0 and dy == 0:
                    continue
                c = self.get_cell(x + dx, y + dy)
                if c is not None:
                    out.append(c)
        return out

    def passable_neighbors(self, x: int, y: int) -> list[tuple[int, int]]:
        coords: list[tuple[int, int]] = []
        for dy, dx in ((-1, 0), (1, 0), (0, -1), (0, 1)):
            nx, ny = x + dx, y + dy
            cell = self.get_cell(nx, ny)
            if cell is not None and cell.passable:
                coords.append((nx, ny))
        return coords

    def regenerate_resources(self) -> None:
        for row in self.cells:
            for cell in row:
                if cell.terrain == TerrainType.WATER:
                    continue
                cell.food = min(cell.food + cell.food_regen, cell.food_capacity)
                cell.fuel = min(cell.fuel + cell.fuel_regen, cell.fuel_capacity)

    def total_food_available(self) -> int:
        return sum(c.food for row in self.cells for c in row)

    def total_fuel_available(self) -> int:
        return sum(c.fuel for row in self.cells for c in row)

    def terrain_array(self) -> list[list[str]]:
        return [[c.terrain.value for c in row] for row in self.cells]

    def food_array(self) -> list[list[int]]:
        return [[c.food for c in row] for row in self.cells]

    def fuel_array(self) -> list[list[int]]:
        return [[c.fuel for c in row] for row in self.cells]