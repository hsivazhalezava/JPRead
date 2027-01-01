import { act, render } from '@testing-library/react';
import { http, HttpResponse } from 'msw';
import { setupServer } from 'msw/node';
import type { ReactNode } from 'react';
import { MemoryRouter } from 'react-router';
import { vi } from 'vitest';
import type {
  AppStatus,
  BookLesson,
  Draft,
  GradeReport,
  LessonSummary,
  LLMCall,
  Making,
  RemakeOptions,
  Run,
  RunEvent,
  RunState,
  SavedWord,
  KnownGrammar,
  KnownWord,
  Sentence,
  Settings,
  TextLesson,
  Token,
} from '../api/types';
import type { Theme } from '../hooks/useTheme';

/** What most tests do not look at: saved and known words, known grammar, stored progress, settings, and a run's drafts. */
export const server = setupServer(
  http.get('*/api/words', () => HttpResponse.json([])),
  http.get('*/api/known_words', () => HttpResponse.json([])),
  http.get('*/api/lessons/:id/known_grammar', () => HttpResponse.json([])),
  http.put('*/api/lessons/:id/progress', () =>
    HttpResponse.json({ status: 'started', last_step: null }),
  ),
  http.get('*/api/settings', () => HttpResponse.json(makeSettings())),
  http.get('*/api/runs/:id/making', () =>
    HttpResponse.json(makeMaking({ article: null, drafts: [] })),
  ),
);

type Body = object | (() => object | null);

const isFactory = (body: Body): body is () => object | null => typeof body === 'function';

/** The value, as the type it must have. Fails the test if it is something else. */
export const instance = <T,>(value: unknown, type: new () => T): T => {
  if (value instanceof type) return value;
  throw new Error(`Expected ${type.name}`);
};

/** Answer GET requests to an API path, such as /lessons/today. */
export const answer = (path: string, body: Body): void => {
  server.use(http.get(`*/api${path}`, () => HttpResponse.json(isFactory(body) ? body() : body)));
};

/** Answer POST or PUT requests, and collect their bodies. */
export const accept = (method: 'post' | 'put', path: string, body: object, status = 200) => {
  const received: unknown[] = [];
  server.use(
    http[method](`*/api${path}`, async ({ request }) => {
      received.push(await request.json());
      return HttpResponse.json(body, { status });
    }),
  );
  return received;
};

export const renderAt = (ui: ReactNode, url = '/') => {
  return render(<MemoryRouter initialEntries={[url]}>{ui}</MemoryRouter>);
};

/** jsdom has no matchMedia. The only query in use asks for the system's theme. */
class FakeThemeQuery extends EventTarget {
  matches = false;
}
let themeQuery = new FakeThemeQuery();

export const installThemeQuery = () => {
  themeQuery = new FakeThemeQuery();
  vi.stubGlobal('matchMedia', () => themeQuery);
};

export const setSystemTheme = (theme: Theme) => {
  themeQuery.matches = theme === 'dark';
  themeQuery.dispatchEvent(new Event('change'));
};

/** Stands in for the browser's EventSource. Tests send the events. */
export class FakeEventSource extends EventTarget {
  static readonly CONNECTING = 0;
  static readonly OPEN = 1;
  static readonly CLOSED = 2;
  static instances: FakeEventSource[] = [];
  readyState = FakeEventSource.OPEN;
  onerror: (() => void) | null = null;

  constructor(readonly url: string) {
    super();
    FakeEventSource.instances.push(this);
  }

  send(event: RunEvent): void {
    act(() => {
      this.dispatchEvent(new MessageEvent(event.type, { data: JSON.stringify(event) }));
    });
  }

  /** The server ended the stream. The browser reconnects, or stops after a 204. */
  drop(readyState: number): void {
    this.readyState = readyState;
    act(() => this.onerror?.());
  }

  close(): void {
    this.readyState = FakeEventSource.CLOSED;
  }
}

export const progress = (node: string, message: string, seq = 0): RunEvent => {
  return { seq, type: 'progress', node, message };
};

export const node = (name: string, state: 'started' | 'done', seq = 0): RunEvent => {
  return { seq, type: 'node', node: name, state };
};

export const token = (surface: string, reading: string | null, level: string | null): Token => {
  return {
    surface,
    dictionary_form: surface,
    reading: reading ?? surface,
    level,
    is_content_word: level !== null,
    part_of_speech: null,
    forms: [],
    endings: 0,
    is_potential_verb: false,
    ruby: [{ text: surface, reading }],
  };
};

export const makeSentences = (withAudio = true): Sentence[] => {
  return [
    {
      index: 1,
      ja: '会社が発表。',
      tokens: [
        token('会社', 'かいしゃ', 'N5'),
        token('が', null, null),
        token('発表', 'はっぴょう', 'N2'),
        token('。', null, null),
      ],
      en: 'The company made an announcement.',
      audio_url: withAudio ? '/api/audio/1.wav' : null,
      check_reading: false,
    },
    {
      index: 2,
      ja: '電車。',
      tokens: [token('電車', 'でんしゃ', 'N5'), token('。', null, null)],
      en: 'A train.',
      audio_url: withAudio ? '/api/audio/2.wav' : null,
      check_reading: true,
    },
  ];
};

