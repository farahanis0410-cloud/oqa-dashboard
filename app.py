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
.tw { overflow: auto; border: 1px solid color-mix(in srgb, currentColor 14%, transparent); border-radius: 12px; }
.tbl { width: 100%; border-collapse: collapse; font-size: .9rem; }
.tbl th { position: sticky; top: 0; background: color-mix(in srgb, currentColor 8%, var(--background-color, transparent)); backdrop-filter: blur(6px);
          text-align: center; font-weight: 600; font-size: .78rem; letter-spacing: .03em; text-transform: uppercase; padding: .6rem .5rem;
          border-bottom: 1px solid color-mix(in srgb, currentColor 18%, transparent); white-space: nowrap; }
.tbl td { text-align: center; padding: .5rem .5rem; border-bottom: 1px solid color-mix(in srgb, currentColor 8%, transparent); white-space: nowrap; }
.tbl tbody tr:hover td { background: color-mix(in srgb, currentColor 5%, transparent); }
.pill { display: inline-block; min-width: 4.6rem; padding: .15rem .7rem; border-radius: 999px; font-size: .8rem; font-weight: 600; }
.pill.ok { background: rgba(34,197,94,.18); color: #16a34a; }
.pill.bad { background: rgba(239,68,68,.18); color: #dc2626; }
.tn { font-size: .8rem; opacity: .7; margin-top: .3rem; }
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


def show_table(df, fmt=None, height=420, max_rows=1500):
    """Centred HTML table (headers and cells), scrollable with a sticky header."""
    import html as _h
    fmt = fmt or {}

    def cell(col, v):
        if v is None or (not isinstance(v, str) and pd.isna(v)):
            return ""
        if col == "Status" and str(v) in ("Open", "Closed"):
            return f'<span class="pill {"ok" if v == "Closed" else "bad"}">{v}</span>'
        if col in fmt:
            return _h.escape(fmt[col](v))
        if hasattr(v, "strftime"):
            return v.strftime("%d-%b-%y")
        if isinstance(v, (int, float)) and not isinstance(v, bool):
            return f"{v:,.0f}" if float(v).is_integer() else f"{v:,.1f}"
        return _h.escape(str(v))

    cols = list(df.columns)
    head = "".join(f"<th>{_h.escape(str(c))}</th>" for c in cols)
    body = "".join("<tr>" + "".join(f"<td>{cell(c, v)}</td>" for c, v in zip(cols, row)) + "</tr>"
                   for row in df.head(max_rows).itertuples(index=False, name=None))
    note = f'<div class="tn">Showing the first {max_rows:,} of {len(df):,} rows.</div>' if len(df) > max_rows else ""
    st.markdown(f'<div class="tw" style="max-height:{height}px"><table class="tbl"><thead><tr>{head}</tr></thead>'
                f'<tbody>{body}</tbody></table></div>{note}', unsafe_allow_html=True)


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

b_nd = batches_all                      # filters without the date range (used to compare with earlier periods)
for col, sel in (("Model", models), ("Quarter", quarters), ("Month", months), ("Inspector", inspectors), ("Status", status)):
    if sel:
        b_nd = b_nd[b_nd[col].isin(sel)]
b = b_nd[(b_nd["Date"].dt.date >= d_from) & (b_nd["Date"].dt.date <= d_to)]
d = defects_all[defects_all["Lot ID"].isin(b["Lot ID"])]
d_nd = defects_all[defects_all["Lot ID"].isin(b_nd["Lot ID"])]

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
    from datetime import timedelta

    def lbl(c, text):
        c.markdown(f'<div style="font-size:.9rem;margin-bottom:.35rem">{text}</div>', unsafe_allow_html=True)

    k1, k2, k3 = st.columns([1.2, 1.4, 2.6])
    lbl(k1, "Pareto by")
    level = k1.segmented_control("Pareto by", ["Defect", "Defect Type"], default="Defect",
                                 label_visibility="collapsed", key="plevel") or "Defect"
    lbl(k2, "Compare last")
    plen = k2.segmented_control("Compare last", ["1 week", "2 weeks", "4 weeks"], default="2 weeks",
                                label_visibility="collapsed", key="plen") or "2 weeks"
    top = k3.slider("Show top", 5, 40, 15)

    days = {"1 week": 7, "2 weeks": 14, "4 weeks": 28}[plen]
    cur_s, cur_e = d_to - timedelta(days=days - 1), d_to
    prev_e = cur_s - timedelta(days=1)
    prev_s = prev_e - timedelta(days=days - 1)

    dd = d_nd.assign(_d=d_nd["Date"].dt.date)
    cur = dd[(dd["_d"] >= cur_s) & (dd["_d"] <= cur_e)]
    prev = dd[(dd["_d"] >= prev_s) & (dd["_d"] <= prev_e)]
    bd = b_nd["Date"].dt.date
    smp_c = b_nd.loc[(bd >= cur_s) & (bd <= cur_e), "Sample Inspected"].sum()
    smp_p = b_nd.loc[(bd >= prev_s) & (bd <= prev_e), "Sample Inspected"].sum()
    dppm_c = cur["Qty"].sum() / smp_c * 1e6 if smp_c else 0
    dppm_p = prev["Qty"].sum() / smp_p * 1e6 if smp_p else 0

    period_txt = f"{cur_s:%d %b} \u2013 {cur_e:%d %b %Y}  vs  {prev_s:%d %b} \u2013 {prev_e:%d %b}"
    section("Defect Pareto", period_txt)

    if cur.empty:
        st.info("No defects in the selected period. Change the date range (its end date sets the period).")
    else:
        pt = pd.DataFrame({"cur": cur.groupby(level)["Qty"].sum(), "prev": prev.groupby(level)["Qty"].sum()}).fillna(0)
        pt = pt[(pt["cur"] > 0) | (pt["prev"] > 0)].sort_values(["cur", "prev"], ascending=False)
        pt["chg"] = pt["cur"] - pt["prev"]
        pt["pct"] = (pt["chg"] / pt["prev"].where(pt["prev"] > 0) * 100)
        pt["share"] = pt["cur"] / pt["cur"].sum() * 100
        pt["cum"] = pt["share"].cumsum()
        tt = pt.head(top)

        def delta_txt(v, p):
            return f"{'\u25b2' if v > 0 else '\u25bc'} {abs(v):,.0f}% " if pd.notna(p) and v != 0 else ("NEW" if (v != 0) else "")

        up, dn = pt.sort_values("chg", ascending=False).iloc[0], pt.sort_values("chg").iloc[0]
        tot_c, tot_p = pt["cur"].sum(), pt["prev"].sum()
        def pct_s(a, b_):
            return "no previous data" if not b_ else f"{'\u25b2' if a > b_ else '\u25bc' if a < b_ else ''} {abs(a / b_ - 1) * 100:.0f}% vs previous"
        st.markdown('<div class="kpis" style="grid-template-columns:repeat(4,1fr)">' + "".join([
            kpi("Defects \u00b7 this period", f"{tot_c:,.0f}", "#3b82f6", hl=True, sub=f"previous {tot_p:,.0f} \u00b7 {pct_s(tot_c, tot_p)}"),
            kpi("DPPM \u00b7 this period", f"{dppm_c:,.0f}", "#ef4444", sub=f"previous {dppm_p:,.0f} \u00b7 {pct_s(dppm_c, dppm_p)}"),
            kpi("Biggest increase", f"+{up['chg']:,.0f}" if up["chg"] > 0 else "\u2013", "#ef4444",
                color="#ef4444" if up["chg"] > 0 else None, sub=up.name if up["chg"] > 0 else "no increase"),
            kpi("Biggest decrease", f"{dn['chg']:,.0f}" if dn["chg"] < 0 else "\u2013", "#22c55e",
                color="#22c55e" if dn["chg"] < 0 else None, sub=dn.name if dn["chg"] < 0 else "no decrease"),
        ]) + "</div>", unsafe_allow_html=True)
        st.write("")

        cats = list(tt.index)
        try:   # category selected on the previous run, used to highlight it
            hi = next((p["x"] for p in st.session_state["pareto_chart"]["selection"]["points"] if p.get("x") in cats), None)
        except Exception:
            hi = None
        fig = make_subplots(specs=[[{"secondary_y": True}]])
        for i, v in enumerate(tt["prev"]):
            if v > 0:
                fig.add_shape(type="rect", x0=i - 0.42, x1=i + 0.42, y0=0, y1=v, layer="below",
                              line=dict(color="#94a3b8", width=1.6, dash="dash"), fillcolor="rgba(148,163,184,0.10)")
        groups = [("Increased vs previous", tt["chg"] > 0, "#ef4444"), ("Decreased vs previous", tt["chg"] < 0, "#22c55e"),
                  ("No change", tt["chg"] == 0, "#3b82f6")]
        for name, mask, colr in groups:
            t = tt[mask]
            if t.empty:
                continue
            labels = [f"<b>{c:,.0f}</b><br>" + (f"{'\u25b2' if ch > 0 else '\u25bc'} {abs(p):.0f}%" if pd.notna(p) and ch != 0
                                                 else ("NEW" if ch != 0 else "\u2013")) for c, ch, p in zip(t["cur"], t["chg"], t["pct"])]
            fig.add_bar(x=list(t.index), y=t["cur"], name=name, marker_color=colr, width=0.62, text=labels,
                        textposition="outside", textfont=dict(size=10), cliponaxis=False,
                        customdata=t[["prev", "chg", "share"]].values,
                        hovertemplate="<b>%{x}</b><br>This period: %{y:,.0f}<br>Previous: %{customdata[0]:,.0f}"
                                      "<br>Change: %{customdata[1]:+,.0f}<br>Share: %{customdata[2]:.1f}%<extra></extra>")
        fig.add_scatter(x=[None], y=[None], mode="lines", line=dict(color="#94a3b8", dash="dash", width=2),
                        name="Previous period (dashed)")
        fig.add_scatter(x=cats, y=tt["cum"], name="Cumulative % (this period)", mode="lines+markers",
                        line=dict(color="#f59e0b", width=2.5), marker=dict(size=6), secondary_y=True,
                        hovertemplate="%{x}<br>Cumulative: %{y:.1f}%<extra></extra>")
        fig.add_hline(y=80, line_dash="dot", line_color=GREY, secondary_y=True, annotation_text="80%",
                      annotation_position="right")
        fig.update_yaxes(title_text="Defect quantity", rangemode="tozero", gridcolor=GRID, zeroline=False, secondary_y=False)
        fig.update_yaxes(title_text="Cumulative %", range=[0, 105], tickvals=[0, 20, 40, 60, 80, 100], showgrid=False,
                         secondary_y=True)
        fig.update_xaxes(tickangle=-40, showgrid=False, type="category", categoryorder="array", categoryarray=cats)
        fig.update_traces(selector=dict(type="bar"), unselected=dict(marker=dict(opacity=0.3)))
        fig.update_traces(selector=dict(type="scatter"), unselected=dict(marker=dict(opacity=1)))
        fig.update_layout(barmode="overlay", height=600, margin=dict(l=10, r=10, t=50, b=10),
                          plot_bgcolor="rgba(0,0,0,0)", paper_bgcolor="rgba(0,0,0,0)", font=dict(size=13, family=FONT),
                          legend=dict(orientation="h", y=1.1, x=0), clickmode="event+select")
        with card(f"Pareto of {level.lower()}s \u00b7 top {len(tt)} of {len(pt)}",
                  "Solid bars = this period, dashed outline = previous period of the same length. "
                  "Red = went up, green = went down. "
                  + (f"<b>Selected: {hi}</b> (details below)." if hi else "Click a bar to see the details below.")):
            ev = st.plotly_chart(fig, key="pareto_chart", on_select="rerun", selection_mode="points")

        sel = None
        try:
            pts = ev.selection.points
            sel = next((p["x"] for p in pts if p.get("x") in pt.index), None)
        except Exception:
            pass

        if sel:
            section(f"Details: {sel}", period_txt)
            sc, sp = cur[cur[level] == sel], prev[prev[level] == sel]
            bm = pd.DataFrame({"This period": sc.groupby("Model")["Qty"].sum(), "Previous period": sp.groupby("Model")["Qty"].sum()}).fillna(0)
            bm["Change"] = bm["This period"] - bm["Previous period"]
            bm = bm.sort_values("This period", ascending=False).reset_index().rename(columns={"index": "Model"})
            l, r = st.columns([1.5, 2])
            with l, card("By model", "Quantity of this defect per model."):
                show_table(bm, {"Change": lambda v: f"{v:+,.0f}"}, height=330)
            with r, card("Defect records \u00b7 this period", f"{len(sc):,} records, newest first."):
                rec = sc[["Date", "Lot ID", "Model", "Round", "Defect Type", "Defect", "Qty"]].sort_values("Date", ascending=False)
                show_table(rec, height=330)
            st.button("Clear selection", on_click=lambda: st.session_state.pop("pareto_chart", None))
        else:
            section("Pareto table", "click a bar above to drill down")
            tab = pt.reset_index().rename(columns={level: level, "cur": "This period", "prev": "Previous period",
                                                   "chg": "Change", "pct": "Change %", "share": "Share %", "cum": "Cumulative %"})
            tab[["This period", "Previous period", "Change"]] = tab[["This period", "Previous period", "Change"]].astype(int)
            show_table(tab, {"Change": lambda v: f"{v:+,.0f}", "Change %": lambda v: f"{v:+.0f}%",
                             "Share %": lambda v: f"{v:.1f}%", "Cumulative %": lambda v: f"{v:.1f}%"}, height=420)

        st.write("")
        section("More defect analysis", "selected date range")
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
                s_ = tr[tr["Defect Type"] == t].set_index("WW")["Qty"].reindex(order, fill_value=0)
                fig.add_bar(x=order, y=s_.values, name=t, marker_color=TYPE_COLORS[i % len(TYPE_COLORS)])
            fig.update_layout(barmode="stack")
            with card("Defects by work week and type", "Weekly defect quantity split by defect type."):
                st.plotly_chart(style(fig, 360))

# ---------------------------------------------------------------- lots
with tab3:
    open_b = b[b["Status"] == "Open"].sort_values("Date")
    section("Open batches", f"{len(open_b)} waiting for production")
    if open_b.empty:
        st.success("No open batches in the selected period.")
    else:
        show_table(open_b[["Date", "Model", "Lots Inspected", "Lots Accepted", "Lots Pending",
                           "Inspection Rounds", "Days Since", "Inspector"]]
                   .rename(columns={"Days Since": "Days since inspection"}), height=300)

    section("All batches")
    cols = ["Date", "WW", "Month", "Quarter", "Model", "Inspector", "Lots Inspected"] + \
           [f"Acc {r}" for r in ["Fresh", "x1", "x2", "x3"]] + \
           ["Total Lot Buy Off", "Status", "Sample Inspected", "Qty Defects"]
    t = b[cols].copy()
    t["Month"] = b["Date"].dt.strftime("%b-%y")
    t["LAR %"] = (b["Acc Fresh"] / b["Lots Inspected"].where(b["Lots Inspected"] > 0) * 100).round(1)
    t["DPPM"] = (b["Qty Defects"] / b["Sample Inspected"].where(b["Sample Inspected"] > 0) * 1e6).round(0)
    t = t.rename(columns={"Acc Fresh": "Accepted Fresh", "Acc x1": "Accepted x1",
                          "Acc x2": "Accepted x2", "Acc x3": "Accepted x3"})
    show_table(t.sort_values("Date", ascending=False), height=520)
    st.download_button("Download this table (CSV)", t.to_csv(index=False).encode("utf-8"),
                       file_name="oqa_batches.csv", mime="text/csv")
