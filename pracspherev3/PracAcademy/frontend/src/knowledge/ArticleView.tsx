/** One article: header bar (breadcrumbs, Share, favourite, history, ... menu), cover, icon, title and the editor
 * with autosave. Writers edit in place, as in Odoo Knowledge; readers see the same page read-only. */
import {
  BgColorsOutlined, CheckOutlined, ColumnWidthOutlined, CopyOutlined, DeleteOutlined, DownloadOutlined, EllipsisOutlined,
  FileAddOutlined, HistoryOutlined, LockOutlined, SafetyCertificateOutlined, SmileOutlined, StarFilled, StarOutlined, SwapOutlined, UnlockOutlined,
} from "@ant-design/icons";
import type { Editor } from "@tiptap/react";
import { App, Alert, Button, Dropdown, Input, Popover, Tooltip } from "antd";
import { useCallback, useEffect, useRef, useState } from "react";
import { Link, useNavigate } from "react-router-dom";

import { api, ApiError } from "../api/client";
import { COVERS, coverCss, errMsg, fmtDate, timeAgo } from "../common";
import { StatusTag, JsonPort, JsonImportError } from "../components/ui";
import { uploadArticleFile, useKbRefresh } from "./api";
import { AddTemplateModal, MoveModal, SearchModal, ShareModal, VersionsDrawer } from "./dialogs";
import RichEditor from "./Editor";
import SopBar from "./SopBar";
import type { SearchHit } from "./types";
import { SECTION_LABEL, type Article } from "./types";

const EMOJI = "📄 📘 📗 📕 📙 📒 📝 ✅ 📌 📎 📅 🗂️ 📁 💼 🧾 🏛️ ⚖️ 💡 🎯 🚀 🔍 🛠️ 🔐 📣 🤝 👋 ⭐ 🔥 🧩 📊 📈 💰 🧮 🏦 🌱 🎓 🧠 ☕ 🗒️ 📚".split(" ");

type SaveState = "saved" | "saving" | "dirty" | "error";

