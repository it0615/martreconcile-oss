# ADR 0002 · Full replay from immutable source evidence

Comparing two copies of the candidate's latest-state selection can miss a shared bug. Full rebuild using the same dbt aggregate is a useful comparison route for cost. It is a second measurement, with an independent correctness reference that reconstructs every business key from the immutable event ledger at one snapshot.

Read accepted revisions no later than the published sequence and resolve keys and aggregates independently. Then compare actual published dates and both values to the full expected mapping. This costs a history scan but keeps the check independent of selective candidate work. A mismatching latest-key selection, date omission or stale aggregate can be represented distinctly. [Oracle read boundary](../ARCHITECTURE.md#independent-comparison-and-trust)
