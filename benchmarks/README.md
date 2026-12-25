# Benchmarks

From an installed wheel environment, use PostgreSQL 17 on PATH and replay the actual dbt baselines and candidate on a private local cluster. The source archive includes the runner and all fixed models. The run owns its PostgreSQL process, temporary schemas and socket, and stops them on completion.

```sh
python -I benchmarks/evaluate.py > local-observations.json
python benchmarks/summarize.py local-observations.json
```

Defaults are fixed in the [evaluation protocol](../docs/evaluation/PROTOCOL.md). The [raw observations](results/local-postgres.json) retain input fingerprints, actual and oracle rows, mismatches, elapsed scopes and process resources. See the [local results](../docs/evaluation/RESULTS.md).

`python -I benchmarks/scale.py` measures the same routes on 100,000 synthetic events and splits the time into dbt, oracle and publication. See the [scale results](../docs/evaluation/SCALE.md).
