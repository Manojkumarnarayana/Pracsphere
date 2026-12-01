"""Practical assignments: the learner uploads work and submits it, a reviewer requests changes or approves, the learner
resubmits; every version keeps its files and feedback. Also the reviewer queue, in-app notices and the My learning inbox.

Learner states: Not submitted, Awaiting review, Changes requested, Approved; overdue is shown beside the state.
Server rules (never only in the screen):
* only the learner (enrolled in the course) uploads and submits, and only when nothing is awaiting review or approved;
* the assignment's reviewer, or a manager or admin of PracAcademy, reviews; never the learner themselves
  (maker-checker, root Hard Rule 3); only the latest version, and only while it awaits review;
* asking for changes needs feedback; approving needs every checklist item ticked;
* files of a submission open only for the learner, the assignment's reviewer and managers/admins of the firm.
Approval marks the content done and re-checks completion, so a required assignment holds back completion and the
certificate until it is approved.
"""
from __future__ import annotations

import uuid
from datetime import timedelta
from typing import Literal

from fastapi import APIRouter, Depends, File, Query, Request, UploadFile
from fastapi.responses import Response
from pydantic import BaseModel, Field
from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from .. import audit
from ..auth import viewer
from ..database import get_db, utcnow
from ..deps import fail, tenant_of
from ..models import (Course, Enrollment, LearnerGroupMember, LearningNotice, LearningPath, Lesson, PathAssignment, PathCourse, StoredFile, Submission, User)
from ..services import progress as pg
from .knowledge import file_response, read_upload
from .learning import (_name, _progress_row, _uuid, can_edit, get_lesson, lesson_out, refresh_completion)

router = APIRouter(prefix="/learning", tags=["assignments"])

MAX_FILES = 20


class SubmitIn(BaseModel):
    note: str = Field("", max_length=5000)
    file_ids: list[str] = Field(default_factory=list, max_length=MAX_FILES)


class ReviewIn(BaseModel):
    decision: Literal["approve", "request_changes"]
    feedback: str = Field("", max_length=10000)
    checks: list[bool] = Field(default_factory=list, max_length=30)


# ---------------------------------------------------------------- helpers
def can_review(user: User, ls: Lesson) -> bool:
    return can_edit(user) or (bool(ls.reviewer_id) and ls.reviewer_id == user.pracauth_user_id)


def can_view(user: User, sub: Submission, ls: Lesson) -> bool:
    return sub.user_id == user.pracauth_user_id or can_review(user, ls)


def _file(f: StoredFile) -> dict:
    url = f"/api/learning/{'files' if f.owner_kind == 'course' else 'submission-files'}/{f.id}"
    return {"id": str(f.id), "name": f.name, "size": f.size, "content_type": f.content_type, "url": url,
            "created_at": f.created_at.isoformat()}


def _files(db: Session, ids: list[str]) -> list[dict]:
    out = []
    for fid in ids or []:
        try:
            f = db.get(StoredFile, uuid.UUID(fid))
        except ValueError:
            continue
        if f is not None:
            out.append(_file(f))
    return out


def _drafts(db: Session, ls: Lesson, user_id: str) -> list[StoredFile]:
    return list(db.scalars(select(StoredFile).where(StoredFile.owner_kind == "subdraft", StoredFile.owner_ref == str(ls.id),
                                                    StoredFile.uploaded_by_id == user_id).order_by(StoredFile.created_at)))


def _history(db: Session, ls: Lesson, user_id: str) -> list[Submission]:
    return list(db.scalars(select(Submission).where(Submission.lesson_id == ls.id, Submission.user_id == user_id)
                           .order_by(Submission.version.desc())))


