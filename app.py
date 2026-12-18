from contextlib import contextmanager

import pandas as pd
import plotly.graph_objects as go
import streamlit as st
from plotly.subplots import make_subplots

from data_loader import by_group, kpis, load_data

st.set_page_config(page_title="OQA DPPM Dashboard", page_icon=":bar_chart:", layout="wide",
                   initial_sidebar_state="collapsed")

BLUE, RED, GREEN, AMBER, GREY = "#3b82f6", "#ef4444", "#22c55e", "#f59e0b", "#94a3b8"
GRID = "rgba(128,128,128,0.22)"
FONT = "Inter, sans-serif"
TYPE_COLORS = ["#3b82f6", "#ef4444", "#f59e0b", "#22c55e", "#a855f7", "#14b8c8", "#f97316", "#64748b", "#ec4899"]

st.markdown("""
<style>
@import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700&family=Source+Serif+4:opsz,wght@8..60,600;8..60,700&display=swap');
.stApp, .stApp p, .stApp label, .stApp button, .stApp input, .stApp li, .stApp td, .stApp th { font-family: 'Inter', sans-serif; }
.block-container { padding-top: 2.2rem; max-width: 1500px; }
header[data-testid="stHeader"] { background: transparent; }
.eyebrow { font-size: .78rem; font-weight: 600; letter-spacing: .16em; text-transform: uppercase; color: #6d78e8; }
.hero h1 { font-family: 'Source Serif 4', serif; font-weight: 700; font-size: 2.9rem; line-height: 1.1; margin: .15rem 0 .35rem; padding: 0; }
.sub { opacity: .75; font-size: 1.05rem; }
.summary { font-size: 1.08rem; padding-top: .6rem; }
.sec { display: flex; align-items: center; gap: .7rem; margin: 1.4rem 0 .7rem; }
.sec .t { font-size: 1.28rem; font-weight: 700; }
.chip { font-size: .78rem; font-weight: 600; padding: .18rem .6rem; border-radius: 999px; background: rgba(99,102,241,.18); color: #7c86ee; letter-spacing: .02em; }
.chip.live { background: rgba(34,197,94,.16); color: #22c55e; }
.kpis { display: grid; grid-template-columns: repeat(6, 1fr); gap: 16px; }
@media (max-width: 1000px) { .kpis { grid-template-columns: repeat(2, 1fr); } }
.kpi { border: 1px solid color-mix(in srgb, currentColor 14%, transparent); background: color-mix(in srgb, currentColor 4%, transparent);
       border-radius: 14px; padding: 16px 20px 18px; min-height: 112px; }
.kpi.hl { background: rgba(99,102,241,.13); border-color: rgba(99,102,241,.5); }
.kpi .l { font-size: .72rem; font-weight: 600; letter-spacing: .13em; text-transform: uppercase; opacity: .8; display: flex; align-items: center; gap: .5rem; }
.kpi .d { width: 7px; height: 7px; border-radius: 50%; display: inline-block; }
.kpi .v { font-size: 2.8rem; font-weight: 600; line-height: 1.15; margin-top: .25rem; letter-spacing: -.01em; }
.kpi .v small { font-size: 1.05rem; font-weight: 600; opacity: .7; margin-left: .15rem; }
.kpi .s { font-size: .8rem; opacity: .7; margin-top: .1rem; }
.kpi .bar { height: 5px; border-radius: 3px; background: color-mix(in srgb, currentColor 14%, transparent); margin-top: .5rem; overflow: hidden; }
.kpi .bar i { display: block; height: 100%; background: #6d78e8; border-radius: 3px; }
[class*="st-key-card"] { border: 1px solid color-mix(in srgb, currentColor 14%, transparent) !important;
       background: color-mix(in srgb, currentColor 3%, transparent); border-radius: 14px !important; padding: .4rem .6rem .2rem; }
.ct { font-size: 1.12rem; font-weight: 700; margin-top: .2rem; }
.cd { font-size: .9rem; opacity: .7; margin: .1rem 0 .4rem; }
button[data-baseweb="tab"][aria-selected="true"], button[data-baseweb="tab"][aria-selected="true"] p { color: #14b8c8 !important; }
[data-baseweb="tab-highlight"] { background-color: #14b8c8 !important; }
[data-testid="stButtonGroup"] { border: 1px solid color-mix(in srgb, currentColor 16%, transparent); border-radius: 999px; padding: 3px; width: fit-content; gap: 2px; }
[data-testid="stButtonGroup"] button { border-radius: 999px !important; border: 0 !important; background: transparent !important; font-weight: 600; padding: .3rem 1rem; }
[data-testid="stButtonGroup"] button[kind="segmented_controlActive"], [data-testid="stButtonGroup"] button[aria-checked="true"] { background: #4a56c4 !important; color: #fff !important; }
[data-testid="stButtonGroup"] button[kind="segmented_controlActive"] p { color: #fff !important; }
</style>
""", unsafe_allow_html=True)

