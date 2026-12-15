# Schema difference: live file against yearly file

Written by `scripts/01b_profile_data.py` on 2026-12-14 06:40 UTC.

- Live file `J1_VIIRS_C2_Australia_NewZealand_7d__20261214T0042Z.csv`: **13 columns**.
- Yearly file `viirs-jpss1_2025_Australia.csv`: **15 columns**.
- Columns only in the yearly file: `instrument`, `type`.

| column | live file (3 most frequent values) | yearly file (3 most frequent values) | status |
|---|---|---|---|
| `latitude` | `-20.34693`, `-20.34888`, `-20.35278` | `-15.90192`, `-16.00961`, `-16.13478` | same |
| `longitude` | `122.67689`, `122.68013`, `125.73723` | `130.4984`, `130.51126`, `139.47752` | same |
| `bright_ti4` | `367`, `207.93`, `346.92` | `367`, `207.93`, `341.93` | same |
| `scan` | `0.39`, `0.42`, `0.43` | `0.39`, `0.4`, `0.41` | same |
| `track` | `0.36`, `0.37`, `0.38` | `0.36`, `0.37`, `0.38` | same |
| `acq_date` | `2026-12-08`, `2026-12-07`, `2026-12-06` | `2025-10-21`, `2025-10-22`, `2025-10-20` | same |
| `acq_time` | `0421`, `0440`, `0522` | `0437`, `0438`, `0419` | same |
| `satellite` | `N20` | `N20` | same |
| `instrument` | **column absent** | `VIIRS` | **only in the yearly file** |
| `confidence` | `nominal`, `low`, `high` | `n`, `l`, `h` | same |
| `version` | `2.0NRT` | `2` | same |
| `bright_ti5` | `296.01`, `293.63`, `298.98` | `292.13`, `291.29`, `290.91` | same |
| `frp` | `1.44`, `1.4`, `1.08` | `0.94`, `0.97`, `0.99` | same |
| `daynight` | `D`, `N` | `D`, `N` | same |
| `type` | **column absent** | `0`, `2`, `3` | **only in the yearly file** |

Same column, different codes:

- `confidence`: live file `high`, `low`, `nominal`; yearly file `h`, `l`, `n`.
- `version`: live file `2.0NRT`; yearly file `2`.
