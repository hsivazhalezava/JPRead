# Scheduler

Goal: today's lesson is made without pressing a button. The scheduler (`Scheduler` in `digest/api/jobs.py`) is built and tested, but off (`app.schedule: false`).
Areas: [app](../areas/app.md) (Scheduling, D26), [llm](../areas/llm.md) (spending limit).

## Steps

- [ ] **A raised spending limit is noticed.** A run in `paused_spending` is resumed only in the next month, also when the limit was raised in Settings. Until then no other scheduled lesson is started. Compare the month's cost with the current limit instead of waiting for the reset.
- [ ] **Other sources than Wikinews.** It starts only Wikinews lessons. The weekly rotation (roadmap) would choose the source.

## Acceptance criteria

- [ ] A test raises the limit within one month, and the paused run is resumed
- [ ] A scheduled lesson can come from each source

## Open questions

- When is a run in `paused_spending` tried again after the limit was raised? A run pauses when its next request could pass the limit, so there is usually a little money left. Checking only that the cost is below the limit would resume and pause it at every check.
- Is a paused run of the source of the day resumed before a new run starts? A new run usually takes the same text again and repeats the requests already made.
- What happens on a day whose source is empty while a paused run waits for a limit? If the scheduler waits too, the spending limit can leave such days without a lesson until the next month. A Tadoku book needs no model, so it could be made meanwhile.