export default function ArticleView({ article }: { article: Article }) {
  const { message, modal } = App.useApp();
  const navigate = useNavigate();
  const refresh = useKbRefresh();
  const writable = article.permission === "write" && !article.trashed_at;
  const editable = writable && !article.locked;

  const [title, setTitle] = useState(article.title);
  const [save, setSave] = useState<SaveState>("saved");
  const [conflict, setConflict] = useState<string | null>(null);
  const revision = useRef(article.revision);
  const pending = useRef<{ body?: string; title?: string }>({});
  const timer = useRef<ReturnType<typeof setTimeout>>(undefined);
  const [dialog, setDialog] = useState<"share" | "versions" | "move" | "template" | "pick" | null>(null);
  const pickResolve = useRef<((h: SearchHit | null) => void) | null>(null);
  const editorRef = useRef<Editor | null>(null);

  useEffect(() => { setTitle(article.title); revision.current = article.revision; }, [article.id]); // eslint-disable-line react-hooks/exhaustive-deps

  // Saves run one at a time, each from the revision the previous one returned, so typing while a save is in
  // flight never sends a stale revision (the server answers 409 to a stale one: someone else saved meanwhile).
  const inFlight = useRef<Promise<void> | null>(null);
  const refreshRef = useRef(refresh);
  refreshRef.current = refresh;
  const flushRef = useRef<() => Promise<void>>(async () => undefined);
  flushRef.current = async () => {
    if (inFlight.current) { await inFlight.current; }
    const change = pending.current;
    if (!Object.keys(change).length) return;
    pending.current = {};
    setSave("saving");
    const run = (async () => {
      try {
        const out = await api<Article>(`/knowledge/articles/${article.id}`, { method: "PATCH", body: { ...change, revision: revision.current } });
        revision.current = out.revision;
        setSave(Object.keys(pending.current).length ? "dirty" : "saved");
        if (change.title !== undefined) refreshRef.current();
      } catch (e) {
        setSave("error");
        if (e instanceof ApiError && e.code === "changed_elsewhere") setConflict(e.message);
        else message.error(errMsg(e));
      }
    })();
    inFlight.current = run;
    await run;
    inFlight.current = null;
  };
  const flush = useCallback(() => flushRef.current(), []);

  const queue = (change: { body?: string; title?: string }) => {
    pending.current = { ...pending.current, ...change };
    setSave("dirty");
    clearTimeout(timer.current);
    timer.current = setTimeout(() => void flush(), 1200);
  };
  // Save what is pending when leaving the article (unmount only).
  useEffect(() => () => { clearTimeout(timer.current); void flushRef.current(); }, []);
  useEffect(() => {
    const warn = (e: BeforeUnloadEvent) => { if (Object.keys(pending.current).length) { void flush(); e.preventDefault(); } };
    window.addEventListener("beforeunload", warn);
    return () => window.removeEventListener("beforeunload", warn);
  }, [flush]);

  const patch = async (body: Record<string, unknown>, ok?: string) => {
    try {
      const out = await api<Article>(`/knowledge/articles/${article.id}`, { method: "PATCH", body });
      revision.current = out.revision;
      refresh(article.id);
      if (ok) message.success(ok);
    } catch (e) { message.error(errMsg(e)); }
  };

  const toggleFavorite = async () => {
    await api(`/knowledge/articles/${article.id}/favorite?on=${!article.is_favorite}`, { method: "POST" });
    refresh(article.id);
  };

  const copy = async () => {
    try {
      const c = await api<Article>(`/knowledge/articles/${article.id}/copy`, { method: "POST" });
      refresh();
      navigate(`/articles/${c.id}`);
      message.success("Copy created");
    } catch (e) { message.error(errMsg(e)); }
  };

  const trash = () => modal.confirm({
    title: `Move "${article.title || "Untitled"}" to the trash?`,
    content: article.children.length ? `The ${article.children.length} article(s) inside it go to the trash too. You can restore them from Trash.` : "You can restore it from Trash.",
    okText: "Move to trash", okButtonProps: { danger: true },
    onOk: async () => {
      try {
        await api(`/knowledge/articles/${article.id}/trash`, { method: "POST" });
        refresh(article.id);
        navigate(article.parent_id ? `/articles/${article.parent_id}` : "/");
      } catch (e) { message.error(errMsg(e)); }
    },
  });

  const restore = async () => {
    try {
      await api(`/knowledge/articles/${article.id}/restore`, { method: "POST" });
      refresh(article.id);
      message.success("Restored");
    } catch (e) { message.error(errMsg(e)); }
  };

  const pickArticle = () => new Promise<{ id: string; title: string } | null>((resolve) => {
    pickResolve.current = (h) => resolve(h ? { id: h.id, title: h.title } : null);
    setDialog("pick");
  });

  const menu = [
    writable && { key: "icon", icon: <SmileOutlined />, label: article.icon ? "Remove icon" : "Add icon",
      onClick: () => (article.icon ? patch({ icon: "" }) : patch({ icon: "📄" })) },
    writable && { key: "cover", icon: <BgColorsOutlined />, label: article.cover ? "Remove cover" : "Add cover",
      onClick: () => patch({ cover: article.cover ? "" : "sky" }) },
    writable && { key: "width", icon: <ColumnWidthOutlined />, label: <span>Full width {article.full_width && <CheckOutlined />}</span>,
      onClick: () => patch({ full_width: !article.full_width }) },
    writable && { type: "divider" as const },
    writable && { key: "move", icon: <SwapOutlined />, label: "Move to", onClick: () => setDialog("move") },
    writable && { key: "sop", icon: <SafetyCertificateOutlined />, label: article.doc_type === "sop" ? "Not an SOP" : "Mark as SOP (owner and review date)",
      onClick: () => patch(article.doc_type === "sop" ? { doc_type: "" } : { doc_type: "sop", review_owner_id: article.review_owner_id || undefined },
        article.doc_type === "sop" ? "No longer an SOP" : "Marked as an SOP: set its owner and next review date") },
    writable && { key: "lock", icon: article.locked ? <UnlockOutlined /> : <LockOutlined />, label: article.locked ? "Unlock content" : "Lock content",
      onClick: () => patch({ locked: !article.locked }, article.locked ? "Unlocked" : "Locked: nobody can edit until it is unlocked") },
    { key: "copy", icon: <CopyOutlined />, label: "Create a copy", onClick: () => void copy() },
    { key: "versions", icon: <HistoryOutlined />, label: "Open version history", onClick: () => setDialog("versions") },
    { key: "pdf", icon: <DownloadOutlined />, label: "Download PDF", onClick: () => window.print() },
    { key: "tpl", icon: <FileAddOutlined />, label: "Add to templates", onClick: () => setDialog("template") },
    writable && { type: "divider" as const },
    writable && { key: "trash", icon: <DeleteOutlined />, label: "Move to trash", danger: true, onClick: trash },
  ].filter(Boolean) as NonNullable<Parameters<typeof Dropdown>[0]["menu"]>["items"];

  const cover = coverCss(article.cover);

  return (
    <article className={`kb-article${article.full_width ? " kb-article--full" : ""}`}>
      <div className="kb-article__bar">
        <nav aria-label="Breadcrumb" className="kb-crumbs">
          <span className="kb-crumbs__section">{SECTION_LABEL[article.section]}</span>
          {article.breadcrumbs.map((b) => (
            <span key={b.id}> / <Link to={`/articles/${b.id}`}>{b.icon} {b.title || "Untitled"}</Link></span>
          ))}
          <span aria-current="page"> / {article.icon} {title || "Untitled"}</span>
        </nav>
        <div className="kb-article__actions">
          <span className={`kb-save kb-save--${save}`} role="status">
            {save === "saving" ? "Saving..." : save === "dirty" ? "Unsaved changes" : save === "error" ? "Not saved" : editable ? "Saved" : ""}
          </span>
          {article.locked && <StatusTag tone="orange" icon={<LockOutlined />}>Locked</StatusTag>}
          {article.permission === "read" && <StatusTag tone="slate">Read only</StatusTag>}
          <JsonPort kind="knowledge-article" name={title || "article"} doneText="Replaced from the JSON file (the old text is in Version history)"
            value={() => ({ title, icon: article.icon, cover: article.cover, body: article.body, full_width: article.full_width })}
            onImport={editable ? (r) => new Promise<void>((resolve, reject) => modal.confirm({
              title: "Replace this article's title and text with the file's?", content: "Version history keeps the current text.", okText: "Replace",
              onCancel: () => reject(new JsonImportError("Not replaced: the article is unchanged")),
              onOk: async () => {
                try {
                  const body: Record<string, unknown> = { revision: article.revision };
                  for (const k of ["title", "icon", "cover", "body", "full_width"]) if (k in r) body[k] = r[k];
                  await api(`/knowledge/articles/${article.id}`, { method: "PATCH", body });
                  refresh(article.id); window.location.reload(); resolve();
                } catch (e) { reject(e); }
              } })) : undefined} />
          <Button onClick={() => setDialog("share")}>Share</Button>
          <Tooltip title={article.is_favorite ? "Remove from favorites" : "Add to favorites"}>
            <Button type="text" aria-label="Favorite" onClick={() => void toggleFavorite()}
              icon={article.is_favorite ? <StarFilled className="kb-star--on" /> : <StarOutlined />} />
          </Tooltip>
          <Tooltip title="Version history"><Button type="text" aria-label="Version history" icon={<HistoryOutlined />} onClick={() => setDialog("versions")} /></Tooltip>
          <Dropdown menu={{ items: menu }} trigger={["click"]} placement="bottomRight">
            <Button type="text" aria-label="More actions" icon={<EllipsisOutlined />} />
          </Dropdown>
        </div>
      </div>

      {article.trashed_at && (
        <Alert type="warning" showIcon title={`This article is in the trash (moved ${timeAgo(article.trashed_at)}).`}
          action={article.permission === "write" ? <Button size="small" onClick={() => void restore()}>Restore</Button> : undefined} />
      )}
      {conflict && (
        <Alert type="error" showIcon title={conflict} action={<Button size="small" onClick={() => { setConflict(null); refresh(article.id); window.location.reload(); }}>Reload</Button>} />
      )}

      {article.doc_type === "sop" && <SopBar article={article} writable={writable} />}

      {cover && (
        <div className="kb-cover" style={{ background: cover }}>
          {writable && (
            <Popover trigger="click" placement="bottomRight" content={
              <div className="kb-covers">{COVERS.map((c) => (
                <button type="button" key={c.key} aria-label={c.label} title={c.label} className="kb-covers__opt" style={{ background: c.css }}
                  onClick={() => void patch({ cover: c.key })} />
              ))}</div>
            }>
              <Button size="small" className="kb-cover__change">Change cover</Button>
            </Popover>
          )}
        </div>
      )}

      <div className="kb-article__page">
        <div className="kb-article__head">
          {article.icon && (
            writable ? (
              <Popover trigger="click" placement="bottomLeft" content={
                <div className="kb-emoji">{EMOJI.map((e) => (
                  <button type="button" key={e} onClick={() => void patch({ icon: e })} aria-label={`Icon ${e}`}>{e}</button>
                ))}</div>
              }>
                <button type="button" className="kb-article__icon" aria-label="Change icon">{article.icon}</button>
              </Popover>
            ) : <span className="kb-article__icon">{article.icon}</span>
          )}
          <Input.TextArea className="kb-article__title" autoSize variant="borderless" value={title} placeholder="Untitled"
            readOnly={!editable} aria-label="Title" maxLength={300}
            onChange={(e) => { setTitle(e.target.value.replace(/\n/g, "")); queue({ title: e.target.value.replace(/\n/g, "") }); }}
            onKeyDown={(e) => { if (e.key === "Enter") { e.preventDefault(); editorRef.current?.commands.focus("start"); } }} />
        </div>

        <RichEditor
          key={article.id}
          content={article.body}
          editable={editable}
          onChange={(html) => queue({ body: html })}
          onReady={(ed) => { editorRef.current = ed; }}
          context={{ articleId: article.id, children: article.children }}
          actions={{
            uploadImage: async (f) => (await uploadArticleFile(article.id, f)).url,
            uploadFile: async (f) => {
              const up = await uploadArticleFile(article.id, f);
              return { id: up.id, name: up.name, size: up.size };
            },
            pickArticle,
          }}
        />

        <footer className="kb-article__foot">
          Last edited {timeAgo(article.last_edited_at)} by {article.last_edited_by_name || article.owner_name} · created {fmtDate(article.created_at)}
        </footer>
      </div>

      <ShareModal article={article} open={dialog === "share"} onClose={() => setDialog(null)} />
      <VersionsDrawer article={article} open={dialog === "versions"} onClose={() => setDialog(null)} />
      <MoveModal article={article} open={dialog === "move"} onClose={() => setDialog(null)} />
      <AddTemplateModal article={article} open={dialog === "template"} onClose={() => setDialog(null)} />
      <SearchModal open={dialog === "pick"} title="Link to an article"
        onClose={() => { setDialog(null); pickResolve.current?.(null); pickResolve.current = null; }}
        onPick={(h) => { pickResolve.current?.(h); pickResolve.current = null; }} />
    </article>
  );
}
