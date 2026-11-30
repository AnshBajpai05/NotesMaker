export type ML = Record<string, string>;

export type Me = {
  id: string;
  role: "student" | "teacher" | "parent" | "principal";
  first_name: string;
  last_name: string;
  lang: string;
  relation?: string | null;
  persona?: string | null;
  names?: Record<string, string>;
  consent?: boolean | null;
  section?: { id: string; name: string; grade: number; lecture_langs: string[] } | null;
  school?: { id: string; name: string } | null;
  child?: { id: string; first_name: string; last_name: string; lang: string; consent: boolean } | null;
  children?: { id: string; first_name: string; parent_id: string; section: string | null }[];
  is_admin?: boolean;
  live_lecture?: { id: string; started_at: string; chapter_id: string | null } | null;
};

export type Persona = {
  id: string;
  persona: string;
  role: Me["role"];
  first_name: string;
  last_name: string;
  lang: string;
  relation?: string | null;
  child?: { id: string; first_name: string } | null;
};

export type TranscribeMeta = {
  provider: string;
  provider_latency_ms: number | null;
  roundtrip_ms: number;
  audio_ms: number;
  fallback_used: boolean;
  detected_language: string | null;
  language_requested: string[];
  quality_warning?: string | null;
};

export type Transcribed = {
  utterance_id: string;
  text: string;
  detected_language: string | null;
  provider: string;
  provider_latency_ms: number | null;
  roundtrip_ms: number;
  meta: TranscribeMeta;
};

export type Segment = {
  id: string;
  seq: number;
  offset_ms: number;
  duration_ms: number;
  text: string;
  status: "queued" | "done" | "failed";
  provider: string | null;
  provider_latency_ms: number | null;
  roundtrip_ms: number | null;
  detected_language: string | null;
  has_audio: boolean;
  error?: string | null;
};

export type Lecture = {
  id: string;
  status: "recording" | "processing" | "draft" | "published";
  section_id: string;
  section: { id: string; name: string; lecture_langs: string[] } | null;
  subject: string;
  chapter: { id: string; title: ML } | null;
  started_at: string;
  ended_at: string | null;
  published_at: string | null;
  outline: ML[];
  error: string | null;
  note: { id: string; status: string; version: number } | null;
  segments?: Segment[];
  catchup_done_at?: string | null;
  scheduled_end_at?: string | null;
  auto_publish?: boolean;
  slot_id?: string | null;
  date?: string | null;
};

export type SubjectInfo = { subject: string; subject_name: ML; color: string };
export type PortalSlot = SubjectInfo & {
  id: string; period: number; start: string; end: string; teacher: string | null; state: "live" | "done" | "upcoming";
  lecture?: { id: string; status: string; note_id: string | null };
};
export type PortalNote = SubjectInfo & {
  note_id: string; lecture_id: string; title: ML; chapter: { title: ML } | null; published_at: string; date: string | null;
  open_revise: number; points: number;
};
export type PortalHomework = SubjectInfo & { id: string; text: ML; due_date: string | null; source: string; state: "pending" | "overdue" | "done"; done_at: string | null };

export type NotePoint = {
  id: string;
  text: ML;
  concept_keys: string[];
  source_segments: string[];
  source_start_ms: number | null;
  source_end_ms: number | null;
  source_seq: number | null;
};

export type NotesDoc = {
  title: ML;
  sections: { heading: ML; points: NotePoint[] }[];
  formulas: { latex: string; spoken: ML; source_start_ms?: number | null; source_seq?: number | null }[];
  key_terms: { term: ML; definition: ML }[];
  homework: { present: boolean; text: ML };
  voice_summary_script: ML;
  parent_line: ML;
  langs: string[];
  chapter: { id: string; title: ML; textbook_pages?: string; board?: string; grade?: number } | null;
};

export type ReviseItem = {
  id: string;
  note_id: string | null;
  point_id: string | null;
  concept_id: string | null;
  source: string;
  title: ML;
  text: ML;
  created_at: string;
  resolved_at: string | null;
};

export type NoteView = {
  id: string;
  lecture_id: string;
  version: number;
  status: string;
  langs: string[];
  content: NotesDoc;
  published_at: string | null;
  created_at: string;
  lecture: { id: string; started_at: string; ended_at: string | null; subject: string };
  teacher: { first_name: string; last_name: string } | null;
  revise_items: ReviseItem[];
  llm_provider?: string | null;
};

export type Delivery = {
  id: string;
  kind: string;
  lang: string;
  title: ML;
  text: string;
  audio_url: string | null;
  tts_provider: string | null;
  lecture_id: string | null;
  ref_id: string | null;
  meta: Record<string, unknown>;
  created_at: string;
  opened_at: string | null;
};

export type QuizQuestion = {
  id: string;
  seq: number;
  concept_id: string | null;
  difficulty: string;
  prompt: ML;
  options: ML[];
  answer_index?: number;
  explanation?: ML;
};

export type QuizView = {
  id: string;
  title: ML;
  kind: string;
  status: string;
  langs: string[];
  request_text: string;
  questions: QuizQuestion[];
  attempt: { id: string; score: number; total: number; answers: { question_id: string; chosen_index: number; correct: boolean }[] } | null;
  attempts_count: number;
};

export type Concept = { id: string; key: string; name: ML; description: ML; ideas: { key: string; text: ML }[]; chapter_id?: string };

export type GradeResult = {
  attempt_id: string;
  hits: { key: string; label: ML; text: ML }[];
  misses: { key: string; label: ML; text: ML }[];
  misconceptions: { idea_key: string; said: string; why_wrong: ML }[];
  feedback: ML;
  follow_up_question: ML;
  feedback_audio_url: string | null;
  spoken_text: string;
  revise_items: { id: string; note_id: string | null; point_id: string | null; idea_key: string; text: ML }[];
  note_id: string | null;
  heard: string;
  meta: TranscribeMeta | null;
  parent_summary?: ML;
  question_for_child?: ML;
  parents_notified?: { parent_id: string; first_name: string; relation: string | null; lang: string }[];
};

export type Confusion = {
  minutes: { minute: number; count: number }[];
  total: number;
  max_minute: number;
  clusters: { id: string; start_ms: number; end_ms: number; count: number; summary: ML; simpler_explanation: ML; minute: number; label: ML; point_id: string | null }[];
  recent: { offset_ms: number; text: string }[];
};
