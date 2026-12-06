# Local deployment assumptions

Use on a trusted local PostgreSQL instance with a task-owned database or namespace and a private Unix socket. Give the operator role only its required database and namespace privileges. Run evaluation with a disposable task-owned test server, TCP listening disabled, and authored fixtures. Existing PostgreSQL services remain outside the validation scope.

The Python package will include a fixed dbt project with PostgreSQL adapter dependencies. On-prem installation uses an independently verified wheel and a wheelhouse prepared for the target Python and platform. Docker-only package checks and actual local dbt/PostgreSQL integration will be recorded separately. No application command accepts arbitrary SQL or remote connection credentials.

See [commands and snapshots](SPEC.md#operator-commands-and-read-boundaries) and [phase verification](PROGRESS.md).
