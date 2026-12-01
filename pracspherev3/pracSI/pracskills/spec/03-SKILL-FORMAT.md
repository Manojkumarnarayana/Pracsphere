# 03 Skill format

## Layout
```
<domain-folder>/                 top-level folder = skill group in pracAiSync
  [skills/]                      some domains keep skills one level down
    <skill-name>/
      SKILL.md                   required
      scripts/                   optional Python calculators/helpers
      references/                optional reference notes
      assets/                    optional templates, images
```
A folder is a skill when it has a `SKILL.md`. A deeper folder with its own `SKILL.md` is a separate skill
(pracAiSync SKL-01). Domain-level `CLAUDE.md`, `README.md`, `agents/` and `commands/` are supporting files.

## SKILL.md frontmatter
```yaml
---
name: process-mapper                      # required; matches the folder name
description: "Use when ..."               # required; when to use it, one or two sentences
license: MIT                              # kept from upstream where present
metadata:                                 # optional
  version: 2.8.0
  tags: [bizops, process]
---
```
The body explains the steps, inputs and outputs; scripts are named where used.

## Install names
The folder name is the install name. If two folders share a name, pracAiSync prefixes the top-level group
(`finance-month-end-close`), so keep names unique where possible.

## Limits applied by pracAiSync
Hidden files, caches and symlinks are skipped; files over `MAX_SKILL_FILE_KB` are skipped and listed.

## Scripts
Python standard library preferred; no network calls to external services with client data; no client data in
sample inputs.
