"""eLearning tables (Odoo eLearning model): courses with sections and contents, quizzes, practical assignments,
enrolments and progress.

Contents are a checklist (root Hard Rule 3): every content can be opened and finished in any order; progress is
"n / total done". The only locks are on the action itself: a content with a quiz is done when its quiz is passed, and an
assignment is done when a reviewer other than the learner approves it (maker-checker).
"""
from __future__ import annotations

import uuid
from datetime import date, datetime

from sqlalchemy import JSON, Boolean, Date, ForeignKey, Integer, String, Text, UniqueConstraint, Uuid
from sqlalchemy.orm import Mapped, mapped_column

from ..database import Base, utcnow
from .base import Timestamps, UTCDateTime, UUIDPk


class Course(UUIDPk, Timestamps, Base):
    __tablename__ = "courses"
    tenant_id: Mapped[str] = mapped_column(String(64), default="", nullable=False, index=True)
    title: Mapped[str] = mapped_column(String(300), nullable=False)
    summary: Mapped[str] = mapped_column(String(500), default="", nullable=False)  # one line on the course card
    description: Mapped[str] = mapped_column(Text, default="", nullable=False)  # sanitised HTML
    tags: Mapped[list] = mapped_column(JSON, default=list, nullable=False)
    cover: Mapped[str] = mapped_column(String(40), default="", nullable=False)
    level: Mapped[str] = mapped_column(String(16), default="beginner", nullable=False)  # beginner|intermediate|advanced
    kind: Mapped[str] = mapped_column(String(16), default="training", nullable=False)  # training|documentation
    visibility: Mapped[str] = mapped_column(String(16), default="firm", nullable=False)  # firm|members (enrolled only)
    enroll_policy: Mapped[str] = mapped_column(String(16), default="open", nullable=False)  # open|invite
    certificate: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)  # certificate on completion
    published: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    responsible_id: Mapped[str] = mapped_column(String(64), default="", nullable=False)
    responsible_name: Mapped[str] = mapped_column(String(200), default="", nullable=False)
    created_by_name: Mapped[str] = mapped_column(String(200), default="", nullable=False)
    # Catalogue grouping (Sai, 2026-11-20): track functional|technical, category a key of services/catalogue.TRACKS.
    track: Mapped[str] = mapped_column(String(16), default="functional", nullable=False, index=True)
    category: Mapped[str] = mapped_column(String(40), default="", nullable=False)
    # Key of the built-in course library entry this course was loaded from ("" = written by the firm).
    library_key: Mapped[str] = mapped_column(String(80), default="", nullable=False, index=True)
    # readable link name, unique in the firm (services/slugs.py); set from the title on create, kept on rename
    slug: Mapped[str] = mapped_column(String(80), default="", nullable=False)

    __table_args__ = (UniqueConstraint("tenant_id", "slug", name="uq_course_slug"),)


class CourseSection(UUIDPk, Base):
    __tablename__ = "course_sections"
    course_id: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey("courses.id", ondelete="CASCADE"), nullable=False, index=True)
    title: Mapped[str] = mapped_column(String(300), nullable=False)
    sequence: Mapped[int] = mapped_column(Integer, default=0, nullable=False)


