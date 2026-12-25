"""python run.py [--smoke]   Writes out/metrics.json, out/states.csv and two charts."""
import argparse
import json
import time
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd

from gasweather import analysis, data

EARLY, LATE = (2005, 2009), (2021, 2025)


def charts(states: pd.DataFrame, d: pd.DataFrame, out: Path) -> None:
    fig, ax = plt.subplots(figsize=(7, 10))
    order = states.sort_values("change_pct", ascending=False)
    colors = ["#1f5fa8" if s else "#9aa5b1" for s in order["significant"]]
    ax.hlines(order.index, order["low_pct"], order["high_pct"], color=colors, linewidth=2)
    ax.scatter(order["change_pct"], order.index, color=colors, s=22, zorder=3)
    ax.axvline(0, color="black", linewidth=0.8)
    ax.set_xlabel("Change in gas used per customer per degree of cold, % (95% interval)")
    ax.set_title("Same cold, how much gas? 2021-2025 against 2005-2009\n(blue: clear change, grey: could be chance)",
                 fontsize=11)
    ax.tick_params(axis="y", labelsize=7)
    fig.tight_layout(); fig.savefig(out / "change_by_state.png", dpi=150); plt.close(fig)
    fig, ax = plt.subplots(figsize=(7, 4.5))
    pick = "WI" if "WI" in set(d["state"]) else d["state"].iloc[0]
    for period, color in ((EARLY, "#c2571a"), (LATE, "#1f5fa8")):
        own = d[(d["state"] == pick) & d["year"].between(*period)]
        ax.scatter(own["hdd_day"], own["use"], s=16, color=color, label=f"{period[0]}-{period[1]}")
    ax.set_xlabel("Heating degree days per day (higher = colder)"); ax.set_ylabel("Cubic feet per customer per day")
    ax.set_title(f"Home gas use against cold, {pick}, one dot per month"); ax.legend(frameon=False)
    fig.tight_layout(); fig.savefig(out / "example_state.png", dpi=150); plt.close(fig)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--smoke", action="store_true", help="three states and one test year")
    args = parser.parse_args()
    began = time.perf_counter()
    d = data.load(Path("data"))
    years = [2025] if args.smoke else range(LATE[0], LATE[1] + 1)
    if args.smoke:
        d = d[d["state"].isin(["WI", "IL", "TX"])].reset_index(drop=True)
    out = Path("out_smoke" if args.smoke else "out"); out.mkdir(exist_ok=True)
    predicted = pd.concat([analysis.predict_year(d, y) for y in years])
    complete = predicted.dropna(subset=analysis.METHODS)
    states = analysis.sensitivity_change(d, EARLY, LATE)
    states.round(3).to_csv(out / "states.csv")
    charts(states, d, out)
    winter = complete[complete["moy"].isin([12, 1, 2])]
    per_state = complete.groupby("state")[["state", "month", "customers", "use", *analysis.METHODS]].apply(
        lambda s: analysis.errors(s)["error"])
    clear = states[states["significant"]]
    metrics = {
        "rows": len(d), "states": int(d["state"].nunique()), "test_months": len(complete),
        "dropped_test_rows": len(predicted) - len(complete),
        "error": analysis.errors(complete)["error"].round(4).to_dict(),
        "winter_error": analysis.errors(winter)["error"].round(4).to_dict(),
        "error_by_year": {int(y): analysis.errors(g)["error"].round(4).to_dict() for y, g in complete.groupby("year")},
        "states_line_beats_last_year": int((per_state["weather_line"] < per_state["last_year"]).sum()),
        "median_change_pct": round(states["change_pct"].median(), 1),
        "clear_drop": int((clear["change_pct"] < 0).sum()), "clear_rise": int((clear["change_pct"] > 0).sum()),
        "not_clear": int((~states["significant"]).sum()), "median_r2": round(states["r2"].median(), 3),
        "largest_drops": clear["change_pct"].head(5).round(1).to_dict(),
        "clear_rises": clear.query("change_pct > 0")["change_pct"].round(1).to_dict(),
        "WI": states.drop(columns="significant").loc["WI"].astype(float).round(3).to_dict() if "WI" in states.index else None,
        "seconds": round(time.perf_counter() - began, 1),
    }
    (out / "metrics.json").write_text(json.dumps(metrics, indent=2, default=str))
    print(json.dumps(metrics, indent=2, default=str))


if __name__ == "__main__":
    main()
