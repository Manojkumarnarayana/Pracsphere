# Automation Definition

## Purpose

An Automation Definition describes a reusable rule.

## Core Fields

Potential:

- id
- workspace_id
- name
- description
- status
- trigger_type
- trigger_config
- condition_tree
- actions
- execution_policy
- rate_limit_policy
- owner
- created_at
- updated_at
- version

## Status

- Draft
- Active
- Paused
- Disabled
- Archived

## Principle

Automation definitions are configuration.

Automation runs are execution history.

## Acceptance Criteria

- definition and run history are separate,
- versioning is supported,
- pause/activate are supported,
- trigger/condition/action are explicit.