class Lesson(UUIDPk, Timestamps, Base):
    """A course content (Odoo "slide"). ``kind``: article (rich text), video (URL), document (PDF), image,
    knowledge (a Knowledge article of the firm, linked, never copied), quiz (questions only), assignment (practical
    work the learner uploads and a reviewer approves). Any content but an assignment can carry a quiz.

    Assignment fields: ``body`` holds the instructions; ``expected_output``, sample files (course files), a due date
    (fixed ``due_on`` or ``due_days`` after the learner's enrolment), the reviewer, the marking checklist, the skill it
    signs off, and ``required`` (course completion and the certificate wait for its approval)."""

    __tablename__ = "lessons"
    course_id: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey("courses.id", ondelete="CASCADE"), nullable=False, index=True)
    section_id: Mapped[uuid.UUID | None] = mapped_column(Uuid, ForeignKey("course_sections.id", ondelete="SET NULL"),
                                                         nullable=True)
    title: Mapped[str] = mapped_column(String(300), nullable=False)
    slug: Mapped[str] = mapped_column(String(80), default="", nullable=False)  # readable link name, unique in the course
    kind: Mapped[str] = mapped_column(String(16), default="article", nullable=False)
    body: Mapped[str] = mapped_column(Text, default="", nullable=False)  # article: sanitised HTML; others: description
    url: Mapped[str] = mapped_column(String(1000), default="", nullable=False)  # video
    file_id: Mapped[str] = mapped_column(String(64), default="", nullable=False)  # document / image (StoredFile)
    article_id: Mapped[str] = mapped_column(String(64), default="", nullable=False)  # knowledge
    duration_min: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    sequence: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    is_preview: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)  # open to people not enrolled
    published: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    # [{"id", "question", "answers": [{"id", "text", "correct", "comment"}]}]
    quiz: Mapped[list] = mapped_column(JSON, default=list, nullable=False)
    quiz_points: Mapped[list] = mapped_column(JSON, default=lambda: [10, 7, 5, 2], nullable=False)  # 1st, 2nd, 3rd, later
    # ---- assignment
    required: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)  # counts towards completion
    # required and approval_required: done when approved; required only: done once submitted (a review is optional)
    approval_required: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    expected_output: Mapped[str] = mapped_column(Text, default="", nullable=False)
    sample_file_ids: Mapped[list] = mapped_column(JSON, default=list, nullable=False)  # course StoredFile ids
    due_on: Mapped[date | None] = mapped_column(Date, nullable=True)
    due_days: Mapped[int | None] = mapped_column(Integer, nullable=True)  # days after the learner's enrolment
    reviewer_id: Mapped[str] = mapped_column(String(64), default="", nullable=False)  # PracAuth user id
    reviewer_name: Mapped[str] = mapped_column(String(200), default="", nullable=False)
    checklist: Mapped[list] = mapped_column(JSON, default=list, nullable=False)  # marking checklist, list of strings
    skill: Mapped[str] = mapped_column(String(200), default="", nullable=False)  # skill signed off on approval

    __table_args__ = (UniqueConstraint("course_id", "slug", name="uq_lesson_slug"),)


class Enrollment(UUIDPk, Base):
    __tablename__ = "enrollments"
    tenant_id: Mapped[str] = mapped_column(String(64), default="", nullable=False, index=True)
    course_id: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey("courses.id", ondelete="CASCADE"), nullable=False, index=True)
    user_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)  # PracAuth user id
    user_name: Mapped[str] = mapped_column(String(200), default="", nullable=False)
    enrolled_at: Mapped[datetime] = mapped_column(UTCDateTime, default=utcnow, nullable=False)
    invited_by_name: Mapped[str] = mapped_column(String(200), default="", nullable=False)  # empty = joined themselves
    completed_at: Mapped[datetime | None] = mapped_column(UTCDateTime, nullable=True)
    # the counted content ids (the course's requirements) when completed_at was stamped; completion is never undone
    completed_against: Mapped[list] = mapped_column(JSON, default=list, nullable=False)
    last_lesson_id: Mapped[str] = mapped_column(String(64), default="", nullable=False)
    # First learning activity (opened a content, quiz attempt, progress, submission). Null = not started; older rows
    # without it count as started when they have a last_lesson_id or progress rows (services/progress.py).
    started_at: Mapped[datetime | None] = mapped_column(UTCDateTime, nullable=True)
    due_on: Mapped[date | None] = mapped_column(Date, nullable=True)  # from a learning path's "complete within" days

    __table_args__ = (UniqueConstraint("course_id", "user_id", name="uq_enrollment"),)


class LessonProgress(UUIDPk, Base):
    __tablename__ = "lesson_progress"
    enrollment_id: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey("enrollments.id", ondelete="CASCADE"), nullable=False,
                                                     index=True)
    lesson_id: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey("lessons.id", ondelete="CASCADE"), nullable=False, index=True)
    done: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    done_at: Mapped[datetime | None] = mapped_column(UTCDateTime, nullable=True)
    quiz_attempts: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    quiz_passed: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    points: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    notes: Mapped[str] = mapped_column(Text, default="", nullable=False)

    __table_args__ = (UniqueConstraint("enrollment_id", "lesson_id", name="uq_lesson_progress"),)


class Submission(UUIDPk, Base):
    """One version of a learner's work on an assignment. A resubmission is a new row (version + 1); earlier versions keep
    their files and the reviewer's feedback. ``status``: submitted (awaiting review) | changes_requested | approved.
    Not tied to the enrolment row, so evidence of an approved skill survives a learner leaving and re-joining."""

    __tablename__ = "assignment_submissions"
    tenant_id: Mapped[str] = mapped_column(String(64), default="", nullable=False, index=True)
    course_id: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey("courses.id", ondelete="CASCADE"), nullable=False, index=True)
    lesson_id: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey("lessons.id", ondelete="CASCADE"), nullable=False, index=True)
    user_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)  # the learner
    user_name: Mapped[str] = mapped_column(String(200), default="", nullable=False)
    version: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    note: Mapped[str] = mapped_column(Text, default="", nullable=False)
    file_ids: Mapped[list] = mapped_column(JSON, default=list, nullable=False)  # StoredFile ids (owner_kind=submission)
    status: Mapped[str] = mapped_column(String(20), default="submitted", nullable=False, index=True)
    submitted_at: Mapped[datetime] = mapped_column(UTCDateTime, default=utcnow, nullable=False)
    reviewed_at: Mapped[datetime | None] = mapped_column(UTCDateTime, nullable=True)
    reviewer_id: Mapped[str] = mapped_column(String(64), default="", nullable=False)  # who reviewed this version
    reviewer_name: Mapped[str] = mapped_column(String(200), default="", nullable=False)
    feedback: Mapped[str] = mapped_column(Text, default="", nullable=False)
    checks: Mapped[list] = mapped_column(JSON, default=list, nullable=False)  # ticked checklist items (bools)

    __table_args__ = (UniqueConstraint("lesson_id", "user_id", "version", name="uq_submission_version"),)


