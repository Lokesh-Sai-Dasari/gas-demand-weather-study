"""Download monthly home gas use (EIA) and heating degree days (NOAA), and join them. No keys needed."""
import io
import json
import re
import zipfile
from pathlib import Path

import pandas as pd
import requests

EIA_URL = "https://www.eia.gov/opendata/bulk/NG.zip"
NOAA_DIR = "https://www.ncei.noaa.gov/monitoring-content/data/us/climdiv/monthly/current/"
NOAA_INDEX = "https://www.ncei.noaa.gov/pub/data/cirs/climdiv/"
# NOAA numbers the 48 contiguous states alphabetically, 001 to 048.
STATES = ("AL AZ AR CA CO CT DE FL GA ID IL IN IA KS KY LA ME MD MA MI MN MS MO MT NE NV NH NJ NM NY NC ND OH OK "
          "OR PA RI SC SD TN TX UT VT VA WA WV WI WY").split()
USE = re.compile(r'^\{"series_id":"NG\.N3010([A-Z]{2})2\.M"')
CUSTOMERS = re.compile(r'^\{"series_id":"NG\.NA1501_S([A-Z]{2})_8\.A"')


def _get(url: str) -> bytes:
    reply = requests.get(url, timeout=180)
    reply.raise_for_status()
    return reply.content


def parse_eia(lines) -> tuple[pd.DataFrame, pd.DataFrame]:
    use, customers = [], []
    for line in lines:
        for pattern, target in ((USE, use), (CUSTOMERS, customers)):
            found = pattern.match(line)
            if found and found[1] in STATES:
                target += [(found[1], period, value) for period, value in json.loads(line)["data"]]
    use = pd.DataFrame(use, columns=["state", "period", "mmcf"])
    use["month"] = pd.to_datetime(use.pop("period"), format="%Y%m")
    customers = pd.DataFrame(customers, columns=["state", "year", "customers"]).astype({"year": int})
    return use, customers


def parse_noaa(text: str) -> pd.DataFrame:
    rows = []
    for line in text.splitlines():
        number, element, year = int(line[:3]), line[4:6], int(line[6:10])
        if number > 48 or element != "25":  # 25 = heating degree days; codes above 48 are regions
            continue
        for month in range(12):
            value = float(line[10 + 7 * month: 17 + 7 * month])
            if value >= 0:  # -9999 means the month has not happened yet
                rows.append((STATES[number - 1], pd.Timestamp(year, month + 1, 1), value))
    return pd.DataFrame(rows, columns=["state", "month", "hdd"])


def build(use: pd.DataFrame, customers: pd.DataFrame, hdd: pd.DataFrame) -> pd.DataFrame:
    hdd = hdd.sort_values(["state", "month"])
    days = hdd["month"].dt.days_in_month
    hdd = hdd.assign(hdd_day=hdd["hdd"] / days)
    # Meters are read through the month, so part of each month's gas was burned in the month before.
    hdd["hdd_day_before"] = hdd.groupby("state")["hdd_day"].shift(1)
    d = use.dropna().merge(hdd, on=["state", "month"])
    d["year"], d["moy"] = d["month"].dt.year, d["month"].dt.month
    d = d.merge(customers.dropna(), on=["state", "year"])
    # Cubic feet per customer per day, so that growth in customers and month length do not matter.
    d["use"] = d["mmcf"] * 1e6 / d["customers"] / d["month"].dt.days_in_month
    return d.dropna().sort_values(["state", "month"]).reset_index(drop=True)


def load(folder: Path) -> pd.DataFrame:
    path = folder / "panel.csv"
    if not path.exists():
        folder.mkdir(parents=True, exist_ok=True)
        with zipfile.ZipFile(io.BytesIO(_get(EIA_URL))) as archive:
            use, customers = parse_eia(archive.read("NG.txt").decode("utf-8", "replace").splitlines())
        name = re.search(r"climdiv-hddcst-v[\d.]+-\d{8}", _get(NOAA_INDEX).decode("utf-8", "replace"))[0]
        build(use, customers, parse_noaa(_get(NOAA_DIR + name).decode())).to_csv(path, index=False)
    return pd.read_csv(path, parse_dates=["month"])
