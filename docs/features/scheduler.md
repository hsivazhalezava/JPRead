# Scheduler

Goal: today's lesson is made without pressing a button. The scheduler (`Scheduler` in `digest/api/jobs.py`) is built and tested, but off (`app.schedule: false`).
Areas: [app](../areas/app.md) (Scheduling, D26), [llm](../areas/llm.md) (spending limit).

## Steps

- [ ] **A raised spending limit is noticed.** A run in `paused_spending` is resumed only in the next month, also when the limit was raised in Settings. Until then no other scheduled lesson is started. Compare the month's cost with the current limit instead of waiting for the reset.
- [ ] **Other sources than Wikinews.** It starts only Wikinews lessons. The weekly rotation (roadmap) would choose the source.

## Acceptance criteria

- [ ] A test raises the limit within one month, and the paused run is resumed
- [ ] A scheduled lesson can come from each source
