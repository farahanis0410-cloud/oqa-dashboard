"""Load and analyse the VMI pin test data (Ground / Datum / Latch / Slug pin).

Source: the "Mechanical Report FVMI" Google Sheet (secret `vmi_sheet_id`).
Each row of a pin tab is one test (a sub-group of 3 to 12 readings: #1, #2, ...).

* Mean / Stdev / UCL / LCL / USL / LSL columns written in the pin tabs are NOT used: they are
  misaligned or show #REF! in places. Everything is recalculated from the raw readings.
* Limits come from one table: tab "Ctrl & Spec Limit By Model" (Model, Description, USL, LSL, UCL, LCL).
  Empty cells = no limit. If all the limits of a row hold the same number (for example Pull Test
  2.25 / 2.25 / 2.25 / 2.25) it is read as a minimum requirement, i.e. LSL only.

For offline testing set VMI_DATA_DIR to a folder with one CSV per tab (header row included).
"""
import math
import os
import re

import numpy as np
import pandas as pd
import streamlit as st

from data_loader import _parse_date, gspread_client

PIN_TABS = {"Ground Pin": "GP", "Datum Pin": "DP", "Latch Pin": "LP", "Slug Pin": "SP"}
LIMITS_TAB = "Ctrl & Spec Limit By Model"
SAMPLE_COL = re.compile(r"^(sample\s*)?#\s*(\d+)$", re.I)

CPK_OK, CPK_WATCH = 1.33, 1.0


def _norm(s) -> str:
    return re.sub(r"[^a-z0-9]", "", str(s).lower())


def _clean_test(s) -> str:
    s = re.sub(r"\s+", " ", str(s)).strip()
    return re.sub(r"\s*\(", " (", s)


def _safe_date(x):
    """Date, or NaT when the cell is empty, unreadable or outside 2000-2100 (typos such as 'Jan-25')."""
    try:
        d = _parse_date(x)
    except Exception:
        return pd.NaT
    return d if pd.notna(d) and 2000 <= d.year <= 2100 else pd.NaT


def _num(x):
    try:
        v = float(str(x).replace(",", "").strip())
    except (TypeError, ValueError):
        return np.nan
    return v if math.isfinite(v) else np.nan


# ---------------------------------------------------------------- reading
def _read_raw() -> dict:
    """Return {tab name (stripped): list of rows} straight from the sheet or the offline CSVs."""
    folder = os.environ.get("VMI_DATA_DIR")
    out = {}
    if folder:
        for name in [*PIN_TABS, LIMITS_TAB]:
            path = os.path.join(folder, f"{name}.csv")
            if os.path.exists(path):
                out[name] = pd.read_csv(path, header=None, dtype=str, keep_default_na=False).values.tolist()
        return out
    if "vmi_sheet_id" not in st.secrets:
        st.error("Secrets are missing `vmi_sheet_id` (the Google Sheet with the VMI pin test data). "
                 "Add it in Manage app > Settings > Secrets and share that Sheet with the service account.")
        st.stop()
    sh = gspread_client().open_by_key(st.secrets["vmi_sheet_id"])
    for ws in sh.worksheets():
        name = ws.title.strip()
        if name in PIN_TABS or name == LIMITS_TAB:
            out[name] = ws.get_all_values(value_render_option="UNFORMATTED_VALUE")
    return out


def _parse_limits(rows) -> pd.DataFrame:
    recs = []
    for r in rows[1:] if rows else []:
        r = list(r) + [""] * 6
        if str(r[0]).strip().lower() in ("", "model"):
            continue
        usl, lsl, ucl, lcl = (_num(v) for v in r[2:6])
        nums = [v for v in (usl, lsl, ucl, lcl) if not np.isnan(v)]
        if nums and len(set(nums)) == 1:          # same number everywhere = minimum requirement
            usl, ucl, lcl, lsl = np.nan, np.nan, np.nan, nums[0]
        recs.append({"mkey": _norm(r[0]), "tkey": _norm(r[1]), "USL": usl, "LSL": lsl, "UCL": ucl, "LCL": lcl})
    cols = ["mkey", "tkey", "USL", "LSL", "UCL", "LCL"]
    return pd.DataFrame(recs, columns=cols).drop_duplicates(["mkey", "tkey"], keep="last")


