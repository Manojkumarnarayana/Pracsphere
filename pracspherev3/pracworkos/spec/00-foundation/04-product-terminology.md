# Product Terminology

## Organization (Tenant)

The unit of hard data isolation, billing, policy and administration. Every workspace, team, role, policy and record belongs to exactly one organization. "Tenant" and "organization" are interchangeable in platform and security specifications (see `spec/25-enterprise-tenancy-rbac/02-tenancy-model-decision.md`).

In the Assets & Property domain, "tenant" means a property occupant/lessee; that domain uses "occupant" or "lessee" where ambiguity is possible.

## Platform

The operator-level layer above all organizations. Platform roles belong to the deployment operator, never to customers.

## Workspace

A contextual container such as Office, Personal, Finance or Health & Medical, inside exactly one organization.

A workspace may enable selected modules and apply workspace-level defaults and permissions within what the organization allows.

## Module

A functional domain such as Projects, Service Tickets, Jobs, Tasks, Approvals or Documents.

## Record

A uniquely identifiable business object owned by a module.

## Project

A structured body of work with outcomes, milestones, participants, progress and linked execution records.

## Service Catalog Item

A reusable definition of a service that can be requested or delivered.

## Service Ticket

A request, case or service instance requiring triage, assignment, execution and resolution.

## Ticket Template

A reusable definition of ticket defaults, fields, service type, priority, SLA, jobs/checklists and routing behavior.

## Job Card

A reusable execution blueprint for standardized work.

A Job Card may define:

- steps,
- checklists,
- expected duration,
- required documents,
- responsible roles,
- dependencies,
- review requirements,
- approvals.

## Job

An actual executable unit of work.

A Job can be created:

- manually,
- from a Service Ticket,
- from a Project,
- from a Service Catalog request,
- from a Job Card,
- from Recurring.

## Task / Todo

A smaller actionable unit that may be standalone or linked to a Project, Ticket, Job or other record.

## Recurring Definition

A schedule/rule that generates or triggers work repeatedly.

The recurring definition is not the same record as each generated execution.

## Approval

A request requiring one or more decisions according to an approval workflow.

## Document

A managed file or document record with metadata, ownership, links, permissions and history.

## Event

A dated/time-based record represented in Calendar.

## Reminder

A notification-oriented record that prompts action at a configured time or condition.

## Notification

A delivered awareness item produced by an underlying event or business condition.

## Activity

A traceable action that occurred against a record or module.

## Comment

A discussion or note attached to a business record.

## Tag

A reusable label for organization and filtering.

## Client

A person or organisation receiving services or linked to Office work. A client is a business record, not an organization (tenant); a client may optionally be granted guest access.

## Principal

Anything that can be authorized: a user, a service identity or an external (guest) user.

## Permission

An atomic capability identified by a stable registry key in the form `<namespace>.<resource>.<action>` (for example `office.project.read`).

## Role

A named bundle of permissions with a scope type (platform, organization, workspace or team). System roles ship with the product; custom roles are organization-defined.

## Role Assignment

The grant of a role to a principal at one specific scope (the platform, an organization, a workspace or a team), optionally time-bound.

## Scope Condition

The record subset a granted permission applies to: self, assigned, team, workspace or organization.

## Membership

A principal's participation in an organization or workspace. Workspace membership requires organization membership.
