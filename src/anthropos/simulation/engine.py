"""Discrete-tick simulation engine."""

from __future__ import annotations

from typing import Any

from anthropos.models.config import SimulationConfig, TerminationReason
from anthropos.simulation.agents import ActionType, Agent, DeathCause, Dispositions
from anthropos.simulation.behavior import BehaviorEngine
from anthropos.simulation.events import EventLog, EventType
from anthropos.simulation.interactions import InteractionEngine
from anthropos.simulation.metrics import MetricsCollector
from anthropos.simulation.rng import SimulationRNG
from anthropos.simulation.world import World


class Simulation:
    """
    Scheduling: each tick —
    1. Regenerate cell resources
    2. Apply pending births from prior tick
    3. Metabolism / exposure for all living agents
    4. Activate living agents in seeded random order (later agents observe earlier changes)
    5. Sample metrics and snapshots at interval boundaries
  """

    def __init__(self, config: SimulationConfig) -> None:
        self.config = config
        self.rng = SimulationRNG(config.run.seed)
        self.world = World(config.world, self.rng.world)
        self.agents: dict[int, Agent] = {}
        self.events = EventLog(config.run.event_retention)
        self.metrics = MetricsCollector(config.run.metrics_interval)
        self.behavior = BehaviorEngine(config, self.rng)
        self.interactions = InteractionEngine(
            config.agents, config.interactions, self.rng, self.events
        )
        self.tick = 0
        self.termination: TerminationReason | None = None
        self._snapshots: list[dict[str, Any]] = []
        self._pending_births: list[Agent] = []
        self._accounting = {
            "gathered_food": 0,
            "gathered_fuel": 0,
            "consumed_food": 0,
            "consumed_fuel": 0,
            "shared_food": 0,
            "regen_food": 0,
            "regen_fuel": 0,
        }
        self._init_population()

    def _init_population(self) -> None:
        cfg = self.config.agents
        w, h = self.world.width, self.world.height
        passable: list[tuple[int, int]] = []
        for y in range(h):
            for x in range(w):
                c = self.world.get_cell(x, y)
                if c and c.passable:
                    passable.append((x, y))
        if len(passable) < cfg.initial_population:
            msg = "Not enough passable cells for initial population"
            raise ValueError(msg)
        idx = self.rng.agents.choice(len(passable), size=cfg.initial_population, replace=False)
        idx = sorted(int(i) for i in idx)
        next_id = 1
        for i in idx:
            x, y = passable[i]
            coop = float(
                self.rng.agents.normal(cfg.initial_cooperation_mean, cfg.initial_cooperation_spread)
            )
            d = Dispositions(
                curiosity=float(self.rng.agents.uniform(0.2, 0.8)),
                cooperation=max(0.0, min(1.0, coop)),
                risk_tolerance=float(self.rng.agents.uniform(0.2, 0.8)),
                resource_conservation=float(self.rng.agents.uniform(0.2, 0.8)),
                sociability=float(self.rng.agents.uniform(0.2, 0.8)),
            )
            age_jitter = int(self.rng.agents.integers(0, max(cfg.age_max // 3, 1)))
            agent = Agent(
                id=next_id,
                parent_ids=(None, None),
                generation=0,
                x=x,
                y=y,
                birth_tick=-age_jitter,
                energy=cfg.max_energy,
                food=cfg.metabolism_food_per_tick * 10,
                fuel=max(8, cfg.metabolism_fuel_per_tick * 6),
                dispositions=d,
            )
            self.agents[next_id] = agent
            next_id += 1
        self.interactions.set_next_id(next_id)
        self._maybe_snapshot()

    def _living(self) -> list[Agent]:
        return [a for a in self.agents.values() if a.alive]

    def _occupied_positions(self) -> set[tuple[int, int]]:
        return {(a.x, a.y) for a in self._living()}

    def _needs_fuel(self) -> bool:
        exposure = self.config.world.environmental_exposure
        if exposure <= 0:
            return False
        # deterministic periodic exposure from seed and tick
        period = max(8, int(1.0 / max(exposure, 0.01)))
        return (self.tick % period) == 0

    def _kill(self, agent: Agent, cause: DeathCause) -> None:
        if not agent.alive:
            return
        agent.alive = False
        agent.death_tick = self.tick
        agent.death_cause = cause
        agent.current_action = ActionType.NONE
        self.events.emit(
            self.tick,
            EventType.DEATH,
            [agent.id],
            agent.x,
            agent.y,
            {"cause": cause.value},
        )

    def _metabolism_phase(self) -> None:
        cfg = self.config.agents
        needs_fuel = self._needs_fuel()
        for agent in sorted(self._living(), key=lambda a: a.id):
            if agent.food >= cfg.metabolism_food_per_tick:
                agent.food -= cfg.metabolism_food_per_tick
                self._accounting["consumed_food"] += cfg.metabolism_food_per_tick
                agent.energy = min(cfg.max_energy, agent.energy + 4)
            else:
                agent.food = 0
                agent.energy -= cfg.starvation_damage
            if needs_fuel:
                if agent.fuel >= max(cfg.metabolism_fuel_per_tick, 1):
                    agent.fuel -= max(cfg.metabolism_fuel_per_tick, 1)
                    self._accounting["consumed_fuel"] += max(cfg.metabolism_fuel_per_tick, 1)
                else:
                    agent.energy -= cfg.cold_damage
            agent.energy = max(0, min(cfg.max_energy, agent.energy))
            if self.tick - agent.birth_tick >= cfg.age_max:
                self._kill(agent, DeathCause.AGING)
            elif agent.energy <= 0:
                self._kill(agent, DeathCause.STARVATION)

    def _regen_accounting(self) -> None:
        before_food = self.world.total_food_available()
        before_fuel = self.world.total_fuel_available()
        self.world.regenerate_resources()
        self._accounting["regen_food"] += self.world.total_food_available() - before_food
        self._accounting["regen_fuel"] += self.world.total_fuel_available() - before_fuel

    def _apply_action(self, agent: Agent, choice, interactions_used: int) -> int:
        cfg = self.config.agents
        outcome: dict[str, Any] = {"ok": False}
        agent.current_action = choice.action
        agent.recent_actions.append(choice.action.value)
        agent.recent_actions = agent.recent_actions[-8:]

        if choice.action == ActionType.REST:
            agent.energy = min(cfg.max_energy, agent.energy + cfg.rest_recovery)
            outcome = {"ok": True, "energy": agent.energy}

        elif choice.action == ActionType.MOVE and isinstance(choice.target, tuple):
            tx, ty = choice.target
            if (tx, ty) not in self.world.passable_neighbors(agent.x, agent.y):
                outcome = {"ok": False, "reason": "invalid_move"}
            elif (tx, ty) in self._occupied_positions() and (tx, ty) != (agent.x, agent.y):
                outcome = {"ok": False, "reason": "occupied"}
            else:
                cell = self.world.get_cell(tx, ty)
                if cell and cell.passable:
                    cost = cell.movement_cost + cfg.movement_energy_cost
                    if agent.energy > cost:
                        agent.energy -= cost
                        agent.x, agent.y = tx, ty
                        outcome = {"ok": True, "x": tx, "y": ty}
                        self.events.emit(
                            self.tick,
                            EventType.MOVE,
                            [agent.id],
                            tx,
                            ty,
                            {},
                        )

        elif choice.action == ActionType.GATHER_FOOD:
            cell = self.world.get_cell(agent.x, agent.y)
            if cell and cell.food > 0:
                amt = min(cfg.gather_amount, cell.food, cfg.max_inventory - agent.food)
                if amt > 0:
                    cell.food -= amt
                    agent.food += amt
                    self._accounting["gathered_food"] += amt
                    outcome = {"ok": True, "amount": amt}
                    self.events.emit(
                        self.tick,
                        EventType.GATHER,
                        [agent.id],
                        agent.x,
                        agent.y,
                        {"resource": "food", "amount": amt},
                    )

        elif choice.action == ActionType.GATHER_FUEL:
            cell = self.world.get_cell(agent.x, agent.y)
            if cell and cell.fuel > 0:
                amt = min(cfg.gather_amount, cell.fuel, cfg.max_inventory - agent.fuel)
                if amt > 0:
                    cell.fuel -= amt
                    agent.fuel += amt
                    self._accounting["gathered_fuel"] += amt
                    outcome = {"ok": True, "amount": amt}
                    self.events.emit(
                        self.tick,
                        EventType.GATHER,
                        [agent.id],
                        agent.x,
                        agent.y,
                        {"resource": "fuel", "amount": amt},
                    )

        elif (
            choice.action == ActionType.SHARE
            and interactions_used < cfg.interactions_per_tick
            and isinstance(choice.target, int)
        ):
            meta = choice.meta or {}
            amt = int(meta.get("food", 1))
            if self.interactions.apply_share(self.tick, agent, choice.target, self.agents, amt):
                self._accounting["shared_food"] += amt
                interactions_used += 1
                outcome = {"ok": True, "to": choice.target}

        elif (
            choice.action == ActionType.EXCHANGE
            and interactions_used < cfg.interactions_per_tick
            and isinstance(choice.target, int)
        ):
            meta = choice.meta or {}

            def partner_accept(partner, proposer, food_amt, fuel_amt) -> bool:
                need_fuel = partner.fuel < 6
                surplus_food = partner.food > food_amt + 4
                util = (
                    partner.dispositions.cooperation * 0.3
                    + partner.reciprocity_with(
                        proposer.id, self.config.interactions.reciprocity_initial
                    )
                    * 0.4
                    + (0.4 if need_fuel else 0.0)
                    + (0.3 if surplus_food else -0.2)
                )
                return util > 0.35

            if self.interactions.try_exchange(
                self.tick,
                agent,
                choice.target,
                self.agents,
                int(meta.get("offer_food", self.config.interactions.default_exchange_food)),
                int(meta.get("want_fuel", self.config.interactions.default_exchange_fuel)),
                partner_accept,
            ):
                interactions_used += 1
                outcome = {"ok": True, "with": choice.target}

        elif (
            choice.action == ActionType.REPRODUCE
            and interactions_used < cfg.interactions_per_tick
            and isinstance(choice.target, int)
        ):
            child = self.interactions.try_reproduce(
                self.tick,
                agent,
                choice.target,
                self.agents,
                self._occupied_positions(),
                len(self._living()),
            )
            if child:
                self._pending_births.append(child)
                interactions_used += 1
                outcome = {"ok": True, "child_id": child.id}

        agent.remember(
            self.tick,
            "action",
            {"action": choice.action.value, "outcome": outcome},
            cfg.memory_capacity,
        )
        agent.decay_memory(self.tick, cfg.memory_decay_ticks, cfg.memory_capacity)
        self.behavior.record_outcome(agent.id, self.tick, outcome)
        return interactions_used

    def _activate_agents(self) -> None:
        cfg = self.config.agents
        needs_fuel = self._needs_fuel()
        living_ids = sorted(a.id for a in self._living())
        order = self.rng.shuffle_agent_ids(living_ids)
        for agent_id in order:
            agent = self.agents.get(agent_id)
            if agent is None or not agent.alive:
                continue
            interactions_used = 0
            for _ in range(cfg.actions_per_tick):
                nearby = self.interactions.nearby(
                    self.agents,
                    agent,
                    max(
                        self.config.interactions.share_radius,
                        self.config.interactions.exchange_radius,
                    ),
                )
                can_interact = interactions_used < cfg.interactions_per_tick
                choice, _obs = self.behavior.evaluate(
                    agent, self.world, self.tick, nearby, needs_fuel, can_interact
                )
                interactions_used = self._apply_action(agent, choice, interactions_used)
                if not agent.alive:
                    break

    def _apply_births(self) -> None:
        for child in self._pending_births:
            if len(self._living()) >= self.config.agents.max_population:
                self.events.emit(
                    self.tick,
                    EventType.POPULATION_CAP,
                    [child.id],
                    child.x,
                    child.y,
                    {"reason": "birth_blocked"},
                )
                continue
            self.agents[child.id] = child
        self._pending_births.clear()

    def _maybe_snapshot(self) -> None:
        if self.tick % self.config.run.snapshot_interval == 0:
            self._snapshots.append(self.snapshot())

    def step(self) -> None:
        if self.termination is not None:
            return
        self._regen_accounting()
        self._apply_births()
        self._metabolism_phase()
        if self.config.run.stop_on_extinction and not self._living():
            self.metrics.note_events(self.events.all())
            self.termination = TerminationReason.EXTINCTION
            self.metrics.sample(self.tick, self.world, self.agents)
            self._maybe_snapshot()
            self.tick += 1
            return
        self._activate_agents()
        self.metrics.note_events(self.events.all())
        self.metrics.sample(self.tick, self.world, self.agents)
        self._maybe_snapshot()
        self.tick += 1
        if self.tick >= self.config.run.ticks:
            self.termination = TerminationReason.TICK_LIMIT

    def run(self, ticks: int | None = None) -> None:
        target = ticks if ticks is not None else self.config.run.ticks
        while self.tick < target and self.termination is None:
            self.step()
        if self.termination is None:
            self.termination = TerminationReason.TICK_LIMIT

    def snapshot(self) -> dict[str, Any]:
        return {
            "tick": self.tick,
            "agents": [
                a.snapshot_dict(self.tick) for a in sorted(self.agents.values(), key=lambda x: x.id)
            ],
            "terrain": self.world.terrain_array(),
            "food": self.world.food_array(),
            "fuel": self.world.fuel_array(),
            "world_food": self.world.total_food_available(),
            "world_fuel": self.world.total_fuel_available(),
        }

    def metrics(self) -> dict[str, Any]:
        return self.metrics_collector_summary()

    def metrics_collector_summary(self) -> dict[str, Any]:
        return {
            **self.metrics.summary(),
            "accounting": dict(self._accounting),
            "termination": self.termination.value if self.termination else None,
            "tick": self.tick,
        }

    @property
    def snapshots(self) -> list[dict[str, Any]]:
        return self._snapshots