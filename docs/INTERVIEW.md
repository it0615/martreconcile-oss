# MartReconcile interview notes

**What is the problem?** A new delivery can target an older business day. A latest-day filter can pass schema quality tests while silently missing a true report correction.

**Why two database operations?** dbt computes a private stage in its own sessions. The application publishes affected rows and their completed sequence in one PostgreSQL transaction after checking full history independently.

**What makes a day disappear?** Recompute all currently active keys for the old and new affected dates. If the previous day loses its last key, the affected-day set contains it and the replacement stage does not. Publication removes that stale row.

Run the [operator demo](DEPLOYMENT.md#inspect-the-workflow) and read the [SQL and recovery cases](../tests/integration/test_postgres.py).
