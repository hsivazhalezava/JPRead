// Match the Pydantic models in backend/digest/api/schemas.py, models.py and graph/history.py.

export type Level = 'N4' | 'N3' | 'N2' | 'N1';
export const Source = {
  WIKINEWS: 'wikinews',
  SCP_JP: 'scp_jp',
  TADOKU: 'tadoku',
  PASTE: 'paste',
} as const;
export type Source = (typeof Source)[keyof typeof Source];
/** Which models are used, from config.yaml. */
export type Profile = 'main' | 'lite';

export interface RubySpan {
  text: string;
  reading: string | null;
}

export interface Token {
  surface: string;
  dictionary_form: string;
  reading: string;
  level: string | null;
  is_content_word: boolean; // false for particles, names and numbers
  part_of_speech: string | null; // null for punctuation and symbols
  forms: string[]; // of the word that starts here, such as passive, past
  endings: number; // how many of the next tokens belong to that word
  is_potential_verb: boolean; // the dictionary form is itself a potential: 読める
  ruby: RubySpan[];
}

export interface Sentence {
  index: number;
  ja: string;
  tokens: Token[];
  en: string | null;
  audio_url: string | null;
  check_reading: boolean;
}

export type MeaningSource = 'llm' | 'jmdict' | 'jmdict_parts';

export interface GlossaryItem {
  word: string;
  reading: string;
  level: string | null;
  meaning: string | null;
  meaning_source: MeaningSource | null;
}

export interface Meaning {
  word: string;
  reading: string;
  meaning: string | null;
  meaning_source: 'jmdict' | 'jmdict_parts' | null;
}

/** Written by a model, not from the text. */
export interface GrammarExample {
  ja: string;
  phrase: string;
  en: string;
  tokens: Token[];
}

export interface GrammarNote {
  sentence: number;
  phrase: string;
  pattern: string;
  explanation: string;
  level: string | null; // an estimate. null if the model gave none
  examples: GrammarExample[];
}

/** The files of a Tadoku lesson, shown as they are. */
export interface Book {
  level: number; // Tadoku's own level, 0 to 5
  pdf_url: string;
  audio_url: string;
}

export type LessonStep = 'listen' | 'read' | 'translate';
export type LessonStatus = 'new' | 'started' | 'done';

export interface Progress {
  status: LessonStatus;
  last_step: LessonStep | null;
}

export interface ProgressChange {
  step?: LessonStep;
  finished?: true;
}

export type Rating = 'too_easy' | 'right' | 'too_hard';

/** The coach on a translation: loose passes with a warning, too_far and wrong fail. */
export type CoachVerdict = 'right' | 'loose' | 'too_far' | 'wrong';

/** The coach's answer to a translation, with the translation it is about. */
export interface SentenceFeedback {
  sentence: number; // its index
  translation: string;
  verdict: CoachVerdict;
  comment: string;
}

/** What a saved and a known word have in common. */
export interface WordEntry {
  id: number;
  word: string;
  reading: string;
  meaning: string | null;
  meaning_source: MeaningSource | null;
  lesson_id: string | null; // null once that lesson is deleted
  lesson_title: string | null;
}

export interface SavedWord extends WordEntry {
  saved_at: string;
}

/** A word the learner knows. Later lessons do not count it as hard. */
export interface KnownWord extends WordEntry {
  known_at: string;
}

/** A grammar pattern the learner knows. */
export interface KnownGrammar {
  id: number;
  pattern: string;
  lesson_id: string | null; // null once that lesson is deleted
  lesson_title: string | null;
  known_at: string;
}

/** A note of a lesson that the learner knows, also in another spelling. */
export interface KnownNote {
  pattern: string;
  known_ids: number[]; // the known patterns that match it
}

export interface LessonSummary {
  id: string;
  article_id: string; // the same for all parts of one text, and for all versions of a part
  lesson_date: string;
  source: Source;
  title: string;
  published_on: string | null;
  part: number;
  parts_total: number;
  target_level: string | null; // null for a Tadoku book, which has book_level
  estimated_level: string | null;
  book_level: number | null;
  harder_than_requested: boolean;
  length_off_target: boolean;
  generated_in_dev_mode: boolean;
  audio: 'all' | 'some' | 'none'; // how many sentences have audio, or the book
  status: LessonStatus;
  is_remake: boolean;
  newer_id: string | null; // the lesson that replaced it. null if it is not outdated
}

