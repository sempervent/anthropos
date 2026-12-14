# Simulation model

- Discrete ticks on a bounded 2D grid (default 64×48, non-toroidal).
- Terrain: grassland, forest, rocky, water (water impassable).
- Cell resources: integer food and fuel with capacities and regeneration.
- World generation uses seeded coarse noise; fragmentation increases water prevalence.

Resource **sources**: initial cell stocks, regeneration each tick.  
Resource **sinks**: metabolism, movement, reproduction costs, sharing, exchange transfers (conserved), death (agent inventory remains until unused).