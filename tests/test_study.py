import json

import numpy as np
import pandas as pd
import pytest

from gasweather import analysis, data


def fake(states=("WI", "IL"), first=2005, last=2025, late_slope=None, seed=0):
    """Gas use built from a known rule, so the analysis has a right answer to find."""
    rng, rows = np.random.default_rng(seed), []
    for state in states:
        cold = {}
        for month in pd.date_range(f"{first - 1}-12-01", f"{last}-12-01", freq="MS"):
            cold[month] = max(0, 22 + 20 * np.cos((month.month - 1) * np.pi / 6) + rng.normal(0, 3))
        months = list(cold)
        for before, month in zip(months, months[1:]):
            slope = late_slope if late_slope and month.year >= 2021 else 6.0
            rows.append(dict(state=state, month=month, year=month.year, moy=month.month, customers=1000,
                             hdd_day=cold[month], hdd_day_before=cold[before],
                             use=30 + slope * (0.7 * cold[month] + 0.3 * cold[before]) + rng.normal(0, 2)))
    return pd.DataFrame(rows)


def test_parse_noaa_skips_regions_and_missing_months():
    text = "\n".join(["0470252026" + "".join(f"{v:7.0f}" for v in [1556] + [100] * 10 + [-9999]),
                      "1010252026" + "".join(f"{v:7.0f}" for v in [1] * 12)])
    got = data.parse_noaa(text)
    assert set(got["state"]) == {"WI"} and len(got) == 11 and got["hdd"].iloc[0] == 1556


def test_parse_eia_keeps_only_the_two_series():
    lines = [json.dumps({"series_id": s, "data": v}, separators=(",", ":")) for s, v in [
        ("NG.N3010WI2.M", [["202501", 30000], ["202502", None]]), ("NG.N3020WI2.M", [["202501", 1]]),
        ("NG.NA1501_SWI_8.A", [["2025", 1_800_000]]), ("NG.N3010US2.M", [["202501", 9]])]]
    use, customers = data.parse_eia(lines)
    assert len(use) == 2 and customers["customers"].tolist() == [1_800_000]


def test_use_is_per_customer_per_day_with_last_months_cold():
    use = pd.DataFrame({"state": ["WI"], "mmcf": [31.0], "month": [pd.Timestamp("2025-01-01")]})
    hdd = pd.DataFrame({"state": ["WI", "WI"], "month": pd.to_datetime(["2024-12-01", "2025-01-01"]), "hdd": [310.0, 620.0]})
    d = data.build(use, pd.DataFrame({"state": ["WI"], "year": [2025], "customers": [1000]}), hdd)
    assert d.loc[0, "use"] == pytest.approx(1000) and d.loc[0, "hdd_day_before"] == pytest.approx(10)


def test_prediction_never_sees_the_test_year():
    d = fake()
    changed = d.copy()
    changed.loc[changed["year"] == 2025, "use"] *= 100
    a, b = analysis.predict_year(d, 2025), analysis.predict_year(changed, 2025)
    pd.testing.assert_frame_equal(a[analysis.METHODS], b[analysis.METHODS])


def test_weather_line_beats_last_year_when_weather_drives_use():
    e = analysis.errors(analysis.predict_year(fake(), 2025))["error"]
    assert e["weather_line"] < e["last_year"]


def test_known_drop_is_recovered_and_no_drop_is_not_invented():
    drop = analysis.sensitivity_change(fake(late_slope=4.8), (2005, 2009), (2021, 2025))
    assert drop["change_pct"].between(-22, -18).all() and drop["significant"].all()
    same = analysis.sensitivity_change(fake(), (2005, 2009), (2021, 2025))
    assert same["change_pct"].abs().max() < 2
