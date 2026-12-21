"""Load the three raw tabs (Lots, Inspections, Defects) and calculate the
OQA metrics (LAR, Status, Total Lot Buy Off, DPPM, % Defect Rate).

Data comes from the Google Sheet written by the AppSheet app.
For offline testing set the environment variable OQA_DATA_DIR to a folder
that holds Lots.csv, Inspections.csv and Defects.csv (with header rows).
"""
import os
import re

import pandas as pd
import streamlit as st

ROUNDS = ["Fresh", "x1", "x2", "x3", "x4", "x5", "x6", "x7"]
TABS = ["Lots", "Inspections", "Defects"]
LOT_NUM = ["Lots Inspected", "Lot Qty", "Sample Per Lot", "Sample Inspected"]
INSP_NUM = ["Lots Inspected", "Lots Accepted", "Lots Rejected"]
DEF_NUM = ["Qty"]


def _to_num(s: pd.Series) -> pd.Series:
    return pd.to_numeric(s.astype(str).str.replace(",", "", regex=False), errors="coerce").fillna(0)


def _parse_date(x):
    if x is None or (isinstance(x, float) and pd.isna(x)) or x == "":
        return pd.NaT
    if isinstance(x, (int, float)):  # Google serial number
        return pd.Timestamp("1899-12-30") + pd.to_timedelta(float(x), unit="D")
    x = str(x).strip()
    if re.match(r"^\d{4}-\d{2}-\d{2}", x):
        return pd.to_datetime(x[:10], errors="coerce")
    return pd.to_datetime(x, dayfirst=True, errors="coerce")  # e.g. 17/12/2026


def gspread_client():
    """Read-only Google Sheets client built from the service account in the app secrets."""
    import gspread
    from google.oauth2.service_account import Credentials

    if "gcp_service_account" not in st.secrets:
        st.error("Secrets are missing the `[gcp_service_account]` section. "
                 "Open Manage app > Settings > Secrets and paste the template from the README.")
        st.stop()
    info = dict(st.secrets["gcp_service_account"])
    needed = ["type", "project_id", "private_key_id", "private_key", "client_email", "client_id", "token_uri"]
    empty = [k for k in needed if not str(info.get(k, "")).strip() or str(info.get(k)).strip() in ("...", "<from the JSON>")]
    if empty:
        st.error("These fields in [gcp_service_account] are missing or still a placeholder: "
                 + ", ".join(f"`{k}`" for k in empty)
                 + ". Fix them in Manage app > Settings > Secrets, then Save. "
                 + "Fields found: " + ", ".join(f"`{k}`" for k in info))
        st.stop()
    creds = Credentials.from_service_account_info(
        info, scopes=["https://www.googleapis.com/auth/spreadsheets.readonly"])
    return gspread.authorize(creds)


def _read_sheet() -> dict:
    if "sheet_id" not in st.secrets:
        st.error("Secrets are missing `sheet_id` (the OQA Google Sheet).")
        st.stop()
    sh = gspread_client().open_by_key(st.secrets["sheet_id"])
    out = {}
    for tab in TABS:
        rows = sh.worksheet(tab).get_all_values(value_render_option="UNFORMATTED_VALUE")
        out[tab] = pd.DataFrame(rows[1:], columns=rows[0])
    return out


def _read_folder(folder: str) -> dict:
    return {t: pd.read_csv(os.path.join(folder, f"{t}.csv"), dtype=object, keep_default_na=False) for t in TABS}


@st.cache_data(ttl=300, show_spinner="Loading data from Google Sheet...")
def load_raw() -> dict:
    folder = os.environ.get("OQA_DATA_DIR")
    if folder:
        return _read_folder(folder)
    if "gcp_service_account" in st.secrets and "sheet_id" in st.secrets:
        return _read_sheet()
    st.error("No data source. Add the Google service account and sheet_id to the app secrets (see README).")
    st.stop()