def sub_out(db: Session, s: Submission) -> dict:
    return {"id": str(s.id), "version": s.version, "status": s.status, "status_label": pg.ASSIGNMENT_LABEL[s.status],
            "note": s.note, "files": _files(db, s.file_ids), "submitted_at": s.submitted_at.isoformat(),
            "reviewed_at": s.reviewed_at.isoformat() if s.reviewed_at else None, "reviewer_name": s.reviewer_name,
            "feedback": s.feedback, "checks": s.checks}


def _next_action(state: str, enrolled: bool) -> str:
    if not enrolled:
        return "Join the course to submit your work."
    return {"not_submitted": "Upload your work and submit it for review.",
            "submitted": "Wait for the reviewer. You will see their feedback here.",
            "changes_requested": "Read the feedback, upload the corrected work and resubmit.",
            "approved": "Approved. Nothing more to do."}[state]


def assignment_block(db: Session, ls: Lesson, c: Course, user: User, enr: Enrollment | None) -> dict:
    """What the learner (and an editor) sees on an assignment content."""
    history = _history(db, ls, user.pracauth_user_id)
    state = pg.assignment_state(history[0] if history else None)
    due = pg.due_for(ls, enr)
    reviewer = can_review(user, ls)
    pending = 0
    if reviewer:
        pending = sum(1 for s in _latest_for_lesson(db, ls) if s.status == "submitted" and s.user_id != user.pracauth_user_id)
    return {
        "expected_output": ls.expected_output, "required": ls.required,
        "approval_required": ls.approval_required, "skill": ls.skill or ls.title,
        "due_on": due.isoformat() if due else None, "due_rule": ("fixed" if ls.due_on else "days" if ls.due_days is not None else None),
        "due_days": ls.due_days, "fixed_due_on": ls.due_on.isoformat() if ls.due_on else None,
        "overdue": enr is not None and pg.is_overdue(due, state),
        "reviewer_id": ls.reviewer_id if can_edit(user) else "", "reviewer_name": ls.reviewer_name,
        "checklist": ls.checklist or [], "samples": _files(db, ls.sample_file_ids),
        "state": state, "state_label": pg.ASSIGNMENT_LABEL[state],
        "can_submit": enr is not None and state in ("not_submitted", "changes_requested"),
        "next_action": _next_action(state, enr is not None),
        "draft_files": [_file(f) for f in _drafts(db, ls, user.pracauth_user_id)] if enr is not None else [],
        "submissions": [sub_out(db, s) for s in history],
        "can_review": reviewer, "pending_reviews": pending,
    }


def _latest_for_lesson(db: Session, ls: Lesson) -> list[Submission]:
    latest: dict[str, Submission] = {}
    for s in db.scalars(select(Submission).where(Submission.lesson_id == ls.id).order_by(Submission.version)):
        latest[s.user_id] = s
    return list(latest.values())


def delete_submissions(db: Session, lesson_ids: list[uuid.UUID]) -> None:
    """Remove the submissions of contents being deleted, with their files and the learners' unsent uploads."""
    if not lesson_ids:
        return
    for s in db.scalars(select(Submission).where(Submission.lesson_id.in_(lesson_ids))):
        db.execute(delete(StoredFile).where(StoredFile.owner_kind == "submission", StoredFile.owner_ref == str(s.id)))
    db.execute(delete(StoredFile).where(StoredFile.owner_kind == "subdraft", StoredFile.owner_ref.in_([str(i) for i in lesson_ids])))
    db.execute(delete(Submission).where(Submission.lesson_id.in_(lesson_ids)))


def notify(db: Session, tenant: str, user_id: str, kind: str, title: str, link: str) -> None:
    if user_id:
        db.add(LearningNotice(tenant_id=tenant, user_id=user_id, kind=kind, title=title[:300], link=link[:300]))


def _assignment(db: Session, user: User, lesson_id: str) -> tuple[Lesson, Course, Enrollment]:
    ls, c, enr = get_lesson(db, user, lesson_id)
    if ls.kind != "assignment":
        raise fail(409, "not_assignment", "This content is not an assignment")
    if enr is None:
        raise fail(403, "not_enrolled", "Join the course to submit your work")
    return ls, c, enr


