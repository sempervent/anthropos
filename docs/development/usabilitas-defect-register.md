# USABILITAS defect register

**Branch:** `stabilitas-iteration-3`  
**Reproduction baseline:** `b1d4b20` production container @ `127.0.0.1:18080`

| ID | Summary | Reproduction | Expected | Actual (reproduced) | Root cause | Fix | Test | Status |
|----|---------|--------------|----------|---------------------|------------|-----|------|--------|
| U1 | Canvas selection / pan | Run baseline 120t; click agent on scaled canvas | Select agent | Pan or miss | No CSS→intrinsic coord map; pointer-down always pans | `canvasTransform` + WorldCanvas pointer FSM | e2e acceptance A/B | fixed (verify in browser) |
| U2 | No hover cursor | Hover living agent | `pointer` + highlight | `crosshair` always | CSS + no hit-test hover | Hover hit-test + tooltip | e2e acceptance A | fixed (verify in browser) |
| U3 | Replay snapshot loss | API baseline seed 42 ticks 1200 | ≥60 frames | **2** frames (0, 315); extinction @601 | `enforce_size_limit` bisects until 1–2 snaps | `replay_delivery` + agent catalog + quality floor | test_replay_delivery + acceptance | fixed (60 frames @ 2.2MB) |
| U4 | Misleading termination UI | Complete any run | Human-readable status | Raw `tick_limit` / `extinction` in header | `App.tsx` prints enum | `experimentStatus` | e2e | fixed |
| U5 | Playback shows config Δ | 120 ticks auto interval | Actual frame spacing | Shows configured interval only | PlaybackBar | replay metadata | PlaybackBar + replay meta | fixed |
| U6 | Legacy default dull | Default baseline societas_legacy 120t | Observable activity demo | Little movement/reproduction | Historical ruleset | `interactive_demonstration` default | demo preset + acceptance | fixed |

## API reproduction notes (2026-12-15, container)

| Experiment | Response bytes | Engine ticks | Termination | Snapshots delivered | export_size steps |
|------------|----------------|--------------|-------------|---------------------|-------------------|
| baseline 42 / 120 | 1,986,407 | 120 | tick_limit | 13 (ticks 0–115, gaps 5–10) | downsampled_snapshots ×1 |
| baseline 42 / 1200 | 905,685 | 601 | extinction | **2** (0, 315) | downsampled ×6 + trimmed_events |
| baseline 42 / 1200 (after fix) | ~2,241,482 | 601 | extinction | **60** (chosen_ticks span 0–601) | agent_catalog + sparse grids + event trim |
| baseline 42 / 120 | ~1,996,548 | 120 | tick_limit | **25** (Δ5, includes tick 120) | no destructive minimal_snapshots |
| multigen 102 / 2000 | 1,644,804 | 611 | extinction | 8 | downsampled ×4 |