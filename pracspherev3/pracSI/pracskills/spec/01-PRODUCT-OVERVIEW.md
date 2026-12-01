# 01 Product overview

## Purpose
A curated set of business skills (about 95) that agents load for office and practice work: PracWorkOS checklists and
SOPs, meetings and inbox, documents and slides, the firm's books and pricing, client advisory, tenders and RFPs,
marketing for VR Filings and Shelb, research and due diligence.

## Source
Curated from the open-source claude-skills collection (MIT, `LICENSE`), trimmed on 2026-11-02. Removed folders sit
in `D:\pracspherev3\_to_delete\pracskills` and in git history.

## Users
- PracAgent Lite and any coding agent working in pracspherev3 (Claude Code, Codex), through pracAiSync.
- Firm staff indirectly, through those agents.

## How it is consumed
pracAiSync scans this folder (`skills_root = ../../pracskills`), stores content-addressed snapshots, and gives each
connected system a plan filtered by its skill groups (top-level folders). Details: `docs/sync.md`.

## Not in scope
Coding skills, Indian statutory playbooks (those live in the Prac* apps), client data.
