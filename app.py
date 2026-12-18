import pandas as pd
import plotly.graph_objects as go
import streamlit as st
from plotly.subplots import make_subplots

from data_loader import by_group, kpis, load_data

st.set_page_config(page_title="OQA DPPM Dashboard", page_icon=":bar_chart:", layout="wide", initial_sidebar_state="collapsed")

BLUE, RED, GREEN, AMBER, GREY = "#1a73e8", "#d93025", "#188038", "#f9ab00", "#9aa0a6"
GRID = "rgba(128,128,128,0.25)"
TYPE_COLORS = ["#1a73e8", "#d93025", "#f9ab00", "#188038", "#9334e6", "#12b5cb", "#e8710a", "#5f6368", "#c2185b"]


def style(fig, height=340):
    fig.update_layout(height=height, margin=dict(l=10, r=10, t=40, b=10), plot_bgcolor="rgba(0,0,0,0)",
                      legend=dict(orientation="h", y=-0.2), font=dict(size=13))
    fig.update_xaxes(showgrid=False)
    fig.update_yaxes(gridcolor=GRID)
    return fig


# ---------------------------------------------------------------- data + filters
batches_all, defects_all = load_data()

dmin, dmax = batches_all["Date"].min().date(), batches_all["Date"].max().date()
th, tf = st.columns([5, 1], vertical_alignment="center")
with th:
    st.title("OQA Inspection Dashboard")
    st.caption("DPPM, lot acceptance and defects from the OQA inspection app. Data refreshes every 5 minutes.")
with tf.popover("Filters", icon=":material/tune:", use_container_width=True):
    picked = st.date_input("Date range", (dmin, dmax), min_value=dmin, max_value=dmax)
    d_from, d_to = (picked if isinstance(picked, (tuple, list)) and len(picked) == 2 else (dmin, dmax))
    models = st.multiselect("Model", sorted(batches_all["Model"].unique()))
    quarters = st.multiselect("Quarter", sorted(batches_all["Quarter"].unique()))
    months = st.multiselect("Month", sorted(batches_all["Month"].unique()))
    inspectors = st.multiselect("Inspector", sorted(batches_all["Inspector"].unique()))
    status = st.multiselect("Status", ["Open", "Closed"])
    target = st.number_input("DPPM target (optional, 0 = none)", min_value=0, value=0, step=1000)
    if st.button("Refresh data now"):
        st.cache_data.clear()
        st.rerun()

b = batches_all[(batches_all["Date"].dt.date >= d_from) & (batches_all["Date"].dt.date <= d_to)]
for col, sel in (("Model", models), ("Quarter", quarters), ("Month", months), ("Inspector", inspectors), ("Status", status)):
    if sel:
        b = b[b[col].isin(sel)]
d = defects_all[defects_all["Lot ID"].isin(b["Lot ID"])]

if b.empty:
    st.warning("No batches match the filters.")
    st.stop()

k = kpis(b)
c = st.columns(6)
c[0].metric("DPPM", f"{k['dppm']:,.0f}", help="Defects / samples inspected x 1,000,000")
c[1].metric("LAR (first-time pass)", f"{k['lar']:.1%}", help="Lots accepted on Fresh / lots inspected")
c[2].metric("% Defect rate", f"{k['defect_rate']:.2%}")
c[3].metric("Lots inspected", f"{k['lots']:,.0f}")
c[4].metric("Total lot buy off", f"{k['buyoff']:,.0f}", help="Lots inspected + lots accepted on x1 to x7 (same as the Excel)")
c[5].metric("Open batches", f"{k['open']:,}", f"{k['pending']:,.0f} lots pending", delta_color="inverse")

tab1, tab2, tab3 = st.tabs(["Overview", "Defects", "Lots & open items"])