interface LessonInfo extends Omit<
  LessonSummary,
  'audio' | 'status' | 'target_level' | 'book_level'
> {
  url: string | null;
  text: string;
  source_text: string;
  sentences: Sentence[];
  glossary: GlossaryItem[];
  grammar_notes: GrammarNote[];
  attribution: string;
  dictionary_credit: string | null;
  voice_credit: string | null;
  progress: Progress;
  rating: Rating | null;
  feedback: SentenceFeedback[];
}

/** A text made for the learner's level. */
export interface TextLesson extends LessonInfo {
  target_level: string;
  book: null;
}

/** A Tadoku book. It has no text, sentences or glossary. */
export interface BookLesson extends LessonInfo {
  target_level: null;
  book: Book;
}

export type Lesson = TextLesson | BookLesson;

interface RunInfo {
  id: string;
  source: string;
  lesson_date: string;
  target_level: string;
  mode: string;
  error: string | null;
  trace_url: string | null;
  is_remake: boolean;
  remade_from_id: string | null; // the lesson. null also if it was deleted
  remade_from_date: string | null; // lesson_date of that lesson
  started_at: string;
  updated_at: string;
}

/** The combinations run_out in backend/digest/api/jobs.py can return. */
export type RunState =
  | { status: 'running'; active: true; resumable: false; resets_at: null }
  | { status: 'ready'; active: false; resumable: false; resets_at: null }
  | {
      status: 'paused_quota' | 'paused_spending';
      active: false;
      resumable: boolean;
      resets_at: string;
    }
  | { status: 'failed' | 'interrupted'; active: false; resumable: boolean; resets_at: null };

export type Run = RunInfo & RunState;
export type RunStatus = Run['status'];
export const RunStatus = {
  RUNNING: 'running',
  READY: 'ready',
  PAUSED_QUOTA: 'paused_quota',
  PAUSED_SPENDING: 'paused_spending',
  FAILED: 'failed',
  INTERRUPTED: 'interrupted',
} as const;
/** Stopped without a lesson. */
export type UnfinishedRun = Exclude<Run, { status: 'running' | 'ready' }>;

export interface UnfinishedLesson {
  run: UnfinishedRun;
  title: string | null; // null if it has not picked an article
  can_continue: boolean; // false also if its article was given up on
}

export interface Today {
  date: string;
  lesson: Lesson | null;
  run: Run | null;
}

/** Sources a lesson can be made from. */
export const RUN_SOURCES = [Source.WIKINEWS, Source.SCP_JP, Source.TADOKU, Source.PASTE] as const;
export type RunSource = (typeof RUN_SOURCES)[number];

/** The pasted text that the next lesson from this source uses. */
export interface NextPasted {
  title: string;
  part: number;
  parts_total: number | null; // null until its first lesson is made
}

export interface RunRequest {
  resume_run_id?: string;
  new_run?: boolean;
  source?: RunSource; // of a new run
  remake_lesson_id?: string; // makes this lesson again, in a new run
  level?: Level; // of a remake
  profile?: Profile; // of a remake
}

export interface RemakeProfile {
  profile: Profile;
  models: Record<string, string>; // model id by step, as a remake started now would use them
  error: string | null; // why it cannot be used
}

/** What a remake of a lesson can use, and what the lesson was made with. */
export interface RemakeOptions {
  level: Level; // the target of the lesson
  levels: Level[];
  made_with_profile: Profile;
  made_with: Record<string, string>; // model id by step. Empty if it is not known
  profile: Profile; // the one in use
  profiles: RemakeProfile[];
}

export interface RunStarted {
  id: string;
  resumed: boolean;
}

/** A step of the graph (backend/digest/graph/build.py) started or is done. */
export interface NodeEvent {
  seq: number;
  type: 'node';
  node: string;
  state: 'started' | 'done';
}

export interface ProgressEvent {
  seq: number;
  type: 'progress';
  node: string | null;
  message: string;
}

export interface StatusEvent {
  seq: number;
  type: 'status';
  status: RunStatus;
  error: string | null;
  resets_at: string | null;
}

export type RunEvent = NodeEvent | ProgressEvent | StatusEvent;

