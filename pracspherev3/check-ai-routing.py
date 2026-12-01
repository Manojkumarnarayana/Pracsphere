#!/usr/bin/env python3
"""Check that no app outside pracAI calls a model directly (platform rule: pracAI is the only service that calls a model).

  cd D:\\pracspherev3; python check-ai-routing.py            # report direct model use outside pracAI (changes nothing)
  cd D:\\pracspherev3; python check-ai-routing.py --allowed  # also list the allowlisted hits

It scans code and configuration (not prose .md files) for model SDK imports and dependencies, model API hosts and vendor
API-key settings. Apps reach a model only through pracAI (`POST /api/tasks/{key}/run`, `POST /api/extract`;
pracSI/SUITE-CONTRACTS.md section 6) with a data class on every request. Exit code 1 on any hit that is not allowlisted.
Added by gap1 P0-06 (2026-11-04). Stdlib only.
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent

# Folders never scanned: tooling, third-party trees, retired code, and folders the rules say never to open.
SKIP_DIRS = {".git", "node_modules", ".venv", "venv", "dist", "build", "__pycache__", ".pytest_cache", ".mypy_cache",
             ".ruff_cache", "target", ".next", "coverage", "playwright-report", "test-results"}
SKIP_TOP = {"legacy", "prompts", "state", "testdata", "othermisctools"}

# Paths (relative, forward slashes; a trailing "/" means the whole folder) where a hit is allowed, each with its reason.
ALLOWED: dict[str, str] = {
    "pracSI/pracAI/": "pracAI is the only service that calls a model (its gateway, adapters, tests and specs)",
    "pracSI/pracAgentLite/": "vendored upstream agent framework with its own provider adapters; example config "
                             "defaults to the local model run for pracAI; exception needs Sai (module.md section 9, Q-04)",
    "PracWebTools/pybackend/app/config.py": "OPEN (needs Sai): PDF 'AI cleanup' still calls OpenAI directly; module.md "
                                            "section 9 row added by gap1 P0-06, not in that batch's app list",
    "PracWebTools/pybackend/app/services/pdf_ai_cleanup.py": "OPEN (needs Sai): see PracWebTools/pybackend/app/config.py",
    "PracWebTools/pybackend/.env.example": "OPEN (needs Sai): see PracWebTools/pybackend/app/config.py",
    "legacy/pracfinance/.claude/": "historical agent workflow notes of PAM-041 (a dated record, not code that runs)",
    "legacy/pracfinance/backend/tests/pam/fixtures/recorded/": "a recorded response of the dated PAM-041 live run (test data; "
                                                         "replayed as pracAI's relayed answer, never sent anywhere)",
    "check-ai-routing.py": "this check (it holds the patterns)",
}

CODE_EXT = {".py", ".ts", ".tsx", ".js", ".mjs", ".cjs", ".jsx", ".json", ".yaml", ".yml", ".toml", ".txt", ".ps1",
            ".sh", ".cmd", ".ini", ".cfg", ".env", ".example"}
CODE_NAMES = {"Dockerfile", ".env.example", "docker.env.example"}

PATTERNS: list[tuple[str, re.Pattern[str]]] = [
    ("model SDK import (Python)", re.compile(
        r"^[ \t]*(?:from|import)[ \t]+(?:openai|anthropic|google\.generativeai|google\.genai|mistralai|cohere|ollama|litellm|groq|"
        r"together|langchain[\w.]*)\b", re.M)),
    ("model SDK import (JS/TS)", re.compile(
        r"""(?:from\s+|require\(\s*|import\(\s*)['"](?:openai|@anthropic-ai/sdk|@google/generative-ai|@google/genai|"""
        r"""@mistralai/mistralai|groq-sdk|ollama|@ai-sdk/[\w-]+|langchain|@langchain/[\w-]+)['"]""")),
    ("model SDK dependency", re.compile(
        r"""^[ \t]*["']?(?:openai|anthropic|google-generativeai|google-genai|mistralai|cohere|litellm|groq|langchain[\w-]*|"""
        r"""@anthropic-ai/sdk|@google/generative-ai)["']?[ \t]*(?:[<>=~!\[;:]|$)""", re.M)),
    ("model API host", re.compile(
        r"api\.openai\.com|api\.anthropic\.com|generativelanguage\.googleapis\.com|api\.mistral\.ai|api\.groq\.com|"
        r"openrouter\.ai|api\.deepseek\.com|api\.cohere\.(?:ai|com)|api\.together\.xyz|api\.fireworks\.ai")),
    ("model API key setting", re.compile(
        r"\b(?:OPENAI|ANTHROPIC|GEMINI|GOOGLE_AI|MISTRAL|GROQ|OPENROUTER|DEEPSEEK|COHERE|CLAUDE)_API_KEY\b|"
        r"\b(?:PRACFINANCE_)?(?:MATE_)?AI_API_KEY\b|\bLLM_API_KEY\b|\b(?:openai|anthropic|mate_ai|ai)_api_key\b")),
]

