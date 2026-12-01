# Office Core Implementation Architecture

PW-007 introduces the first canonical Office domain records:

Client -> Project -> Service Ticket -> Job -> Task

The chain is common but not mandatory. Projects, Jobs and Tasks can exist without every upstream record where the specification permits it.

Office records remain canonical in the Office module. Global Productivity receives permission-safe references for My Work, Today, Calendar and Starred.

Permissions:

- office.client.read / manage
- office.project.read / manage
- office.ticket.read / manage
- office.job.read / manage
- office.task.read / manage

Workspace owners continue to receive grants-all semantics. Workspace administrators receive Office permissions through the migration. Workspace members receive Office read permissions.
