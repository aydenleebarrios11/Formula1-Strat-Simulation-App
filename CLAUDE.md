# F1 Strategy Replay

A race-replay and pit-strategy counterfactual tool built on FastF1 data, with an
LLM agent layer for grounded natural-language Q&A over race data.

## Scope and boundaries (read before extending the sim)

- **Data source**: FastF1, seasons 2022-2025 only (the ground-effect regulation
  era). Degradation curves are fit within this regime. 2026 introduces new
  regulations — do not assume transfer without re-validation, and say so
  explicitly anywhere the sim's output is presented.
- **Counterfactual model is single-car, no opponent reaction.** Given "what if
  driver X pitted on lap N instead of M," we replay X's own lap times forward
  under the new stint plan and compare cumulative race time against the
  *actual* recorded times of every other driver (a ghost-car comparison).
  Opponents do not react to the hypothetical strategy change — no undercut/
  overcut dynamics, no traffic. This is a known, stated limitation, not a bug
  to "fix" by adding hidden heuristics. If asked to make the sim more
  realistic, the correct next step is a multi-agent race sim, which is out of
  scope for v1.
- **Lap time model**: `lap_time ≈ base_pace(driver, circuit) + tire_deg(compound,
  tyre_age) + track_evolution`. Fit per (circuit, compound) from historical
  stint data in `degradation_models`.
- **Laps excluded from degradation fitting**: in-laps, out-laps, laps under
  yellow/VSC/SC/red track status, and laps FastF1 flags as inaccurate
  (`is_accurate = false`). Do not fit on raw lap times without these filters —
  this is the leakage-equivalent mistake for this project (see box office
  project's feature-leakage discipline for the same instinct applied here).
- **Pit loss** is circuit-specific and measured directly from
  `pit_stops.duration_ms`, stored as a median in `pit_loss_models`. Don't treat
  it as a global constant across circuits.

## Schema

See `schema.sql`. Key tables: `races` / `sessions` / `laps` / `pit_stops` /
`results` (raw ingested data), plus `degradation_models` / `pit_loss_models`
(fitted artifacts consumed by the sim engine at request time — these are
outputs of an offline job, not hand-edited).

## Architecture

FastF1 ingestion job → Postgres → FastAPI (sim engine + query layer) →
Next.js frontend. The LLM agent sits beside the frontend and calls the same
FastAPI layer as tools — it does not get its own data path.

## Agent tools (v1)

- `get_lap_times(driver, race, lap_range)`
- `get_stint_summary(driver, race)`
- `run_counterfactual(driver, race, new_pit_lap)`
- `compare_drivers(a, b, race, lap_range)`

## Eval contract

Every agent change must be checked against the golden question set (target:
~40 questions) before being considered done. Each golden question has an
expected tool-call sequence and an expected factual answer. Score: tool-call
correctness, factual accuracy, hallucination rate, latency, cost per query.
Results go in a table in the README — this is the project's main
differentiator, don't let it silently bit-rot as the agent evolves.

## Stack

Next.js + TypeScript, FastAPI, Postgres, Docker, Fly.io/Railway, GitHub
Actions CI.

## Non-goals for v1

- Multi-agent / opponent-reactive strategy simulation.
- Live/current-season real-time data (batch ingestion of completed sessions
  is sufficient).
- Modeling 2026+ regulation-era races until re-validated separately.