def _state_of(db: Session, ls: Lesson, user_id: str) -> tuple[str, Submission | None]:
    h = _history(db, ls, user_id)
    return pg.assignment_state(h[0] if h else None), (h[0] if h else None)


def _open_for_submitting(db: Session, ls: Lesson, user: User) -> Submission | None:
    state, last = _state_of(db, ls, user.pracauth_user_id)
    if state == "submitted":
        raise fail(409, "awaiting_review", "Your work is awaiting review. You can resubmit if changes are requested.")
    if state == "approved":
        raise fail(409, "already_approved", "This assignment is already approved")
    return last


# ---------------------------------------------------------------- learner: upload and submit
@router.post("/lessons/{lesson_id}/submission-files", status_code=201)
async def upload_work(lesson_id: str, file: UploadFile = File(...), user: User = Depends(viewer),
                      db: Session = Depends(get_db)) -> dict:
    ls, c, enr = _assignment(db, user, lesson_id)
    _open_for_submitting(db, ls, user)
    if len(_drafts(db, ls, user.pracauth_user_id)) >= MAX_FILES:
        raise fail(409, "too_many_files", f"Up to {MAX_FILES} files per submission")
    data = await read_upload(file)
    f = StoredFile(tenant_id=c.tenant_id, owner_kind="subdraft", owner_ref=str(ls.id), name=(file.filename or "file")[:255],
                   content_type=(file.content_type or "application/octet-stream")[:120], size=len(data), data=data,
                   uploaded_by_id=user.pracauth_user_id, uploaded_by_name=_name(user))
    db.add(f)
    pg.touch(enr)
    db.commit()
    return _file(f)


@router.delete("/submission-files/{file_id}", status_code=204)
def remove_upload(file_id: str, user: User = Depends(viewer), db: Session = Depends(get_db)) -> Response:
    f = db.get(StoredFile, _uuid(file_id, "File"))
    if f is None or f.owner_kind != "subdraft" or f.uploaded_by_id != user.pracauth_user_id or f.tenant_id != tenant_of(user):
        raise fail(404, "not_found", "File not found")  # submitted files are kept with their version
    db.delete(f)
    db.commit()
    return Response(status_code=204)


@router.get("/submission-files/{file_id}")
def open_work(file_id: str, download: bool = Query(False), user: User = Depends(viewer), db: Session = Depends(get_db)):
    f = db.get(StoredFile, _uuid(file_id, "File"))
    if f is None or f.tenant_id != tenant_of(user) or f.owner_kind not in ("subdraft", "submission"):
        raise fail(404, "not_found", "File not found")
    if f.owner_kind == "subdraft":
        if f.uploaded_by_id != user.pracauth_user_id:
            raise fail(404, "not_found", "File not found")
        return file_response(f, download)
    s = db.get(Submission, _uuid(f.owner_ref, "Submission"))
    ls = db.get(Lesson, s.lesson_id) if s is not None else None
    if s is None or ls is None or not can_view(user, s, ls):
        raise fail(404, "not_found", "File not found")  # 404, not 403: do not confirm another learner's file exists
    return file_response(f, download)


