# Release

Goal: the public repo explains itself, and everything in it may be published.
Areas: [app](../areas/app.md) (Repository, D15), [sources](../areas/sources.md) (licences).

## Steps

- [ ] README: diagram of the workflow, screen recording, setup and credits
- [ ] `CREDITS.md`, with EDRDG, the sources, the word levels and the voice
- [ ] One function that decides from the licence fields (`allow_share`) whether a text may be exported. Pasted texts and Tadoku books are refused.
- [ ] `samples/`: 2-3 finished lessons made through that function, with full credits. SCP samples are CC BY-SA 4.0.
- [ ] Licence check of the repo and its history

## Acceptance criteria

- [ ] No source archives, Tadoku files, word list, audio or secrets in Git history
- [ ] A test proves that a pasted text and a Tadoku book cannot be exported
- [ ] Every sample states its source, author, URL, licence and changes
