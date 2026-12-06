# Working on MartReconcile

Read the [specification](docs/SPEC.md), [roadmap](docs/ROADMAP.md) and current approved phase before editing.

- The Astra planning role defines phase requirements and evidence. The implementation role adds failing checks and implements those requirements. A separate Astra reviewer checks the exact head, owns CI and merge, and repeats regression on main.
- Create one phase branch from the preceding independently verified merge. Use Conventional Commits and one phase PR. Record requirement, criterion, test and evidence in [traceability](docs/REQUIREMENTS_TRACEABILITY.md), [progress](docs/PROGRESS.md) and the PR.
- Run `./scripts/ci.sh`. Put package code in `src/martreconcile/`, tests in `tests/`, measurement scripts and sanitized observations in `benchmarks/`.
- Use only task-owned PostgreSQL instances or schemas approved for this work and authored source data. Keep credentials, private data, external writes and original local paths outside Git and shared evidence. No modifications to the host's existing database services are part of the task.