@router.post("/lessons/{lesson_id}/submissions", status_code=201)
def submit(lesson_id: str, body: SubmitIn, request: Request, user: User = Depends(viewer), db: Session = Depends(get_db)) -> dict:
    ls, c, enr = _assignment(db, user, lesson_id)
    if not ls.published:
        raise fail(409, "not_published", "This assignment is not published yet")
    last = _open_for_submitting(db, ls, user)
    drafts = {str(f.id): f for f in _drafts(db, ls, user.pracauth_user_id)}
    ids = body.file_ids or list(drafts)
    missing = [i for i in ids if i not in drafts]
    if missing:
        raise fail(422, "unknown_file", "Upload the files to this assignment first", missing)
    if not ids:
        raise fail(422, "files_required", "Upload at least one file of your work")
    s = Submission(tenant_id=c.tenant_id, course_id=c.id, lesson_id=ls.id, user_id=user.pracauth_user_id,
                   user_name=_name(user), version=(last.version + 1) if last else 1, note=body.note.strip(), file_ids=ids)
    db.add(s)
    db.flush()
    for i in ids:
        drafts[i].owner_kind, drafts[i].owner_ref = "submission", str(s.id)
    pg.touch(enr)
    if not ls.approval_required:  # counts once submitted: this may complete the course
        db.flush()
        refresh_completion(db, c, enr, user)
    link = f"/reviews/{s.id}"
    title = f"{_name(user)} submitted {ls.title} ({c.title})" + (f", version {s.version}" if s.version > 1 else "")
    reviewer = ls.reviewer_id if ls.reviewer_id and ls.reviewer_id != user.pracauth_user_id else c.responsible_id
    if reviewer != user.pracauth_user_id:
        notify(db, c.tenant_id, reviewer, "submission.new", title, link)
    audit.record(db, actor=user, action="assignment.submit", entity_type="course", entity_id=str(c.id), label=c.title,
                 summary=f"{ls.title}: version {s.version} submitted", request=request,
                 metadata={"lesson_id": str(ls.id), "submission_id": str(s.id)})
    db.commit()
    return lesson_out(db, ls, c, user, enr)


# ---------------------------------------------------------------- reviewer: queue, detail, decision
def _queue(db: Session, user: User, *, scope: str = "pending") -> list[dict]:
    tenant = tenant_of(user)
    manager_ = can_edit(user)
    q = select(Lesson).join(Course, Course.id == Lesson.course_id).where(Course.tenant_id == tenant, Lesson.kind == "assignment")
    if not manager_:
        q = q.where(Lesson.reviewer_id == user.pracauth_user_id)
    lessons = {ls.id: ls for ls in db.scalars(q)}
    if not lessons:
        return []
    courses = {c.id: c for c in db.scalars(select(Course).where(Course.id.in_({ls.course_id for ls in lessons.values()})))}
    latest: dict[tuple, Submission] = {}
    for s in db.scalars(select(Submission).where(Submission.lesson_id.in_(list(lessons)), Submission.tenant_id == tenant)
                        .order_by(Submission.version)):
        latest[(s.lesson_id, s.user_id)] = s
    rows = []
    now = utcnow()
    for s in latest.values():
        if s.user_id == user.pracauth_user_id:
            continue  # never your own work
        if scope == "pending" and s.status != "submitted":
            continue
        ls, c = lessons[s.lesson_id], courses[s.course_id]
        enr = db.scalars(select(Enrollment).where(Enrollment.course_id == c.id, Enrollment.user_id == s.user_id)).first()
        due = pg.due_for(ls, enr)
        rows.append({"id": str(s.id), "learner_id": s.user_id, "learner_name": s.user_name, "course_id": str(c.id),
                     "course_title": c.title, "lesson_id": str(ls.id), "lesson_title": ls.title, "version": s.version,
                     "submitted_at": s.submitted_at.isoformat(), "status": s.status, "status_label": pg.ASSIGNMENT_LABEL[s.status],
                     "waiting_days": (now - s.submitted_at).days if s.status == "submitted" else None,
                     "review_overdue": pg.review_overdue(s, now), "due_on": due.isoformat() if due else None,
                     "reviewer_name": ls.reviewer_name, "reviewed_at": s.reviewed_at.isoformat() if s.reviewed_at else None})
    rows.sort(key=lambda r: (r["status"] != "submitted", r["submitted_at"]))
    return rows