export interface OffendingWord {
  word: string;
  surface: string;
  level: string;
  count: number;
  reason: 'two_or_more_above' | 'next_level_over_limit';
}

export interface HardWord {
  word: string;
  surface: string;
  level: string;
  steps: number; // levels above the target
  topic: boolean; // kept on purpose, so it does not count against the limits
}

/** Would count as hard, but the learner knows it. */
export interface KnownHardWord {
  word: string;
  surface: string;
  level: string | null; // null if it is not in the JLPT list
}

export interface GrammarIssue {
  phrase: string;
  pattern: string;
  level: string;
  suggestion: string;
}

export interface GradeReport {
  passed: boolean;
  stage: 'code' | 'llm';
  estimated_level: string | null;
  coverage: number;
  length_ratio: number;
  length_band: [number, number];
  unlisted_share: number;
  max_unlisted_share: number;
  words_above: HardWord[]; // also those within the limits
  known_words: KnownHardWord[]; // above the target or unlisted, but not counted
  offending_words: OffendingWord[];
  offending_grammar: GrammarIssue[];
  next_level_grammar: GrammarIssue[]; // one level above the target, within the limit
  known_grammar: GrammarIssue[]; // above the target, but not counted
  unlisted_words: string[];
  hard_unlisted_words: string[];
  problems: string[];
  length_note: string | null;
  warnings: string[];
}

export interface FactReport {
  draft: number;
  passed: boolean;
  numbers: string[];
  names: string[];
  problems: string[];
}

export interface FidelityIssue {
  kind: string;
  source_quote: string;
  draft_quote: string;
  explanation: string;
  severity: 'major' | 'minor';
}

export interface FidelityReport {
  draft: number;
  passed: boolean;
  issues: FidelityIssue[];
  problems: string[];
}

export interface Draft {
  index: number;
  text: string;
  length_ratio: number;
  topic_words: string[];
  verdict: string | null;
  grade: GradeReport | null;
  facts: FactReport | null;
  fidelity: FidelityReport | null;
  chosen: boolean;
}

export interface LLMCall {
  created_at: string;
  node: string;
  purpose: string;
  role: string;
  model: string;
  mode: string;
  outcome: string;
  error: string | null;
  input_tokens: number | null;
  output_tokens: number | null;
  duration_ms: number | null;
  draft: number | null; // that it was about. null also if that is not known
}

export interface MakingArticle {
  id: string;
  title: string;
  author: string;
  url: string | null;
  published_on: string | null;
  licence: string;
  content_tags: string[];
}

export interface Making {
  run: Run;
  lesson_id: string | null;
  article: MakingArticle | null;
  curator_reason: string | null;
  part: number | null;
  parts_total: number | null;
  source_text: string | null;
  next_node: string | null; // where an unfinished run is or stopped, null once the graph has ended
  drafts: Draft[];
  max_drafts: number; // the limit now
  llm_calls: LLMCall[];
}

export interface Voice {
  speaker: number;
  character: string;
  style: string;
}

export interface BudgetUsage {
  model: string;
  steps: string[]; // that use the model now
  used: number;
  limit: number;
  remaining: number;
}

/** What the AI requests of this month cost, in EUR. */
export interface Spending {
  spent: number;
  limit: number;
  resets_at: string;
}

export type Exclusion = 'sexual_content' | 'graphic_self_harm';

export interface Settings {
  level: Level;
  levels: Level[];
  default_level: string;
  voice: { speaker: number; credit: string | null; available: Voice[] };
  exclude: Exclusion[]; // topics left out of lessons
  exclude_options: Exclusion[];
  profile: Profile;
  budget: BudgetUsage[];
  budget_resets_at: string;
  spending: Spending;
  schedule: boolean;
}

export interface SettingsChange {
  level?: Level;
  speaker?: number;
  exclude?: Exclusion[]; // the whole list
  monthly_eur?: number;
}

export type SetupItem = 'wikinews' | 'scp' | 'jmdict' | 'word_list';

export interface AppStatus {
  setup: {
    state: 'idle' | 'running' | 'done' | 'failed';
    message: string | null;
    missing: SetupItem[];
  };
  llm_ready: boolean;
  llm_error: string | null;
  profile: Profile;
  tracing: boolean;
  schedule: boolean;
}
