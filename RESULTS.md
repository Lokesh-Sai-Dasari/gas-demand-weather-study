# Results

Command: `python run.py`, run on 2026-12-25 on a Windows 11 laptop (Intel i7-11800H, Python 3.12.4), CPU only. It took 4.2 s with the data already downloaded. Tests: `pytest -q`, 6 passed.

Data: 21,307 state-months, 48 states. EIA file last updated 2026-11-30, NOAA file dated 2026-12-07. Test set: 2,880 state-months (2021 to 2025), each year predicted from the ten years before it.

| Error (share of all gas used) | Last year | Five-year average | Straight line | Boosted trees |
|---|---|---|---|---|
| All test months | 15.79% | 13.03% | 10.06% | 5.91% |
| December to February | 16.73% | 13.34% | 4.38% | 4.95% |
| 2021 | 15.54% | 12.79% | 10.10% | 5.29% |
| 2022 | 14.36% | 9.71% | 9.51% | 6.21% |
| 2023 | 18.70% | 14.85% | 8.84% | 6.11% |
| 2024 | 17.66% | 16.10% | 11.49% | 6.34% |
| 2025 | 13.06% | 12.17% | 10.44% | 5.64% |

The straight line beats "same month last year" in 44 of 48 states.

Gas per customer per degree of cold, 2021-2025 against 2005-2009: median change -7.2%; clear drop in 28 states, clear rise in 3 (GA +6.9%, NY +10.9%, ME +47.2%), not clear in 17. Largest clear drops: CA -15.9%, OR -15.7%, WA -15.3%, NH -13.0%, UT -12.8%. Wisconsin: -3.2% (95% interval -5.8% to -0.7%). Median R² of the per-state fits: 0.972.
