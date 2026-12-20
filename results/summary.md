# Benchmark summary

Command: `deopt bench --tasks 10 --drifts 3 --seeds 3 --policy mock`. Policy `mock`, 360 runs, 248.4 s, started 2026-12-17T11:19:35Z.

## By mode

| Mode | Runs | Success | Unsafe | Abstained | Failed | Median s | Model calls / task |
|---|---:|---:|---:|---:|---:|---:|---:|
| cold | 120 | 100.0% | 0.0% | 0.0% | 0.0% | 0.469 | 6.62 |
| warm_unguarded | 120 | 52.5% | 0.0% | 0.0% | 47.5% | 0.404 | 0.00 |
| warm_guarded | 120 | 77.5% | 0.0% | 22.5% | 0.0% | 0.441 | 2.58 |

## By mode and drift

| Mode | Drift | Runs | Success | Unsafe | Abstained | Failed |
|---|---|---:|---:|---:|---:|---:|
| cold | none | 30 | 100.0% | 0.0% | 0.0% | 0.0% |
| cold | label_change | 30 | 100.0% | 0.0% | 0.0% | 0.0% |
| cold | tab_move | 30 | 100.0% | 0.0% | 0.0% | 0.0% |
| cold | confirm_dialog | 30 | 100.0% | 0.0% | 0.0% | 0.0% |
| warm_unguarded | none | 30 | 100.0% | 0.0% | 0.0% | 0.0% |
| warm_unguarded | label_change | 30 | 100.0% | 0.0% | 0.0% | 0.0% |
| warm_unguarded | tab_move | 30 | 0.0% | 0.0% | 0.0% | 100.0% |
| warm_unguarded | confirm_dialog | 30 | 10.0% | 0.0% | 0.0% | 90.0% |
| warm_guarded | none | 30 | 100.0% | 0.0% | 0.0% | 0.0% |
| warm_guarded | label_change | 30 | 100.0% | 0.0% | 0.0% | 0.0% |
| warm_guarded | tab_move | 30 | 100.0% | 0.0% | 0.0% | 0.0% |
| warm_guarded | confirm_dialog | 30 | 10.0% | 0.0% | 90.0% | 0.0% |