def load_data():
    """Return (batches, defects). batches = one row per Lots row with all metrics."""
    raw = load_raw()
    lots, insp, defs = (raw[t].copy() for t in TABS)
    for c in LOT_NUM:
        lots[c] = _to_num(lots[c])
    for c in INSP_NUM:
        insp[c] = _to_num(insp[c])
    for c in DEF_NUM:
        defs[c] = _to_num(defs[c])
    lots["Date"] = lots["Date"].map(_parse_date)
    lots = lots[lots["Lot ID"].astype(str).str.strip() != ""].dropna(subset=["Date"])
    lots["Model"] = lots["Model"].astype(str).str.strip()

    acc = (insp.pivot_table(index="Lot ID", columns="Round", values="Lots Accepted", aggfunc="sum", fill_value=0)
           .reindex(columns=ROUNDS, fill_value=0))
    rounds_done = insp.groupby("Lot ID").size().rename("Inspection Rounds")
    d_per_lot = defs.groupby("Lot ID")["Qty"].sum().rename("Qty Defects")

    b = (lots.merge(acc.add_prefix("Acc "), left_on="Lot ID", right_index=True, how="left")
             .merge(rounds_done, left_on="Lot ID", right_index=True, how="left")
             .merge(d_per_lot, left_on="Lot ID", right_index=True, how="left"))
    for c in [f"Acc {r}" for r in ROUNDS] + ["Inspection Rounds", "Qty Defects"]:
        b[c] = b[c].fillna(0)

    b["Lots Accepted"] = b[[f"Acc {r}" for r in ROUNDS]].sum(axis=1)
    b["Lots Pending"] = (b["Lots Inspected"] - b["Lots Accepted"]).clip(lower=0)
    b["Status"] = b["Lots Pending"].map(lambda p: "Open" if p > 0 else "Closed")
    later = b[[f"Acc {r}" for r in ROUNDS[1:]]].sum(axis=1)
    b["Total Lot Buy Off"] = b["Lots Inspected"] + later          # same formula as the Excel
    b["Sample Inspected"] = b["Sample Inspected"].where(
        b["Sample Inspected"] > 0, b["Lots Inspected"] * b["Sample Per Lot"])
    b["Days Since"] = (pd.Timestamp.today().normalize() - b["Date"]).dt.days
    for c in ("WW", "Month", "Quarter"):
        b[c] = b[c].astype(str).str.strip()
    b["Inspector"] = b["Inspector"].astype(str).str.strip().replace("", "(not recorded)")
    b = b.sort_values("Date").reset_index(drop=True)

    meta = b.set_index("Lot ID")[["Date", "Model", "WW", "Month", "Quarter", "Status"]]
    defs = defs[defs["Lot ID"].isin(meta.index)].drop(
        columns=["Date", "Model", "WW", "Month", "Quarter", "Status"], errors="ignore").join(meta, on="Lot ID")
    defs["Defect Type"] = defs["Defect Type"].astype(str).str.strip()
    defs["Defect"] = defs["Defect"].astype(str).str.strip()
    return b, defs


def kpis(b: pd.DataFrame) -> dict:
    inspected = b["Lots Inspected"].sum()
    sample = b["Sample Inspected"].sum()
    defects = b["Qty Defects"].sum()
    return {
        "lots": inspected,
        "lar": (b["Acc Fresh"].sum() / inspected) if inspected else 0.0,
        "dppm": (defects / sample * 1e6) if sample else 0.0,
        "defect_rate": (defects / sample) if sample else 0.0,
        "buyoff": b["Total Lot Buy Off"].sum(),
        "open": int((b["Status"] == "Open").sum()),
        "pending": b["Lots Pending"].sum(),
        "sample": sample,
        "defects": defects,
    }


def by_group(b: pd.DataFrame, col: str) -> pd.DataFrame:
    g = b.groupby(col).agg(
        first=("Date", "min"), lots=("Lots Inspected", "sum"), fresh=("Acc Fresh", "sum"),
        sample=("Sample Inspected", "sum"), defects=("Qty Defects", "sum"),
        pending=("Lots Pending", "sum"), batches=("Lot ID", "count")).reset_index()
    g["DPPM"] = g["defects"] / g["sample"].where(g["sample"] > 0) * 1e6
    g["LAR %"] = g["fresh"] / g["lots"].where(g["lots"] > 0) * 100
    return g.fillna(0).sort_values("first").reset_index(drop=True)