def _parse_pin_tab(rows, pin_type: str) -> pd.DataFrame:
    if not rows or len(rows) < 2:
        return pd.DataFrame()
    header = [str(h).strip() for h in rows[0]]
    df = pd.DataFrame(rows[1:], columns=range(len(header)))
    names = {h.lower(): i for i, h in enumerate(header) if h}
    sample_idx = [i for i, h in enumerate(header) if SAMPLE_COL.match(h)]

    def col(*cands):
        for c in cands:
            if c in names:
                return df[names[c]]
        return pd.Series([""] * len(df), index=df.index)

    out = pd.DataFrame({
        "Date": pd.to_datetime(col("date").map(_safe_date), errors="coerce"),
        "Shift": col("shift").astype(str).str.strip(),
        "WW": col("week").astype(str).str.strip(),
        "Model": col("model").astype(str).str.strip(),
        "PinType": col("pin type").astype(str).str.strip().replace("", pin_type),
        "Fixture": col("fixture no").astype(str).str.strip(),
        "Test": col("description").map(_clean_test),
        "AutoLine": col("auto line").astype(str).str.strip(),
        "MFG ID": col("mfg id").astype(str).str.strip(),
        "Lot": col("pin lot #").astype(str).str.strip(),
    })
    if "description" not in names:               # Slug Pin has no description column
        out["Test"] = "Push Test (SP)"
    vals = df[sample_idx].apply(lambda s: s.map(_num)).to_numpy(dtype=float)
    out["Values"] = [list(v[~np.isnan(v)]) for v in vals]
    has_data = (out["Model"] != "") & (out["Values"].map(len) > 0)
    bad = has_data & out["Date"].isna()           # a test with readings but no usable date
    out.attrs["skipped"] = int(bad.sum())
    return out[has_data & out["Date"].notna()]


@st.cache_data(ttl=300, show_spinner="Loading VMI pin test data...")
def load_vmi() -> pd.DataFrame:
    raw = _read_raw()
    frames = [_parse_pin_tab(raw.get(tab), pt) for tab, pt in PIN_TABS.items()]
    frames = [f for f in frames if not f.empty]
    if not frames:
        return pd.DataFrame()
    skipped = sum(f.attrs.get("skipped", 0) for f in frames)
    t = pd.concat(frames, ignore_index=True)
    t["Model"] = t["Model"].str.replace(r"\s+", " ", regex=True)
    t["TestType"] = np.where(t["Test"].str.contains(r"^(?:pull|push)", case=False, regex=True), "Force", "Height")
    t["Position"] = t["Test"].str.extract(r"\(([^)]+)\)")[0].fillna(t["PinType"])
    arr = t["Values"]
    t["n"] = arr.map(len)
    t["Mean"] = arr.map(np.mean)
    t["Std"] = arr.map(lambda v: float(np.std(v, ddof=1)) if len(v) > 1 else np.nan)
    t["Min"] = arr.map(min)
    t["Max"] = arr.map(max)
    lim = _parse_limits(raw.get(LIMITS_TAB))
    t["mkey"], t["tkey"] = t["Model"].map(_norm), t["Test"].map(_norm)
    t = t.merge(lim, on=["mkey", "tkey"], how="left").drop(columns=["mkey", "tkey"])
    t["Fail"] = ((t["LSL"].notna() & (t["Min"] < t["LSL"])) | (t["USL"].notna() & (t["Max"] > t["USL"])))
    t["HasLimit"] = t[["USL", "LSL"]].notna().any(axis=1)
    t = t.sort_values(["Date", "Model", "Test"]).reset_index(drop=True).assign(Seq=lambda d: range(len(d)))
    t.attrs["skipped"] = skipped
    return t


# ---------------------------------------------------------------- statistics
def pooled_sigma(sub: pd.DataFrame) -> float:
    """Within-subgroup standard deviation (pooled over the tests)."""
    v = sub.loc[sub["n"] > 1, "Std"] ** 2
    return float(np.sqrt(v.mean())) if len(v) else np.nan


