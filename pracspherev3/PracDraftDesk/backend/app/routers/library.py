"""Categories, templates and template versions (LIB, TPL)."""
from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from .. import audit
from ..auth import admin, viewer
from ..database import get_db, utcnow
from ..models import Category, Draft, Template, TemplateVersion, User, UserFavourite, UserRecentTemplate
from ..schemas import (CategoryIn, CategoryOut, CategoryPatch, PreviewIn, PreviewOut, TemplateDetail, TemplateIn,
                       TemplateOut, TemplatePatch, TemplateVersionOut, VersionIn)
from ..services import engine, tenant
from ..services.bindings import missing_required, ratio_warnings, render_context
from ..services.sanitize import clean
from .parties_util import resolve_parties

router = APIRouter()


def visible(model, user: User):  # noqa: ANN001, ANN201
    return or_(model.tenant_id.is_(None), model.tenant_id == user.tenant_id)


def get_template(db: Session, tid: uuid.UUID, user: User) -> Template:
    t = db.scalar(select(Template).where(Template.id == tid, visible(Template, user)))
    if t is None:
        raise HTTPException(404, {"code": "not_found", "message": "Template not found"})
    return t


def own_template(db: Session, tid: uuid.UUID, user: User) -> Template:
    t = get_template(db, tid, user)
    if t.tenant_id is None:
        raise HTTPException(409, {"code": "system_template", "message": "System templates are read-only; use Customise to copy it"})
    return t


def tpl_out(t: Template, cls=TemplateOut, fav: set | None = None, version: TemplateVersion | None = None,
            used: dict | None = None):  # noqa: ANN001, ANN201
    o = cls.model_validate(t)
    o.last_used_at = (used or {}).get(t.id)
    o.is_system = t.tenant_id is None
    o.category_code, o.category_name = t.category.code, t.category.name
    o.favourite = bool(fav and t.id in fav)
    if version is not None:
        o.current_version_no = version.version_no
        if isinstance(o, TemplateDetail):
            o.current_version = TemplateVersionOut.model_validate(version)
    return o


# ---------------- categories ----------------
@router.get("/categories", response_model=list[CategoryOut])
def list_categories(user: User = Depends(viewer), db: Session = Depends(get_db), include_hidden: bool = False):
    """Categories with active template counts. Categories the firm hid (LIB-05) are left out unless asked for."""
    hidden = tenant.hidden_ids(tenant.get(db, user.tenant_id))
    counts = dict(db.execute(select(Template.category_id, func.count()).where(visible(Template, user), Template.is_active)
                             .group_by(Template.category_id)).all())
    rows = db.scalars(select(Category).where(visible(Category, user)).order_by(Category.sort_order, Category.name)).all()
    out = []
    for c in rows:
        if str(c.id) in hidden and not include_hidden:
            continue
        o = CategoryOut.model_validate(c)
        o.is_system, o.template_count, o.is_hidden = c.tenant_id is None, counts.get(c.id, 0), str(c.id) in hidden
        out.append(o)
    return out


@router.post("/categories", response_model=CategoryOut, status_code=201)
def create_category(body: CategoryIn, request: Request, user: User = Depends(admin), db: Session = Depends(get_db)):
    if db.scalar(select(Category).where(visible(Category, user), Category.code == body.code)):
        raise HTTPException(409, {"code": "duplicate", "message": "A category with this code exists"})
    c = Category(tenant_id=user.tenant_id, sort_order=1000, **body.model_dump())
    db.add(c)
    db.flush()
    audit.record(db, actor=user, action="category.create", entity_type="category", entity_id=str(c.id), label=c.name,
                 request=request)
    db.commit()
    return CategoryOut.model_validate(c)


