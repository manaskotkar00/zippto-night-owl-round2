import pandas as pd
import streamlit as st

st.set_page_config(page_title="Zippto Night Owl Dashboard", layout="wide")
st.title("Zippto Night Owl — India AI Open Round 2")

m1 = pd.read_csv("m1_data_quality_log.csv")
weekly = pd.read_csv("m4_weekly_experiment.csv")

c1, c2, c3, c4 = st.columns(4)
c1.metric("Cleaned Delivered Orders", "316,981")
c2.metric("Night Share (Since Launch)", "16.91%")
c3.metric("Night Margin / Order", "-₹184.34", "Day: +₹97.13")
c4.metric("Night Repeat Rate", "39.53%")

st.subheader("Weekly Night Orders: Free Delivery vs Control")
if "week_ist" in weekly.columns:
    st.line_chart(weekly.set_index("week_ist"))
else:
    st.dataframe(weekly)

st.subheader("M1 Data Quality Log")
st.dataframe(m1, width="stretch")