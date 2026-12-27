# Scheduler

Goal: today's lesson is made without pressing a button, from a random source. The scheduler (`Scheduler` in `digest/api/jobs.py`) is built and tested, but off (`app.schedule: false`), makes only Wikinews lessons and can get stuck.
Areas: [app](../areas/app.md) (Scheduling, D26), [llm](../areas/llm.md) (spending limit), [ui](../areas/ui.md) (Today).

Choosing sources by weekday is not part of this.

## Behaviour

**Once a day.** The scheduler acts once a day, at 06:00 UTC, or as soon as the app runs after that. The hour is a constant, and does not follow `TZ` or summer time. The lesson still gets the local date. The UTC date of the last time is stored, so a restart does not act again. Whatever comes of it, the next try is the next day. It is turned on in `config.yaml`, as now, and `schedule_minutes` is removed.

It does the first of these that fits:

1. **Nothing**, if a run is active, today has a lesson (also one made by hand) or a run that failed, or the last 3 lessons are all unopened.
2. **Resume** a run that stopped and can go on now, the one that changed last first. Its requests are already used.
3. **Nothing**, if a run is paused at the daily limit and that has not reset yet.
4. **Continue a longer text** that has parts left, until it is finished or given up (a part that failed twice). This includes a pasted text that the learner started.
5. **Start a new text** from a random available source.

**Available sources.** Each has the same chance, however many texts it has. A source is available if its data is downloaded and it has an unread text that is not left out in Settings. Tadoku is also available when its list of books was never read, or is due to be read again. Pasted text is never picked. A new source only has to say when it is available. Inside a source nothing changes: the curator picks from a random sample, and Tadoku goes from the easiest book up.

**Failures.** A failed run is not tried again that day, also when the model was only busy (503): saving requests matters more than a lesson every day. A run that failed this way counts as stopped in rule 2 the next day. Its text stays in progress, so a new run would take it again and repeat the requests already made.

**Spending limit.** A run paused at the limit can wait for weeks. Meanwhile only what needs no model can be made, which is a Tadoku book now. The pause stores what the refused request could have cost, and the run can go on when that fits under the current limit. So a raised limit is noticed, and a run is not resumed only to pause again.

**Ended runs.** A run whose graph ended as failed is shown as failed, also if the process stopped before that was stored. Now it counts as interrupted, and is resumed and refused every time.

**Today** shows a lesson or run that the scheduler started when the learner comes back to an open tab. If there is no lesson because 3 are unopened, it says so. "Nothing resumes by itself" is shown only when the scheduler is off.

## How

- The thread compares the clock with 06:00 UTC every few minutes. One long wait would not do: the time the computer sleeps is probably not counted, so the lesson would be hours late. Check this in step 4.
- Downloads that are missing are tried again before the daily run, not only when the server starts.
- 06:00 UTC is before the daily request limits reset (midnight Pacific time), so the run uses what the day before left.

## Steps

- [ ] 1. Stopped runs: rule 2, the spending limit and ended runs
- [ ] 2. Once a day, unopened lessons, longer texts and the random source
- [ ] 3. Today
- [ ] 4. The owner turns it on for a few days in Docker, also with the computer asleep at 06:00 UTC

## Acceptance criteria

- [ ] A test: it acts once a day, not before 06:00 UTC, and not again after a restart
- [ ] A test: every available source can be picked. One without texts or data never is, nor is pasted text
- [ ] A test: a text with 3 parts gives the lessons of 3 days, and then a source is picked at random
- [ ] A test: after a 503 nothing is made that day, and the next day the run goes on from its checkpoint
- [ ] A test: after 3 unopened lessons nothing is made, and after one is opened it goes on
- [ ] A test: the limit is raised within the month, and the paused run is resumed, but not if the raise is too small. Meanwhile a Tadoku lesson is made
- [ ] A test: an interrupted run is resumed although a newer run is paused
- [ ] A test: a run whose graph ended as failed does not stop new lessons
- [ ] A test: Today shows a lesson the scheduler made when the tab is opened again
- [ ] In Docker, a lesson is there a few minutes after the computer wakes up