@router.patch("/categories/{cid}", response_model=CategoryOut)
def patch_category(cid: uuid.UUID, body: CategoryPatch, request: Request, user: User = Depends(admin),
                   db: Session = Depends(get_db)):
    """Tenant categories can be edited; system categories can only be hidden for this firm (LIB-05)."""
    c = db.scalar(select(Category).where(Category.id == cid, visible(Category, user)))
    if c is None:
        raise HTTPException(404, {"code": "not_found", "message": "Category not found"})
    data = body.model_dump(exclude_none=True)
    hide = data.pop("is_hidden", None)
    if c.tenant_id is None and data:
        raise HTTPException(409, {"code": "system_category", "message": "System categories can only be hidden or shown"})
    for k, v in data.items():
        setattr(c, k, v)
    ts = tenant.get(db, user.tenant_id)
    hidden = tenant.hidden_ids(ts)
    if hide is not None:
        hidden = (hidden | {str(c.id)}) if hide else (hidden - {str(c.id)})
        ts.hidden_category_ids, ts.updated_by = sorted(hidden), user.pracauth_user_id
        db.merge(ts)
    audit.record(db, actor=user, action="category.hide" if hide else ("category.show" if hide is False else "category.update"),
                 entity_type="category", entity_id=str(c.id), label=c.name, request=request, emit=False)
    db.commit()
    o = CategoryOut.model_validate(c)
    o.is_system, o.is_hidden = c.tenant_id is None, str(c.id) in hidden
    return o


# ---------------- templates ----------------
@router.get("/templates", response_model=list[TemplateOut])
def list_templates(user: User = Depends(viewer), db: Session = Depends(get_db), category: str | None = None,
                   q: str | None = None, active: bool | None = True, favourites: bool = False, recent: bool = False,
                   code: str | None = None, parent: uuid.UUID | None = None, include_hidden: bool = False):
    """Filters: category (id or code), q, active, favourites, recent (LIB-06, most recent first), code (deep links,
    GEN-01: the firm's own template wins over the system one with the same code), parent (sub-deeds, LIB-04)."""
    stmt = select(Template).join(Category).where(visible(Template, user))
    hidden = tenant.hidden_ids(tenant.get(db, user.tenant_id))
    if hidden and not include_hidden and not code:
        stmt = stmt.where(Template.category_id.not_in([uuid.UUID(h) for h in hidden]))
    if code:
        stmt = stmt.where(Template.code == code)
    if parent:
        stmt = stmt.where(Template.parent_template_id == parent)
    if category:
        try:
            stmt = stmt.where(Template.category_id == uuid.UUID(category))
        except ValueError:
            stmt = stmt.where(Category.code == category)
    if active is not None:
        stmt = stmt.where(Template.is_active == active)
    if q:
        like = f"%{q.strip().lower()}%"
        stmt = stmt.where(or_(func.lower(Template.title).like(like), func.lower(Template.sub_label).like(like),
                              func.lower(Category.name).like(like)))
    fav = set(db.scalars(select(UserFavourite.template_id).where(UserFavourite.user_id == user.pracauth_user_id)).all())
    if favourites:
        stmt = stmt.where(Template.id.in_(fav or {uuid.uuid4()}))
    used = dict(db.execute(select(UserRecentTemplate.template_id, UserRecentTemplate.used_at)
                           .where(UserRecentTemplate.user_id == user.pracauth_user_id)).all())
    if used:  # "Recently used" = a draft was created from it and that draft still exists (UAT 2026-11-03)
        live = set(db.scalars(select(Draft.template_id).where(
            Draft.tenant_id == user.tenant_id, Draft.prepared_by == user.pracauth_user_id, Draft.deleted_at.is_(None),
            Draft.template_id.in_(list(used)))).all())
        used = {k: v for k, v in used.items() if k in live}
    if recent:
        stmt = stmt.where(Template.id.in_(list(used) or [uuid.uuid4()]))
    rows = db.scalars(stmt.order_by(Category.sort_order, Template.sort_order, Template.title)).unique().all()
    if code:  # tenant copy first
        rows = sorted(rows, key=lambda t: t.tenant_id is None)
    if recent:
        rows = sorted(rows, key=lambda t: used[t.id], reverse=True)[:12]
    vers = {v.id: v for v in db.scalars(select(TemplateVersion).where(
        TemplateVersion.id.in_([t.current_version_id for t in rows if t.current_version_id]))).all()}
    return [tpl_out(t, fav=fav, version=vers.get(t.current_version_id), used=used) for t in rows]