@router.get("/reviews")
def reviews(scope: Literal["pending", "all"] = "pending", user: User = Depends(viewer), db: Session = Depends(get_db)) -> dict:
    """Submissions this person may review: assignments where they are the reviewer, or every one for managers/admins."""
    rows = _queue(db, user, scope=scope)
    return {"rows": rows, "pending": sum(1 for r in rows if r["status"] == "submitted"),
            "overdue": sum(1 for r in rows if r["review_overdue"]), "review_sla_days": pg.REVIEW_SLA_DAYS}


def _get_sub(db: Session, user: User, sub_id: str) -> tuple[Submission, Lesson, Course]:
    s = db.get(Submission, _uuid(sub_id, "Submission"))
    if s is None or s.tenant_id != tenant_of(user):
        raise fail(404, "not_found", "Submission not found")
    ls, c = db.get(Lesson, s.lesson_id), db.get(Course, s.course_id)
    if ls is None or c is None or not can_view(user, s, ls):
        raise fail(404, "not_found", "Submission not found")
    return s, ls, c


def submission_detail(db: Session, s: Submission, ls: Lesson, c: Course, user: User) -> dict:
    history = _history(db, ls, s.user_id)
    enr = db.scalars(select(Enrollment).where(Enrollment.course_id == c.id, Enrollment.user_id == s.user_id)).first()
    due = pg.due_for(ls, enr)
    latest = history[0] if history else s
    reviewable = can_review(user, ls) and s.user_id != user.pracauth_user_id
    return {"submission": sub_out(db, s), "is_latest": latest.id == s.id,
            "learner_id": s.user_id, "learner_name": s.user_name, "course_id": str(c.id), "course_title": c.title,
            "lesson_id": str(ls.id), "lesson_title": ls.title, "instructions": ls.body, "expected_output": ls.expected_output,
            "checklist": ls.checklist or [], "samples": _files(db, ls.sample_file_ids), "skill": ls.skill or ls.title,
            "required": ls.required, "approval_required": ls.approval_required, "reviewer_name": ls.reviewer_name, "due_on": due.isoformat() if due else None,
            "overdue": pg.is_overdue(due, latest.status), "review_overdue": pg.review_overdue(latest),
            "history": [sub_out(db, x) for x in history],
            "can_decide": reviewable and latest.id == s.id and s.status == "submitted",
            "is_reviewer": reviewable}


@router.get("/submissions/{sub_id}")
def submission(sub_id: str, user: User = Depends(viewer), db: Session = Depends(get_db)) -> dict:
    s, ls, c = _get_sub(db, user, sub_id)
    return submission_detail(db, s, ls, c, user)


@router.post("/submissions/{sub_id}/review")
def review(sub_id: str, body: ReviewIn, request: Request, user: User = Depends(viewer), db: Session = Depends(get_db)) -> dict:
    s, ls, c = _get_sub(db, user, sub_id)
    if not can_review(user, ls):
        raise fail(403, "not_reviewer", "Only the assignment's reviewer or a manager can review it")
    if s.user_id == user.pracauth_user_id:
        raise fail(403, "own_work", "You cannot review your own work")
    history = _history(db, ls, s.user_id)
    if history[0].id != s.id or s.status != "submitted":
        raise fail(409, "not_awaiting_review", "Only the latest version awaiting review can be reviewed")
    feedback = body.feedback.strip()
    checklist = ls.checklist or []
    checks = (list(body.checks) + [False] * len(checklist))[:len(checklist)]
    if body.decision == "request_changes" and not feedback:
        raise fail(422, "feedback_required", "Say what needs to change")
    if body.decision == "approve" and not all(checks):
        raise fail(422, "checklist_incomplete", "Tick every item of the marking checklist to approve, or request changes")
    s.status = "approved" if body.decision == "approve" else "changes_requested"
    s.feedback, s.checks = feedback, checks
    s.reviewed_at, s.reviewer_id, s.reviewer_name = utcnow(), user.pracauth_user_id, _name(user)
    enr = db.scalars(select(Enrollment).where(Enrollment.course_id == c.id, Enrollment.user_id == s.user_id)).first()
    if enr is not None and body.decision == "approve":
        p = _progress_row(db, enr, ls)
        p.done, p.done_at = True, utcnow()
        db.flush()
        refresh_completion(db, c, enr, user)
    link = f"/courses/{c.id}/lessons/{ls.id}"
    if body.decision == "approve":
        notify(db, c.tenant_id, s.user_id, "submission.approved", f"{ls.title} approved by {_name(user)}", link)
    else:
        notify(db, c.tenant_id, s.user_id, "submission.changes", f"Changes requested on {ls.title} by {_name(user)}", link)
    audit.record(db, actor=user, action=f"assignment.{'approve' if body.decision == 'approve' else 'request_changes'}",
                 entity_type="course", entity_id=str(c.id), label=c.title,
                 summary=f"{ls.title}: version {s.version} of {s.user_name} {'approved' if body.decision == 'approve' else 'sent back'}",
                 request=request, metadata={"lesson_id": str(ls.id), "submission_id": str(s.id)})
    db.commit()
    return submission_detail(db, s, ls, c, user)


