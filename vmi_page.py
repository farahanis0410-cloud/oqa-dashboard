import numpy as np
import pandas as pd
import plotly.graph_objects as go
import streamlit as st
from plotly.subplots import make_subplots

from ui import (AMBER, BLUE, FONT, GREEN, GREY, GRID, RED, begin_page, card, kpi, section, show_table)
from vmi_data import CPK_OK, CPK_WATCH, capability, flag_control, load_vmi, summarize

begin_page()
INDIGO = "#6d78e8"

t_all = load_vmi()

st.markdown('<div class="hero"><div class="eyebrow">Mechanical \u00b7 VMI</div><h1>VMI Dashboard</h1>'
            '<div class="sub">Pin force tests and pin height: spec, control limits and capability at a glance</div></div>',
            unsafe_allow_html=True)

if t_all.empty:
    st.warning("No VMI test data found. Check the Sheet id and that the Sheet is shared with the service account.")
    st.stop()

# ---------------------------------------------------------------- section + filters
section_pick = st.segmented_control("Section", ["Force test", "Pin height"], default="Force test",
                                    label_visibility="collapsed", key="vmi_section") or "Force test"
tt = "Force" if section_pick == "Force test" else "Height"
base = t_all[t_all["TestType"] == tt]

c_days, c_ref, c_flt, _ = st.columns([1.2, 1.1, 1.3, 4], vertical_alignment="bottom")
days_opt = c_days.selectbox("Days shown", [7, 14, 30, 60, 90, 180, "All"], index=2)
if c_ref.button("Refresh data", use_container_width=True, key="vmi_refresh"):
    st.cache_data.clear()
    st.rerun()
with c_flt.popover("More filters", icon=":material/tune:", use_container_width=True):
    f_model = st.multiselect("Model", sorted(base["Model"].unique()), key="f_model")
    f_pin = st.multiselect("Pin type", sorted(base["PinType"].unique()), key="f_pin")
    f_test = st.multiselect("Test", sorted(base["Test"].unique()), key="f_test")
    f_line = st.multiselect("Auto line", sorted(x for x in base["AutoLine"].unique() if x), key="f_line")
    f_shift = st.multiselect("Shift", sorted(x for x in base["Shift"].unique() if x), key="f_shift")
    f_fix = st.multiselect("Fixture", sorted(x for x in base["Fixture"].unique() if x), key="f_fix")
    mode_label = st.radio("Control limits", ["Limits tab, else calculated", "Calculated from the data shown"],
                          help="Calculated = mean \u00b1 3 sigma(within) / sqrt(n) of the tests shown.")
mode = "sheet" if mode_label.startswith("Limits") else "calc"

last = base["Date"].max()
t = base if days_opt == "All" else base[base["Date"] > last - pd.Timedelta(days=int(days_opt))]
for col, sel in (("Model", f_model), ("PinType", f_pin), ("Test", f_test), ("AutoLine", f_line),
                 ("Shift", f_shift), ("Fixture", f_fix)):
    if sel:
        t = t[t[col].isin(sel)]
if t.empty:
    st.warning("No tests match the filters.")
    st.stop()
t = flag_control(t, mode)
summ = summarize(t)
no_lim = int((summ["Status"] == "No limit").sum())

st.markdown(f'<div class="summary" style="padding-top:.2rem">Showing {t["Date"].min():%d %b} to {t["Date"].max():%d %b %Y} '
            f'({len(t):,} tests, {int(t["n"].sum()):,} readings). Limits are read from the "Ctrl &amp; Spec Limit By Model" tab'
            + (f"; <b>{no_lim}</b> model/test combination{'s have' if no_lim != 1 else ' has'} no limit set yet." if no_lim else ".") + "</div>",
            unsafe_allow_html=True)
if t_all.attrs.get("skipped"):
    st.caption(f"{t_all.attrs['skipped']:,} test rows were skipped because their date is missing or not a valid date "
               "(for example 'Jan-25'). Fix the Date cell in the pin tab to include them.")