@router.get("/templates/{tid}", response_model=TemplateDetail)
def template_detail(tid: uuid.UUID, user: User = Depends(viewer), db: Session = Depends(get_db)):
    t = get_template(db, tid, user)
    v = db.get(TemplateVersion, t.current_version_id) if t.current_version_id else None
    fav = set(db.scalars(select(UserFavourite.template_id).where(UserFavourite.user_id == user.pracauth_user_id)).all())
    o = tpl_out(t, TemplateDetail, fav, v)
    subs = db.scalars(select(Template).where(Template.parent_template_id == t.id, visible(Template, user), Template.is_active)
                      .order_by(Template.sort_order, Template.title)).unique().all()
    o.sub_deeds = [tpl_out(x, fav=fav) for x in subs]
    return o


def _check_parent(db: Session, user: User, t_id: uuid.UUID | None, parent_id: uuid.UUID | None, category_id: uuid.UUID) -> None:
    if parent_id is None:
        return
    p = db.scalar(select(Template).where(Template.id == parent_id, visible(Template, user)))
    if p is None or p.id == t_id or p.parent_template_id is not None or p.category_id != category_id:
        raise HTTPException(422, {"code": "bad_parent", "message": "The main type must be a top-level template in the same category"})


@router.post("/templates", response_model=TemplateDetail, status_code=201)
def create_template(body: TemplateIn, request: Request, user: User = Depends(admin), db: Session = Depends(get_db)):
    cat = db.scalar(select(Category).where(Category.id == body.category_id, visible(Category, user)))
    if cat is None:
        raise HTTPException(422, {"code": "unknown_category", "message": "Category not found"})
    if db.scalar(select(Template).where(Template.tenant_id == user.tenant_id, Template.code == body.code)):
        raise HTTPException(409, {"code": "duplicate", "message": "A template with this code exists"})
    _check_parent(db, user, None, body.parent_template_id, body.category_id)
    t = Template(tenant_id=user.tenant_id, created_by=user.pracauth_user_id, **body.model_dump())
    db.add(t)
    db.flush()
    v = TemplateVersion(template_id=t.id, version_no=1, status="draft", body_html="<p></p>",
                        metadata_profile=cat.metadata_profile)
    db.add(v)
    audit.record(db, actor=user, action="template.create", entity_type="template", entity_id=str(t.id), label=t.title,
                 request=request)
    db.commit()
    return tpl_out(t, TemplateDetail)


@router.post("/templates/{tid}/copy", response_model=TemplateDetail, status_code=201)
def copy_template(tid: uuid.UUID, request: Request, user: User = Depends(admin), db: Session = Depends(get_db)):
    """'Customise': a tenant-owned copy whose first version is a draft with the source's content (TPL-01)."""
    src = get_template(db, tid, user)
    sv = db.get(TemplateVersion, src.current_version_id) if src.current_version_id else None
    code = src.code + "-custom"
    n = 2
    while db.scalar(select(Template).where(Template.tenant_id == user.tenant_id, Template.code == code)):
        code, n = f"{src.code}-custom-{n}", n + 1
    t = Template(tenant_id=user.tenant_id, category_id=src.category_id, code=code, title=src.title + " (custom)",
                 sub_label=src.sub_label, description=src.description, tags=list(src.tags), sort_order=src.sort_order,
                 parent_template_id=src.parent_template_id if src.tenant_id == user.tenant_id else None,
                 copied_from_template_version_id=sv.id if sv else None, created_by=user.pracauth_user_id)
    db.add(t)
    db.flush()
    db.add(TemplateVersion(template_id=t.id, version_no=1, status="draft", body_html=sv.body_html if sv else "<p></p>",
                           field_defs=sv.field_defs if sv else [], party_slots=sv.party_slots if sv else [],
                           metadata_profile=sv.metadata_profile if sv else "none",
                           export_settings=sv.export_settings if sv else {}, sample_values=sv.sample_values if sv else {},
                           tokens=sv.tokens if sv else []))
    audit.record(db, actor=user, action="template.copy", entity_type="template", entity_id=str(t.id), label=t.title,
                 summary=f"copied from {src.code}", request=request)
    db.commit()
    return tpl_out(t, TemplateDetail)


