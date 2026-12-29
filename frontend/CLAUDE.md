# CLAUDE.md (frontend)

React 19 + TypeScript 6 single-page app, built with Vite 8. Versions checked on npm on 2026-12-18: react 19.3, typescript 6.0 (not 7, see D28), vite 8.4, vitest 5.1, msw 3.0, eslint 10.17. Check the current official docs before coding against any of them.

The screens are in `docs/areas/ui.md`, the API in `docs/areas/api-data.md` and Tadoku in `docs/areas/sources.md`. The root `CLAUDE.md` rules apply here too.

## Commands

Run from `frontend/`. Keep these scripts in `package.json` under these names.

```sh
pnpm dev                                               # dev server on 127.0.0.1:3000
pnpm build                                             # production build
pnpm test                                              # all tests (Vitest)
pnpm test src/components/RubyText.test.tsx             # one test file (no `--`, pnpm passes it on and every test runs)
pnpm test src/components/RubyText.test.tsx -t "name"   # one test or describe block, by name
pnpm lint                                              # ESLint + Stylelint + Prettier check
pnpm lint:fix                                          # auto-fix lint issues
pnpm typecheck                                         # tsc --noEmit
```

Always run `pnpm typecheck && pnpm lint` before committing.

## Dev server

- Port 3000 by default, on `127.0.0.1` only.
- `/api` is proxied to the FastAPI backend in `vite.config.ts`. Do not hard-code the backend URL in app code.

## Architecture

- `src/components/` - reusable UI components (Button, Modal, Player, etc.)
- `src/features/` - one module per screen (today, library, words, settings, how-it-was-made), each with its own components, hooks and API calls. `lesson/` is shared by Today and `/lessons/:id`
- `src/styles/` - `tokens.css` (every colour, font, size, spacing and radius, for both themes) and `base.css` (plain elements)
- `src/hooks/` - shared custom hooks
- `src/api/` - API client and typed request/response definitions
- `src/utils/` - pure utility functions

## UI requirements

The design is in `docs/design/HANDOFF.md`, with mockups in `docs/design/prototype/`. Where the app differs from it on purpose is in `docs/areas/ui.md` (D40).

Screens:
- **Today:** the lesson in Listen, Read and Translate steps. If there is no lesson, show a "Make today's lesson" button. While it is generated, show progress from `GET /api/runs/{id}/events` (server-sent events, `EventSource`). On `paused_quota` and `paused_spending`, show when the limit resets. A spending pause can be resumed at once, because the limit may have been raised.
- **Library:** past lessons with New / Started / Done (D16), filter by source and level, outdated and stopped lessons in tables that are collapsed at first, the form to paste text, and a dialog that asks before a lesson is deleted.
- **Words & Grammar:** three tabs, saved words (remove, export CSV), known words (remove) and known grammar (remove).
- **Settings:** level, voice, content exclusions, monthly spending limit, remaining LLM requests. Weekly rotation is only a placeholder card.
- **How it was made:** per lesson, each draft, the grader's reasons, the retries and a Langfuse link. This is the portfolio screen. Hide the Langfuse link when there is no trace (the app runs without Langfuse keys).

Lesson steps:
- **Listen:** text hidden; play all or sentence by sentence; speed 0.75x / 1x / 1.25x, changed in the browser with pitch preserved (`preservesPitch`).
- **Read:** furigana on/off, hover over or click a word for a small card with its reading and meaning, current sentence highlighted. The source text can be shown beside the adapted text.
- Every step but Listen renders a `StepPanel` (a book has `BookReader` instead), with a toolbar and a side column if it needs them. Each part scrolls on its own.
- **Translate:** one English input per sentence; the reference stays hidden until the learner presses "Reveal reference" or "Reveal all references", and can be hidden again. Feedback, references and finish are in the side column, which is hidden at first, as in Read.
- **Remake lesson:** in the lesson details, a panel to make the lesson again (`RemakePanel`). Not for books and outdated lessons.
- **Finish and rate:** at the end of the last step. "Finish lesson" sets Done. Rating is optional and appears after finishing: too easy / right / too hard. Say on screen that the rating is development data and does not change lessons or level. Skipping it blocks nothing. A book has "Finish book" beside its page buttons, and no rating.