def capability(sub: pd.DataFrame) -> dict:
    """Mean, sigma, Cp and Cpk for one Model + Test group (all readings, overall sigma)."""
    x = np.concatenate(sub["Values"].to_list()) if len(sub) else np.array([])
    out = {"readings": len(x), "tests": len(sub), "mean": np.nan, "sd": np.nan, "min": np.nan, "max": np.nan,
           "cp": np.nan, "cpk": np.nan, "fails": int(sub["Fail"].sum()) if len(sub) else 0}
    if not len(x):
        return out
    out.update(mean=float(x.mean()), sd=float(x.std(ddof=1)) if len(x) > 1 else np.nan, min=float(x.min()), max=float(x.max()))
    usl = sub["USL"].dropna().iloc[-1] if sub["USL"].notna().any() else np.nan
    lsl = sub["LSL"].dropna().iloc[-1] if sub["LSL"].notna().any() else np.nan
    out["usl"], out["lsl"] = usl, lsl
    sd = out["sd"]
    if sd and not np.isnan(sd) and sd > 0:
        up = (usl - out["mean"]) / (3 * sd) if not np.isnan(usl) else np.nan
        lo = (out["mean"] - lsl) / (3 * sd) if not np.isnan(lsl) else np.nan
        cands = [v for v in (up, lo) if not np.isnan(v)]
        out["cpk"] = min(cands) if cands else np.nan
        if not np.isnan(usl) and not np.isnan(lsl):
            out["cp"] = (usl - lsl) / (6 * sd)
    return out


def status_of(cap: dict, ooc: int = 0) -> str:
    if np.isnan(cap.get("usl", np.nan)) and np.isnan(cap.get("lsl", np.nan)):
        return "No limit"
    if cap["fails"] > 0 or (not np.isnan(cap["cpk"]) and cap["cpk"] < CPK_WATCH):
        return "Alert"
    if ooc > 0 or (not np.isnan(cap["cpk"]) and cap["cpk"] < CPK_OK):
        return "Watch"
    return "OK"


def flag_control(t: pd.DataFrame, mode: str = "sheet") -> pd.DataFrame:
    """Add Centre / UCLr / LCLr (limits actually used) and OOC (sub-group mean outside them).

    mode "sheet": UCL/LCL from the limits tab, calculated where the tab has none.
    mode "calc" : always mean +/- 3 sigma_within / sqrt(n), from the data shown.
    """
    t = t.copy()
    for c in ("Centre", "UCLr", "LCLr"):
        t[c] = np.nan
    for _, g in t.groupby(["Model", "Test"], sort=False):
        x = np.concatenate(g["Values"].to_list())
        centre, sw = float(x.mean()), pooled_sigma(g)
        half = 3 * sw / np.sqrt(g["n"]) if not np.isnan(sw) else pd.Series(np.nan, index=g.index)
        cu, cl = centre + half, centre - half
        if mode == "sheet":
            cu, cl = g["UCL"].fillna(cu), g["LCL"].fillna(cl)
        t.loc[g.index, "Centre"], t.loc[g.index, "UCLr"], t.loc[g.index, "LCLr"] = centre, cu, cl
    t["OOC"] = (t["Mean"] > t["UCLr"]) | (t["Mean"] < t["LCLr"])
    return t


def summarize(t: pd.DataFrame) -> pd.DataFrame:
    """One row per Model + Test: capability, fails and status (worst first). `t` must come from flag_control."""
    rows = []
    for (model, test), g in t.groupby(["Model", "Test"], sort=False):
        c = capability(g)
        ooc = int(g["OOC"].sum())
        rows.append({"Model": model, "Test": test, "TestType": g["TestType"].iloc[0], "Tests": c["tests"],
                     "Readings": c["readings"], "Mean": c["mean"], "Std": c["sd"], "Min": c["min"], "Max": c["max"],
                     "LSL": c.get("lsl", np.nan), "USL": c.get("usl", np.nan), "Cp": c["cp"], "Cpk": c["cpk"],
                     "Fails": c["fails"], "OOC": ooc, "Status": status_of(c, ooc), "Last test": g["Date"].max()})
    s = pd.DataFrame(rows)
    if s.empty:
        return s
    order = {"Alert": 0, "Watch": 1, "OK": 2, "No limit": 3}
    return s.sort_values(by=["Status", "Cpk"], key=lambda c: c.map(order) if c.name == "Status" else c.fillna(99)
                         ).reset_index(drop=True)
