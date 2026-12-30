import pandas as pd
import streamlit as st

from nexus.db import get_conn, init_db

init_db()

st.set_page_config(page_title="Security — NEXUS AI", page_icon="🛡️", layout="wide")
st.markdown("""
<style>
  .main { background-color: #0B0F1A; }
  [data-testid="stSidebar"] { background-color: #0A0E18; }
</style>
""", unsafe_allow_html=True)

st.markdown("# 🛡️ Security & Governance")

conn = get_conn()
df = pd.read_sql_query(
    "SELECT * FROM requests WHERE status='blocked' OR block_reason IS NOT NULL "
    "ORDER BY timestamp DESC LIMIT 500",
    conn,
)
conn.close()

if df.empty:
    st.success("✅ No blocked requests yet. All clear.")
    st.stop()

st.metric("Total Blocked", len(df))

st.markdown("### Blocked Reason Breakdown")
reasons = df["block_reason"].fillna("unknown").value_counts().reset_index()
reasons.columns = ["reason", "count"]
st.dataframe(reasons, use_container_width=True)

st.markdown("### Blocked Requests Log")
show = [c for c in ["timestamp", "provider", "model", "block_reason", "prompt", "trace_id"] if c in df.columns]
st.dataframe(df[show], use_container_width=True)