# ---------------------------------------------------------------- focus selectors
st.markdown('<div class="sec" style="margin:1rem 0 .2rem"><span class="t" style="font-size:1rem">Focus</span>'
            '<span class="chip">used by the Control chart and Fixtures tabs</span></div>', unsafe_allow_html=True)
f1, f2, _ = st.columns([1.3, 1.6, 3])
models = list(dict.fromkeys(summ["Model"]))                    # worst first
sel_model = f1.selectbox("Focus model", models, key="focus_model")
tests = list(dict.fromkeys(summ.loc[summ["Model"] == sel_model, "Test"]))
sel_test = f2.selectbox("Focus test", tests, key="focus_test")
focus = t[(t["Model"] == sel_model) & (t["Test"] == sel_test)].sort_values(["Date", "Seq"])

tab_over, tab_ctl, tab_fix, tab_log = st.tabs(["Overview", "Control chart", "Fixtures & lines", "Test log"])


def fig_base(fig, height=360):
    fig.update_layout(height=height, margin=dict(l=10, r=10, t=40, b=10), plot_bgcolor="rgba(0,0,0,0)",
                      paper_bgcolor="rgba(0,0,0,0)", font=dict(size=13, family=FONT),
                      legend=dict(orientation="h", y=1.12, x=0))
    fig.update_xaxes(showgrid=False)
    fig.update_yaxes(gridcolor=GRID, zeroline=False)
    return fig


# ================================================================ overview
with tab_over:
    fails = int(t["Fail"].sum())
    ooc = int(t["OOC"].sum())
    judged = summ[summ["Status"] != "No limit"]
    attention = int(summ["Status"].isin(["Alert", "Watch"]).sum())
    low = judged.dropna(subset=["Cpk"]).sort_values("Cpk").head(1)
    lowv = f'{low["Cpk"].iloc[0]:.2f}' if len(low) else "\u2013"
    lowsub = f'{low["Model"].iloc[0]} \u00b7 {low["Test"].iloc[0]}' if len(low) else "no limits set yet"
    section("Scorecards", f"{section_pick} \u00b7 last {days_opt} days" if days_opt != "All" else section_pick)
    st.markdown('<div class="kpis">' + "".join([
        kpi("Tests logged", f"{len(t):,}", "#3b82f6", hl=True, sub=f'{int(t["n"].sum()):,} readings'),
        kpi("Failed tests", f"{fails:,}", "#ef4444", color="#ef4444" if fails else None,
            sub=f"{fails / len(t) * 100:.1f}% of tests (a reading outside spec)"),
        kpi("Out of control", f"{ooc:,}", "#f59e0b", color="#f59e0b" if ooc else None, sub="sub-group mean beyond UCL/LCL"),
        kpi("Lowest Cpk", lowv, "#a855f7", sub=lowsub,
            color="#ef4444" if len(low) and low["Cpk"].iloc[0] < CPK_WATCH else None),
        kpi("Need attention", f"{attention}", "#ef4444", hl=True, sub=f"of {len(summ)} model/test combinations"),
        kpi("Latest test", f'{t["Date"].max():%d %b}', "#22c55e", sub=f'{t["Date"].max():%A}'),
    ]) + "</div>", unsafe_allow_html=True)

    section("Needs attention", f"Cpk \u2265 {CPK_OK} OK \u00b7 {CPK_WATCH}\u2013{CPK_OK} Watch \u00b7 < {CPK_WATCH} or any failed test: Alert")
    tab = summ[["Status", "Model", "Test", "Tests", "Mean", "Std", "Min", "LSL", "USL", "Cpk", "Fails", "OOC", "Last test"]].copy()
    tab = tab.rename(columns={"Std": "Sigma", "OOC": "Out of control", "Fails": "Failed tests"})
    f3 = lambda v: f"{v:.3f}"
    show_table(tab, {"Mean": f3, "Sigma": f3, "Min": f3, "LSL": f3, "USL": f3, "Cpk": lambda v: f"{v:.2f}",
                     "Last test": lambda v: v.strftime("%d-%b-%y")}, height=380)

    st.write("")
    l, r = st.columns(2)
    with l, card("Tests and failures by work week", "Bars: tests logged. Red bars: tests with a reading outside spec."):
        w = t.groupby("WW").agg(first=("Date", "min"), tests=("Seq", "count"), fails=("Fail", "sum")).sort_values("first")
        fig = go.Figure()
        fig.add_bar(x=w.index, y=w["tests"], name="Tests", marker_color=BLUE)
        fig.add_bar(x=w.index, y=w["fails"], name="Failed", marker_color=RED)
        fig.update_layout(barmode="group", bargap=0.2)
        fig.update_xaxes(type="category", tickangle=-45)
        st.plotly_chart(fig_base(fig, 380))
    with r, card("Cpk by model and test", "Green \u2265 1.33, amber 1.00\u20131.33, red < 1.00. Blank = no limit set."):
        pv = summ.pivot_table(index="Model", columns="Test", values="Cpk", aggfunc="first")
        z = pv.clip(upper=2.0)
        cs = [[0, RED], [0.5, RED], [0.5, AMBER], [CPK_OK / 2, AMBER], [CPK_OK / 2, GREEN], [1, GREEN]]
        fig = go.Figure(go.Heatmap(z=z.values, x=list(z.columns), y=list(z.index), colorscale=cs, zmin=0, zmax=2,
                                   text=[[("" if pd.isna(v) else f"{v:.2f}") for v in row] for row in pv.values],
                                   texttemplate="%{text}", showscale=False, xgap=3, ygap=3,
                                   hovertemplate="%{y} \u00b7 %{x}<br>Cpk %{text}<extra></extra>"))
        fig.update_xaxes(tickangle=-45)
        st.plotly_chart(fig_base(fig, 380))

