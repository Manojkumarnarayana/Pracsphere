export type LessonKind = "article" | "video" | "document" | "image" | "knowledge" | "quiz" | "assignment";
/** One progress status for every screen (backend services/progress.py). */
export type CourseStatus = "not_enrolled" | "not_started" | "in_progress" | "completed";
/** Learner-facing assignment states: Not submitted, Awaiting review, Changes requested, Approved. */
export type AssignmentState = "not_submitted" | "submitted" | "changes_requested" | "approved";

/** Catalogue grouping (backend services/catalogue.py): Functional and Technical tracks with fixed categories. */
export type Track = "functional" | "technical";
export interface TrackInfo { key: Track; label: string; categories: { key: string; label: string }[] }

export interface CourseCard {
  id: string;
  /** Readable link name, unique in the firm (backend services/slugs.py); the id when a course has none. */
  slug: string;
  track: Track;
  category: string;
  category_label: string;
  library_key: string;
  title: string;
  summary: string;
  tags: string[];
  cover: string;
  level: "beginner" | "intermediate" | "advanced";
  kind: "training" | "documentation";
  visibility: "firm" | "members";
  enroll_policy: "open" | "invite";
  certificate: boolean;
  published: boolean;
  responsible_name: string;
  lessons: number;
  duration_min: number;
  attendees: number;
  enrolled: boolean;
  status: CourseStatus;
  status_label: string;
  started: boolean;
  done: number;
  completed: boolean;
  completed_at: string | null;
  due_on: string | null;
  updated_at: string;
}

export interface LessonRow {
  id: string;
  /** Readable link name, unique in the course. */
  slug: string;
  title: string;
  kind: LessonKind;
  duration_min: number;
  is_preview: boolean;
  published: boolean;
  has_quiz: boolean;
  questions: number;
  done: boolean;
  points: number;
  section_id: string | null;
  counts: boolean;
  required?: boolean;
  assignment_state?: AssignmentState | null;
  due_on?: string | null;
  overdue?: boolean;
}

export interface OutlineSection { section_id: string | null; title: string; lessons: LessonRow[] }

export interface CourseDetail extends CourseCard {
  description: string;
  can_edit: boolean;
  can_join: boolean;
  created_by_name: string;
  points: number;
  outline: OutlineSection[];
  last_lesson_id: string;
  enrolled_at: string | null;
  advice: { course_id: string; title: string; path_title: string }[];
}

export interface FileRef { id: string; name: string; size: number; content_type: string; url: string; created_at?: string }

export interface SubmissionOut {
  id: string; version: number; status: Exclude<AssignmentState, "not_submitted">; status_label: string; note: string; files: FileRef[];
  submitted_at: string; reviewed_at: string | null; reviewer_name: string; feedback: string; checks: boolean[];
}

export interface AssignmentBlock {
  expected_output: string; required: boolean; skill: string; due_on: string | null; due_rule: "fixed" | "days" | null;
  due_days: number | null; fixed_due_on: string | null; overdue: boolean; reviewer_id: string; reviewer_name: string;
  checklist: string[]; samples: FileRef[]; state: AssignmentState; state_label: string; can_submit: boolean; next_action: string;
  draft_files: FileRef[]; submissions: SubmissionOut[]; can_review: boolean; pending_reviews: number;
}

export interface Answer { id: string; text: string; correct?: boolean; comment?: string }
export interface Question { id: string; question: string; answers: Answer[]; multiple?: boolean }

export interface LessonDetail {
  id: string;
  slug: string;
  course_id: string;
  course_slug: string;
  course_title: string;
  title: string;
  kind: LessonKind;
  section_id: string | null;
  body: string;
  url: string;
  embed_url: string | null;
  file: { id: string; name: string; size: number; content_type: string; url: string } | null;
  article: { id: string; title: string; icon: string; body: string; access: boolean; last_edited_at?: string; doc_type?: string;
    next_review_on?: string | null; review_owner_name?: string } | null;
  assignment?: AssignmentBlock;
  duration_min: number;
  is_preview: boolean;
  published: boolean;
  quiz: Question[];
  quiz_points: number[];
  can_edit: boolean;
  enrolled: boolean;
  progress: { done: boolean; quiz_attempts: number; quiz_passed: boolean; points: number };
}

export interface QuizResult {
  passed: boolean;
  all_correct: boolean;
  attempts: number;
  points_gained: number;
  results: { question_id: string; correct: boolean; comments: string[] }[];
  lesson: LessonDetail;
}

export const KIND_LABEL: Record<LessonKind, string> = {
  article: "Article", video: "Video", document: "Document", image: "Infographic", knowledge: "Knowledge article", quiz: "Quiz",
  assignment: "Assignment",
};

export interface QueueRow {
  id: string; learner_id: string; learner_name: string; course_id: string; course_title: string; lesson_id: string; lesson_title: string;
  version: number; submitted_at: string; status: AssignmentState; status_label: string; waiting_days: number | null; review_overdue: boolean;
  due_on: string | null; reviewer_name: string; reviewed_at: string | null;
}

export interface SubmissionDetail {
  submission: SubmissionOut; is_latest: boolean; learner_id: string; learner_name: string; course_id: string; course_title: string;
  lesson_id: string; lesson_title: string; instructions: string; expected_output: string; checklist: string[]; samples: FileRef[];
  skill: string; required: boolean; reviewer_name: string; due_on: string | null; overdue: boolean; review_overdue: boolean;
  history: SubmissionOut[]; can_decide: boolean; is_reviewer: boolean;
}

export interface Inbox {
  continue: { course_id: string; course_title: string; status: CourseStatus; status_label: string; done: number; total: number;
    lesson_id: string; lesson_title: string; action: string; link: string; due_on: string | null }[];
  due_this_week: { kind: "course" | "assignment"; course_id: string; course_title: string; title: string; due_on: string; overdue: boolean;
    state?: AssignmentState; state_label: string; link: string }[];
  changes_requested: { course_id: string; course_title: string; lesson_id: string; title: string; version: number; reviewer_name: string;
    feedback: string; reviewed_at: string | null; due_on: string | null; overdue: boolean; link: string }[];
  reviews: { rows: QueueRow[]; pending: number; overdue: number };
  paths: { id: string; title: string; completed: number; total: number; courses: { course_id: string; title: string; status: CourseStatus;
    status_label: string; done: number; total: number; due_on: string | null; prerequisite_id: string | null; prerequisite_title: string;
    prerequisite_done: boolean }[] }[];
  today: string;
}

export interface Notice { id: string; kind: string; title: string; link: string; created_at: string; read: boolean }

export const LEVEL_LABEL = { beginner: "Beginner", intermediate: "Intermediate", advanced: "Advanced" } as const;

/** One course of the built-in course library (GET /learning/library). */
export interface LibraryEntry {
  key: string;
  title: string;
  summary: string;
  track: Track;
  category: string;
  category_label: string;
  level: "beginner" | "intermediate" | "advanced";
  tags: string[];
  certificate: boolean;
  contents: number;
  duration_min: number;
  questions: number;
  loaded: boolean;
  course_id: string | null;
}