export const makeLesson = (changes: Partial<TextLesson> = {}): TextLesson => {
  return {
    id: 'run1',
    article_id: 'wikinews:1',
    lesson_date: '2026-12-18',
    source: 'wikinews',
    title: '新しい電車',
    url: 'https://ja.wikinews.org/wiki/x',
    published_on: '2011-03-12',
    part: 1,
    parts_total: 1,
    target_level: 'N3',
    estimated_level: 'N3',
    harder_than_requested: false,
    length_off_target: false,
    generated_in_dev_mode: false,
    is_remake: false,
    newer_id: null,
    text: '会社が発表。電車。',
    source_text: '元の記事。',
    sentences: makeSentences(),
    glossary: [
      {
        word: '発表',
        reading: 'はっぴょう',
        level: 'N2',
        meaning: 'announcement',
        meaning_source: 'llm',
      },
    ],
    grammar_notes: [
      {
        sentence: 1,
        phrase: '会社が',
        pattern: '〜が',
        explanation: 'Marks the subject.',
        level: 'N5',
        examples: [],
      },
    ],
    attribution: 'Wikinews, CC BY 4.0. Adapted for language learners.',
    dictionary_credit: null,
    voice_credit: 'VOICEVOX:剣崎雌雄',
    progress: { status: 'new', last_step: null },
    rating: null,
    feedback: [],
    book: null,
    ...changes,
  };
};

export const makeBook = (changes: Partial<BookLesson> = {}): BookLesson => {
  return {
    ...makeLesson(),
    source: 'tadoku',
    title: '眠い町',
    url: 'https://tadoku.org/japanese/book/48397/',
    published_on: null,
    target_level: null,
    estimated_level: null,
    text: '',
    source_text: '',
    sentences: [],
    glossary: [],
    grammar_notes: [],
    attribution: 'NPO多言語多読, CC BY-NC-ND 4.0. Shown unmodified.',
    voice_credit: null,
    book: {
      level: 3,
      pdf_url: '/api/lessons/run1/book.pdf',
      audio_url: '/api/lessons/run1/book.mp3',
    },
    ...changes,
  };
};

export const makeSummary = (changes: Partial<LessonSummary> = {}): LessonSummary => {
  return {
    id: 'run1',
    article_id: 'wikinews:1',
    lesson_date: '2026-12-18',
    source: 'wikinews',
    title: '新しい電車',
    published_on: '2011-03-12',
    part: 1,
    parts_total: 1,
    target_level: 'N3',
    estimated_level: 'N3',
    book_level: null,
    harder_than_requested: false,
    length_off_target: false,
    generated_in_dev_mode: false,
    audio: 'all',
    status: 'new',
    is_remake: false,
    newer_id: null,
    ...changes,
  };
};

export const makeWord = (changes: Partial<SavedWord> = {}): SavedWord => {
  return {
    id: 1,
    word: '発表',
    reading: 'はっぴょう',
    meaning: 'announcement',
    meaning_source: 'llm',
    lesson_id: 'run1',
    lesson_title: '新しい電車',
    saved_at: '2026-12-18T09:00:00+00:00',
    ...changes,
  };
};

export const makeKnownWord = (changes: Partial<KnownWord> = {}): KnownWord => {
  return {
    id: 1,
    word: '発表',
    reading: 'はっぴょう',
    meaning: 'announcement',
    meaning_source: 'llm',
    lesson_id: 'run1',
    lesson_title: '新しい電車',
    known_at: '2026-12-18T09:00:00+00:00',
    ...changes,
  };
};

export const makeKnownGrammar = (changes: Partial<KnownGrammar> = {}): KnownGrammar => {
  return {
    id: 1,
    pattern: '〜によると',
    lesson_id: 'run1',
    lesson_title: '新しい電車',
    known_at: '2026-12-18T09:00:00+00:00',
    ...changes,
  };
};

// The states of makeRun.
export const READY = {
  status: 'ready',
  active: false,
  resumable: false,
  resets_at: null,
} satisfies RunState;
export const RUNNING = {
  status: 'running',
  active: true,
  resumable: false,
  resets_at: null,
} satisfies RunState;

export const stopped = (status: 'failed' | 'interrupted', resumable = true) => {
  return { status, active: false, resumable, resets_at: null } satisfies RunState;
};

export const paused = (resets_at: string) => {
  return { status: 'paused_quota', active: false, resumable: true, resets_at } satisfies RunState;
};

export const pausedSpending = (resets_at: string) => {
  return { ...paused(resets_at), status: 'paused_spending' } satisfies RunState;
};

type RunChanges = Partial<
  Pick<
    Run,
    | 'id'
    | 'source'
    | 'target_level'
    | 'error'
    | 'trace_url'
    | 'is_remake'
    | 'remade_from_id'
    | 'remade_from_date'
  >
