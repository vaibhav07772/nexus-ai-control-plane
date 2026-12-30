from datetime import datetime, timedelta

import pandas as pd
import plotly.express as px
import streamlit as st

from nexus.db import get_conn, init_db

init_db()

st.set_page_config(page_title="Observability — NEXUS AI", page_icon="📊", layout="wide")
st.markdown("""
<style>
  .main { background-color: #0B0F1A; }
  [data-testid="stSidebar"] { background-color: #0A0E18; }
</style>
""", unsafe_allow_html=True)

st.markdown("# 📊 LLM Tracking & Observability")

conn = get_conn()
df = pd.read_sql_query("SELECT * FROM requests ORDER BY timestamp DESC LIMIT 2000", conn)
conn.close()

if df.empty:
    st.info("No data yet. Send a request from the Playground first.")
    st.stop()

c1, c2, c3 = st.columns(3)
with c1:
    hours = st.selectbox("Time Window", [1, 6, 24, 72, 168], index=2)
with c2:
    prov_options = ["All"] + sorted(df["provider"].dropna().unique().tolist())
    prov_filter = st.selectbox("Provider", prov_options)
with c3:
    status_options = ["All"] + sorted(df["status"].dropna().unique().tolist())
    status_filter = st.selectbox("Status", status_options)

since = (datetime.utcnow() - timedelta(hours=hours)).isoformat()
df = df[df["timestamp"] >= since]
if prov_filter != "All":
    df = df[df["provider"] == prov_filter]
if status_filter != "All":
    df = df[df["status"] == status_filter]

total = len(df)
success = int((df["status"] == "success").sum()) if total else 0
avg_lat = int(df["latency_ms"].mean()) if total else 0
total_tokens = int(df["total_tokens"].sum()) if total else 0
cost_avoided = float(df["cost_avoided"].sum()) if total else 0
error_rate = (1 - success / total) * 100 if total else 0

m1, m2, m3, m4 = st.columns(4)
m1.metric("Total Requests", f"{total}")
m2.metric("Success Rate", f"{(success/total*100 if total else 0):.1f}%")
m3.metric("Avg Latency", f"{avg_lat} ms")
m4.metric("Total Tokens", f"{total_tokens:,}")

m1, m2, m3, m4 = st.columns(4)
m1.metric("Cost Avoided", f"${cost_avoided:.4f}")
m2.metric("Error Rate", f"{error_rate:.1f}%")
m3.metric("Input Tokens", f"{int(df['input_tokens'].sum()):,}" if total else "0")
m4.metric("Output Tokens", f"{int(df['output_tokens'].sum()):,}" if total else "0")

if total:
    st.markdown("### Provider Performance")
    by_prov = df.groupby("provider").agg(
        requests=("id", "count"),
        tokens=("total_tokens", "sum"),
        avg_latency=("latency_ms", "mean"),
        cost_avoided=("cost_avoided", "sum"),
    ).reset_index()
    st.dataframe(by_prov, use_container_width=True)

    st.markdown("### Request Volume Over Time")
    df2 = df.copy()
    df2["hour"] = pd.to_datetime(df2["timestamp"]).dt.floor("h")
    agg = df2.groupby(["hour", "provider"]).size().reset_index(name="count")
    fig = px.line(agg, x="hour", y="count", color="provider")
    fig.update_layout(
        paper_bgcolor="#0B0F1A", plot_bgcolor="#0B0F1A",
        font=dict(color="#E5E7EB"), height=340,
    )
    st.plotly_chart(fig, use_container_width=True)

    st.markdown("### Recent Requests")
    cols = ["timestamp", "provider", "model", "status", "verdict",
            "total_tokens", "latency_ms", "cost_avoided", "block_reason"]
    cols = [c for c in cols if c in df.columns]
    st.dataframe(df[cols].head(50), use_container_width=True)