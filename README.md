# gas-demand-weather-study

When a cold winter drives up home gas use, how much of that is just the weather, and are homes using less gas than they used to in the same cold? This project joins monthly home gas use for the 48 contiguous states (US Energy Information Administration) with heating degree days, a standard measure of how cold a month was (NOAA), and answers both questions.

Built with AI pair-programming (Claude Code); I reviewed and ran it.

## What it found

**Weather explains most of it.** Each year from 2021 to 2025 was predicted using only the ten years before it, with that year's actual weather given. The error is the total miss as a share of all gas used.

| Method | All months | December to February |
|---|---|---|
| Same month last year | 15.8% | 16.7% |
| Average of the last five years | 13.0% | 13.3% |
| Straight line on cold, one per state | 10.1% | **4.4%** |
| Boosted trees (scikit-learn), all states together | **5.9%** | 5.0% |

The straight line is the best method in winter, when it matters most, and it is much easier to explain. It loses to the trees over the rest of the year, when gas use depends less on cold.

**Most states use less gas for the same cold.** Comparing 2021-2025 with 2005-2009, the gas used per customer per degree of cold fell by 7.2% in the median state. The drop is clear in 28 states, 17 could be chance, and 3 went up (Georgia, New York and Maine).

![Change by state](docs/change_by_state.png)

## Run it

```bash
pip install -r requirements.txt
pytest -q               # 6 tests, no network
python run.py --smoke   # three states, one test year
python run.py           # the full study, a few seconds once the data is downloaded
```

## How it works

- `gasweather/data.py` downloads and joins the data. Gas use is turned into cubic feet per customer per day, so that growth in customers and the length of a month do not matter. Meters are read through the month, so the previous month's cold is included too.
- `gasweather/analysis.py` makes the predictions and tests the change. One month's miss carries into the next, so the confidence intervals use errors that allow for that (HAC). Testing 48 states at once would throw up false alarms, so the false discovery rate is held at 5%.
- The tests build gas use from a known rule and check that the analysis finds a 20% drop when there is one, finds none when there is none, and never uses the year it is predicting.

## Limits

- The predictions are given the real weather of the year they predict. They show how much weather explains, not how good a forecast made in advance would be.
- A drop per customer can come from better insulation and furnaces, from homes moving some heating to electricity, or from a different mix of customers. This data cannot tell those apart. Maine's 47% rise is a likely example of the mix changing, but I have not verified that.
- State averages hide differences between households.

Data: EIA natural gas bulk file and NOAA nClimDiv, both public.
