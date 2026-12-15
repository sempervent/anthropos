# Decision utility inventory

Schema versions and rulesets are configured via `decision_ruleset`:

| Ruleset | Scoring semantics |
|---------|-------------------|
| `societas_legacy` | Phase II raw resource-weighted utilities (default) |
| `vita_experimental` | Drive, opportunity bonus, optional `legacy_competitor_cap` |
| `normalized` | Bounded expected need improvements minus costs |

## Actions

| Action | Hard eligibility (examples) | Legacy scale (typical) | Normalized scale (typical) |
|--------|----------------------------|------------------------|---------------------------|
| `rest` | energy below max | 0–1.5 urgency | 0–1.2 from energy urgency |
| `gather_food` | cell food, not juvenile-restricted | 0.5–2.5 | 0–0.8 marginal food gain |
| `gather_fuel` | cell fuel, exposure need | 0–1.2 | 0–0.6 marginal fuel gain |
| `move` | passable dest, energy | **0–20+** (raw cell food) | **0–1.2** expected dest gain / distance − cost |
| `share` | sharing on, surplus food | 0–1.2 | 0–1.1 partner gain − food cost |
| `exchange` | exchange on, inventories | 0–1.0 | 0–1.0 fuel gain − food offer |
| `coop_gather` | mechanism on | 0–0.8 | 0–0.85 cooperation bonus − implicit energy |
| `transmit_knowledge` | knowledge present | 0–0.5 | 0–0.7 social − transmission energy |
| `reproduce` | adjacency, age, resources, cooldown | 0.8–2.5 (+ VITA bonuses) | 0–1.15 security − reproduction costs |

Stochastic variation: uniform noise in `[0, 0.08)` per candidate (legacy and normalized).

Normalization **does not** apply competitor caps or reproduction opportunity bonuses.

Optional traces store `UtilityComponents` per candidate when `run.decision_trace_agents` includes the individual.