# ================================================================ control chart
with tab_ctl:
    if focus.empty:
        st.info("No tests for this model and test in the period.")
    else:
        cap = capability(focus)
        status = summ[(summ["Model"] == sel_model) & (summ["Test"] == sel_test)]["Status"].iloc[0]
        unit_note = "mm" if tt == "Height" else "force"
        section(f"{sel_model} \u00b7 {sel_test}", status)
        fv = lambda v, d=3: "\u2013" if v is None or pd.isna(v) else f"{v:.{d}f}"
        st.markdown('<div class="kpis">' + "".join([
            kpi("Mean", fv(cap["mean"]), "#3b82f6", hl=True, sub=f'{cap["readings"]:,} readings \u00b7 {cap["tests"]} tests'),
            kpi("Sigma", fv(cap["sd"]), "#a855f7", sub="overall standard deviation"),
            kpi("Cpk", fv(cap["cpk"], 2), "#22c55e", sub="process capability vs spec",
                color=None if pd.isna(cap["cpk"]) else (GREEN if cap["cpk"] >= CPK_OK else AMBER if cap["cpk"] >= CPK_WATCH else RED)),
            kpi("Min \u2013 Max", f'{fv(cap["min"], 2)} \u2013 {fv(cap["max"], 2)}', "#f97316",
                sub=f'LSL {fv(cap.get("lsl"), 2)} \u00b7 USL {fv(cap.get("usl"), 2)}'),
            kpi("Failed tests", f'{cap["fails"]}', "#ef4444", color=RED if cap["fails"] else None, sub=f"of {cap['tests']}"),
            kpi("Out of control", f'{int(focus["OOC"].sum())}', "#f59e0b", sub="sub-group means"),
        ]) + "</div>", unsafe_allow_html=True)
        st.write("")

        # X-bar chart -------------------------------------------------------------
        g = focus.copy()
        g["x"] = g["Date"] + pd.to_timedelta(g.groupby("Date").cumcount() / (g.groupby("Date")["Seq"].transform("count") + 1), unit="D")
        usl = g["USL"].dropna().iloc[-1] if g["USL"].notna().any() else None
        lsl = g["LSL"].dropna().iloc[-1] if g["LSL"].notna().any() else None
        fig = go.Figure()
        fig.add_scatter(x=g["x"], y=g["LCLr"], mode="lines", line=dict(width=0, shape="hv"), showlegend=False, hoverinfo="skip")
        fig.add_scatter(x=g["x"], y=g["UCLr"], mode="lines", line=dict(width=1.4, dash="dash", color=AMBER, shape="hv"),
                        fill="tonexty", fillcolor="rgba(109,120,232,0.09)", name="Control band (UCL / LCL)", hoverinfo="skip")
        fig.add_scatter(x=g["x"], y=g["LCLr"], mode="lines", line=dict(width=1.4, dash="dash", color=AMBER, shape="hv"),
                        showlegend=False, hoverinfo="skip")
        fig.add_scatter(x=g["x"], y=g["Centre"], mode="lines", line=dict(width=1.2, dash="dot", color=GREY), name="Centre line",
                        hoverinfo="skip")
        x0, x1 = g["x"].min(), g["x"].max()
        for val, nm in ((usl, "USL"), (lsl, "LSL")):
            if val is not None:
                fig.add_scatter(x=[x0, x1], y=[val, val], mode="lines", line=dict(color=RED, width=2), name=f"{nm} {val:g}",
                                hoverinfo="skip")
        state = np.where(g["Fail"], "Failed spec", np.where(g["OOC"], "Out of control", "In control"))
        for name, colr, sym in (("In control", BLUE, "circle"), ("Out of control", AMBER, "diamond"), ("Failed spec", RED, "x")):
            m = state == name
            if not m.any():
                continue
            d = g[m]
            fig.add_scatter(
                x=d["x"], y=d["Mean"], mode="markers", name=name, customdata=d[["Seq"]].values,
                marker=dict(color=colr, size=9 if name == "In control" else 11, symbol=sym, line=dict(width=1, color="rgba(0,0,0,.35)")),
                error_y=dict(type="data", symmetric=False, array=(d["Max"] - d["Mean"]).values,
                             arrayminus=(d["Mean"] - d["Min"]).values, thickness=1, width=0, color="rgba(148,163,184,.7)"),
                hovertemplate="<b>%{x|%d %b %Y}</b><br>Mean %{y:.3f}<br>Min / Max: %{customdata[0]}<extra>" + name + "</extra>")
        fig.update_traces(selector=dict(mode="markers"), unselected=dict(marker=dict(opacity=0.35)))
        # replace the placeholder hover with real min/max text
        for tr in fig.data:
            if tr.mode == "markers":
                seq = [int(s[0]) for s in tr.customdata]
                sub = g.set_index("Seq").loc[seq]
                tr.hovertext = [f"{r.Fixture} \u00b7 {r.AutoLine} \u00b7 {r.Shift} shift<br>Min {r.Min:.3f} / Max {r.Max:.3f}"
                                for r in sub.itertuples()]
                tr.hovertemplate = "<b>%{x|%d %b %Y}</b><br>Mean %{y:.3f}<br>%{hovertext}<extra>" + tr.name + "</extra>"
        fig.update_layout(clickmode="event+select")
        fig.update_yaxes(title_text=sel_test)
        with card("Control chart (X-bar)", "One point = one test (mean of its readings, grey bar = min to max). "
                  "Red = a reading is outside spec, amber = mean beyond the control limits. Click a point for its readings."):
            ev = st.plotly_chart(fig_base(fig, 480), key="vmi_xbar", on_select="rerun", selection_mode="points")
        picked = None
        try:
            picked = next((int(p["customdata"][0]) for p in ev.selection.points if p.get("customdata")), None)
        except Exception:
            pass
        if picked is not None and picked in set(g["Seq"]):
            r = g[g["Seq"] == picked].iloc[0]
            section("Selected test", f'{r["Date"]:%d %b %Y} \u00b7 {r["Fixture"] or "no fixture"}')
            vals = {f"#{i + 1}": f"{v:.3f}" for i, v in enumerate(r["Values"])}
            row = {"Date": r["Date"], "Shift": r["Shift"], "Fixture": r["Fixture"], "Auto line": r["AutoLine"],
                   "MFG ID": r["MFG ID"], "Pin lot": r["Lot"], **vals, "Mean": r["Mean"],
                   "Result": "FAIL" if r["Fail"] else "PASS"}
            show_table(pd.DataFrame([row]), {"Mean": lambda v: f"{v:.3f}"}, height=120)
            st.button("Clear selection", key="vmi_clear", on_click=lambda: st.session_state.pop("vmi_xbar", None))
        st.write("")

        l, r = st.columns(2)
        with l, card("Distribution of readings", "All readings of this test with the normal curve, spec and mean."):
            x = np.concatenate(g["Values"].to_list())
            counts, edges = np.histogram(x, bins=min(30, max(8, int(np.sqrt(len(x))))))
            mid = (edges[:-1] + edges[1:]) / 2
            fig = go.Figure(go.Bar(x=mid, y=counts, width=np.diff(edges) * 0.95, marker_color=BLUE, name="Readings",
                                   hovertemplate="%{x:.3f}: %{y} readings<extra></extra>"))
            if cap["sd"] and not np.isnan(cap["sd"]) and cap["sd"] > 0:
                xs = np.linspace(min(x.min(), lsl or x.min()) - cap["sd"], max(x.max(), usl or x.max()) + cap["sd"], 200)
                pdf = np.exp(-0.5 * ((xs - cap["mean"]) / cap["sd"]) ** 2) / (cap["sd"] * np.sqrt(2 * np.pi))
                fig.add_scatter(x=xs, y=pdf * len(x) * np.diff(edges).mean(), mode="lines", line=dict(color=INDIGO, width=2.5),
                                name="Normal fit", hoverinfo="skip")
            for val, nm, colr, dash in ((usl, "USL", RED, "solid"), (lsl, "LSL", RED, "solid"), (cap["mean"], "Mean", GREY, "dot")):
                if val is not None and not pd.isna(val):
                    fig.add_vline(x=val, line_color=colr, line_dash=dash, line_width=2, annotation_text=nm,
                                  annotation_position="top")
            st.plotly_chart(fig_base(fig, 380))
        with r, card("Tests to review", "Failed or out-of-control tests of this selection, newest first."):
            bad = g[g["Fail"] | g["OOC"]].sort_values("Date", ascending=False)
            if bad.empty:
                st.success("No failed or out-of-control tests in this period.")
            else:
                v = bad[["Date", "Fixture", "AutoLine", "Mean", "Min", "Max", "Fail"]].copy()
                v["Result"] = np.where(v.pop("Fail"), "FAIL", "Watch")
                show_table(v.rename(columns={"AutoLine": "Auto line"}),
                           {c: (lambda q: f"{q:.3f}") for c in ("Mean", "Min", "Max")}, height=330)