@router.patch("/templates/{tid}", response_model=TemplateOut)
def patch_template(tid: uuid.UUID, body: TemplatePatch, request: Request, user: User = Depends(admin),
                   db: Session = Depends(get_db)):
    t = own_template(db, tid, user)
    data = body.model_dump(exclude_unset=True)
    if "parent_template_id" in data:
        _check_parent(db, user, t.id, data["parent_template_id"], t.category_id)
    for k, v in data.items():
        if v is not None or k == "parent_template_id":
            setattr(t, k, v)
    audit.record(db, actor=user, action="template.deactivate" if body.is_active is False else "template.update",
                 entity_type="template", entity_id=str(t.id), label=t.title, request=request)
    db.commit()
    return tpl_out(t)


@router.delete("/templates/{tid}", status_code=204)
def delete_template(tid: uuid.UUID, request: Request, user: User = Depends(admin), db: Session = Depends(get_db)):
    t = own_template(db, tid, user)
    if db.scalar(select(func.count()).select_from(Draft).where(Draft.template_id == t.id)):
        raise HTTPException(409, {"code": "template_in_use", "message": "Drafts use this template; deactivate it instead"})
    audit.record(db, actor=user, action="template.delete", entity_type="template", entity_id=str(t.id), label=t.title,
                 request=request)
    db.delete(t)
    db.commit()


@router.post("/templates/{tid}/favourite", status_code=204)
def favourite(tid: uuid.UUID, user: User = Depends(viewer), db: Session = Depends(get_db)):
    get_template(db, tid, user)
    if not db.get(UserFavourite, (user.pracauth_user_id, tid)):
        db.add(UserFavourite(user_id=user.pracauth_user_id, template_id=tid))
        db.commit()


@router.delete("/templates/{tid}/favourite", status_code=204)
def unfavourite(tid: uuid.UUID, user: User = Depends(viewer), db: Session = Depends(get_db)):
    f = db.get(UserFavourite, (user.pracauth_user_id, tid))
    if f:
        db.delete(f)
        db.commit()


# ---------------- versions ----------------
def get_version(db: Session, t: Template, vid: uuid.UUID) -> TemplateVersion:
    v = db.scalar(select(TemplateVersion).where(TemplateVersion.id == vid, TemplateVersion.template_id == t.id))
    if v is None:
        raise HTTPException(404, {"code": "not_found", "message": "Template version not found"})
    return v


@router.get("/templates/{tid}/versions", response_model=list[TemplateVersionOut])
def list_versions(tid: uuid.UUID, user: User = Depends(viewer), db: Session = Depends(get_db)):
    t = get_template(db, tid, user)
    return db.scalars(select(TemplateVersion).where(TemplateVersion.template_id == t.id)
                      .order_by(TemplateVersion.version_no.desc())).all()


@router.post("/templates/{tid}/versions", response_model=TemplateVersionOut, status_code=201)
def new_version(tid: uuid.UUID, request: Request, user: User = Depends(admin), db: Session = Depends(get_db)):
    """Start editing: a new draft version copied from the latest one (only one draft version at a time)."""
    t = own_template(db, tid, user)
    latest = db.scalar(select(TemplateVersion).where(TemplateVersion.template_id == t.id)
                       .order_by(TemplateVersion.version_no.desc()).limit(1))
    if latest and latest.status == "draft":
        return latest
    v = TemplateVersion(template_id=t.id, version_no=(latest.version_no + 1) if latest else 1, status="draft",
                        body_html=latest.body_html if latest else "<p></p>",
                        field_defs=latest.field_defs if latest else [], party_slots=latest.party_slots if latest else [],
                        metadata_profile=latest.metadata_profile if latest else "none",
                        export_settings=latest.export_settings if latest else {},
                        sample_values=latest.sample_values if latest else {}, tokens=latest.tokens if latest else [])
    db.add(v)
    audit.record(db, actor=user, action="template.update", entity_type="template", entity_id=str(t.id), label=t.title,
                 summary=f"draft version {v.version_no}", request=request)
    db.commit()
    return v


