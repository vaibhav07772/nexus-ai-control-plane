import uuid
from datetime import datetime, timedelta

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st
from dotenv import load_dotenv

from nexus.db import get_conn, init_db
from nexus.providers import PROVIDERS, get_available_providers
from nexus.router import get_provider_health

load_dotenv()
init_db()

st.set_page_config(
    page_title="NEXUS AI — Command Center",
    page_icon="🧠",
    layout="wide",
)

st.markdown("""
<style>
  .main { background-color: #0B0F1A; }
  [data-testid="stSidebar"] { background-color: #0A0E18; }
  .metric-card {
      background: #131A2A; border: 1px solid #1F2A44; border-radius: 14px;
      padding: 18px 20px; margin-bottom: 10px;
  }
  .metric-label { color: #94A3B8; font-size: 13px; font-weight: 500; }
  .metric-value { color: #FFFFFF; font-size: 26px; font-weight: 700; margin-top: 6px; }
  .metric-delta { color: #22C55E; font-size: 12px; margin-top: 4px; }
  .status-badge { display:inline-block; padding:2px 10px; border-radius:999px;
                  font-size:11px; font-weight:600; }
  .status-ok    { background:#052E1A; color:#22C55E; }
  .status-warn  { background:#2E1F0A; color:#F59E0B; }
  .status-block { background:#2E0A0A; color:#EF4444; }
</style>
""", unsafe_allow_html=True)


def metric_card(label, value, suffix=""):
    st.markdown(f"""
    <div class="metric-card">
      <div class="metric-label">{label}</div>
      <div class="metric-value">{value}{suffix}</div>
    </div>
    """, unsafe_allow_html=True)


def load_stats(hours=24):
    conn = get_conn()
    since = (datetime.utcnow() - timedelta(hours=hours)).isoformat()
    df = pd.read_sql_query(
        "SELECT * FROM requests WHERE timestamp >= ? ORDER BY timestamp DESC",
        conn, params=(since,),
    )
    conn.close()
    return df


# Header
c1, c2 = st.columns([3, 1])
with c1:
    st.markdown("# 🧠 NEXUS AI — AI Workflow Command Center")
    st.caption("Monitor routing, quality, approvals, cost, and provider health in one place.")
with c2:
    st.markdown("")
    st.markdown("")
    if st.button("🚀 Open Playground", use_container_width=True, type="primary"):
        st.switch_page("pages/1_Playground.py")

df = load_stats(24)

# Top metrics
c1, c2, c3, c4 = st.columns(4)
total = len(df)
success = int((df["status"] == "success").sum()) if total else 0
success_rate = (success / total * 100) if total else 0
total_tokens = int(df["total_tokens"].sum()) if total else 0
cost_avoided = float(df["cost_avoided"].sum()) if total else 0
blocked = int((df["status"] == "blocked").sum()) if total else 0
avg_latency = int(df["latency_ms"].mean()) if total else 0

with c1:
    metric_card("Total Requests (24h)", f"{total}")
with c2:
    metric_card("Success Rate", f"{success_rate:.1f}%")
with c3:
    metric_card("Total Tokens", f"{total_tokens:,}")
with c4:
    metric_card("Cost Avoided", f"${cost_avoided:.4f}")

c1, c2, c3, c4 = st.columns(4)
available = get_available_providers()
with c1:
    metric_card("Avg Latency", f"{avg_latency} ms")
with c2:
    metric_card("Blocked Requests", f"{blocked}")
with c3:
    metric_card("Active Providers", f"{len(available)}/{len(PROVIDERS)}")
with c4:
    metric_card("Models Configured",
                f"{sum(len(p['models']) for p in PROVIDERS.values())}")

st.markdown("---")
col_map, col_queue = st.columns([2, 1])

