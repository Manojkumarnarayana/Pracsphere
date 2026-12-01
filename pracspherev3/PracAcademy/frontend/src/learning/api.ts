import { QueryClient, useQuery, useQueryClient } from "@tanstack/react-query";
import { AuditOutlined, FilePdfOutlined, FileTextOutlined, PictureOutlined, PlayCircleOutlined, QuestionCircleOutlined, ReadOutlined } from "@ant-design/icons";
import { createElement } from "react";

import { api } from "../api/client";
import type { CourseCard, CourseDetail, Inbox, LessonDetail, LessonKind, LibraryEntry, Notice, QueueRow, TrackInfo } from "./types";

export const lKeys = {
  courses: ["lr", "courses"] as const,
  course: (id: string) => ["lr", "course", id] as const,
  lesson: (id: string) => ["lr", "lesson", id] as const,
  /** A content opened from its readable link: the course and the content, each by link name or id. */
  lessonIn: (course: string, lesson: string) => ["lr", "lesson", course, lesson] as const,
  me: ["lr", "me"] as const,
  inbox: ["lr", "inbox"] as const,
  reviews: (scope: string) => ["lr", "reviews", scope] as const,
  notices: ["lr", "notices"] as const,
  library: ["lr", "library"] as const,
};

export const useCourses = () =>
  useQuery({ queryKey: lKeys.courses, queryFn: () => api<{ courses: CourseCard[]; can_edit: boolean; tracks: TrackInfo[] }>("/learning/courses") });
export const useLibrary = (enabled = true) =>
  useQuery({ queryKey: lKeys.library, enabled, queryFn: () => api<{ courses: LibraryEntry[]; tracks: TrackInfo[] }>("/learning/library") });

/** Category options of a track, for course forms. */
export const categoryOptions = (tracks: TrackInfo[] | undefined, track: string | undefined) =>
  [{ value: "", label: "Other" }, ...(tracks?.find((t) => t.key === track)?.categories ?? []).map((c) => ({ value: c.key, label: c.label }))];
export const useCourse = (id?: string) =>
  useQuery({ queryKey: lKeys.course(id ?? ""), queryFn: () => api<CourseDetail>(`/learning/courses/${id}`), enabled: !!id });
/** A content by its course and its own link name or id, as the address bar gives them (`/courses/:id/:lessonId`). */
export const useLessonIn = (course?: string, lesson?: string) =>
  useQuery({ queryKey: lKeys.lessonIn(course ?? "", lesson ?? ""), enabled: !!course && !!lesson,
    queryFn: () => api<LessonDetail>(`/learning/courses/${course}/lessons/${lesson}`) });

/** Put a content returned by the API into every cached copy of it, whichever link it was opened by. */
export function putLesson(qc: QueryClient, out: LessonDetail) {
  qc.setQueriesData<LessonDetail>({ queryKey: ["lr", "lesson"] }, (old) => (old && old.id === out.id ? out : old));
}
export const useMe = () =>
  useQuery({ queryKey: lKeys.me, queryFn: () => api<{ points: number; courses: number; completed: number; in_progress: number; rank: number | null }>("/learning/me") });

export const useInbox = () => useQuery({ queryKey: lKeys.inbox, queryFn: () => api<Inbox>("/learning/inbox") });
export const useReviews = (scope: "pending" | "all" = "pending") =>
  useQuery({ queryKey: lKeys.reviews(scope), queryFn: () => api<{ rows: QueueRow[]; pending: number; overdue: number; review_sla_days: number }>(`/learning/reviews?scope=${scope}`) });
export const useNotices = () =>
  useQuery({ queryKey: lKeys.notices, queryFn: () => api<{ items: Notice[]; unread: number }>("/learning/notices"), refetchInterval: 120_000 });

export function useLrRefresh() {
  const qc = useQueryClient();
  return (courseId?: string) => {
    void qc.invalidateQueries({ queryKey: lKeys.courses });
    void qc.invalidateQueries({ queryKey: lKeys.library });
    void qc.invalidateQueries({ queryKey: lKeys.me });
    void qc.invalidateQueries({ queryKey: lKeys.inbox });
    void qc.invalidateQueries({ queryKey: ["lr", "reviews"] });
    void qc.invalidateQueries({ queryKey: ["lr", "manager"] });
    // A course may be cached under its link name and its id, so every cached course is refreshed.
    if (courseId) void qc.invalidateQueries({ queryKey: ["lr", "course"] });
  };
}

const KIND_ICON = {
  article: FileTextOutlined, video: PlayCircleOutlined, document: FilePdfOutlined, image: PictureOutlined,
  knowledge: ReadOutlined, quiz: QuestionCircleOutlined, assignment: AuditOutlined,
};
export const kindIcon = (k: LessonKind) => createElement(KIND_ICON[k] ?? FileTextOutlined);