# A file is searched with the patterns only when one of these words appears in it (lower case): keeps the scan fast.
CHEAP = ("openai", "anthropic", "api_key", "genai", "generativeai", "mistral", "cohere", "ollama", "litellm", "groq",
         "langchain", "openrouter", "deepseek", "together", "fireworks", "ai-sdk")
# Dependency lines are only meaningful in dependency files.
DEP_FILES = re.compile(r"(?:^|/)(?:requirements[\w.-]*\.txt|pyproject\.toml|package\.json|Pipfile)$")


def allowed_reason(rel: str) -> str | None:
    for path, reason in ALLOWED.items():
        if rel == path or (path.endswith("/") and rel.startswith(path)):
            return reason
    return None


def wanted(p: Path) -> bool:
    if p.name in CODE_NAMES or p.name.endswith(".env.example"):
        return True
    return p.suffix.lower() in CODE_EXT and p.suffix.lower() != ".md"


def walk(root: Path, base: Path, with_allowed: bool):  # noqa: ANN201
    for child in sorted(root.iterdir()):
        if child.is_dir():
            if child.name in SKIP_DIRS or child.name.lower().startswith("zzzz"):
                continue
            if child.parent == base and child.name in SKIP_TOP:
                continue
            if not with_allowed and (child.relative_to(base).as_posix() + "/") in ALLOWED:
                continue  # a wholly allowlisted folder: not walked unless --allowed asks for its hits
            yield from walk(child, base, with_allowed)
        elif child.is_file() and wanted(child):
            yield child


def scan(root: Path = ROOT, with_allowed: bool = False) -> tuple[list[tuple[str, int, str, str]], list[tuple[str, int, str, str]]]:
    """(hits, allowed hits): each (relative path, line number, kind, line text)."""
    hits, allowed = [], []
    for f in walk(root, root, with_allowed):
        rel = f.relative_to(root).as_posix()
        try:
            text = f.read_text(encoding="utf-8", errors="ignore")
        except OSError:
            continue
        if len(text) > 2_000_000:
            continue
        low = text.lower()
        if not any(w in low for w in CHEAP):
            continue
        for kind, rx in PATTERNS:
            if kind == "model SDK dependency" and not DEP_FILES.search(rel):
                continue
            for m in rx.finditer(text):
                line_no = text.count("\n", 0, m.start()) + 1
                start, end = text.rfind("\n", 0, m.start()) + 1, text.find("\n", m.end())
                line = text[start:end if end >= 0 else len(text)].strip()[:160]
                hit = (rel, line_no, kind, line)
                bucket = allowed if allowed_reason(rel) else hits
                if not bucket or bucket[-1] != hit:  # one report per line and kind
                    bucket.append(hit)
    return hits, allowed


def main(argv: list[str]) -> int:
    hits, allowed = scan(with_allowed="--allowed" in argv)
    if "--allowed" in argv:
        by_path: dict[str, int] = {}
        for rel, *_ in allowed:
            key = next((p for p in ALLOWED if rel == p or (p.endswith("/") and rel.startswith(p))), rel)
            by_path[key] = by_path.get(key, 0) + 1
        print("Allowlisted:")
        for path, n in sorted(by_path.items()):
            print(f"  {path}: {n} hit(s): {ALLOWED[path]}")
    for rel, line_no, kind, line in hits:
        print(f"{rel}:{line_no}: {kind}: {line}")
    print(f"{len(hits)} direct model use(s) outside pracAI ({len(allowed)} allowlisted hit(s))")
    return 1 if hits else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
