"""Utility-based local decision making."""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING, Any

from anthropos.models.config import AgentConfig, InteractionConfig, SimulationConfig
from anthropos.models.decision import DecisionRuleset
from anthropos.simulation import utility_norm
from anthropos.simulation.agents import ActionType, Agent
from anthropos.simulation.interactions import manhattan
from anthropos.simulation.reproduction_helpers import (
    agent_reproduction_eligibility,
    partner_eligible,
    physiological_ok,
)
from anthropos.simulation.reproduction_pipeline import ReproductionPipelineDiagnostics
from anthropos.simulation.world import World

if TYPE_CHECKING:
    from anthropos.simulation.rng import SimulationRNG


@dataclass
class CandidateAction:
    action: ActionType
    utility: float
    target: tuple[int, int] | int | None = None
    meta: dict[str, Any] | None = None


@dataclass
class DecisionRecord:
    tick: int
    agent_id: int
    position: tuple[int, int]
    observations: dict[str, Any]
    candidates: list[dict[str, Any]]
    selected: str
    outcome: dict[str, Any] | None = None


class BehaviorEngine:
    def __init__(self, config: SimulationConfig, rng: SimulationRNG) -> None:
        self.config = config
        self.agent_cfg: AgentConfig = config.agents
        self.inter_cfg: InteractionConfig = config.interactions
        self.mech = config.mechanisms
        self.social_cfg = config.social
        self.rng = rng
        self.traces: list[DecisionRecord] = []
        self._trace_ids = set(config.run.decision_trace_agents)
        self.pipeline: ReproductionPipelineDiagnostics | None = None
        self.demography = config.demography

    def _interaction_radius(self) -> int:
        return max(self.inter_cfg.share_radius, self.inter_cfg.exchange_radius)

    def _repro_candidate_radius(self) -> int:
        if self.demography.legacy_reproduction_candidates:
            return self._interaction_radius()
        return self.demography.partner_seeking.repro_radius

    def _partner_accept_reproduce(self, partner: Agent, proposer: Agent) -> bool:
        if not self.demography.independent_partner_acceptance:
            return True
        d = partner.dispositions
        util = (
            d.sociability * 0.35
            + d.cooperation * 0.15
            + partner.reproductive_drive * 0.25
            + partner.reciprocity_with(
                proposer.id, self.inter_cfg.reciprocity_initial, self.mech.social_memory
            )
            * 0.2
        )
        return util >= self.demography.partner_accept_threshold

    def _local_observations(
        self, agent: Agent, world: World, tick: int, nearby_agents: list[Agent]
    ) -> dict[str, Any]:
        cell = world.get_cell(agent.x, agent.y)
        perceived_cells: list[dict[str, Any]] = []
        r = self.agent_cfg.perception_radius
        for dy in range(-r, r + 1):
            for dx in range(-r, r + 1):
                c = world.get_cell(agent.x + dx, agent.y + dy)
                if c is not None:
                    perceived_cells.append(
                        {
                            "x": c.x,
                            "y": c.y,
                            "terrain": c.terrain.value,
                            "food": c.food,
                            "fuel": c.fuel,
                        }
                    )
        return {
            "tick": tick,
            "cell_food": cell.food if cell else 0,
            "cell_fuel": cell.fuel if cell else 0,
            "energy": agent.energy,
            "inventory_food": agent.food,
            "inventory_fuel": agent.fuel,
            "nearby_agent_count": len(nearby_agents),
            "perceived_cells": perceived_cells[:20],
        }

    def _urgency_energy(self, agent: Agent) -> float:
        return 1.0 - agent.energy / max(self.agent_cfg.max_energy, 1)

    def _urgency_food(self, agent: Agent) -> float:
        target = max(self.agent_cfg.metabolism_food_per_tick * 8, 8)
        return max(0.0, 1.0 - agent.food / target)

    def _urgency_fuel(self, agent: Agent, needs_fuel: bool) -> float:
        if not needs_fuel:
            return 0.0
        target = max(self.agent_cfg.metabolism_fuel_per_tick * 6, 4)
        return max(0.0, 1.0 - agent.fuel / target)

    def evaluate(
        self,
        agent: Agent,
        world: World,
        tick: int,
        nearby_agents: list[Agent],
        needs_fuel: bool,
        can_interact: bool,
    ) -> tuple[CandidateAction, dict[str, Any]]:
        d = agent.dispositions
        obs = self._local_observations(agent, world, tick, nearby_agents)
        candidates: list[CandidateAction] = []

        eu = self._urgency_energy(agent)
        fu = self._urgency_food(agent)
        fl_u = self._urgency_fuel(agent, needs_fuel)
        ruleset = self.config.decision_ruleset
        normalized = ruleset == DecisionRuleset.NORMALIZED
        trace_detail = agent.id in self._trace_ids
        component_rows: list[dict[str, object]] = []

        if normalized:
            rest_u = utility_norm.rest_utility(agent, self.agent_cfg, d.risk_tolerance)
        else:
            rest_u = eu * 1.1 + (1.0 - d.risk_tolerance) * 0.2
            if agent.food <= self.agent_cfg.metabolism_food_per_tick * 2:
                rest_u *= 0.55
        if agent.energy < self.agent_cfg.max_energy * 0.95:
            candidates.append(CandidateAction(ActionType.REST, rest_u))

        from anthropos.simulation.vita_demography import developmental_stage

        stage = developmental_stage(agent, tick, self.demography)
        cell = world.get_cell(agent.x, agent.y)
        if (
            cell
            and cell.food > 0
            and not (
                stage.value == "juvenile" and not self.demography.development.juveniles_gather
            )
        ):
            if normalized:
                gather_f = utility_norm.expected_gather_food_utility(
                    agent, cell.food, self.agent_cfg
                )
            else:
                gather_f = 0.45 + fu * 1.5 + eu * 0.35 + (1.0 - d.resource_conservation) * 0.1
            candidates.append(CandidateAction(ActionType.GATHER_FOOD, gather_f))

        if cell and cell.fuel > 0:
            if normalized:
                gather_fu = utility_norm.expected_gather_fuel_utility(
                    agent, cell.fuel, self.agent_cfg, needs_fuel
                )
            else:
                gather_fu = fl_u * 1.1 + d.resource_conservation * 0.05
            candidates.append(CandidateAction(ActionType.GATHER_FUEL, gather_fu))

        # Move toward best known resource in perception
        best_move: tuple[int, int] | None = None
        best_move_u = 0.0
        for pc in obs["perceived_cells"]:
            px, py = pc["x"], pc["y"]
            if (px, py) == (agent.x, agent.y):
                continue
            ncell = world.get_cell(px, py)
            if ncell is None or not ncell.passable:
                continue
            dist = abs(px - agent.x) + abs(py - agent.y)
            if normalized:
                move_u = utility_norm.expected_move_utility(
                    agent, px, py, world, self.agent_cfg, needs_fuel, d.curiosity
                )
            else:
                resource_score = pc["food"] * (0.5 + fu) + pc["fuel"] * (0.3 + fl_u)
                move_u = resource_score / max(dist, 1) * (0.4 + d.curiosity * 0.6)
                move_u -= self.agent_cfg.movement_energy_cost * 0.05
            if move_u > best_move_u:
                best_move_u = move_u
                best_move = (px, py)

        if best_move is None and eu < 0.75:
            moves = world.passable_neighbors(agent.x, agent.y)
            if moves:
                idx = int(self.rng.behavior.integers(0, len(moves)))
                best_move = moves[idx]
                best_move_u = d.curiosity * 0.35 + d.risk_tolerance * 0.15

        if agent.intention.is_active(tick) and agent.intention.target_xy is not None:
            tx, ty = agent.intention.target_xy
            dist = abs(tx - agent.x) + abs(ty - agent.y)
            if dist > 0 and world.get_cell(tx, ty) is not None:
                raw_intent = self.demography.partner_seeking.move_priority_boost / max(dist, 1)
                intent_u = (
                    min(0.42, raw_intent * 0.22)
                    if normalized
                    else raw_intent
                )
                if intent_u > best_move_u:
                    best_move_u = intent_u
                    best_move = (tx, ty)

        if best_move is not None and eu < 0.85:
            candidates.append(CandidateAction(ActionType.MOVE, best_move_u, target=best_move))

        if can_interact and self.inter_cfg.sharing_enabled and agent.food > 2:
            for other in sorted(nearby_agents, key=lambda a: a.id):
                if other.id == agent.id or not other.alive:
                    continue
                recip = agent.reciprocity_with(
                    other.id, self.inter_cfg.reciprocity_initial, self.mech.social_memory
                )
                if self.mech.kin_preference and agent.parent_ids and other.id in agent.parent_ids:
                    recip += self.social_cfg.kin_preference_weight
                if normalized:
                    comp, share_u = utility_norm.share_utility_components(
                        agent,
                        other,
                        1,
                        self.agent_cfg,
                        self.inter_cfg,
                        recip,
                        d,
                    )
                    if trace_detail:
                        component_rows.append(comp.as_dict())
                else:
                    share_u = (
                        d.cooperation * 0.5
                        + d.sociability * 0.3
                        + recip * 0.4
                        - fu * 0.5
                        - d.resource_conservation * 0.3
                    )
                if share_u > 0.15:
                    candidates.append(
                        CandidateAction(
                            ActionType.SHARE, share_u, target=other.id, meta={"food": 1}
                        )
                    )

        if can_interact and self.inter_cfg.exchange_enabled:
            for other in sorted(nearby_agents, key=lambda a: a.id):
                if other.id == agent.id or not other.alive:
                    continue
                has_food_surplus = agent.food > self.agent_cfg.metabolism_food_per_tick * 6
                needs_fuel_self = agent.fuel < 4
                if has_food_surplus and needs_fuel_self and other.fuel > 4:
                    recip = agent.reciprocity_with(
                        other.id, self.inter_cfg.reciprocity_initial, self.mech.social_memory
                    )
                    offer = self.inter_cfg.default_exchange_food
                    want = self.inter_cfg.default_exchange_fuel
                    if normalized:
                        comp, ex_u = utility_norm.exchange_utility_components(
                            agent,
                            self.agent_cfg,
                            recip,
                            d,
                            offer,
                            want,
                        )
                        if trace_detail:
                            component_rows.append(comp.as_dict())
                    else:
                        ex_u = d.cooperation * 0.3 + recip * 0.3
                    candidates.append(
                        CandidateAction(
                            ActionType.EXCHANGE,
                            ex_u,
                            target=other.id,
                            meta={
                                "offer_food": self.inter_cfg.default_exchange_food,
                                "want_fuel": self.inter_cfg.default_exchange_fuel,
                            },
                        )
                    )

        repro_radius = self.demography.partner_seeking.repro_radius
        perceived = [
            o
            for o in nearby_agents
            if o.id != agent.id
            and manhattan(agent.x, agent.y, o.x, o.y) <= self.agent_cfg.perception_radius
        ]
        in_range = [
            o
            for o in nearby_agents
            if o.id != agent.id
            and manhattan(agent.x, agent.y, o.x, o.y) <= self._repro_candidate_radius()
        ]
        mutual = [
            o
            for o in in_range
            if partner_eligible(o, agent, tick, self.agent_cfg, self.demography, repro_radius)
            and partner_eligible(agent, o, tick, self.agent_cfg, self.demography, repro_radius)
        ]

        agent.reproductive_eligibility = agent_reproduction_eligibility(
            agent, tick, self.agent_cfg, self.demography
        )

        if self.pipeline and self.demography.pipeline_diagnostics:
            pipe = self.pipeline
            elig = agent.reproductive_eligibility
            gen = agent.generation
            if all(elig.get(k) is True for k in ("reproductive_age", "cooldown_ok")):
                pipe.reproductive_age += 1
                pipe.inc_generation(gen, "reproductive_age")
                if elig.get("physiological_ok"):
                    pipe.physiological_ok += 1
                    pipe.inc_generation(gen, "physiological_ok")
                if (
                    elig.get("physiological_ok")
                    and elig.get("food_ok")
                    and elig.get("fuel_ok")
                ):
                    pipe.resource_ok += 1
                    pipe.cooldown_ok += 1
                    pipe.inc_generation(gen, "resource_ok")
            if perceived:
                pipe.partner_in_perception += 1
            if in_range:
                pipe.partner_in_interaction_range += 1
            if mutual:
                pipe.partner_mutually_eligible += 1
                pipe.inc_generation(agent.generation, "partner_mutually_eligible")
                pipe.opportunity_ticks[agent.id] += 1

        if can_interact and mutual:
            partner = mutual[0]
            if normalized:
                comp, repro_u = utility_norm.reproduce_utility_components(
                    agent,
                    self.agent_cfg,
                    self.demography,
                    d,
                    self.demography.drive,
                )
                if trace_detail:
                    component_rows.append(comp.as_dict())
                if not comp.eligible:
                    repro_u = 0.0
                else:
                    repro_u = comp.final_utility
            elif self.demography.drive.enabled:
                repro_u = (
                    0.15
                    + d.sociability * 0.2
                    + (1.0 - fu) * 0.35
                    + agent.energy / self.agent_cfg.max_energy * 0.25
                    + agent.reproductive_drive * self.demography.drive.utility_weight
                    + d.sociability * self.demography.drive.disposition_weight
                )
                drive_cfg = self.demography.drive
                if (
                    not normalized
                    and agent.reproductive_drive >= drive_cfg.opportunity_drive_threshold
                    and drive_cfg.opportunity_utility_bonus > 0
                ):
                    repro_u += drive_cfg.opportunity_utility_bonus
            else:
                repro_u = (
                    0.25
                    + d.sociability * 0.25
                    + (1.0 - fu) * 0.45
                    + agent.energy / self.agent_cfg.max_energy * 0.35
                )
            if self.pipeline and self.demography.pipeline_diagnostics:
                self.pipeline.candidate_generated += 1
                self.pipeline.candidate_scored += 1
                self.pipeline.inc_generation(agent.generation, "candidate_generated")
                self.pipeline.utility_reproduce.append(repro_u)
            if repro_u > 0.0 or not normalized:
                candidates.append(
                    CandidateAction(ActionType.REPRODUCE, repro_u, target=partner.id)
                )
        elif can_interact and self.pipeline and self.demography.pipeline_diagnostics:
            elig = agent.reproductive_eligibility
            if (
                elig.get("reproductive_age")
                and elig.get("cooldown_ok")
                and physiological_ok(agent, self.agent_cfg)
            ):
                self.pipeline.eligibility_ticks[agent.id] += 1

        if (
            can_interact
            and self.mech.cooperative_gathering
            and self.config.cooperation.enabled
            and nearby_agents
        ):
            partner = nearby_agents[0]
            if normalized:
                comp, coop_u = utility_norm.coop_gather_components(d)
                if trace_detail:
                    component_rows.append(comp.as_dict())
            else:
                coop_u = d.cooperation * 0.35 + d.sociability * 0.25
            candidates.append(CandidateAction(ActionType.COOP_GATHER, coop_u, target=partner.id))

        if (
            can_interact
            and self.mech.knowledge_sharing
            and agent.knowledge
            and nearby_agents
        ):
            partner = nearby_agents[0]
            if normalized:
                comp, know_u = utility_norm.knowledge_transmit_components(
                    agent,
                    d,
                    self.config.knowledge.transmission_energy_cost,
                    self.agent_cfg,
                )
                if trace_detail:
                    component_rows.append(comp.as_dict())
            else:
                know_u = d.sociability * 0.2 + d.cooperation * 0.15
            candidates.append(
                CandidateAction(ActionType.TRANSMIT_KNOWLEDGE, know_u, target=partner.id)
            )

        if not candidates:
            candidates.append(CandidateAction(ActionType.REST, 0.1))

        repro_cands = [c for c in candidates if c.action == ActionType.REPRODUCE]
        if (
            repro_cands
            and self.demography.legacy_competitor_cap
            and not normalized
            and eu < 0.72
            and fu < 0.6
        ):
            cap = repro_cands[0].utility + 0.02
            for cand in candidates:
                if cand.action in (ActionType.REPRODUCE, ActionType.REST):
                    continue
                if cand.utility > cap:
                    cand.utility = cap

        noise = self.rng.behavior.random(len(candidates)) * 0.08
        for i, cand in enumerate(candidates):
            cand.utility += float(noise[i])

        candidates.sort(key=lambda c: (-c.utility, c.action.value))
        chosen = candidates[0]

        agent.last_decision_utilities = [
            {"action": c.action.value, "utility": round(c.utility, 4)} for c in candidates[:12]
        ]
        if trace_detail:
            agent.last_decision_components = component_rows
        if self.pipeline and self.demography.pipeline_diagnostics:
            self.pipeline.utility_winner.append(chosen.utility)
            repro_candidates = [c for c in candidates if c.action == ActionType.REPRODUCE]
            if repro_candidates and chosen.action != ActionType.REPRODUCE:
                self.pipeline.utility_when_reproduce_lost.append(repro_candidates[0].utility)
            if chosen.action == ActionType.REPRODUCE:
                self.pipeline.candidate_won += 1
                self.pipeline.inc_generation(agent.generation, "candidate_won")

        if agent.id in self._trace_ids:
            self.traces.append(
                DecisionRecord(
                    tick=tick,
                    agent_id=agent.id,
                    position=(agent.x, agent.y),
                    observations=obs,
                    candidates=[
                        {
                            "action": c.action.value,
                            "utility": round(c.utility, 4),
                            "target": c.target,
                            "meta": c.meta,
                        }
                        for c in candidates
                    ],
                    selected=chosen.action.value,
                )
            )

        return chosen, obs

    def record_outcome(self, agent_id: int, tick: int, outcome: dict[str, Any]) -> None:
        for rec in reversed(self.traces):
            if rec.agent_id == agent_id and rec.tick == tick:
                rec.outcome = outcome
                break