class LearningNotice(UUIDPk, Base):
    """In-app notice for one person (new submission to review, changes requested, approved). PracHub's bell
    (contract 12) only carries its own register's due dates and has no API for apps, so PracAcademy keeps its own;
    deadlines are worked out live in My learning rather than stored."""

    __tablename__ = "learning_notices"
    tenant_id: Mapped[str] = mapped_column(String(64), default="", nullable=False, index=True)
    user_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    kind: Mapped[str] = mapped_column(String(40), nullable=False)  # submission.new | submission.changes | submission.approved
    title: Mapped[str] = mapped_column(String(300), nullable=False)
    link: Mapped[str] = mapped_column(String(300), default="", nullable=False)
    created_at: Mapped[datetime] = mapped_column(UTCDateTime, default=utcnow, nullable=False)
    read_at: Mapped[datetime | None] = mapped_column(UTCDateTime, nullable=True)


class LearnerGroup(UUIDPk, Timestamps, Base):
    """A team, role or onboarding batch that learning paths are assigned to. Kept in PracAcademy: PracAuth carries only
    the access level, and no other app publishes teams yet."""

    __tablename__ = "learner_groups"
    tenant_id: Mapped[str] = mapped_column(String(64), default="", nullable=False, index=True)
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    kind: Mapped[str] = mapped_column(String(16), default="team", nullable=False)  # team|role|batch
    description: Mapped[str] = mapped_column(String(500), default="", nullable=False)


class LearnerGroupMember(UUIDPk, Base):
    __tablename__ = "learner_group_members"
    group_id: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey("learner_groups.id", ondelete="CASCADE"), nullable=False,
                                                index=True)
    user_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    user_name: Mapped[str] = mapped_column(String(200), default="", nullable=False)
    added_at: Mapped[datetime] = mapped_column(UTCDateTime, default=utcnow, nullable=False)

    __table_args__ = (UniqueConstraint("group_id", "user_id", name="uq_group_member"),)


class LearningPath(UUIDPk, Timestamps, Base):
    """An ordered set of existing courses assigned to groups. Assigning enrols each member in each course once (the
    enrolment's unique key stops duplicates when a course reaches someone through several paths)."""

    __tablename__ = "learning_paths"
    tenant_id: Mapped[str] = mapped_column(String(64), default="", nullable=False, index=True)
    title: Mapped[str] = mapped_column(String(300), nullable=False)
    description: Mapped[str] = mapped_column(Text, default="", nullable=False)
    created_by_name: Mapped[str] = mapped_column(String(200), default="", nullable=False)


class PathCourse(UUIDPk, Base):
    __tablename__ = "path_courses"
    path_id: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey("learning_paths.id", ondelete="CASCADE"), nullable=False,
                                               index=True)
    course_id: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey("courses.id", ondelete="CASCADE"), nullable=False, index=True)
    sequence: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    # Advisory only (root Hard Rule 3): learners see "usually done after ...", nothing is locked.
    prerequisite_id: Mapped[uuid.UUID | None] = mapped_column(Uuid, nullable=True)
    due_days: Mapped[int | None] = mapped_column(Integer, nullable=True)  # complete within n days of enrolment

    __table_args__ = (UniqueConstraint("path_id", "course_id", name="uq_path_course"),)


class PathAssignment(UUIDPk, Base):
    __tablename__ = "path_assignments"
    path_id: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey("learning_paths.id", ondelete="CASCADE"), nullable=False,
                                               index=True)
    group_id: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey("learner_groups.id", ondelete="CASCADE"), nullable=False,
                                                index=True)
    assigned_at: Mapped[datetime] = mapped_column(UTCDateTime, default=utcnow, nullable=False)
    assigned_by_name: Mapped[str] = mapped_column(String(200), default="", nullable=False)

    __table_args__ = (UniqueConstraint("path_id", "group_id", name="uq_path_group"),)