# ---------------------------------------------------------------- notices
@router.get("/notices")
def notices(user: User = Depends(viewer), db: Session = Depends(get_db)) -> dict:
    rows = list(db.scalars(select(LearningNotice).where(LearningNotice.tenant_id == tenant_of(user),
                                                        LearningNotice.user_id == user.pracauth_user_id)
                           .order_by(LearningNotice.created_at.desc()).limit(30)))
    return {"items": [{"id": str(n.id), "kind": n.kind, "title": n.title, "link": n.link, "created_at": n.created_at.isoformat(),
                       "read": n.read_at is not None} for n in rows],
            "unread": sum(1 for n in rows if n.read_at is None)}


@router.post("/notices/read-all")
def notices_read(user: User = Depends(viewer), db: Session = Depends(get_db)) -> dict:
    now = utcnow()
    for n in db.scalars(select(LearningNotice).where(LearningNotice.tenant_id == tenant_of(user),
                                                     LearningNotice.user_id == user.pracauth_user_id,
                                                     LearningNotice.read_at.is_(None))):
        n.read_at = now
    db.commit()
    return {"unread": 0}


# ---------------------------------------------------------------- My learning inbox
def my_paths(db: Session, user: User) -> list[dict]:
    groups = [m.group_id for m in db.scalars(select(LearnerGroupMember).where(LearnerGroupMember.user_id == user.pracauth_user_id))]
    if not groups:
        return []
    path_ids = {a.path_id for a in db.scalars(select(PathAssignment).where(PathAssignment.group_id.in_(groups)))}
    out = []
    for p in db.scalars(select(LearningPath).where(LearningPath.id.in_(path_ids or {uuid.uuid4()}),
                                                   LearningPath.tenant_id == tenant_of(user)).order_by(LearningPath.title)):
        items = []
        pcs = list(db.scalars(select(PathCourse).where(PathCourse.path_id == p.id).order_by(PathCourse.sequence)))
        titles = {pc.course_id: (db.get(Course, pc.course_id).title if db.get(Course, pc.course_id) else "") for pc in pcs}
        status_of: dict = {}
        for pc in pcs:
            c = db.get(Course, pc.course_id)
            if c is None:
                continue
            e = db.scalars(select(Enrollment).where(Enrollment.course_id == c.id, Enrollment.user_id == user.pracauth_user_id)).first()
            st = pg.state(db, c, e)
            status_of[c.id] = st.status
            items.append({"course_id": str(c.id), "title": c.title, "status": st.status, "status_label": pg.STATUS_LABEL[st.status],
                          "done": st.done, "total": st.total, "due_on": e.due_on.isoformat() if e and e.due_on else None,
                          "prerequisite_id": str(pc.prerequisite_id) if pc.prerequisite_id else None,
                          "prerequisite_title": titles.get(pc.prerequisite_id, "") if pc.prerequisite_id else ""})
        for it in items:
            pre = it["prerequisite_id"]
            it["prerequisite_done"] = (not pre) or status_of.get(uuid.UUID(pre)) == "completed"
        out.append({"id": str(p.id), "title": p.title, "courses": items,
                    "completed": sum(1 for i in items if i["status"] == "completed"), "total": len(items)})
    return out


