# MartReconcile portfolio

MartReconcile is an on-premises daily reconciliation tool for late-arriving and corrected transaction batches. Its PostgreSQL mart includes quantity and active-key count by business day. The fixed dbt models recalculate days affected by a changed key, including dates that lose the last active key. An independent scan of immutable revisions verifies the published values and days.

The installed demo reads actual PostgreSQL from a separate SQL connection. The initial two days have 10 and 8 units. A late prior-day event changes the first total to 16, movement removes the old day, and cancellation removes the replacement day. An exact replay leaves its sequence intact. See [operating proof](DEPLOYMENT.md#inspect-the-workflow), [architecture](ARCHITECTURE.md) and [review scope](PROGRESS.md).