# Sankey routing map
with col_map:
    st.markdown("### 🗺️ Workflow Routing Map")
    prov_counts = df["provider"].value_counts().to_dict() if total else {}
    if not prov_counts:
        st.info("No requests yet — go to the Playground and send your first prompt.")
    else:
        labels = ["Intake", "Guardrail Check"] + list(prov_counts.keys()) + ["Delivered", "Blocked"]
        idx = {lbl: i for i, lbl in enumerate(labels)}
        sources, targets, values = [], [], []
        sources.append(idx["Intake"]); targets.append(idx["Guardrail Check"]); values.append(int(total))
        for prov, cnt in prov_counts.items():
            sources.append(idx["Guardrail Check"]); targets.append(idx[prov]); values.append(int(cnt))
            sources.append(idx[prov]); targets.append(idx["Delivered"]); values.append(int(cnt))
        if blocked:
            sources.append(idx["Guardrail Check"]); targets.append(idx["Blocked"]); values.append(int(blocked))

        base_colors = ["#6366F1", "#8B5CF6", "#EC4899", "#22C55E",
                       "#F59E0B", "#06B6D4", "#EF4444", "#3B82F6"]
        colors = [base_colors[i % len(base_colors)] for i in range(len(labels))]

        fig = go.Figure(data=[go.Sankey(
            node=dict(pad=20, thickness=20, color=colors, label=labels,
                      line=dict(color="rgba(255,255,255,0.1)", width=1)),
            link=dict(source=sources, target=targets, value=values,
                      color="rgba(99,102,241,0.35)"),
        )])
        fig.update_layout(
            paper_bgcolor="#0B0F1A", plot_bgcolor="#0B0F1A",
            font=dict(color="#E5E7EB", size=12), height=380,
            margin=dict(l=10, r=10, t=10, b=10),
        )
        st.plotly_chart(fig, use_container_width=True)

# Approval queue
with col_queue:
    st.markdown("### ✅ Approval Queue")
    blocked_df = df[df["status"] == "blocked"].head(6) if total else pd.DataFrame()
    if blocked_df.empty:
        st.success("No blocked requests. All clear.")
    else:
        for _, row in blocked_df.iterrows():
            st.markdown(f"""
            <div class="metric-card" style="padding:12px;">
              <div style="color:#EF4444;font-weight:600;font-size:13px;">
                🚫 Blocked — {row['block_reason'] or 'policy'}
              </div>
              <div style="color:#94A3B8;font-size:11px;margin-top:4px;">
                {(row['prompt'] or '')[:60]}...
              </div>
              <div style="color:#94A3B8;font-size:10px;margin-top:4px;">
                {row['timestamp'][:19]}
              </div>
            </div>
            """, unsafe_allow_html=True)

st.markdown("---")
col_chart, col_health = st.columns([2, 1])

with col_chart:
    st.markdown("### 📈 Cost Pulse (Last 24h)")
    if total == 0:
        st.info("No data yet.")
    else:
        df2 = df.copy()
        df2["hour"] = pd.to_datetime(df2["timestamp"]).dt.floor("h")
        agg = df2.groupby("hour").agg(cost_avoided=("cost_avoided", "sum")).reset_index()
        fig = px.area(agg, x="hour", y="cost_avoided", markers=True)
        fig.update_layout(
            paper_bgcolor="#0B0F1A", plot_bgcolor="#0B0F1A",
            font=dict(color="#E5E7EB"),
            xaxis=dict(gridcolor="#1F2A44"),
            yaxis=dict(gridcolor="#1F2A44"),
            height=320, margin=dict(l=10, r=10, t=10, b=10),
            showlegend=False,
        )
        fig.update_traces(line=dict(color="#8B5CF6", width=2),
                          fillcolor="rgba(139,92,246,0.2)")
        st.plotly_chart(fig, use_container_width=True)

with col_health:
    st.markdown("### 🏥 Provider Health")
    health = get_provider_health()
    for prov in PROVIDERS:
        st_info = health.get(prov, {})
        errors = st_info.get("error_count", 0)
        in_cooldown = st_info.get("cooldown_until", 0) > datetime.utcnow().timestamp()
        if prov not in available:
            badge = '<span class="status-badge status-warn">NO KEY</span>'
        elif in_cooldown:
            badge = '<span class="status-badge status-block">COOLDOWN</span>'
        elif errors > 0:
            badge = f'<span class="status-badge status-warn">{errors} err</span>'
        else:
            badge = '<span class="status-badge status-ok">OK</span>'
        st.markdown(f"""
        <div class="metric-card" style="padding:12px;">
          <div style="display:flex;justify-content:space-between;align-items:center;">
            <div style="color:#fff;font-weight:600;font-size:14px;">{prov.upper()}</div>
            {badge}
          </div>
          <div style="color:#94A3B8;font-size:11px;margin-top:4px;">
            {len(PROVIDERS[prov]['models'])} models
          </div>
        </div>
        """, unsafe_allow_html=True)