# Performance budget and scaling results

Source: `scripts/scaling.py` -> `reports/scaling/scaling.csv` (full file: 10,489,992 rows x 41 columns).
Hardware / OS / RAM: 8 CPU cores, 16 GB RAM (UCSD DSMLP Jupyter container, Linux, Python 3.11). One run per size, no repeats.

## Measurements

| Fraction | Rows | load_parquet | build_lookup | train_model* | Peak RSS |
|---|---|---|---|---|---|
| 1% | 104,900 | 4.17 s | 0.64 s | 1.78 s | 6.3 GB |
| 10% | 1,048,999 | 4.14 s | 7.57 s | 13.24 s | 6.5 GB |
| 100% | 10,489,992 | 4.09 s | 44.17 s | 48.57 s | 10.9 GB |

\* `train_model` calls `build_lookup` internally, so it includes that time. Subtracting it gives the model-fit part:
1.1 s (1%), 5.7 s (10%), 4.4 s (100%). Training is capped at 300,000 sampled rows, so the fit is roughly flat
once the data exceeds that size; the growth comes from aggregation.

Whole-script timings on the full file: `preliminary_eda.py` 7.15 s, `subset_eda.py` 5.19 s.

## What the numbers show

- **Aggregation (`build_lookup`) is the part that scales.** 10x more rows cost about 5.8x more time (10% -> 100%),
  so growth is at most linear.
- **Loading does not grow here because of how the benchmark is built:** `load_parquet` always reads the whole file
  (14 columns) and only then samples. So the 1% and 10% rows measure downstream steps on a sample; the
  ~6.3 GB baseline memory is the cost of loading the full file. This benchmark therefore does not measure
  loading scaling.
- **Memory is the binding constraint.** The full run peaks at 10.9 GB.

## Performance budget (proposed; the team should confirm the numbers)

| ID | Budget | Measured (100%) | Met? |
|---|---|---|---|
| PB-1 | Full rebuild (load + build_lookup + train) <= 120 s | 4.09 + 48.57 = 52.7 s | Yes |
| PB-2 | Peak memory <= 16 GB | 10.9 GB | Yes on a 16 GB machine; **no on an 8 GB machine** |
| PB-3 | Each EDA script <= 30 s on the full file | 7.15 s and 5.19 s | Yes |
| PB-4 | Aggregation time grows no faster than linearly with rows | 10x rows -> 5.8x time | Yes |

## Caveats to state in the report

- The budget was written **after** the measurements, so it documents the current behaviour rather than a target set in advance.
- Browser-side latency (page load, scoring in JavaScript) was **not measured**.
- Single run per size; timings vary with the machine, so treat them as order-of-magnitude.
- `train_model` and `build_lookup` overlap, so their times must not be added together.
