# Scale benchmark at 100,000 events

This is a later, separate measurement from the [original experiment](RESULTS.md), which stops at 800 keys. The data is synthetic. [Raw observations](../../benchmarks/results/scale-100k.json) · [Runner](../../benchmarks/scale.py)

**Selective rebuild did not win.** With one late event it wrote 1 mart row instead of 1,000 and took the same time as a full rebuild. With 10,000 moved keys it was about 2% slower.

## Setup

The ledger starts with 100,000 events over 1,000 days, sent as ten batches of 10,000, the `MAX_EVENTS` limit. Five sparse batches of one late event follow, then five dense batches of 10,000 date-moving revisions that touch every day. The ledger ends at 150,005 events. All routes read the same ledger at the same boundary, one after another, in rotating order. Statistics are refreshed before each round.

The host was macOS 27.2.1 arm64 with PostgreSQL 17.6, dbt-core 1.12.8, dbt-postgres 1.11.0 and Python 3.11.14. Other programs were running on it.

## Median time per batch, in milliseconds

| Batch | Route | Exact runs | Mart rows written | dbt total | of which models | Oracle | Publish | Total |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| Sparse | Watermark | 0/5 | 1 | 2,123.7 | 94.3 | 85.8 | – | 2,206.7 |
| Sparse | Full | 5/5 | 1,000 | 2,113.6 | 74.2 | 82.9 | – | 2,198.1 |
| Sparse | Candidate | 5/5 | 1 | 2,110.0 | 66.7 | 81.7 | 3.1 | 2,197.7 |
| Dense | Watermark | 0/5 | 1 | 2,140.1 | 105.0 | 106.5 | – | 2,256.7 |
| Dense | Full | 5/5 | 1,000 | 2,110.2 | 85.0 | 105.8 | – | 2,217.8 |
| Dense | Candidate | 5/5 | 1,000 | 2,162.6 | 106.1 | 103.1 | 4.8 | 2,266.7 |

- dbt total includes process start and project parsing. "Models" is the time dbt reports for the model SQL.
- The full and watermark routes write their table inside dbt, so they have no separate publish time. The oracle check is added to them so that totals compare like with like.
- Each median is taken on its own, so the parts need not add up to the total.

## What the split shows

About 2 of the 2.2 seconds is dbt starting and parsing, which every route pays. The candidate's models also read the whole ledger to find each key's latest revision, so writing fewer rows saves only a few milliseconds of SQL. The oracle takes about as long as the models and also grows with the ledger. Skipping unchanged days would matter only with many more days, or with a stored latest-state table that removes the ledger scan. Neither was tested.

The case for the candidate here is correctness with fewer rows written, not speed. The watermark was wrong in every run: on one day after the sparse batches, and on 999 of 1,000 days after the dense ones.

## Limits

These are five runs per cell on one shared machine, so differences of a few percent are not significant. PostgreSQL server CPU and memory were not measured. No result is published for 1,000,000 events because that run exceeded the five-minute budget. These times are not comparable with the original experiment, which used another Python version and a project without dbt tests.

```sh
python -I benchmarks/scale.py --repetitions 5 > scale.json
```
