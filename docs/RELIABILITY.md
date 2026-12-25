# Reliability and safe operations

## Owned scope

Use explicit local PostgreSQL socket, role, database and `mr_` schema. The application verifies a private socket and owner and accepts no DSN or password argument. It ignores inherited database connection configuration in the dbt child and uses an empty owned password-file placeholder. Runtime dbt flags and profiles are generated from pinned settings and private temporary files. They take no external SQL or macros. The role must own the MartReconcile schema and its expected managed tables. An absent source schema can be initialized explicitly; an existing unfamiliar or incomplete schema is retained.

Before removing an abandoned or completed private stage, verify its registered attempt, namespace owner and exact owner marker. Only known stage tables are removed. PostgreSQL restrictive drops preserve externally referenced objects and turn unusual dependencies into a surfaced state problem. An old unpublished stage without that proof is retained. Review it with the operator before changing the evidence. A child stopping before publication cannot change the published rows or sequence.

## Trace a sequence

```sh
mr status --format text
mr audit --limit 20
mr mart
mr reconcile --expect-sequence 12
```

Use the shell wrapper from the [deployment guide](DEPLOYMENT.md#inspect-the-workflow) and replace the sequence with the actual boundary. Audit obtains recent accepted batches and recent materialization attempts from one snapshot, up to the supplied 1–100 bound per list. Follow the batch fingerprint and sequence from pending acceptance to a recognized start, finished state and published sequence. A staged attempt without a finish can indicate an interrupted invocation. A refused writer lock returns `busy` before opening a new stage. Input bodies, connection details and private paths are excluded from all results.

| Observation | Action |
|---|---|
| Accepted exceeds published | Inspect audit and resume the first pending sequence after checking the dbt or connection condition. |
| Busy writer | Inspect status while the holder runs. Retry the original batch or resume after the holder releases the lock. |
| dbt failure | Keep the old published boundary. Verify the pinned adapter and model/DB configuration, then resume the pending source. |
| Incompatible state or stage ownership | Preserve the schema and its marker/attempt evidence. Confirm the selected role and schema. Resolve ownership and dependencies before resume. |
| Reconciliation difference | Compare the displayed published sequence and named differing days. Read `boundary_matches` as a lead, not a verdict: a match is consistent with batch `before_sequence` being unapplied, and an outside edit can look the same. Null means the value matches no batch boundary, which can follow a skipped batch or an edit. Use `audit` to see which batches were published. Check immutable accepted history at the same boundary. Running resume rolls back a tentative publication that differs from full truth. |
| Process stopped after commit | Status may show the later published sequence even if the call returned no response. Resume skips exactly those sequences. |

The [real integration checks](../tests/integration/test_postgres.py) use an unrelated sentinel schema in their own cluster, a faulted SQL shape, forced child interruption, held advisory lock and an incompatible stage. They observe the mart from another connection and confirm normal operations afterward.

The boundary assumes a trusted local operator and PostgreSQL role. A superuser or an operator who manually rewrites the evidence can defeat local ownership proof. The supported environment excludes host compromise, high availability, replicas, external credentials and storage power-loss qualification. [Full-source review and exact-head evidence](phases/phase-09.md)
