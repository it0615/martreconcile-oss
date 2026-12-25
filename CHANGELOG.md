# Changelog

## Unreleased

- Fixed the demo and test cluster on macOS when neither `LC_ALL` nor `LANG` is set.
- Added dbt tests for the source and models. Parsing them adds about 0.15 s to each `resume` on the development host.
- `reconcile` reports, for each wrong day, the last batch boundary its value matches.
- Added a [scale benchmark](docs/evaluation/SCALE.md), hosted CI on Ubuntu with PostgreSQL 17, and a parallel test runner.

## 0.1.0

- Added strict immutable revision intake and real local PostgreSQL/dbt daily publication.
- Added selective affected-date SQL, same-transaction progress and independent full-history reconciliation.
- Added read-boundary controls, owned staging cleanup, bounded audit and real interruption recovery.
- Published actual baseline and candidate data, a reproducible operator demo, and private exact-commit wheel, source and offline dependency packaging. [Release verification](docs/evaluation/RELEASE.md)