@router.put("/templates/{tid}/versions/{vid}", response_model=TemplateVersionOut)
def save_version(tid: uuid.UUID, vid: uuid.UUID, body: VersionIn, request: Request, user: User = Depends(admin),
                 db: Session = Depends(get_db)):
    t = own_template(db, tid, user)
    v = get_version(db, t, vid)
    if v.status != "draft":
        raise HTTPException(409, {"code": "version_frozen", "message": "Published versions cannot change; create a new version"})
    for k, val in body.model_dump().items():
        setattr(v, k, val)
    v.tokens = engine.scan_tokens(v.body_html)
    audit.record(db, actor=user, action="template.update", entity_type="template", entity_id=str(t.id), label=t.title,
                 summary=f"edited draft version {v.version_no}", request=request, emit=False)
    db.commit()
    return v


@router.post("/templates/{tid}/versions/{vid}/validate")
def validate_version(tid: uuid.UUID, vid: uuid.UUID, user: User = Depends(admin), db: Session = Depends(get_db)):
    v = get_version(db, get_template(db, tid, user), vid)
    return {"problems": engine.validate(v.body_html, v.field_defs, v.party_slots, v.sample_values)}


@router.post("/templates/{tid}/versions/{vid}/scan")
def scan_version(tid: uuid.UUID, vid: uuid.UUID, user: User = Depends(admin), db: Session = Depends(get_db)):
    """Propose field definitions for tokens in the body that have none (TPL-05)."""
    v = get_version(db, get_template(db, tid, user), vid)
    known = {f["key"] for f in v.field_defs} | {s["key"] for s in v.party_slots}
    return {"proposed": [{"key": k, "label": k.replace("_", " ").title(), "type": "text", "required": False}
                         for k in engine.scan_tokens(v.body_html) if k not in known and k != "system"]}


@router.post("/templates/{tid}/versions/{vid}/publish", response_model=TemplateVersionOut)
def publish(tid: uuid.UUID, vid: uuid.UUID, request: Request, user: User = Depends(admin), db: Session = Depends(get_db)):
    t = own_template(db, tid, user)
    v = get_version(db, t, vid)
    if v.status != "draft":
        raise HTTPException(409, {"code": "version_frozen", "message": "Already published"})
    problems = engine.validate(v.body_html, v.field_defs, v.party_slots, v.sample_values)
    if problems:
        raise HTTPException(422, {"code": "template_invalid", "message": "Template cannot be published", "problems": problems})
    if t.current_version_id:
        old = db.get(TemplateVersion, t.current_version_id)
        if old:
            old.status = "superseded"
    v.status, v.published_by, v.published_at = "published", user.pracauth_user_id, utcnow()
    t.current_version_id = v.id
    audit.record(db, actor=user, action="template.publish", entity_type="template", entity_id=str(t.id), label=t.title,
                 summary=f"version {v.version_no}", metadata={"template_code": t.code}, request=request,
                 event_action="template.published")
    db.commit()
    return v


@router.post("/templates/{tid}/versions/{vid}/preview", response_model=PreviewOut)
def preview_version(tid: uuid.UUID, vid: uuid.UUID, body: PreviewIn, request: Request, user: User = Depends(viewer),
                    db: Session = Depends(get_db)):
    v = get_version(db, get_template(db, tid, user), vid)
    values = body.values or v.sample_values
    parties = resolve_parties(body.parties, request) if body.parties else []
    try:
        r = engine.render(v.body_html, render_context(values, parties, v.field_defs,
                                                      tenant.firm_values(tenant.get(db, user.tenant_id))))
    except engine.TemplateSyntaxError as e:
        raise HTTPException(422, {"code": "template_invalid", "message": str(e)})
    return PreviewOut(html=clean(r.html), missing=missing_required(v.field_defs, values),
                      warnings=r.warnings + ratio_warnings(v.field_defs, values))
