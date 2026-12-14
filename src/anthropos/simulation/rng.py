"""Seeded pseudorandom generation for deterministic simulation."""

from __future__ import annotations

import numpy as np
from numpy.random import Generator, SeedSequence


class SimulationRNG:
    """Isolated RNG streams derived from a single experiment seed."""

    def __init__(self, seed: int) -> None:
        self._seed = seed
        self._root = SeedSequence(seed)
        streams = self._root.spawn(8)
        self.world: Generator = np.random.default_rng(streams[0])
        self.agents: Generator = np.random.default_rng(streams[1])
        self.behavior: Generator = np.random.default_rng(streams[2])
        self.interactions: Generator = np.random.default_rng(streams[3])
        self.reproduction: Generator = np.random.default_rng(streams[4])
        self.scheduling: Generator = np.random.default_rng(streams[5])
        self.mutation: Generator = np.random.default_rng(streams[6])
        self.misc: Generator = np.random.default_rng(streams[7])

    @property
    def seed(self) -> int:
        return self._seed

    def shuffle_agent_ids(self, agent_ids: list[int]) -> list[int]:
        order = np.array(agent_ids, dtype=np.int64)
        self.scheduling.shuffle(order)
        return [int(x) for x in order.tolist()]