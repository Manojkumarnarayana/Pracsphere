/** Custom editor blocks (the Odoo Knowledge "/" boxes): clipboard, table of contents, article index, file, video,
 * and images loaded through the PracAuth token. Each is stored as a `div[data-type]` the server allow-lists. */
import { CopyOutlined, DownloadOutlined, EyeOutlined, FileOutlined, FileTextOutlined, UnorderedListOutlined } from "@ant-design/icons";
import { mergeAttributes, Node, NodeViewContent, NodeViewWrapper, ReactNodeViewRenderer, type NodeViewProps } from "@tiptap/react";
import Image from "@tiptap/extension-image";
import { App, Button, Tooltip } from "antd";
import { createContext, useContext, useEffect, useState } from "react";
import { Link } from "react-router-dom";

import { fmtSize, openFile, useBlobUrl } from "../common";

/** What the blocks need to know about the article they are in. */
export interface EditorCtx {
  articleId?: string;
  children?: { id: string; title: string; icon: string }[];
  linkTo?: (id: string) => string;
}
export const EditorContext = createContext<EditorCtx>({});

// ---------------------------------------------------------------- clipboard
function ClipboardView({ node }: NodeViewProps) {
  const { message } = App.useApp();
  const copy = async () => {
    try {
      await navigator.clipboard.writeText(node.textContent);
      message.success("Copied to the clipboard");
    } catch {
      message.error("The browser did not allow copying");
    }
  };
  return (
    <NodeViewWrapper className="kb-box kb-clipboard" data-type="clipboard">
      <div className="kb-box__head" contentEditable={false}>
        <span><CopyOutlined /> Clipboard</span>
        <Button size="small" icon={<CopyOutlined />} onClick={copy}>Copy</Button>
      </div>
      <NodeViewContent className="kb-box__body" />
    </NodeViewWrapper>
  );
}

export const Clipboard = Node.create({
  name: "clipboard",
  group: "block",
  content: "block+",
  defining: true,
  parseHTML: () => [{ tag: 'div[data-type="clipboard"]' }],
  renderHTML: ({ HTMLAttributes }) => ["div", mergeAttributes(HTMLAttributes, { "data-type": "clipboard" }), 0],
  addNodeView: () => ReactNodeViewRenderer(ClipboardView),
});

// ---------------------------------------------------------------- table of contents
function TocView({ editor }: NodeViewProps) {
  const [items, setItems] = useState<{ level: number; text: string; pos: number }[]>([]);
  useEffect(() => {
    const read = () => {
      const out: { level: number; text: string; pos: number }[] = [];
      editor.state.doc.descendants((n, pos) => {
        if (n.type.name === "heading" && n.textContent.trim()) out.push({ level: n.attrs.level, text: n.textContent, pos });
      });
      setItems(out);
    };
    read();
    editor.on("update", read);
    return () => { editor.off("update", read); };
  }, [editor]);
  const go = (pos: number) => {
    const dom = editor.view.nodeDOM(pos) as HTMLElement | null;
    dom?.scrollIntoView({ behavior: "smooth", block: "start" });
  };
  return (
    <NodeViewWrapper className="kb-box kb-toc" data-type="toc" contentEditable={false}>
      <div className="kb-box__head"><span><UnorderedListOutlined /> Table of contents</span></div>
      {items.length === 0 ? <div className="kb-muted">Add headings (/heading) and they appear here.</div> : (
        <ul>{items.map((i) => (
          <li key={i.pos} style={{ paddingLeft: (i.level - 1) * 16 }}><a onClick={() => go(i.pos)}>{i.text}</a></li>
        ))}</ul>
      )}
    </NodeViewWrapper>
  );
}

export const Toc = Node.create({
  name: "toc",
  group: "block",
  atom: true,
  parseHTML: () => [{ tag: 'div[data-type="toc"]' }],
  renderHTML: ({ HTMLAttributes }) => ["div", mergeAttributes(HTMLAttributes, { "data-type": "toc" })],
  addNodeView: () => ReactNodeViewRenderer(TocView),
});

// ---------------------------------------------------------------- article index (child articles)
function ArticleIndexView() {
  const ctx = useContext(EditorContext);
  const kids = ctx.children ?? [];
  return (
    <NodeViewWrapper className="kb-box kb-index" data-type="article-index" contentEditable={false}>
      <div className="kb-box__head"><span><FileTextOutlined /> Articles in this page</span></div>
      {kids.length === 0 ? <div className="kb-muted">No child articles yet. Add one with + next to this article in the tree.</div> : (
        <ul>{kids.map((k) => (
          <li key={k.id}><Link to={ctx.linkTo ? ctx.linkTo(k.id) : `/articles/${k.id}`}>{k.icon || "📄"} {k.title || "Untitled"}</Link></li>
        ))}</ul>
      )}
    </NodeViewWrapper>
  );
}

