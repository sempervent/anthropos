# Scheduling semantics

Per tick:

1. Regenerate world resources.
2. Apply births scheduled from the previous tick.
3. Metabolism (food/fuel consumption, exposure damage, aging mortality).
4. Seeded random-order activation; later agents observe earlier agents' changes in the same tick.
5. Metrics/events sampling; snapshots on interval.

Each agent has bounded `actions_per_tick` and `interactions_per_tick`.