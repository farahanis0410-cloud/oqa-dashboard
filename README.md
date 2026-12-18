# OQA DPPM Dashboard (Streamlit)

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

## Notes
- Data is cached for 5 minutes. The **Refresh data now** button in the sidebar reloads it at once.
- Imported history has no inspector, so it appears as "(not recorded)".
- Offline test: set `OQA_DATA_DIR` to a folder with `Lots.csv`, `Inspections.csv`, `Defects.csv` (with header rows).