_n = [0]


@contextmanager
def card(title, desc=""):
    _n[0] += 1
    with st.container(border=True, key=f"card{_n[0]}"):
        st.markdown(f'<div class="ct">{title}</div>' + (f'<div class="cd">{desc}</div>' if desc else ""),
                    unsafe_allow_html=True)
        yield


def section(title, chip="", live=False):
    c = f'<span class="chip{" live" if live else ""}">{chip}</span>' if chip else ""
    st.markdown(f'<div class="sec"><span class="t">{title}</span>{c}</div>', unsafe_allow_html=True)


def kpi(label, value, dot, unit="", sub="", hl=False, color=None, bar=None, tip=""):
    vs = f' style="color:{color}"' if color else ""
    u = f"<small>{unit}</small>" if unit else ""
    s = f'<div class="s">{sub}</div>' if sub else ""
    br = f'<div class="bar"><i style="width:{max(0, min(bar, 100)):.0f}%"></i></div>' if bar is not None else ""
    return (f'<div class="kpi{" hl" if hl else ""}" title="{tip}"><div class="l"><span class="d" style="background:{dot}"></span>'
            f'{label}</div><div class="v"{vs}>{value}{u}</div>{s}{br}</div>')


def style(fig, height=340):
    fig.update_layout(height=height, margin=dict(l=10, r=10, t=40, b=10), plot_bgcolor="rgba(0,0,0,0)", paper_bgcolor="rgba(0,0,0,0)",
                      legend=dict(orientation="h", y=1.12, x=0), font=dict(size=13, family=FONT))
    fig.update_xaxes(showgrid=False)
    fig.update_yaxes(gridcolor=GRID, zeroline=False)
    return fig


# ---------------------------------------------------------------- data + header
batches_all, defects_all = load_data()
dmin, dmax = batches_all["Date"].min().date(), batches_all["Date"].max().date()

st.markdown('<div class="hero"><div class="eyebrow">E-Block \u00b7 OQA inspection</div><h1>OQA Dashboard</h1>'
            '<div class="sub">AQL 1.0% lot inspection: DPPM, lot acceptance rate and defects</div></div>',
            unsafe_allow_html=True)

c_sum, c_ref, c_date, c_flt = st.columns([4, 1.1, 2, 1.3], vertical_alignment="bottom")
summary = c_sum.empty()
if c_ref.button("Refresh data", use_container_width=True):
    st.cache_data.clear()
    st.rerun()
picked = c_date.date_input("Date range", (dmin, dmax), min_value=dmin, max_value=dmax)
d_from, d_to = (picked if isinstance(picked, (tuple, list)) and len(picked) == 2 else (dmin, dmax))
with c_flt.popover("More filters", icon=":material/tune:", use_container_width=True):
    models = st.multiselect("Model", sorted(batches_all["Model"].unique()))
    quarters = st.multiselect("Quarter", sorted(batches_all["Quarter"].unique()))
    months = st.multiselect("Month", sorted(batches_all["Month"].unique()))
    inspectors = st.multiselect("Inspector", sorted(batches_all["Inspector"].unique()))
    status = st.multiselect("Status", ["Open", "Closed"])
    target = st.number_input("DPPM target (optional, 0 = none)", min_value=0, value=0, step=1000)

b = batches_all[(batches_all["Date"].dt.date >= d_from) & (batches_all["Date"].dt.date <= d_to)]
for col, sel in (("Model", models), ("Quarter", quarters), ("Month", months), ("Inspector", inspectors), ("Status", status)):
    if sel:
        b = b[b[col].isin(sel)]
d = defects_all[defects_all["Lot ID"].isin(b["Lot ID"])]

if b.empty:
    st.warning("No batches match the filters.")
    st.stop()

k = kpis(b)
summary.markdown(f'<div class="summary"><b>FY2027</b> \u00b7 {d_from:%d %b %Y} to {d_to:%d %b %Y}. '
                 f'<b>{len(b):,}</b> batches, <b>{k["lots"]:,.0f}</b> lots inspected, '
                 f'<b>{k["open"]:,}</b> open.</div>', unsafe_allow_html=True)

