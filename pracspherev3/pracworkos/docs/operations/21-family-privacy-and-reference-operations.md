# Family Privacy & Reference Operations

## Family Member vs User

A Family Member is not automatically a login account.

`linked_user_id` is an association only.

Never grant workspace access merely because a Family Member points to a user.

Use Identity & Access membership/roles/permissions.

## Minors and Dependants

Treat Family Member records marked as minors/dependants as restricted.

Avoid exposing their names or details in generic notifications, logs or cross-workspace previews unless the authorized Family surface requires them.

## Health

Do not copy detailed Health & Medical data into Family.

Family Health references should carry the minimum coordination data necessary.

## Finance

When a Family Contribution references a Finance Transaction, do not count both as separate economic events.

Finance remains canonical for money.

## Documents

Document IDs are references into the shared Documents platform.

A Family link does not bypass the Document permission model.

## Emergency Information

Do not place emergency phone numbers or emergency notes into:

- generic global previews,
- routine logs,
- analytics dimensions,
- notification titles.

## Source references

Shared Tasks, Health references and Asset references do not grant access to their source record.

Resolve source permissions independently when showing source detail.
