"""Discrete-tick simulation engine."""

from __future__ import annotations

import bisect
from typing import Any

from anthropos.models.config import SimulationConfig, TerminationReason
from anthropos.models.societas import ExportDetailLevel
from anthropos.models.vita import DemographyPreset, MortalityModel
from anthropos.simulation.agents import ActionType, Agent, DeathCause, Dispositions
from anthropos.simulation.behavior import BehaviorEngine, CandidateAction
from anthropos.simulation.communities import CommunityAnalyzer
from anthropos.simulation.cooperation import CooperationEngine
from anthropos.simulation.demographics import ExtendedDemographics
from anthropos.simulation.events import EventLog, EventType
from anthropos.simulation.intentions import IntentionKind
from anthropos.simulation.interactions import InteractionEngine
from anthropos.simulation.knowledge import KnowledgeStore
from anthropos.simulation.learning import LearningSystem
from anthropos.simulation.metrics import MetricsCollector
from anthropos.simulation.reproduction_helpers import partner_eligible
from anthropos.simulation.reproduction_pipeline import ReproductionPipelineDiagnostics
from anthropos.simulation.rng import SimulationRNG
from anthropos.simulation.social import SocialGraph
from anthropos.simulation.spatial import OccupancyGrid
from anthropos.simulation.vita_demography import (
    apply_post_reproduction_drive,
    developmental_stage,
    seeded_age_mortality,
    update_reproductive_drive,
)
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
        self.metrics_collector = MetricsCollector(config.run.metrics_interval)
        self.behavior = BehaviorEngine(config, self.rng)
        self.interactions = InteractionEngine(
            config.agents, config.interactions, self.rng, self.events
        )
        self.occupancy = OccupancyGrid(self.world)
        self.demographics = ExtendedDemographics()
        self.reproduction_pipeline = ReproductionPipelineDiagnostics()
        if config.demography.pipeline_diagnostics:
            self.behavior.pipeline = self.reproduction_pipeline
        self.social = SocialGraph(config.social)
        self.learning = LearningSystem(config.learning)
        self.knowledge = KnowledgeStore(config.knowledge)
        self.cooperation = CooperationEngine(config.cooperation, config.agents, self.events)
        self.communities = CommunityAnalyzer(
            edge_threshold=config.communities.edge_threshold,
            lookback_ticks=config.communities.lookback_ticks,
        )
        self.mechanisms = config.mechanisms
        self.tick = 0
        self.termination: TerminationReason | None = None
        self._snapshots: list[dict[str, Any]] = []
        self._pending_births: list[Agent] = []
        self._living_ids: list[int] = []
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
        spawn_cells = passable
        if self.config.demography.preset == DemographyPreset.MULTIGENERATIONAL_REFERENCE:
            anchor_i = int(self.rng.agents.integers(0, len(passable)))
            ax, ay = passable[anchor_i]
            clustered = [
                p for p in passable if abs(p[0] - ax) + abs(p[1] - ay) <= 6
            ]
            if len(clustered) >= cfg.initial_population:
                spawn_cells = clustered
        chosen = self.rng.agents.choice(
            len(spawn_cells), size=cfg.initial_population, replace=False
        )
        idx = sorted(int(i) for i in chosen.tolist())
        next_id = 1
        for i in idx:
            x, y = spawn_cells[i]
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
                is_founder=True,
            )
            self.occupancy.place(next_id, x, y)
            self.agents[next_id] = agent
            next_id += 1
        self.interactions.set_next_id(next_id)
        self._living_ids = sorted(self.agents.keys())
        self._maybe_snapshot()

    def _living(self) -> list[Agent]:
        return [self.agents[i] for i in self._living_ids]

    def _register_living(self, agent_id: int) -> None:
        bisect.insort(self._living_ids, agent_id)

    def _unregister_living(self, agent_id: int) -> None:
        idx = bisect.bisect_left(self._living_ids, agent_id)
        if idx < len(self._living_ids) and self._living_ids[idx] == agent_id:
            del self._living_ids[idx]

    def _living_positions(self) -> dict[int, tuple[int, int]]:
        return {a.id: (a.x, a.y) for a in self._living()}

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
        self.occupancy.remove(agent.x, agent.y, agent.id)
        self._unregister_living(agent.id)
        self.demographics.note_death(agent, self.tick, self.config.demography)
        self.reproduction_pipeline.inc_generation(agent.generation, "deaths")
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
            food_tick_cost = cfg.metabolism_food_per_tick
            stage = developmental_stage(agent, self.tick, self.config.demography)
            if stage.value == "juvenile":
                disc = self.config.demography.parental_investment.juvenile_metabolism_discount
                food_tick_cost = max(0, int(food_tick_cost * (1.0 - disc)))
            if food_tick_cost > 0 and agent.food >= food_tick_cost:
                agent.food -= food_tick_cost
                self._accounting["consumed_food"] += food_tick_cost
                self.demographics.consumed_food_total += food_tick_cost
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
            self.demographics.note_physiology(
                agent, cfg.max_energy // 4, cfg.metabolism_food_per_tick * 3
            )
            if self.mechanisms.individual_learning:
                self.learning.decay(agent.skills)
            if self.mechanisms.knowledge_sharing:
                self.knowledge.decay(agent.knowledge, self.tick)
            update_reproductive_drive(agent, self.tick, cfg, self.config.demography)
            if self.config.demography.mortality_model == MortalityModel.FIXED_MAX_AGE:
                if self.tick - agent.birth_tick >= cfg.age_max:
                    self._kill(agent, DeathCause.AGING)
            elif seeded_age_mortality(
                agent, self.tick, cfg, self.config.demography, self.rng
            ):
                self._kill(agent, DeathCause.AGING)
            elif agent.energy <= 0:
                self._kill(agent, DeathCause.STARVATION)

    def _regen_accounting(self) -> None:
        before_food = self.world.total_food_available()
        before_fuel = self.world.total_fuel_available()
        self.world.regenerate_resources()
        self._accounting["regen_food"] += self.world.total_food_available() - before_food
        self._accounting["regen_fuel"] += self.world.total_fuel_available() - before_fuel

    def _apply_action(self, agent: Agent, choice: CandidateAction, interactions_used: int) -> int:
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
            elif self.occupancy.is_occupied(tx, ty):
                outcome = {"ok": False, "reason": "occupied"}
            else:
                cell = self.world.get_cell(tx, ty)
                if cell and cell.passable:
                    move_mod = (
                        self.learning.move_cost_modifier(agent.skills)
                        if self.mechanisms.individual_learning
                        else 1.0
                    )
                    cost = int((cell.movement_cost + cfg.movement_energy_cost) * move_mod)
                    if agent.energy > cost:
                        if self.occupancy.move(agent.id, agent.x, agent.y, tx, ty):
                            agent.energy -= cost
                            agent.x, agent.y = tx, ty
                            if self.mechanisms.individual_learning:
                                self.learning.learn_navigation(agent.skills)
                            agent.note_activity(ActionType.MOVE.value)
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
                mult = (
                    self.learning.gather_multiplier(agent.skills, "food")
                    if self.mechanisms.individual_learning
                    else 1.0
                )
                amt = min(int(cfg.gather_amount * mult), cell.food, cfg.max_inventory - agent.food)
                if amt > 0:
                    cell.food -= amt
                    agent.food += amt
                    self._accounting["gathered_food"] += amt
                    self.demographics.gathered_food_total += amt
                    if self.mechanisms.individual_learning:
                        self.learning.learn_food(agent.skills)
                    if self.mechanisms.knowledge_sharing:
                        self.knowledge.observe(
                            agent.knowledge, "food", agent.x, agent.y, cell.food, self.tick
                        )
                    agent.note_activity(ActionType.GATHER_FOOD.value)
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
                mult = (
                    self.learning.gather_multiplier(agent.skills, "fuel")
                    if self.mechanisms.individual_learning
                    else 1.0
                )
                amt = min(int(cfg.gather_amount * mult), cell.fuel, cfg.max_inventory - agent.fuel)
                if amt > 0:
                    cell.fuel -= amt
                    agent.fuel += amt
                    self._accounting["gathered_fuel"] += amt
                    if self.mechanisms.individual_learning:
                        self.learning.learn_fuel(agent.skills)
                    if self.mechanisms.knowledge_sharing:
                        self.knowledge.observe(
                            agent.knowledge, "fuel", agent.x, agent.y, cell.fuel, self.tick
                        )
                    agent.note_activity(ActionType.GATHER_FUEL.value)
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
                if self.mechanisms.social_memory:
                    self.social.record_giving(agent.relationships, choice.target, self.tick, amt)
                    recip = self.agents[choice.target]
                    self.social.record_success(recip.relationships, agent.id, self.tick, amt)
                interactions_used += 1
                outcome = {"ok": True, "to": choice.target}

        elif (
            choice.action == ActionType.EXCHANGE
            and interactions_used < cfg.interactions_per_tick
            and isinstance(choice.target, int)
        ):
            meta = choice.meta or {}

            def partner_accept(
                partner: Agent, proposer: Agent, food_amt: int, fuel_amt: int
            ) -> bool:
                need_fuel = partner.fuel < 6
                surplus_food = partner.food > food_amt + 4
                util = (
                    partner.dispositions.cooperation * 0.3
                    +                     partner.reciprocity_with(
                        proposer.id,
                        self.config.interactions.reciprocity_initial,
                        self.mechanisms.social_memory,
                    )
                    * 0.4
                    + (0.4 if need_fuel else 0.0)
                    + (0.3 if surplus_food else -0.2)
                )
                return util > 0.35

            ok = self.interactions.try_exchange(
                self.tick,
                agent,
                choice.target,
                self.agents,
                int(meta.get("offer_food", self.config.interactions.default_exchange_food)),
                int(meta.get("want_fuel", self.config.interactions.default_exchange_fuel)),
                partner_accept,
            )
            if ok:
                if self.mechanisms.social_memory and isinstance(choice.target, int):
                    partner = self.agents[choice.target]
                    self.social.record_success(agent.relationships, partner.id, self.tick)
                    self.social.record_success(partner.relationships, agent.id, self.tick)
                interactions_used += 1
                outcome = {"ok": True, "with": choice.target}

        elif (
            choice.action == ActionType.COOP_GATHER
            and self.mechanisms.cooperative_gathering
            and interactions_used < cfg.interactions_per_tick
            and isinstance(choice.target, int)
        ):

            def accept_partner(p: Agent, initiator: Agent) -> bool:
                util = p.dispositions.cooperation * 0.4 + p.dispositions.sociability * 0.2
                if self.mechanisms.social_memory:
                    recip_init = self.config.interactions.reciprocity_initial
                    util += self.social.trust_with(
                        p.relationships, initiator.id, self.tick, recip_init
                    ) * 0.3
                return util > 0.35

            bonus = (
                self.config.cooperation.base_yield_bonus if self.config.cooperation.enabled else 0.0
            )
            partners = [choice.target]
            if self.cooperation.try_coop_gather_food(
                self.tick, agent, partners, self.agents, self.world, bonus, accept_partner
            ):
                interactions_used += 1
                outcome = {"ok": True, "partners": partners}

        elif (
            choice.action == ActionType.TRANSMIT_KNOWLEDGE
            and self.mechanisms.knowledge_sharing
            and interactions_used < cfg.interactions_per_tick
            and isinstance(choice.target, int)
        ):
            target = self.agents.get(choice.target)
            if target and target.alive and agent.knowledge:
                if agent.energy >= self.config.knowledge.transmission_energy_cost:
                    entry = agent.knowledge[-1]
                    received = self.knowledge.receive(
                        target.knowledge,
                        entry.resource_type,
                        entry.x,
                        entry.y,
                        entry.abundance_est,
                        self.tick,
                        agent.id,
                        entry.confidence,
                    )
                    if received:
                        agent.energy -= self.config.knowledge.transmission_energy_cost
                        self.events.emit(
                            self.tick,
                            EventType.KNOWLEDGE_TRANSMITTED,
                            [agent.id, target.id],
                            agent.x,
                            agent.y,
                            {"resource": entry.resource_type, "x": entry.x, "y": entry.y},
                        )
                        self.events.emit(
                            self.tick,
                            EventType.KNOWLEDGE_RECEIVED,
                            [target.id, agent.id],
                            target.x,
                            target.y,
                            {"resource": entry.resource_type},
                        )
                        if self.mechanisms.social_memory:
                            self.social.encounter(agent.relationships, target.id, self.tick, True)
                            self.social.encounter(target.relationships, agent.id, self.tick, True)
                        interactions_used += 1
                        outcome = {"ok": True, "to": target.id}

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
                self.occupancy,
                len(self._living()),
                self.demographics,
                self.mechanisms.genetic_disposition_inheritance,
                min_food_margin=self.config.demography.min_food_margin,
                partner_accepts=(
                    self.behavior._partner_accept_reproduce
                    if self.config.demography.independent_partner_acceptance
                    else None
                ),
            )
            if child:
                apply_post_reproduction_drive(agent, self.config.demography)
                if isinstance(choice.target, int):
                    partner_agent = self.agents.get(choice.target)
                    if partner_agent is not None:
                        apply_post_reproduction_drive(partner_agent, self.config.demography)
                self.reproduction_pipeline.partner_accepted += 1
                self.reproduction_pipeline.birth_site_ok += 1
                self.reproduction_pipeline.succeeded += 1
                self.reproduction_pipeline.inc_generation(child.generation, "births")
                self.reproduction_pipeline.inc_generation(
                    max(agent.generation, self.agents[choice.target].generation)
                    if isinstance(choice.target, int)
                    and self.agents.get(choice.target)
                    else agent.generation,
                    "succeeded",
                )
                self._pending_births.append(child)
                interactions_used += 1
                outcome = {"ok": True, "child_id": child.id}
            elif choice.action == ActionType.REPRODUCE:
                self.reproduction_pipeline.partner_accepted += (
                    1 if self.config.demography.independent_partner_acceptance else 0
                )

        agent.remember(
            self.tick,
            "action",
            {"action": choice.action.value, "outcome": outcome},
            cfg.memory_capacity,
        )
        agent.decay_memory(self.tick, cfg.memory_decay_ticks, cfg.memory_capacity)
        self.behavior.record_outcome(agent.id, self.tick, outcome)
        return interactions_used

    def _update_partner_intention(self, agent: Agent) -> None:
        dem = self.config.demography
        if not dem.partner_seeking.enabled:
            return
        seek_cfg = dem.partner_seeking
        agent_cfg = self.config.agents
        if (
            agent.energy < agent_cfg.max_energy * seek_cfg.cancel_energy_fraction
            or agent.food <= seek_cfg.cancel_food_ticks
        ):
            agent.intention.clear()
            return
        seeking = (
            agent.intention.is_active(self.tick)
            and agent.intention.kind == IntentionKind.SEEK_PARTNER
        )
        if seeking:
            target = self.agents.get(agent.intention.target_agent_id or -1)
            if target is None or not target.alive:
                agent.intention.clear()
                return
            repro_r = seek_cfg.repro_radius
            if partner_eligible(agent, target, self.tick, agent_cfg, dem, repro_r):
                agent.intention.target_xy = (target.x, target.y)
                return
            agent.intention.clear()

        nearby = self.interactions.nearby(
            self.agents, agent, seek_cfg.perception_radius, self.occupancy
        )
        mutual = [
            o
            for o in nearby
            if o.id != agent.id
            and partner_eligible(agent, o, self.tick, agent_cfg, dem, seek_cfg.repro_radius)
            and partner_eligible(o, agent, self.tick, agent_cfg, dem, seek_cfg.repro_radius)
        ]
        if not mutual:
            return
        target = mutual[0]
        agent.intention.kind = IntentionKind.SEEK_PARTNER
        agent.intention.target_agent_id = target.id
        agent.intention.target_xy = (target.x, target.y)
        agent.intention.started_tick = self.tick
        agent.intention.expires_tick = self.tick + seek_cfg.max_pursuit_ticks

    def _activate_agents(self) -> None:
        cfg = self.config.agents
        needs_fuel = self._needs_fuel()
        living = self._living()
        if self.config.demography.pipeline_diagnostics:
            self.reproduction_pipeline.note_tick_sample(len(living))
            self.reproduction_pipeline.alive += len(living)
        living_ids = sorted(a.id for a in living)
        order = self.rng.shuffle_agent_ids(living_ids)
        for agent_id in order:
            agent = self.agents.get(agent_id)
            if agent is None or not agent.alive:
                continue
            self._update_partner_intention(agent)
            interactions_used = 0
            for _ in range(cfg.actions_per_tick):
                nearby = self.interactions.nearby(
                    self.agents,
                    agent,
                    max(
                        self.config.interactions.share_radius,
                        self.config.interactions.exchange_radius,
                        self.config.demography.partner_seeking.perception_radius
                        if self.config.demography.partner_seeking.enabled
                        else 0,
                    ),
                    self.occupancy,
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
            if self.occupancy.is_occupied(child.x, child.y):
                sites = self.occupancy.birth_sites_near(child.x, child.y, radius=2)
                if not sites:
                    self.demographics.note_birth_placement_failure()
                    continue
                child.x, child.y = sites[0]
            try:
                self.occupancy.place(child.id, child.x, child.y)
            except ValueError:
                self.demographics.note_birth_placement_failure()
                continue
            self._apply_parental_investment(child)
            self._apply_parental_instruction(child)
            self.agents[child.id] = child
            self._register_living(child.id)
        self._pending_births.clear()

    def _apply_parental_investment(self, child: Agent) -> None:
        inv = self.config.demography.parental_investment
        if not inv.enabled:
            return
        p1, p2 = child.parent_ids
        parents: list[Agent] = []
        for pid in (p1, p2):
            if pid is None:
                continue
            p = self.agents.get(pid)
            if p is not None and p.alive:
                parents.append(p)
        if not parents:
            return
        per_parent = max(1, len(parents))
        for parent in parents:
            food_t = min(inv.birth_food_transfer // per_parent, parent.food)
            fuel_t = min(inv.birth_fuel_transfer // per_parent, parent.fuel)
            energy_t = min(inv.birth_energy_transfer // per_parent, parent.energy)
            parent.food -= food_t
            parent.fuel -= fuel_t
            parent.energy -= energy_t
            child.food = min(self.config.agents.max_inventory, child.food + food_t)
            child.fuel = min(self.config.agents.max_inventory, child.fuel + fuel_t)
            child.energy = min(self.config.agents.max_inventory, child.energy + energy_t)
            self.demographics.note_provisioning(food_t, fuel_t)

    def _apply_parental_instruction(self, child: Agent) -> None:
        if not self.mechanisms.parental_instruction:
            return
        p1, p2 = child.parent_ids
        parents_instr: list[Agent] = []
        for pid in (p1, p2):
            if pid is None:
                continue
            p = self.agents.get(pid)
            if p is not None:
                parents_instr.append(p)
        if not parents_instr:
            return
        cap_k = self.config.knowledge.parental_transmit_cap
        for parent in parents_instr:
            for entry in sorted(parent.knowledge, key=lambda e: -e.confidence)[:cap_k]:
                self.knowledge.receive(
                    child.knowledge,
                    entry.resource_type,
                    entry.x,
                    entry.y,
                    entry.abundance_est,
                    self.tick,
                    parent.id,
                    entry.confidence * self.config.knowledge.transmission_fidelity,
                )
            if self.mechanisms.social_memory:
                cap_f = self.config.knowledge.parental_familiarity_cap
                for oid, rel in sorted(
                    parent.relationships.items(), key=lambda x: -x[1].familiarity
                )[:cap_f]:
                    r = self.social.encounter(child.relationships, oid, self.tick)
                    r.familiarity = min(1.0, rel.familiarity * 0.5)
                    r.trust = min(1.0, rel.trust * 0.7 + 0.15)
            if self.mechanisms.individual_learning:
                frac = self.config.knowledge.parental_skill_fraction
                child.skills.food_gather += parent.skills.food_gather * frac
                child.skills.fuel_gather += parent.skills.fuel_gather * frac
                child.skills.navigation += parent.skills.navigation * frac
                child.skills.clamp(
                    self.config.learning.min_proficiency, self.config.learning.max_proficiency
                )
                child.learned_proficiency_fraction = frac

    def _maybe_snapshot(self) -> None:
        if self.config.run.export.detail_level == ExportDetailLevel.SUMMARY:
            return
        if self.tick % self.config.run.snapshot_interval != 0:
            return
        detailed = self.config.run.export.detail_level == ExportDetailLevel.FULL
        self._snapshots.append(self.snapshot(detailed_agents=detailed))

    def step(self) -> None:
        if self.termination is not None:
            return
        self._regen_accounting()
        self._apply_births()
        self._metabolism_phase()
        if self.config.run.stop_on_extinction and not self._living():
            self.metrics_collector.note_new_events(self.events)
            self.termination = TerminationReason.EXTINCTION
            self.demographics.record_agents(self.tick, self.agents, self.config.demography)
            self.metrics_collector.sample(self.tick, self.world, self.agents)
            self._maybe_snapshot()
            self.tick += 1
            return
        self._activate_agents()
        self.metrics_collector.note_new_events(self.events)
        self.demographics.record_agents(self.tick, self.agents, self.config.demography)
        self.metrics_collector.sample(self.tick, self.world, self.agents)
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

    def world_static(self) -> dict[str, Any]:
        caps_food: list[list[int]] = []
        caps_fuel: list[list[int]] = []
        for row in self.world.cells:
            caps_food.append([c.food_capacity for c in row])
            caps_fuel.append([c.fuel_capacity for c in row])
        return {
            "width": self.world.width,
            "height": self.world.height,
            "terrain": self.world.terrain_array(),
            "food_capacity": caps_food,
            "fuel_capacity": caps_fuel,
        }

    def snapshot(self, detailed_agents: bool = True) -> dict[str, Any]:
        return {
            "tick": self.tick,
            "agents": [
                a.snapshot_dict(
                    self.tick,
                    detailed=detailed_agents,
                    demography=self.config.demography,
                )
                for a in sorted(self.agents.values(), key=lambda x: x.id)
            ],
            "food": self.world.food_array(),
            "fuel": self.world.fuel_array(),
            "world_food": self.world.total_food_available(),
            "world_fuel": self.world.total_fuel_available(),
        }

    def metrics(self) -> dict[str, Any]:
        """Public metrics summary (alias for metrics_collector_summary)."""
        return self.metrics_collector_summary()

    def metrics_collector_summary(self) -> dict[str, Any]:
        living = self._living()
        holdings = {a.id: (a.food, a.fuel) for a in living}
        community = None
        if self.config.communities.enabled:
            snap = self.communities.detect(
                self.tick, {a.id for a in living}, self.events.all()
            )
            community = self.communities.metrics_from_snapshot(snap, holdings)
        return {
            **self.metrics_collector.summary(
                agents=self.agents,
                learning=self.learning,
                social_cfg=self.config.social,
                mechanisms=self.mechanisms,
            ),
            "demographics": self.demographics.summary(self.tick),
            "reproduction_pipeline": self.reproduction_pipeline.summary(),
            "communities": community,
            "community_observational_events": self.communities.observational_events[-20:],
            "accounting": dict(self._accounting),
            "model_ruleset": self.config.model_ruleset.value,
            "mechanisms": self.config.mechanisms.model_dump(),
            "termination": self.termination.value if self.termination else None,
            "tick": self.tick,
        }

    @property
    def snapshots(self) -> list[dict[str, Any]]:
        return self._snapshots