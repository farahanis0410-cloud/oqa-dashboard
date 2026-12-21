# E-Block dashboards (Streamlit): OQA and VMI

Reads the three raw tabs written by the OQA AppSheet app (**Lots**, **Inspections**, **Defects**)
from the Google Sheet and calculates everything in Python. No extra report tabs and no Apps Script are needed.

| Metric | How it is calculated |
|---|---|
| Lot inspected | Sum of *Lots Inspected* in Lots |
| LAR % | Lots accepted on **Fresh** / lots inspected |
| Total lot buy off | Lots inspected + lots accepted on x1 to x7 (same formula as the Excel) |
| Status | **Open** if lots pending > 0 (lots inspected - all lots accepted), otherwise **Closed** |
| DPPM | Qty defects / sample inspected x 1,000,000 |
| % Defect rate | Qty defects / sample inspected |

## 1. Let the dashboard read the Google Sheet (one-time, about 10 minutes)

The data is company data, so the dashboard reads it with a **service account** (a robot Google account),
not a public link.

1. Open <https://console.cloud.google.com>, create (or pick) a project.
2. **APIs & Services > Library**: enable **Google Sheets API**.
3. **APIs & Services > Credentials > Create credentials > Service account**. Give it any name, finish.
4. Open the service account > **Keys > Add key > Create new key > JSON**. A JSON file downloads. Keep it private.
5. Open your OQA Google Sheet > **Share**. Paste the service account e-mail (`...@...iam.gserviceaccount.com`,
   inside the JSON as `client_email`) and give it **Viewer** access.
6. Copy the Sheet ID from the Sheet URL: `https://docs.google.com/spreadsheets/d/<SHEET_ID>/edit`.

Check with your IT / data owner that company policy allows inspection data in Google Cloud and Streamlit Cloud.

## 2. Run it on your own computer

```bash
pip install -r requirements.txt
mkdir -p .streamlit
cp .streamlit/secrets.toml.example .streamlit/secrets.toml   # then fill in the values from the JSON file
streamlit run app.py
```

## 3. Put it on GitHub and Streamlit Community Cloud

1. Create a **private** GitHub repository and upload this folder.
   `.gitignore` already keeps `secrets.toml`, `data/` and CSV/Excel files out of GitHub. Never upload them.
2. Go to <https://share.streamlit.io>, **New app**, choose the repository, branch `main`, main file `app.py`.
3. Before deploying, open **Advanced settings > Secrets** and paste the content of your `secrets.toml`.
4. Deploy. Share the app link with your manager (restrict viewers in the app's Share settings).

## VMI Dashboard (pin force test and pin height)

Second page of the app (sidebar > VMI Dashboard). It reads the Google Sheet "Mechanical Report FVMI":

1. Share that Sheet with the same service-account e-mail (Viewer), and add its id to the secrets as `vmi_sheet_id`.
2. Tabs used: `Ground Pin`, `Datum Pin`, `Latch Pin`, `Slug Pin`, and the limits tab `Ctrl & Spec Limit By Model`.
3. Every row of a pin tab is one test (readings `#1`, `#2`, ...). The Mean / Stdev / UCL / LCL / USL / LSL columns in the
   pin tabs are ignored (misaligned or `#REF!` in places); everything is recalculated from the raw readings.
4. Limits come only from the limits tab (Model, Description, USL, LSL, UCL, LCL). Empty cell = no limit. If all the limits of
   a row are the same number (Pull Test 2.25 / 2.25 / 2.25 / 2.25) it is read as a **minimum requirement** (LSL only).
   Model + Description are matched ignoring case, spaces and punctuation ("Oakmont 2" = "Oakmont2").
5. Status per model and test: **Alert** = a reading outside spec or Cpk < 1.00, **Watch** = Cpk 1.00 to 1.33 or a sub-group
   mean beyond UCL/LCL, **OK** = Cpk >= 1.33, **No limit** = no spec in the limits tab.
6. Offline test: set `VMI_DATA_DIR` to a folder with one CSV per tab (header row included).

## Notes
- Data is cached for 5 minutes. The **Refresh data now** button in the sidebar reloads it at once.
- Imported history has no inspector, so it appears as "(not recorded)".
- Offline test: set `OQA_DATA_DIR` to a folder with `Lots.csv`, `Inspections.csv`, `Defects.csv` (with header rows).
