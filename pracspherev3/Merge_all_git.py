#!/usr/bin/env python3
"""Merge every remote branch into main, push, then delete the merged branches.

What it does, in order:
  1. Checks the main worktree is on main and clean, fetches with --prune, and
     fast-forwards main to origin/main.
  2. For each origin/* branch (except main/HEAD):
       - already contained in main  -> marked for deletion
       - merges cleanly             -> merged with --no-ff, marked for deletion
       - conflicts                  -> merge aborted, branch KEPT and reported
     Branches named with --supersede are recorded as merged with `-s ours`
     (their commits enter main's history, main's content is unchanged). Use it
     only for branches whose work is obsolete or already reimplemented on main.
  3. Pushes main, deletes the merged remote branches, removes clean linked
     worktrees whose branch is merged, and deletes merged local branches.

Usage:
  python Merge_all_git.py                    # do it
  python Merge_all_git.py --dry-run          # report only, change nothing
  python Merge_all_git.py --prefix pracfinance/
  python Merge_all_git.py --supersede pracfinance/batch-65-foo --supersede ...
  python Merge_all_git.py --keep-worktrees --no-push
"""
from __future__ import annotations

import argparse
import subprocess
import sys
from pathlib import Path

REMOTE = "origin"
MAIN = "main"
REPO = Path(__file__).resolve().parent


def git(*args: str, check: bool = True, cwd: Path = REPO) -> subprocess.CompletedProcess:
    proc = subprocess.run(["git", *args], cwd=cwd, capture_output=True, text=True, encoding="utf-8", errors="replace")
    if check and proc.returncode != 0:
        sys.exit(f"git {' '.join(args)} failed:\n{proc.stdout}{proc.stderr}")
    return proc


def out(*args: str) -> str:
    return git(*args).stdout.strip()


def is_merged(ref: str) -> bool:
    return git("merge-base", "--is-ancestor", ref, MAIN, check=False).returncode == 0


def remote_branches(prefix: str) -> list[str]:
    refs = out("for-each-ref", "--format=%(refname:short)", f"refs/remotes/{REMOTE}/").splitlines()
    names = []
    for ref in refs:
        name = ref[len(REMOTE) + 1:]
        if name in (MAIN, "HEAD", "") or ref == REMOTE or not name.startswith(prefix):
            continue
        names.append(name)
    # Merge in commit order so later batches land on top of earlier ones.
    return sorted(names, key=lambda n: int(out("log", "-1", "--format=%ct", f"{REMOTE}/{n}")))


def linked_worktrees() -> list[tuple[Path, str]]:
    result, path = [], None
    for line in out("worktree", "list", "--porcelain").splitlines():
        if line.startswith("worktree "):
            path = Path(line[9:])
        elif line.startswith("branch refs/heads/") and path is not None:
            result.append((path, line[len("branch refs/heads/"):]))
    return [(p, b) for p, b in result if p.resolve() != REPO]


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--dry-run", action="store_true", help="report what would happen, change nothing")
    ap.add_argument("--prefix", default="", help="only consider remote branches starting with this")
    ap.add_argument("--supersede", action="append", default=[], metavar="BRANCH",
                    help="record BRANCH as merged with -s ours (keeps main's content); repeatable")
    ap.add_argument("--keep-worktrees", action="store_true", help="do not remove merged linked worktrees")
    ap.add_argument("--no-push", action="store_true", help="merge locally only; no push or remote deletes")
    args = ap.parse_args()

    if out("rev-parse", "--abbrev-ref", "HEAD") != MAIN:
        sys.exit(f"Check out {MAIN} in {REPO} first.")
    if out("status", "--porcelain"):
        sys.exit("Working tree is not clean; commit or stash first.")

    print(f"Fetching {REMOTE} ...")
    git("fetch", "--prune", REMOTE)
    if not args.dry_run:
        git("merge", "--ff-only", f"{REMOTE}/{MAIN}")

    merged, kept = [], []
    for name in remote_branches(args.prefix):
        ref = f"{REMOTE}/{name}"
        if is_merged(ref):
            print(f"  already in {MAIN}: {name}")
            merged.append(name)
            continue
        ahead = out("rev-list", "--count", f"{MAIN}..{ref}")
        if name in args.supersede:
            print(f"  supersede (-s ours, {ahead} commits): {name}")
            if not args.dry_run:
                git("merge", "--no-ff", "-s", "ours", "-m", f"Merge branch '{name}' (superseded; content already on {MAIN})", ref)
            merged.append(name)
            continue
        clean = git("merge-tree", "--write-tree", "--name-only", MAIN, ref, check=False)
        if clean.returncode != 0:
            files = [l for l in clean.stdout.splitlines()[1:] if l and not l.startswith(("Auto-merging", "CONFLICT"))]
            print(f"  CONFLICT, kept ({ahead} commits): {name}  [{', '.join(files)}]")
            kept.append(name)
            continue
        print(f"  merge ({ahead} commits): {name}")
        if not args.dry_run:
            res = git("merge", "--no-ff", "--no-edit", "-m", f"Merge branch '{name}'", ref, check=False)
            if res.returncode != 0:
                git("merge", "--abort", check=False)
                print(f"    merge failed, aborted and kept: {res.stdout}{res.stderr}")
                kept.append(name)
                continue
        merged.append(name)

    if args.dry_run:
        print(f"\nDry run: would merge/delete {len(merged)}, keep {len(kept)}.")
        return 0

    if not args.no_push:
        print(f"\nPushing {MAIN} ...")
        git("push", REMOTE, MAIN)
        if merged:
            print(f"Deleting {len(merged)} remote branches ...")
            git("push", REMOTE, "--delete", *merged)

    if not args.keep_worktrees:
        for path, branch in linked_worktrees():
            if not is_merged(branch):
                print(f"  worktree kept (unmerged): {path} [{branch}]")
            elif git("status", "--porcelain", cwd=path, check=False).stdout.strip():
                print(f"  worktree kept (dirty): {path} [{branch}]")
            else:
                print(f"  removing worktree: {path} [{branch}]")
                git("worktree", "remove", str(path), check=False)
        git("worktree", "prune")

    for branch in out("for-each-ref", "--format=%(refname:short)", "refs/heads/").splitlines():
        if branch != MAIN and is_merged(branch):
            if git("branch", "-d", branch, check=False).returncode == 0:
                print(f"  deleted local branch: {branch}")

    print(f"\nDone: {len(merged)} merged/deleted, {len(kept)} kept.")
    for name in kept:
        print(f"  needs manual resolution: {name}")
    return 1 if kept else 0


if __name__ == "__main__":
    sys.exit(main())
