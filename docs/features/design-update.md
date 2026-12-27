# Design update

Goal: the screens match v3 of the design ([HANDOFF.md](../design/HANDOFF.md), mockups in `design/prototype/`).
Areas: [ui](../areas/ui.md) (D40).

Each step is one screen, and the owner checks it in the browser before the next one. What the design shows of a planned feature, such as deleting, remaking or the scheduler, comes with that feature, not here.

## Steps

- [x] 1. Settings
- [x] 2. Library: tables, sections, filters, paste panel
- [ ] 3. Today: start, being made, stopped and setup
- [ ] 4. Lesson bar, details and Listen
- [ ] 5. Translate
- [ ] 6. Tadoku
- [ ] 7. After [known words](known-words.md): Read, Words & Grammar, "Why?" and How it was made

## Decided

- The design says that a pasted text goes to Google Gemini's free tier. That is not so: `lite` is for development only, and lessons are made with `main` (owner, 2026-12-27). The paste form and Today keep the app's own text, until [private texts use main](private-main.md) changes it.

## Open questions

- A remake has the new date in the design, and the date of the old lesson in [remake lessons](remake-lessons.md).
