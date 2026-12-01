# Generic Relationship Pattern

PracWorkOS has many cross-module relationships.

A generic relationship mechanism may be useful for relationships such as:

- related-to,
- blocked-by,
- references,
- generated-from.

However, direct domain foreign keys should still be preferred for core relationships with strong semantics.

Example:

A Service Ticket's Client relationship is core domain data and should normally be modeled directly.

A loose RELATED_TO link between a Note and a Project may use the generic relationship system.

The final table design is defined in later database implementation specifications.
