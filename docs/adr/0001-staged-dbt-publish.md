# ADR 0001 · Fixed dbt stage and a single published PostgreSQL transition

Date-watermark filtering misses later delivered events with older business dates. A complete rebuild can recompute all daily groups, with higher work at larger history sizes. A change can add to one date and remove the last event from another. Keep explicit affected dates and replace exactly their aggregates, deleting dates with no surviving key.

Execute the packaged dbt models against accepted immutable evidence in a private working schema. The dbt adapter runs in separate sessions and may commit its own stage. Its output is outside consumers' published schema. A separate PostgreSQL transaction then deletes/replaces the affected mart rows and advances progress together. An interrupted attempt cannot permanently advance progress ahead of the actual rows.

Only the fixed project and owner-configured Unix socket are supported. The separate staging and writer lock cost are part of the [architecture](../ARCHITECTURE.md).
