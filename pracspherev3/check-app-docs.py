#!/usr/bin/env python3
"""Check that every PracSphere app carries the standard doc set and the design-system pointer.

  cd D:\\pracspherev3; python check-app-docs.py           # report gaps for every app (changes nothing)
  cd D:\\pracspherev3; python check-app-docs.py PracGST   # one or more apps (folder name, or pracSI/<App>)

The rule is in CLAUDE.md / AGENT.md ("App doc set"). New apps start from _apptemplate, which carries the full set.
Exit code 1 when any app has a gap. Design-system copies are checked separately by pracappsdesign/scripts/sync.py.
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "pracappsdesign" / "scripts"))
import sync  # noqa: E402  (app discovery and on/off-system lists)

AI_CONTEXT = ("00-", "01-", "02-", "03-", "04-")
# docs/<name>.md or docs/<name>/ for each required doc; older apps use the alias names listed.
DOCS = {
    "architecture": ("architecture",),
    "runbook": ("runbook", "runbooks", "operations"),
    "setup": ("setup", "getting-started", "developer", "deployment", "operations"),
    "testing": ("testing",),
}
NO_UI = {"PracAuth", "PracAutoDex", "pracCaptha", "pracSI/pracskills", "pracSI/pracAgentLite"}
# Library apps with no service to run: no runbook / setup / testing / architecture docs needed.
LIBRARY = {"pracSI/pracskills"}


def has_doc(app: Path, names: tuple[str, ...]) -> bool:
    d = app / "docs"
    return any((d / f"{n}.md").exists() or (d / n).is_dir() for n in names)


def gaps(app: Path, on_system: set[str]) -> list[str]:
    n = sync.name(app)
    out = []
    if not (app / "CLAUDE.md").exists():
        out.append("CLAUDE.md")
    if not ((app / "AGENT.md").exists() or (app / "AGENTS.md").exists()):
        out.append("AGENT.md")
    if not ((app / "README.md").exists() or (app / "README.MD").exists()):
        out.append("README.md")
    spec = app / "spec"
    if not (spec.is_dir() and any(spec.glob("00-*"))):
        out.append("spec/ (00-SPEC-INDEX ...)")
    ctx = app / "ai-context"
    missing = [p for p in AI_CONTEXT if not (ctx.is_dir() and any(ctx.glob(p + "*")))]
    if missing:
        out.append("ai-context/" + ",".join(m.rstrip("-") for m in missing))
    if n not in LIBRARY:
        missing = [s for s, names in DOCS.items() if not has_doc(app, names)]
        if missing:
            out.append("docs/" + ",".join(missing))
    if n not in NO_UI and n != "_apptemplate":
        if n in on_system and not (app / "docs" / "design-screens").is_dir():
            out.append("docs/design-screens/")
        for f in ("CLAUDE.md", "AGENT.md", "AGENTS.md"):
            p = app / f
            if p.exists() and "pracappsdesign" not in p.read_text(encoding="utf-8", errors="ignore"):
                out.append(f"{f}: no Design system section")
    return out


def main(argv: list[str]) -> int:
    on = {sync.name(a) for a in sync.apps()}
    apps = [a for a in sync.app_roots() if not argv or sync.name(a) in argv or a.name in argv]
    bad = 0
    for app in apps:
        g = gaps(app, on)
        if g:
            bad += 1
            print(f"  GAP  {sync.name(app)}: " + "; ".join(g))
        else:
            print(f"  ok   {sync.name(app)}")
    print(f"\n{bad} app(s) with gaps out of {len(apps)}.")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