Text and layout:
- Japanese-capable font stack (for example `"Hiragino Sans", "Noto Sans JP", "Yu Gothic", "Meiryo", sans-serif`); set `lang="ja"` on Japanese text and `lang="en"` on the page.
- Furigana with `<ruby>` / `<rt>`, from the furigana spans the API returns. Do not compute readings in the frontend.
- Desktop layout only for now, for a 1920 x 1080 window (D27, D40).

Player:
- Every source uses the same controls, `PlayerFrame`. `Player` moves by sentence, `BookPlayer` (Tadoku, one recording) by 10 seconds.
- `PlayerFrame` has two layouts, a card in Listen and a bar in the other steps. The bar is hidden behind a button until it is opened, but the audio and the keys go on. `LessonFrame` keeps the player at the same place in the tree in both, so that the audio goes on when the step changes. Do not give it a key or wrap it in only one of them.
- A lesson with some audio has the player, which skips the sentences without any.
- Full keyboard control: play/pause, previous/next sentence, speed. Buttons get accessible names and visible focus.
- Show the voice credit in the player as `VOICEVOX:剣崎雌雄`.
- Show a "!" after a sentence in Read where the API flags a reading mismatch. The player has none.
- A lesson without any audio shows "Make audio" instead of the player in Listen, and nothing in the other steps.

Levels, credits and dates:
- Show levels as "about N3", with the reasons, never as a certified level. Tadoku lessons use Tadoku's own level labels.
- Every lesson shows its attribution (source, author, URL, licence, and "adapted from" when changed) and the original publication date, so an old article does not look like recent news.
- A sources screen or section acknowledges EDRDG (JMdict).
- Tadoku lessons: `BookReader` (two pages at a time, Left and Right while the book has the focus, Page Up and Page Down anywhere, zoom, full screen) plus audio player, listen and read only. pdf.js is imported only by `pdfBook.ts`, which `usePdf` loads when a book is opened: import only types from it elsewhere. Tests mock `pdfBook.ts`, because jsdom has no canvas. Show them unmodified: no furigana, word lookup or sentence highlighting.

## Component conventions

- Functional components only, no class components
- Named exports, no default exports
- Co-locate tests: `Button.tsx` -> `Button.test.tsx` in the same directory
- Co-locate styles: `Button.tsx` -> `Button.module.css` (CSS Modules)
- No raw colours, font families, font sizes, spacing or radii outside `src/styles/tokens.css`: use `var(--...)`. Stylelint fails otherwise. Add a token only if no existing one fits
- Props interface named `{Component}Props`, e.g. `ButtonProps`
- Destructure props in the function signature
- List keys: use a unique value from the data (`id`, `seq`, `sentence.index`), or combine fields if no single one is unique. Use the array index only if items can repeat and have nothing to tell them apart, and the list is never reordered, filtered or added to: tokens, ruby spans, paragraphs of the original text

```tsx
export const Button = ({ label, onClick, variant = 'primary' }: ButtonProps) => {
  return <button className={styles[variant]} onClick={onClick}>{label}</button>;
};
```

## State management

- Local state: `useState` / `useReducer`
- Server data: `useGet` for reading, `useAction` for buttons that send a request
- Routes: react-router, in `App.tsx`

## Testing

- Vitest + React Testing Library
- Test behaviour, not implementation: query by role, text or test ID
- Every component has at least a smoke test (renders without crashing)
- Mock API calls with MSW, not `vi.mock` of the API client
- Test utilities go in `src/test/helpers.tsx`
- Unit tests make no real backend, LLM or website calls
- Integration tests can make backend calls, but no real llm calls

## TypeScript

- Strict mode. No `any` unless necessary, with a comment explaining why
- Arrow functions assigned to a `const` everywhere: components, hooks, utils, API client, tests and helpers. Use `function` only where an arrow cannot work (generators, overloads, a function that needs its own `this`)
- Prefer `interface` over `type` for object shapes
- Discriminated unions for state machines and complex state (run status, lesson step)
- API response types live in `src/api/types.ts` and match the backend's Pydantic models
- Use type guards instead of casts
- useEffect is only for side effects (fetching, web workers, e.t.c.)
- useMemo and useCallback should be used only for expensive computations/functions, otherwise we will waste memory
- Lower cyclomatic complexity is better

## Do not

- Use `any` without a justifying comment
- Add new dependencies without discussing first
- Use inline styles; use CSS Modules
- Use default exports
- Use `function` declarations where an arrow function works