# ---------------------------------------------------------------- overview
with tab1:
    # ---- DPPM charts (same layout as the Excel report) ----------------------
    MODEL_COLORS = {"Carmel": "#4472C4", "Carmel 2D": "#C0504D", "Venice": "#9BBB59",
                    "Pebble beach": "#8064A2", "FB Lite2": "#4BACC6", "Oakmont2": "#F79646"}
    FY_MONTHS = [f"{m}-{y}" for m, y in [("Jul", 26), ("Aug", 26), ("Sep", 26), ("Oct", 26), ("Nov", 26), ("Dec", 26),
                                         ("Jan", 27), ("Feb", 27), ("Mar", 27), ("Apr", 27), ("May", 27), ("Jun", 27)]]
    bb = b.copy()
    bb["Mon"] = bb["Date"].dt.strftime("%b-%y")

    hl, hr = st.columns([3, 1])
    hl.subheader("DPPM trend")
    view = hr.segmented_control("View", ["Weekly", "Monthly"], default="Weekly",
                                label_visibility="collapsed", key="dppm_view") or "Weekly"
    col = "WW" if view == "Weekly" else "Mon"
    order = sorted(bb["WW"].unique()) if view == "Weekly" else FY_MONTHS
    xtitle = "FY2027 Work Week" if view == "Weekly" else "FY2027 Month"

    def kfmt(v):
        return f"{v/1000:,.1f}K" if v else ""

    def base(fig, title, height=440):
        fig.update_layout(title=dict(text=title, x=0, font=dict(size=16)), height=height,
                          plot_bgcolor="rgba(0,0,0,0)", margin=dict(l=10, r=10, t=60, b=40),
                          yaxis=dict(title="DPPM", rangemode="tozero", gridcolor=GRID, tickformat="~s", zeroline=False),
                          xaxis=dict(type="category", title=xtitle, showgrid=False, tickangle=-90 if view == "Weekly" else 0),
                          hoverlabel=dict(font_size=13))
        if target:
            fig.add_hline(y=target, line_dash="dash", line_color=RED, annotation_text=f"Target {target:,}",
                          annotation_position="top left")
        return fig

    g = bb.groupby([col, "Model"]).agg(d=("Qty Defects", "sum"), s=("Sample Inspected", "sum")).reset_index()
    g["DPPM"] = g["d"] / g["s"].where(g["s"] > 0) * 1e6
    tot = bb.groupby(col).agg(d=("Qty Defects", "sum"), s=("Sample Inspected", "sum"))
    tot_v = (tot["d"] / tot["s"].where(tot["s"] > 0) * 1e6).reindex(order)

    l, r = st.columns([2.6, 1.4])
    with l:
        fig = go.Figure()
        for m in [m for m in MODEL_COLORS if m in set(g["Model"])] + sorted(set(g["Model"]) - set(MODEL_COLORS)):
            x = g[g["Model"] == m].set_index(col)["DPPM"].reindex(order)
            kw = dict(text=[kfmt(v) if pd.notna(v) else "" for v in x], textposition="outside",
                      textfont=dict(size=10), textangle=-90, cliponaxis=False) if view == "Monthly" else {}
            fig.add_bar(x=order, y=x, name=m, marker_color=MODEL_COLORS.get(m, GREY),
                        hovertemplate="%{x}<br>" + m + ": %{y:,.0f} DPPM<extra></extra>", **kw)
        fig.update_layout(barmode="group", bargap=0.18, bargroupgap=0.03,
                          legend=dict(orientation="h", y=1.08, x=0, font=dict(size=12)))
        st.plotly_chart(base(fig, f"DPPM by Model \u2014 {view}"))
    with r:
        fig = go.Figure(go.Bar(x=order, y=tot_v, marker_color="#C55A11",
                               text=[kfmt(x) if pd.notna(x) else "" for x in tot_v], textposition="outside",
                               textfont=dict(size=11), textangle=-90, cliponaxis=False,
                               hovertemplate="%{x}<br>%{y:,.0f} DPPM<extra></extra>"))
        fig.update_layout(bargap=0.3, showlegend=False, xaxis_tickangle=-90)
        st.plotly_chart(base(fig, f"Overall DPPM \u2014 {view}"))

    st.divider()
    wk = by_group(b, "WW")
    md = by_group(b, "Model").sort_values("LAR %", ascending=False)
    l, r = st.columns(2)
    with l:
        fig = go.Figure(go.Scatter(x=wk["WW"], y=wk["LAR %"], mode="lines+markers", line=dict(color=GREEN, width=3)))
        fig.update_yaxes(title_text="LAR %", range=[0, 100])
        fig.update_layout(title="LAR % (first-time pass) by work week")
        st.plotly_chart(style(fig))
    with r:
        fig = go.Figure(go.Bar(x=md["Model"], y=md["LAR %"], marker_color=GREEN,
                               text=md["LAR %"].map("{:.0f}%".format), textposition="outside"))
        fig.update_yaxes(range=[0, 110])
        fig.update_layout(title="LAR % by model")
        st.plotly_chart(style(fig))

    mo = by_group(bb, "Mon")
    fig = make_subplots(specs=[[{"secondary_y": True}]])
    fig.add_bar(x=mo["Mon"], y=mo["defects"], name="Defects", marker_color="#fad2cf")
    fig.add_scatter(x=mo["Mon"], y=mo["DPPM"], name="DPPM", mode="lines+markers",
                    line=dict(color=RED, width=3), secondary_y=True)
    fig.update_yaxes(rangemode="tozero")
    fig.update_layout(title="Monthly defects and DPPM")
    st.plotly_chart(style(fig, 320))

