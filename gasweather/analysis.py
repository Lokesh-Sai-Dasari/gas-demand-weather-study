"""Two questions: how well does weather predict gas use, and has use at the same weather changed?"""
import numpy as np
import pandas as pd
import statsmodels.api as sm
from sklearn.ensemble import HistGradientBoostingRegressor
from statsmodels.stats.multitest import multipletests

WEATHER = ["hdd_day", "hdd_day_before"]


def design(d: pd.DataFrame) -> pd.DataFrame:
    x = d[WEATHER].copy()
    x["trend"] = d["year"] + (d["moy"] - 1) / 12 - 2015
    return sm.add_constant(x, has_constant="add")


def predict_year(d: pd.DataFrame, year: int, history: int = 10) -> pd.DataFrame:
    """Predict one year using only the years before it. Weather for the year itself is taken as known."""
    train = d[d["year"].between(year - history, year - 1)]
    test = d[d["year"] == year].copy()
    keys = [test["state"], test["moy"]]
    before = d.set_index(["state", "year", "moy"])["use"]
    test["last_year"] = before.reindex(pd.MultiIndex.from_arrays([keys[0], test["year"] - 1, keys[1]])).to_numpy()
    recent = train[train["year"] >= year - 5].groupby(["state", "moy"])["use"].mean()
    test["five_year_average"] = recent.reindex(pd.MultiIndex.from_arrays(keys)).to_numpy()
    test["weather_line"] = np.nan
    for state, part in test.groupby("state"):
        own = train[train["state"] == state]
        test.loc[part.index, "weather_line"] = sm.OLS(own["use"], design(own)).fit().predict(design(part))
    features = [*WEATHER, "moy", "year", "state"]
    as_x = lambda f: f[features].assign(state=pd.Categorical(f["state"], sorted(d["state"].unique())))
    boosted = HistGradientBoostingRegressor(categorical_features=["state"], random_state=0, max_iter=300)
    test["boosted_trees"] = boosted.fit(as_x(train), train["use"]).predict(as_x(test))
    return test


METHODS = ["last_year", "five_year_average", "weather_line", "boosted_trees"]


def errors(predictions: pd.DataFrame) -> pd.DataFrame:
    """Total absolute error as a share of total gas used, weighted by customers so big states count more."""
    volume = predictions["customers"] * predictions["month"].dt.days_in_month
    actual = (predictions["use"] * volume).sum()
    return pd.DataFrame({m: [((predictions[m] - predictions["use"]).abs() * volume).sum() / actual]
                         for m in METHODS}, index=["error"]).T


def sensitivity_change(d: pd.DataFrame, early: tuple[int, int], late: tuple[int, int]) -> pd.DataFrame:
    """Per state: gas per customer per degree day in two periods, and a confidence interval on the change."""
    rows = []
    for state, own in d.groupby("state"):
        own = own[own["year"].between(*early) | own["year"].between(*late)]
        is_late = own["year"].between(*late).astype(float)
        x = own[WEATHER].copy()
        x["late"] = is_late
        for name in WEATHER:
            x[name + "_late"] = own[name] * is_late
        # HAC errors, because one month's miss carries over into the next.
        fit = sm.OLS(own["use"], sm.add_constant(x)).fit(cov_type="HAC", cov_kwds={"maxlags": 12})
        before = fit.params["hdd_day"] + fit.params["hdd_day_before"]
        test = fit.t_test("hdd_day_late + hdd_day_before_late = 0")
        low, high = test.conf_int()[0]
        change = float(np.squeeze(test.effect))
        rows.append(dict(state=state, early=before, late=before + change, change_pct=100 * change / before,
                         low_pct=100 * low / before, high_pct=100 * high / before,
                         p=float(np.squeeze(test.pvalue)), r2=fit.rsquared))
    out = pd.DataFrame(rows).set_index("state")
    # 48 tests at once: control the false discovery rate at 5%.
    out["significant"] = multipletests(out["p"], alpha=0.05, method="fdr_bh")[0]
    return out.sort_values("change_pct")
