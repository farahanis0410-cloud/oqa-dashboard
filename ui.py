"""Shared look and helpers for every dashboard page."""
from contextlib import contextmanager

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

BLUE, RED, GREEN, AMBER, GREY = "#3b82f6", "#ef4444", "#22c55e", "#f59e0b", "#94a3b8"
GRID = "rgba(128,128,128,0.22)"
FONT = "Inter, sans-serif"
TYPE_COLORS = ["#3b82f6", "#ef4444", "#f59e0b", "#22c55e", "#a855f7", "#14b8c8", "#f97316", "#64748b", "#ec4899"]


CSS = """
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
.kpi .v { font-size: clamp(1.7rem, 2.3vw, 2.8rem); font-weight: 600; line-height: 1.15; margin-top: .25rem; letter-spacing: -.01em; }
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
.pill.warn { background: rgba(245,158,11,.2); color: #d97706; }
.pill.na { background: rgba(148,163,184,.2); color: #64748b; }
.tn { font-size: .8rem; opacity: .7; margin-top: .3rem; }
</style>
"""

_n = [0]


def begin_page():
    """Call first on every page: injects the shared CSS and resets card keys."""
    _n[0] = 0
    st.markdown(CSS, unsafe_allow_html=True)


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


PILLS = {"Closed": "ok", "Open": "bad", "OK": "ok", "PASS": "ok", "Alert": "bad", "FAIL": "bad",
         "Watch": "warn", "No limit": "na"}


def show_table(df, fmt=None, height=420, max_rows=1500):
    """Centred HTML table (headers and cells), scrollable with a sticky header."""
    import html as _h
    fmt = fmt or {}

    def cell(col, v):
        if v is None or (not isinstance(v, str) and pd.isna(v)):
            return ""
        if col in ("Status", "Result") and str(v) in PILLS:
            return f'<span class="pill {PILLS[str(v)]}">{v}</span>'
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


