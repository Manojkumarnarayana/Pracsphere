# Folders, Collections & Organization

## Principle

PracWorkOS should not require deep folder trees to organize every file.

Records, tags, document types and relationships provide primary context.

## Optional Folders

Folder-like organization may be supported for user familiarity.

Potential fields:

- id
- workspace_id
- parent_id
- name
- visibility
- created_at

## Collections

A Collection may group documents without physical storage movement.

## Rules

- moving between folders does not move physical storage object,
- document identity remains stable,
- record links remain intact.

## Acceptance Criteria

- folders are optional,
- collections can group documents,
- storage location is independent from logical organization,
- deep nesting can be limited.