# ---------------------------------------------------------------- defects
with tab2:
    if d.empty:
        st.info("No defects in the selected batches.")
    else:
        level = st.radio("Pareto by", ["Defect", "Defect Type"], horizontal=True)
        top = st.slider("Show top", 5, 40, 15)
        p = d.groupby(level)["Qty"].sum().sort_values(ascending=False)
        cum = p.cumsum() / p.sum() * 100
        p_top, cum_top = p.head(top), cum.head(top)
        fig = make_subplots(specs=[[{"secondary_y": True}]])
        fig.add_bar(x=p_top.index, y=p_top.values, name="Qty", marker_color=BLUE)
        fig.add_scatter(x=cum_top.index, y=cum_top.values, name="Cumulative %", mode="lines+markers",
                        line=dict(color=RED, width=2), secondary_y=True)
        fig.add_hline(y=80, line_dash="dot", line_color=GREY, secondary_y=True)
        fig.update_yaxes(title_text="Qty", secondary_y=False)
        fig.update_yaxes(title_text="Cumulative %", range=[0, 105], tickvals=[0, 20, 40, 60, 80, 100], secondary_y=True, showgrid=False)
        fig.update_xaxes(tickangle=-40)
        fig.update_layout(title=f"Pareto of defects (top {top} of {len(p)})")
        fig = style(fig, 520)
        fig.update_layout(margin=dict(l=10, r=10, t=40, b=150), legend=dict(orientation="h", y=1.08))
        st.plotly_chart(fig)

        l, r = st.columns(2)
        with l:
            sample_by_model = b.groupby("Model")["Sample Inspected"].sum()
            hm = d.groupby(["Model", "Defect Type"])["Qty"].sum().unstack(fill_value=0)
            hm = hm.div(sample_by_model.reindex(hm.index), axis=0) * 1e6
            fig = go.Figure(go.Heatmap(z=hm.values, x=hm.columns, y=hm.index, colorscale="Blues",
                                       hovertemplate="%{y} / %{x}<br>DPPM %{z:,.0f}<extra></extra>"))
            fig.update_layout(title="DPPM by model and defect type")
            st.plotly_chart(style(fig, 360))
        with r:
            tr = d.groupby(["WW", "Defect Type"])["Qty"].sum().reset_index()
            order = d.groupby("WW")["Date"].min().sort_values().index
            fig = go.Figure()
            for i, t in enumerate(sorted(tr["Defect Type"].unique())):
                s = tr[tr["Defect Type"] == t].set_index("WW")["Qty"].reindex(order, fill_value=0)
                fig.add_bar(x=order, y=s.values, name=t, marker_color=TYPE_COLORS[i % len(TYPE_COLORS)])
            fig.update_layout(barmode="stack", title="Defects by work week and type")
            st.plotly_chart(style(fig, 360))

        top_def = p.head(10).reset_index()
        top_def.columns = [level, "Qty"]
        top_def["Share %"] = (top_def["Qty"] / p.sum() * 100).round(1)
        st.subheader("Top 10")
        st.dataframe(top_def, hide_index=True)

# ---------------------------------------------------------------- lots
with tab3:
    open_b = b[b["Status"] == "Open"].sort_values("Date")
    st.subheader(f"Open batches ({len(open_b)})")
    if open_b.empty:
        st.success("No open batches in the selected period.")
    else:
        st.dataframe(open_b[["Date", "Model", "Lots Inspected", "Lots Accepted", "Lots Pending",
                             "Inspection Rounds", "Days Since", "Inspector"]]
                     .rename(columns={"Days Since": "Days since inspection"}),
                     hide_index=True, column_config={"Date": st.column_config.DateColumn(format="DD-MMM-YY")})

    st.subheader("All batches")
    cols = ["Date", "WW", "Month", "Quarter", "Model", "Inspector", "Lots Inspected"] + \
           [f"Acc {r}" for r in ["Fresh", "x1", "x2", "x3"]] + \
           ["Total Lot Buy Off", "Status", "Sample Inspected", "Qty Defects"]
    t = b[cols].copy()
    t["LAR %"] = (b["Acc Fresh"] / b["Lots Inspected"].where(b["Lots Inspected"] > 0) * 100).round(1)
    t["DPPM"] = (b["Qty Defects"] / b["Sample Inspected"].where(b["Sample Inspected"] > 0) * 1e6).round(0)
    t = t.rename(columns={"Acc Fresh": "Accepted Fresh", "Acc x1": "Accepted x1",
                          "Acc x2": "Accepted x2", "Acc x3": "Accepted x3"})
    st.dataframe(t.sort_values("Date", ascending=False), hide_index=True,
                 column_config={"Date": st.column_config.DateColumn(format="DD-MMM-YY")})
    st.download_button("Download this table (CSV)", t.to_csv(index=False).encode("utf-8"),
                       file_name="oqa_batches.csv", mime="text/csv")