# ================================================================ fixtures & lines
with tab_fix:
    if focus.empty:
        st.info("No tests for this model and test in the period.")
    else:
        section("Where does it come from?", f"{sel_model} \u00b7 {sel_test}")
        rd = focus.explode("Values").rename(columns={"Values": "Reading"})
        rd["Reading"] = rd["Reading"].astype(float)
        top_fx = focus["Fixture"].replace("", "(none)").value_counts().head(20).index
        rd["Fx"] = rd["Fixture"].replace("", "(none)")
        lsl = focus["LSL"].dropna().iloc[-1] if focus["LSL"].notna().any() else None
        usl = focus["USL"].dropna().iloc[-1] if focus["USL"].notna().any() else None

        def spec_lines(fig):
            for val, nm in ((usl, "USL"), (lsl, "LSL")):
                if val is not None:
                    fig.add_hline(y=val, line_color=RED, line_width=2, annotation_text=nm, annotation_position="top right")
            return fig

        l, r = st.columns(2)
        with l, card("Readings by fixture", "Box = middle 50% of readings. A fixture sitting low or wide is the suspect."):
            fig = go.Figure()
            for fx in top_fx:
                d = rd[rd["Fx"] == fx]
                fig.add_box(y=d["Reading"], name=fx, boxpoints="outliers", marker_color=BLUE, line_width=1.5, showlegend=False)
            spec_lines(fig)
            fig.update_xaxes(type="category", tickangle=-45)
            st.plotly_chart(fig_base(fig, 400))
        with r, card("Readings by auto line", "Same view per auto line."):
            fig = go.Figure()
            for al in sorted(x for x in rd["AutoLine"].unique() if x):
                d = rd[rd["AutoLine"] == al]
                fig.add_box(y=d["Reading"], name=al, boxpoints="outliers", marker_color="#a855f7", line_width=1.5, showlegend=False)
            spec_lines(fig)
            fig.update_xaxes(type="category", tickangle=-45)
            st.plotly_chart(fig_base(fig, 400))

        section("Fixture scorecard")
        fx = focus.assign(Fx=focus["Fixture"].replace("", "(none)")).groupby("Fx").agg(
            Model=("Model", "first"), AutoLines=("AutoLine", lambda s: ", ".join(sorted(set(x for x in s if x)))),
            Tests=("Seq", "count"), Mean=("Mean", "mean"), Min=("Min", "min"), Max=("Max", "max"),
            Fails=("Fail", "sum"), Last=("Date", "max")).reset_index()
        fx["Status"] = np.where(fx["Fails"] > 0, "Alert", "OK")
        fx = fx.sort_values(["Fails", "Tests"], ascending=False).rename(columns={"Fx": "Fixture", "AutoLines": "Auto lines", "Fails": "Failed tests", "Last": "Last test"})
        show_table(fx[["Status", "Fixture", "Model", "Auto lines", "Tests", "Mean", "Min", "Max", "Failed tests", "Last test"]],
                   {"Mean": lambda v: f"{v:.3f}", "Min": lambda v: f"{v:.3f}", "Max": lambda v: f"{v:.3f}",
                    "Last test": lambda v: v.strftime("%d-%b-%y")}, height=360)

# ================================================================ test log
with tab_log:
    section("Test log", f"{len(t):,} tests, newest first")
    lg = t.sort_values(["Date", "Seq"], ascending=False).copy()
    lg["Readings"] = lg["Values"].map(lambda v: " \u00b7 ".join(f"{x:.3f}" for x in v))
    lg["Result"] = np.where(lg["Fail"], "FAIL", np.where(lg["HasLimit"], "PASS", "No limit"))
    cols = ["Date", "Shift", "WW", "Model", "PinType", "Fixture", "Test", "AutoLine", "MFG ID", "Lot", "Readings", "Mean",
            "Min", "Max", "LSL", "USL", "Result"]
    out = lg[cols].rename(columns={"PinType": "Pin", "AutoLine": "Auto line", "Lot": "Pin lot"})
    f3 = lambda v: f"{v:.3f}"
    show_table(out, {c: f3 for c in ("Mean", "Min", "Max", "LSL", "USL")}, height=560, max_rows=1000)
    st.download_button("Download this table (CSV)", out.to_csv(index=False).encode("utf-8"),
                       file_name="vmi_test_log.csv", mime="text/csv")