export const ArticleIndex = Node.create({
  name: "articleIndex",
  group: "block",
  atom: true,
  parseHTML: () => [{ tag: 'div[data-type="article-index"]' }],
  renderHTML: ({ HTMLAttributes }) => ["div", mergeAttributes(HTMLAttributes, { "data-type": "article-index" })],
  addNodeView: () => ReactNodeViewRenderer(ArticleIndexView),
});

// ---------------------------------------------------------------- file box
function FileView({ node }: NodeViewProps) {
  const { id, name, size } = node.attrs as { id: string; name: string; size: string };
  const url = `/api/knowledge/files/${id}`;
  return (
    <NodeViewWrapper className="kb-box kb-file" data-type="file" contentEditable={false}>
      <FileOutlined className="kb-file__icon" />
      <div className="kb-file__name"><strong>{name}</strong><span className="kb-muted">{size ? fmtSize(Number(size)) : ""}</span></div>
      <Tooltip title="Open"><Button size="small" icon={<EyeOutlined />} aria-label="Open file" onClick={() => void openFile(url, name)} /></Tooltip>
      <Tooltip title="Download"><Button size="small" icon={<DownloadOutlined />} aria-label="Download file" onClick={() => void openFile(url, name, true)} /></Tooltip>
    </NodeViewWrapper>
  );
}

export const FileBox = Node.create({
  name: "fileBox",
  group: "block",
  atom: true,
  addAttributes: () => ({
    id: { default: "", parseHTML: (el) => el.getAttribute("data-id"), renderHTML: (a) => ({ "data-id": a.id }) },
    name: { default: "", parseHTML: (el) => el.getAttribute("data-name"), renderHTML: (a) => ({ "data-name": a.name }) },
    size: { default: "", parseHTML: (el) => el.getAttribute("data-size"), renderHTML: (a) => ({ "data-size": a.size }) },
  }),
  parseHTML: () => [{ tag: 'div[data-type="file"]' }],
  renderHTML: ({ HTMLAttributes }) => ["div", mergeAttributes(HTMLAttributes, { "data-type": "file" })],
  addNodeView: () => ReactNodeViewRenderer(FileView),
});

// ---------------------------------------------------------------- video
function VideoView({ node }: NodeViewProps) {
  return (
    <NodeViewWrapper className="kb-video" data-type="video" contentEditable={false}>
      <iframe src={node.attrs.url} title="Video" allowFullScreen sandbox="allow-scripts allow-same-origin allow-presentation" />
    </NodeViewWrapper>
  );
}

export const Video = Node.create({
  name: "video",
  group: "block",
  atom: true,
  addAttributes: () => ({
    url: { default: "", parseHTML: (el) => el.getAttribute("data-url"), renderHTML: (a) => ({ "data-url": a.url }) },
  }),
  parseHTML: () => [{ tag: 'div[data-type="video"]' }],
  renderHTML: ({ HTMLAttributes }) => ["div", mergeAttributes(HTMLAttributes, { "data-type": "video" })],
  addNodeView: () => ReactNodeViewRenderer(VideoView),
});

/** YouTube / Vimeo / Drive / Loom link -> embeddable URL (the server checks it again). */
export function embedUrl(url: string): string | null {
  const u = url.trim();
  if (!u.startsWith("https://")) return null;
  const yt = /(?:youtube\.com|youtu\.be|youtube-nocookie\.com)/.test(u) && /(?:v=|youtu\.be\/|\/embed\/|\/shorts\/)([A-Za-z0-9_-]{6,20})/.exec(u);
  if (yt) return `https://www.youtube-nocookie.com/embed/${yt[1]}`;
  const vm = /vimeo\.com\/(?:video\/)?(\d{5,12})/.exec(u);
  if (vm) return `https://player.vimeo.com/video/${vm[1]}`;
  const gd = /drive\.google\.com\/file\/d\/([A-Za-z0-9_-]+)/.exec(u);
  if (gd) return `https://drive.google.com/file/d/${gd[1]}/preview`;
  const lm = /loom\.com\/(?:share|embed)\/([0-9a-f]{32})/.exec(u);
  if (lm) return `https://www.loom.com/embed/${lm[1]}`;
  return null;
}

// ---------------------------------------------------------------- images behind the token
function AuthImageView({ node, selected }: NodeViewProps) {
  const src = useBlobUrl(node.attrs.src as string);
  return (
    <NodeViewWrapper as="span" className={`kb-img${selected ? " kb-img--selected" : ""}`}>
      {src ? <img src={src} alt={node.attrs.alt || ""} /> : <span className="kb-muted">Loading image...</span>}
    </NodeViewWrapper>
  );
}

export const AuthImage = Image.extend({
  addNodeView: () => ReactNodeViewRenderer(AuthImageView),
});