>;

export const makeRun = <S extends RunState>(state: S, changes: RunChanges = {}) => {
  return {
    id: 'run1',
    source: 'wikinews',
    lesson_date: '2026-12-18',
    target_level: 'N3',
    mode: 'main',
    error: null,
    trace_url: null,
    is_remake: false,
    remade_from_id: null,
    remade_from_date: null,
    started_at: '2026-12-18T07:00:00Z',
    updated_at: '2026-12-18T07:03:00Z',
    ...changes,
    ...state,
  };
};

export const makeRemakeOptions = (changes: Partial<RemakeOptions> = {}): RemakeOptions => {
  const lite = { simplifier: 'small', grammar_check: 'medium', fidelity_check: 'small' };
  return {
    level: 'N3',
    levels: ['N4', 'N3', 'N2', 'N1'],
    made_with_profile: 'lite',
    made_with: { ...lite, translator: 'old' },
    profile: 'lite',
    profiles: [
      {
        profile: 'main',
        models: {
          simplifier: 'large',
          grammar_check: 'large',
          fidelity_check: 'large',
          translator: 'large',
        },
        error: null,
      },
      { profile: 'lite', models: { ...lite, translator: 'small' }, error: null },
    ],
    ...changes,
  };
};

export const makeStatus = (changes: Partial<AppStatus> = {}): AppStatus => {
  return {
    setup: { state: 'idle', message: null, missing: [] },
    llm_ready: true,
    llm_error: null,
    profile: 'main',
    tracing: false,
    schedule: false,
    ...changes,
  };
};

export const makeSettings = (changes: Partial<Settings> = {}): Settings => {
  return {
    level: 'N3',
    levels: ['N4', 'N3', 'N2', 'N1'],
    default_level: 'N3',
    voice: {
      speaker: 21,
      credit: 'VOICEVOX:剣崎雌雄',
      available: [
        { speaker: 21, character: '剣崎雌雄', style: 'ノーマル' },
        { speaker: 3, character: 'ずんだもん', style: 'ノーマル' },
      ],
    },
    exclude: ['sexual_content', 'graphic_self_harm'],
    exclude_options: ['sexual_content', 'graphic_self_harm'],
    profile: 'main',
    budget: [
      {
        model: 'gemini-4-hydrogen',
        steps: ['simplifier', 'fidelity_check'],
        used: 4,
        limit: 20,
        remaining: 16,
      },
    ],
    budget_resets_at: '2026-12-19T08:00:00Z',
    spending: { spent: 1.25, limit: 5, resets_at: '2027-01-01T08:00:00Z' },
    schedule: false,
    ...changes,
  };
};

export const makeGrade = (changes: Partial<GradeReport> = {}): GradeReport => {
  return {
    passed: true,
    stage: 'llm',
    estimated_level: 'N3',
    coverage: 0.94,
    length_ratio: 0.8,
    length_band: [0.7, 0.85],
    unlisted_share: 0.1,
    max_unlisted_share: 0.15,
    words_above: [],
    known_words: [],
    offending_words: [],
    offending_grammar: [],
    next_level_grammar: [],
    known_grammar: [],
    unlisted_words: [],
    hard_unlisted_words: [],
    problems: [],
    length_note: null,
    warnings: [],
    ...changes,
  };
};

export const makeDraft = (changes: Partial<Draft> = {}): Draft => {
  const index = changes.index ?? 1;
  return {
    index,
    text: `下書き${index}。`,
    length_ratio: 0.8,
    topic_words: [],
    verdict: 'passed',
    grade: makeGrade(),
    facts: { draft: index, passed: true, numbers: [], names: [], problems: [] },
    fidelity: { draft: index, passed: true, issues: [], problems: [] },
    chosen: true,
    ...changes,
  };
};

export const makeCall = (changes: Partial<LLMCall> = {}): LLMCall => {
  return {
    created_at: '2026-12-18T07:00:00Z',
    node: 'simplifier',
    purpose: 'call',
    role: 'main',
    model: 'gemini-4-hydrogen',
    mode: 'main',
    outcome: 'ok',
    error: null,
    input_tokens: 100,
    output_tokens: 50,
    duration_ms: 1500,
    draft: null,
    ...changes,
  };
};

export const makeMaking = (changes: Partial<Making> = {}): Making => {
  return {
    run: makeRun(READY),
    lesson_id: 'run1',
    article: {
      id: 'a1',
      title: '新しい電車',
      author: 'Wikinews contributors',
      url: 'https://ja.wikinews.org/wiki/x',
      published_on: '2011-03-12',
      licence: 'CC-BY-4.0',
      content_tags: ['trains'],
    },
    curator_reason: 'A clear single story.',
    part: 1,
    parts_total: 1,
    source_text: '元の記事。',
    next_node: null,
    drafts: [makeDraft()],
    max_drafts: 3,
    llm_calls: [makeCall()],
    ...changes,
  };
};