section("Scorecards", f"{d_from:%d %b %Y} \u2013 {d_to:%d %b %Y}")
st.markdown('<div class="kpis">' + "".join([
    kpi("DPPM", f'{k["dppm"]:,.0f}', "#ef4444", hl=True, tip="Defects / samples inspected x 1,000,000"),
    kpi("LAR (first-time pass)", f'{k["lar"]*100:.1f}', "#22c55e", unit="%", bar=k["lar"] * 100,
        tip="Lots accepted on Fresh / lots inspected"),
    kpi("% Defect rate", f'{k["defect_rate"]*100:.2f}', "#f97316", unit="%"),
    kpi("Lots inspected", f'{k["lots"]:,.0f}', "#3b82f6", hl=True),
    kpi("Total lot buy off", f'{k["buyoff"]:,.0f}', "#a855f7", tip="Lots inspected + lots accepted on x1 to x7 (same as the Excel)"),
    kpi("Open batches", f'{k["open"]:,}', "#f97316", color="#f97316", sub=f'{k["pending"]:,.0f} lots pending'),
]) + "</div>", unsafe_allow_html=True)

st.write("")
tab1, tab2, tab3 = st.tabs(["Overview", "Defects", "Lots & open items"])

# ---------------------------------------------------------------- overview
with tab1:
    MODEL_COLORS = {"Carmel": "#4472C4", "Carmel 2D": "#C0504D", "Venice": "#9BBB59",
                    "Pebble beach": "#8064A2", "FB Lite2": "#4BACC6", "Oakmont2": "#F79646"}
    FY_MONTHS = [f"{m}-{y}" for m, y in [("Jul", 26), ("Aug", 26), ("Sep", 26), ("Oct", 26), ("Nov", 26), ("Dec", 26),
                                         ("Jan", 27), ("Feb", 27), ("Mar", 27), ("Apr", 27), ("May", 27), ("Jun", 27)]]
    bb = b.copy()
    bb["Mon"] = bb["Date"].dt.strftime("%b-%y")

    hl, hr = st.columns([3, 1.3], vertical_alignment="center")
    with hl:
        section("DPPM trend", "FY2027")
    view = hr.segmented_control("View", ["Weekly", "Monthly"], default="Weekly",
                                label_visibility="collapsed", key="dppm_view") or "Weekly"
    col = "WW" if view == "Weekly" else "Mon"
    order = sorted(bb["WW"].unique()) if view == "Weekly" else FY_MONTHS
    xtitle = "FY2027 Work Week" if view == "Weekly" else "FY2027 Month"

    def kfmt(v):
        return f"{v/1000:,.1f}K" if v else ""

    def base(fig, height=440):
        fig.update_layout(height=height, plot_bgcolor="rgba(0,0,0,0)", paper_bgcolor="rgba(0,0,0,0)", margin=dict(l=10, r=10, t=40, b=40),
                          font=dict(size=13, family=FONT),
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

    with card(f"DPPM by model \u00b7 {view.lower()}", "Defective parts per million for each model. Hover a bar for the exact value."):
        fig = go.Figure()
        for m in [m for m in MODEL_COLORS if m in set(g["Model"])] + sorted(set(g["Model"]) - set(MODEL_COLORS)):
            x = g[g["Model"] == m].set_index(col)["DPPM"].reindex(order)
            kw = dict(text=[kfmt(v) if pd.notna(v) else "" for v in x], textposition="outside",
                      textfont=dict(size=10), textangle=-90, cliponaxis=False) if view == "Monthly" else {}
            fig.add_bar(x=order, y=x, name=m, marker_color=MODEL_COLORS.get(m, GREY),
                        hovertemplate="%{x}<br>" + m + ": %{y:,.0f} DPPM<extra></extra>", **kw)
        fig.update_layout(barmode="group", bargap=0.18, bargroupgap=0.03,
                          legend=dict(orientation="h", y=1.1, x=0, font=dict(size=12)))
        st.plotly_chart(base(fig))
    with card(f"Overall DPPM \u00b7 {view.lower()}", "All models combined."):
        fig = go.Figure(go.Bar(x=order, y=tot_v, marker_color="#C55A11",
                               text=[kfmt(x) if pd.notna(x) else "" for x in tot_v], textposition="outside",
                               textfont=dict(size=11), textangle=-90, cliponaxis=False,
                               hovertemplate="%{x}<br>%{y:,.0f} DPPM<extra></extra>"))
        fig.update_layout(bargap=0.3, showlegend=False, xaxis_tickangle=-90 if view == "Weekly" else 0)
        st.plotly_chart(base(fig))

    section("Lot acceptance", "LAR = lots accepted on Fresh / lots inspected")
    wk = by_group(b, "WW")
    md = by_group(b, "Model").sort_values("LAR %", ascending=False)
    l, r = st.columns(2)
    with l, card("LAR % by work week", "First-time pass rate."):
        fig = go.Figure(go.Scatter(x=wk["WW"], y=wk["LAR %"], mode="lines+markers", line=dict(color=GREEN, width=3)))
        fig.update_yaxes(title_text="LAR %", range=[0, 100])
        st.plotly_chart(style(fig))
    with r, card("LAR % by model", "Share of lots accepted at the first inspection."):
        fig = go.Figure(go.Bar(x=md["Model"], y=md["LAR %"], marker_color=GREEN,
                               text=md["LAR %"].map("{:.0f}%".format), textposition="outside"))
        fig.update_yaxes(range=[0, 110])
        st.plotly_chart(style(fig))

    mo = by_group(bb, "Mon")
    fig = make_subplots(specs=[[{"secondary_y": True}]])
    fig.add_bar(x=mo["Mon"], y=mo["defects"], name="Defects", marker_color="#f59e0b")
    fig.add_scatter(x=mo["Mon"], y=mo["DPPM"], name="DPPM", mode="lines+markers",
                    line=dict(color=RED, width=3), secondary_y=True)
    fig.update_yaxes(rangemode="tozero")
    with card("Monthly defects and DPPM", "Bars: defect quantity. Line: DPPM."):
        st.plotly_chart(style(fig, 320))

# ---------------------------------------------------------------- defects
with tab2:
    if d.empty:
        st.info("No defects in the selected batches.")
    else:
        c1, c2 = st.columns([1, 2])
        c1.markdown('<div style="font-size:.9rem;margin-bottom:.35rem">Pareto by</div>', unsafe_allow_html=True)
        level = c1.segmented_control("Pareto by", ["Defect", "Defect Type"], default="Defect",
                                     label_visibility="collapsed") or "Defect"
        top = c2.slider("Show top", 5, 40, 15)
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
        fig = style(fig, 520)
        fig.update_layout(margin=dict(l=10, r=10, t=40, b=150), legend=dict(orientation="h", y=1.08, x=0))
        with card(f"Pareto of defects (top {top} of {len(p)})", "Bars: defect quantity. Line: cumulative share, dotted line marks 80%."):
            st.plotly_chart(fig)

        l, r = st.columns(2)
        with l:
            sample_by_model = b.groupby("Model")["Sample Inspected"].sum()
            hm = d.groupby(["Model", "Defect Type"])["Qty"].sum().unstack(fill_value=0)
            hm = hm.div(sample_by_model.reindex(hm.index), axis=0) * 1e6
            fig = go.Figure(go.Heatmap(z=hm.values, x=hm.columns, y=hm.index, colorscale="Blues",
                                       hovertemplate="%{y} / %{x}<br>DPPM %{z:,.0f}<extra></extra>"))
            with card("DPPM by model and defect type", "Darker = more defective parts per million."):
                st.plotly_chart(style(fig, 360))
        with r:
            tr = d.groupby(["WW", "Defect Type"])["Qty"].sum().reset_index()
            order = d.groupby("WW")["Date"].min().sort_values().index
            fig = go.Figure()
            for i, t in enumerate(sorted(tr["Defect Type"].unique())):
                s = tr[tr["Defect Type"] == t].set_index("WW")["Qty"].reindex(order, fill_value=0)
                fig.add_bar(x=order, y=s.values, name=t, marker_color=TYPE_COLORS[i % len(TYPE_COLORS)])
            fig.update_layout(barmode="stack")
            with card("Defects by work week and type", "Weekly defect quantity split by defect type."):
                st.plotly_chart(style(fig, 360))

        top_def = p.head(10).reset_index()
        top_def.columns = [level, "Qty"]
        top_def["Share %"] = (top_def["Qty"] / p.sum() * 100).round(1)
        section("Top 10")
        st.dataframe(top_def, hide_index=True)

# ---------------------------------------------------------------- lots
with tab3:
    open_b = b[b["Status"] == "Open"].sort_values("Date")
    section("Open batches", f"{len(open_b)} waiting for production")
    if open_b.empty:
        st.success("No open batches in the selected period.")
    else:
        st.dataframe(open_b[["Date", "Model", "Lots Inspected", "Lots Accepted", "Lots Pending",
                             "Inspection Rounds", "Days Since", "Inspector"]]
                     .rename(columns={"Days Since": "Days since inspection"}),
                     hide_index=True, column_config={"Date": st.column_config.DateColumn(format="DD-MMM-YY")})

    section("All batches")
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
