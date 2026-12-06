# Requirements traceability

| Requirement | Acceptance | Implementation or evidence | Checks |
|---|---|---|---|
| P01-R01 | P01-A01, P01-A02 | [Daily mart and operator decision](SPEC.md) | P01-T01, P01-T02 |
| P01-R02 | P01-A01 | [Public market evidence](phases/phase-01.md#specification) | P01-T01 |
| P01-R03 | P01-A01, P01-A02 | [Existing dbt and SQLMesh capabilities](phases/phase-01.md#specification) | P01-T01, P01-T03 |
| P01-R04 | P01-A02 | [Expected daily rows](SPEC.md#expected-daily-rows) | P01-T02, P01-T03 |
| P01-R05 | P01-A02 | [Operating scope](SPEC.md#scope) | P01-T03 |

| Requirement | Acceptance | Implementation or evidence | Checks |
|---|---|---|---|
| P02-R01 | P02-A01 | [Versioned batch input](SPEC.md#version-1-batch-input) · P05 validation | P02-T01 |
| P02-R02 | P02-A01, P02-A02 | [Revision rules](SPEC.md#revision-and-replay-rules) · P05 source and oracle | P02-T01, P02-T02 |
| P02-R03 | P02-A01 | [Whole-batch and fingerprint rules](SPEC.md#revision-and-replay-rules) · P05/P06 durability | P02-T01, P02-T02 |
| P02-R04 | P02-A02, P02-A03 | [Expected daily rows](SPEC.md#expected-daily-rows) · P06 real dbt output | P02-T02, P02-T03 |
| P02-R05 | P02-A03 | [Read and commit boundaries](SPEC.md#operator-commands-and-read-boundaries) · P06 recovery | P02-T03 |
| P02-R06 | P02-A02, P02-A03 | [Independent reconciliation](SPEC.md#operator-commands-and-read-boundaries) · P05 oracle/P06 PostgreSQL | P02-T03 |
| P02-R07 | P02-A03 | [Commands and stable errors](SPEC.md#operator-commands-and-read-boundaries) · P07/P09 operation | P02-T03 |
