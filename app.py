import streamlit as st

st.set_page_config(page_title="E-Block Dashboards", page_icon=":bar_chart:", layout="wide",
                   initial_sidebar_state="expanded")

pages = [
    st.Page("oqa_page.py", title="OQA Dashboard", icon=":material/fact_check:", default=True),
    st.Page("vmi_page.py", title="VMI Dashboard", icon=":material/precision_manufacturing:"),
]
st.navigation(pages).run()