@router.get("/inbox")
def inbox(user: User = Depends(viewer), db: Session = Depends(get_db)) -> dict:
    """My learning: what to continue, what is due this week, what came back with changes, and reviews waiting for me."""
    today = pg.today()
    horizon = today + timedelta(days=7)
    cont, due, changes = [], [], []
    for e in db.scalars(select(Enrollment).where(Enrollment.user_id == user.pracauth_user_id, Enrollment.tenant_id == tenant_of(user))):
        c = db.get(Course, e.course_id)
        if c is None or (not c.published and not can_edit(user)):
            continue
        lessons = pg.published_lessons(db, c.id)
        st = pg.state(db, c, e, lessons)
        if st.status in ("not_started", "in_progress") and lessons:
            counted = [ls for ls in lessons if pg.counts(ls)] or lessons
            last = next((ls for ls in lessons if str(ls.id) == e.last_lesson_id and ls.id not in st.done_ids), None)
            nxt = last or next((ls for ls in counted if ls.id not in st.done_ids), None) or counted[0]
            cont.append({"course_id": str(c.id), "course_title": c.title, "status": st.status, "status_label": pg.STATUS_LABEL[st.status],
                         "done": st.done, "total": st.total, "lesson_id": str(nxt.id), "lesson_title": nxt.title,
                         "action": "Continue" if st.started else "Start",
                         "link": f"/courses/{c.id}/lessons/{nxt.id}", "due_on": e.due_on.isoformat() if e.due_on else None,
                         "_sort": (st.status != "in_progress", -(e.started_at or e.enrolled_at).timestamp())})
        if e.due_on and st.status != "completed" and e.due_on <= horizon:
            due.append({"kind": "course", "course_id": str(c.id), "course_title": c.title, "title": c.title,
                        "due_on": e.due_on.isoformat(), "overdue": e.due_on < today, "state_label": pg.STATUS_LABEL[st.status],
                        "link": f"/courses/{c.id}"})
        for ls in lessons:
            if ls.kind != "assignment":
                continue
            sub = st.submissions.get(ls.id)
            state = pg.assignment_state(sub)
            d = pg.due_for(ls, e)
            link = f"/courses/{c.id}/lessons/{ls.id}"
            if state in ("not_submitted", "changes_requested") and d and d <= horizon:
                due.append({"kind": "assignment", "course_id": str(c.id), "course_title": c.title, "title": ls.title,
                            "due_on": d.isoformat(), "overdue": d < today, "state": state,
                            "state_label": pg.ASSIGNMENT_LABEL[state], "link": link})
            if state == "changes_requested" and sub is not None:
                changes.append({"course_id": str(c.id), "course_title": c.title, "lesson_id": str(ls.id), "title": ls.title,
                                "version": sub.version, "reviewer_name": sub.reviewer_name, "feedback": sub.feedback,
                                "reviewed_at": sub.reviewed_at.isoformat() if sub.reviewed_at else None,
                                "due_on": d.isoformat() if d else None, "overdue": pg.is_overdue(d, state), "link": link})
    cont.sort(key=lambda r: r.pop("_sort"))
    due.sort(key=lambda r: r["due_on"])
    queue = _queue(db, user, scope="pending")
    return {"continue": cont, "due_this_week": due, "changes_requested": changes,
            "reviews": {"rows": queue, "pending": len(queue), "overdue": sum(1 for r in queue if r["review_overdue"])},
            "paths": my_paths(db, user), "today": today.isoformat()}
