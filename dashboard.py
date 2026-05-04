import streamlit as st
import pandas as pd
import numpy as np
import plotly.express as px
import plotly.graph_objects as go
from datetime import datetime
import os
import sqlite3
import json

# ─────────────────────────────────────────────
#  PAGE CONFIG
# ─────────────────────────────────────────────
st.set_page_config(
    page_title="AeroMaint Pro",
    page_icon="✈️",
    layout="wide",
    initial_sidebar_state="expanded",
)

# ─────────────────────────────────────────────
#  GLOBAL CSS
# ─────────────────────────────────────────────
st.markdown("""
<style>
@import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600&family=JetBrains+Mono:wght@400;600&display=swap');

html, body, [class*="css"] { font-family: 'Inter', sans-serif; }

.stApp { background-color: #090C10; }

/* Sidebar */
[data-testid="stSidebar"] {
    background: #0D1117;
    border-right: 1px solid #21262D;
}

/* Metric cards */
[data-testid="stMetric"] {
    background: #0D1117;
    border: 1px solid #21262D;
    border-radius: 10px;
    padding: 16px 20px !important;
}
[data-testid="stMetricValue"] {
    font-family: 'JetBrains Mono', monospace;
    font-size: 1.9rem !important;
    font-weight: 600;
}
[data-testid="stMetricLabel"] { color: #8B949E; font-size: 0.78rem; letter-spacing: 0.05em; text-transform: uppercase; }

/* Section cards */
.section-card {
    background: #0D1117;
    border: 1px solid #21262D;
    border-radius: 12px;
    padding: 20px 24px;
    margin-bottom: 16px;
}

/* Status badges */
.badge {
    display: inline-block;
    padding: 3px 10px;
    border-radius: 20px;
    font-family: 'JetBrains Mono', monospace;
    font-size: 0.72rem;
    font-weight: 600;
    letter-spacing: 0.08em;
}
.badge-critical { background: #3D1F1F; color: #F85149; border: 1px solid #6E2B2B; }
.badge-warning  { background: #2D2010; color: #E3B341; border: 1px solid #5A3E10; }
.badge-normal   { background: #1A2D1A; color: #3FB950; border: 1px solid #255225; }

/* Alert cards */
.alert-card-critical {
    background: #160B0B;
    border: 1px solid #6E2B2B;
    border-left: 4px solid #F85149;
    border-radius: 8px;
    padding: 14px 18px;
    margin-bottom: 10px;
}
.alert-card-warning {
    background: #14100A;
    border: 1px solid #5A3E10;
    border-left: 4px solid #E3B341;
    border-radius: 8px;
    padding: 14px 18px;
    margin-bottom: 10px;
}
.alert-engine-id {
    font-family: 'JetBrains Mono', monospace;
    font-size: 1.05rem;
    font-weight: 600;
    color: #E6EDF3;
}
.alert-rul {
    font-family: 'JetBrains Mono', monospace;
    font-size: 0.85rem;
    color: #8B949E;
}

/* Page title */
.page-title {
    font-size: 1.5rem;
    font-weight: 600;
    color: #E6EDF3;
    margin-bottom: 4px;
    letter-spacing: -0.02em;
}
.page-subtitle {
    font-size: 0.85rem;
    color: #8B949E;
    margin-bottom: 24px;
}

/* Divider */
.divider { border: none; border-top: 1px solid #21262D; margin: 20px 0; }

/* Sidebar nav item */
.nav-label {
    font-size: 0.72rem;
    font-weight: 600;
    color: #8B949E;
    text-transform: uppercase;
    letter-spacing: 0.1em;
    margin: 16px 0 6px 0;
}

/* KPI strip */
.kpi-critical { color: #F85149; }
.kpi-warning  { color: #E3B341; }
.kpi-normal   { color: #3FB950; }

/* Dataframe tweaks */
[data-testid="stDataFrame"] { border: 1px solid #21262D; border-radius: 8px; overflow: hidden; }

/* Scrollbar */
::-webkit-scrollbar { width: 6px; height: 6px; }
::-webkit-scrollbar-track { background: #0D1117; }
::-webkit-scrollbar-thumb { background: #30363D; border-radius: 3px; }
</style>
""", unsafe_allow_html=True)

# ─────────────────────────────────────────────
#  DATABASE  (SQLite — persists between runs)
# ─────────────────────────────────────────────
DB_PATH = "aeromaint.db"

def init_db():
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    c.execute("""
        CREATE TABLE IF NOT EXISTS maintenance_log (
            engine_id   INTEGER PRIMARY KEY,
            reviewed    INTEGER DEFAULT 0,
            notes       TEXT    DEFAULT '',
            updated_at  TEXT    DEFAULT ''
        )
    """)
    conn.commit()
    conn.close()

def get_log(engine_id):
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    c.execute("SELECT reviewed, notes FROM maintenance_log WHERE engine_id=?", (engine_id,))
    row = c.fetchone()
    conn.close()
    if row:
        return {"reviewed": bool(row[0]), "notes": row[1]}
    return {"reviewed": False, "notes": ""}

def save_log(engine_id, reviewed, notes):
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    c.execute("""
        INSERT INTO maintenance_log (engine_id, reviewed, notes, updated_at)
        VALUES (?, ?, ?, ?)
        ON CONFLICT(engine_id) DO UPDATE SET
            reviewed=excluded.reviewed,
            notes=excluded.notes,
            updated_at=excluded.updated_at
    """, (engine_id, int(reviewed), notes, datetime.now().isoformat()))
    conn.commit()
    conn.close()

def get_all_logs():
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    c.execute("SELECT engine_id, reviewed, notes FROM maintenance_log")
    rows = c.fetchall()
    conn.close()
    return {r[0]: {"reviewed": bool(r[1]), "notes": r[2]} for r in rows}

init_db()

# ─────────────────────────────────────────────
#  MODEL + DATA LOADING
# ─────────────────────────────────────────────
SENSOR_NAMES = [f"s{i}" for i in [2, 3, 4, 6, 7, 8, 9, 10, 11, 12, 13, 14, 17, 18, 20, 21]] + ["s_extra"]
DEFAULT_SENSORS = ["s2", "s3", "s4", "s11"]

@st.cache_resource
def load_model():
    try:
        from tensorflow.keras.models import load_model as tf_load
        if os.path.exists("FD004_best_model.keras"):
            return tf_load("FD004_best_model.keras"), False
        # Also check original model name from earlier notebooks
        if os.path.exists("best_model.keras"):
            return tf_load("best_model.keras"), False
    except Exception:
        pass
    return None, True

@st.cache_data
def load_data_and_predict():
    model, model_missing = load_model()

    try:
        X_test = np.load("FD004_X_test.npy")
        y_test = np.load("FD004_y_test.npy")
        data_missing = False
    except FileNotFoundError:
        np.random.seed(42)
        X_test = np.random.uniform(0.2, 0.8, size=(248, 30, 17))
        y_test = np.random.randint(5, 126, size=(248,)).astype(float)
        data_missing = True

    demo_mode = model_missing or data_missing

    if not demo_mode:
        y_pred = model.predict(X_test, verbose=0).flatten()
    else:
        np.random.seed(7)
        y_pred = np.clip(y_test + np.random.normal(0, 12, size=y_test.shape), 0, 125)

    y_pred = np.clip(y_pred, 0, 125).round(1)

    def status(r):
        if r <= 30: return "CRITICAL"
        if r <= 60: return "WARNING"
        return "NORMAL"

    df = pd.DataFrame({
        "Engine ID":    range(1, len(y_pred) + 1),
        "Predicted RUL": y_pred,
        "True RUL":     y_test.round(1),
        "Error":        (y_pred - y_test).round(1),
        "Status":       [status(r) for r in y_pred],
    })
    return df, X_test, demo_mode

df, X_test, demo_mode = load_data_and_predict()

# ─────────────────────────────────────────────
#  HELPERS
# ─────────────────────────────────────────────
STATUS_COLORS = {"CRITICAL": "#F85149", "WARNING": "#E3B341", "NORMAL": "#3FB950"}
PLOTLY_THEME  = "plotly_dark"
PLOTLY_BG     = "rgba(0,0,0,0)"
PLOTLY_PAPER  = "rgba(0,0,0,0)"
GRID_COLOR    = "#21262D"

def badge_html(status):
    cls = f"badge badge-{status.lower()}"
    return f'<span class="{cls}">{status}</span>'

def chart_defaults(fig, height=380):
    fig.update_layout(
        height=height,
        margin=dict(l=10, r=10, t=30, b=10),
        plot_bgcolor=PLOTLY_BG,
        paper_bgcolor=PLOTLY_PAPER,
        font=dict(family="Inter", color="#8B949E"),
        legend=dict(bgcolor="rgba(0,0,0,0)", bordercolor="#21262D", borderwidth=1),
    )
    fig.update_xaxes(gridcolor=GRID_COLOR, zerolinecolor=GRID_COLOR, linecolor="#21262D")
    fig.update_yaxes(gridcolor=GRID_COLOR, zerolinecolor=GRID_COLOR, linecolor="#21262D")
    return fig

# ─────────────────────────────────────────────
#  SIDEBAR
# ─────────────────────────────────────────────
with st.sidebar:
    st.markdown("""
    <div style="padding:12px 0 4px 0;">
        <div style="font-family:'JetBrains Mono',monospace;font-size:1.1rem;font-weight:600;color:#E6EDF3;letter-spacing:-0.01em;">
            ✈ AeroMaint Pro
        </div>
        <div style="font-size:0.72rem;color:#8B949E;margin-top:2px;">NASA C-MAPSS · FD004 Dataset</div>
    </div>
    """, unsafe_allow_html=True)
    st.markdown("<hr class='divider'>", unsafe_allow_html=True)

    if demo_mode:
        st.markdown("""
        <div style="background:#1C1200;border:1px solid #5A3E10;border-radius:8px;padding:10px 12px;margin-bottom:12px;">
            <div style="color:#E3B341;font-size:0.78rem;font-weight:600;">⚠ DEMO MODE</div>
            <div style="color:#8B949E;font-size:0.72rem;margin-top:4px;">
                Model / data files not found.<br>Showing synthetic telemetry.
            </div>
        </div>
        """, unsafe_allow_html=True)

    st.markdown("<div class='nav-label'>Navigation</div>", unsafe_allow_html=True)
    page = st.radio("", ["Fleet Overview", "Engine Inspector", "Alerts & Log"],
                    label_visibility="collapsed")

    st.markdown("<hr class='divider'>", unsafe_allow_html=True)

    # Live fleet summary strip
    n_crit = len(df[df["Status"] == "CRITICAL"])
    n_warn = len(df[df["Status"] == "WARNING"])
    n_norm = len(df[df["Status"] == "NORMAL"])
    st.markdown(f"""
    <div style="font-size:0.72rem;color:#8B949E;text-transform:uppercase;letter-spacing:0.1em;margin-bottom:8px;">Fleet Status</div>
    <div style="display:flex;gap:8px;margin-bottom:16px;">
        <div style="flex:1;background:#160B0B;border:1px solid #6E2B2B;border-radius:8px;padding:8px;text-align:center;">
            <div style="font-family:'JetBrains Mono',monospace;font-size:1.3rem;font-weight:600;color:#F85149;">{n_crit}</div>
            <div style="font-size:0.65rem;color:#8B949E;margin-top:2px;">CRITICAL</div>
        </div>
        <div style="flex:1;background:#14100A;border:1px solid #5A3E10;border-radius:8px;padding:8px;text-align:center;">
            <div style="font-family:'JetBrains Mono',monospace;font-size:1.3rem;font-weight:600;color:#E3B341;">{n_warn}</div>
            <div style="font-size:0.65rem;color:#8B949E;margin-top:2px;">WARNING</div>
        </div>
        <div style="flex:1;background:#0D160D;border:1px solid #255225;border-radius:8px;padding:8px;text-align:center;">
            <div style="font-family:'JetBrains Mono',monospace;font-size:1.3rem;font-weight:600;color:#3FB950;">{n_norm}</div>
            <div style="font-size:0.65rem;color:#8B949E;margin-top:2px;">NORMAL</div>
        </div>
    </div>
    """, unsafe_allow_html=True)

    # Refresh
    last_update = st.session_state.get("last_update", datetime.now().strftime("%H:%M:%S"))
    st.markdown(f"<div style='font-size:0.72rem;color:#8B949E;'>Last updated: <span style='color:#E6EDF3;font-family:JetBrains Mono,monospace;'>{last_update}</span></div>", unsafe_allow_html=True)
    if st.button("↺  Refresh", use_container_width=True):
        st.session_state.last_update = datetime.now().strftime("%H:%M:%S")
        st.cache_data.clear()
        st.rerun()

    st.markdown("<hr class='divider'>", unsafe_allow_html=True)
    st.markdown("""
    <div style="font-size:0.72rem;color:#8B949E;line-height:1.6;">
        <div style="color:#E6EDF3;font-weight:600;margin-bottom:6px;">What is RUL?</div>
        Remaining Useful Life — the estimated number of flight <b>cycles</b> before an engine requires maintenance overhaul.
        <br><br>
        <span style="color:#F85149;">● CRITICAL</span> ≤ 30 cycles<br>
        <span style="color:#E3B341;">● WARNING</span> ≤ 60 cycles<br>
        <span style="color:#3FB950;">● NORMAL</span> > 60 cycles
    </div>
    """, unsafe_allow_html=True)

# ─────────────────────────────────────────────
#  PAGE 1 — FLEET OVERVIEW
# ─────────────────────────────────────────────
if page == "Fleet Overview":
    st.markdown("<div class='page-title'>Fleet Maintenance Overview</div>", unsafe_allow_html=True)
    st.markdown("<div class='page-subtitle'>Real-time health monitoring across all 248 engines</div>", unsafe_allow_html=True)

    # KPI row
    c1, c2, c3, c4 = st.columns(4)
    with c1:
        st.metric("Total Engines", len(df))
    with c2:
        st.metric("🔴 Critical", n_crit)
    with c3:
        st.metric("🟡 Warning", n_warn)
    with c4:
        st.metric("🟢 Normal", n_norm)

    st.markdown("<hr class='divider'>", unsafe_allow_html=True)

    # Charts row
    col_a, col_b = st.columns([3, 2])

    with col_a:
        st.markdown("<div style='font-size:0.88rem;font-weight:600;color:#E6EDF3;margin-bottom:12px;'>RUL Distribution Across Fleet</div>", unsafe_allow_html=True)
        fig_hist = px.histogram(
            df, x="Predicted RUL", nbins=30, color="Status",
            color_discrete_map=STATUS_COLORS,
            template=PLOTLY_THEME,
        )
        fig_hist.add_vline(x=30, line_dash="dot", line_color="#F85149",
                           annotation_text="30 — Critical", annotation_font_color="#F85149",
                           annotation_font_size=11)
        fig_hist.add_vline(x=60, line_dash="dot", line_color="#E3B341",
                           annotation_text="60 — Warning", annotation_font_color="#E3B341",
                           annotation_font_size=11)
        chart_defaults(fig_hist, height=340)
        st.plotly_chart(fig_hist, use_container_width=True)

    with col_b:
        st.markdown("<div style='font-size:0.88rem;font-weight:600;color:#E6EDF3;margin-bottom:12px;'>Health Category Split</div>", unsafe_allow_html=True)
        fig_pie = px.pie(
            df, names="Status", color="Status",
            color_discrete_map=STATUS_COLORS,
            hole=0.55, template=PLOTLY_THEME,
        )
        fig_pie.update_traces(textfont_size=12, marker=dict(line=dict(color="#090C10", width=2)))
        chart_defaults(fig_pie, height=340)
        st.plotly_chart(fig_pie, use_container_width=True)

    st.markdown("<hr class='divider'>", unsafe_allow_html=True)
    st.markdown("<div style='font-size:0.88rem;font-weight:600;color:#E6EDF3;margin-bottom:12px;'>All Engines — Telemetry Table</div>", unsafe_allow_html=True)

    # Filter controls
    f1, f2, f3 = st.columns([2, 2, 4])
    with f1:
        status_filter = st.multiselect("Filter by Status", ["CRITICAL", "WARNING", "NORMAL"],
                                        default=["CRITICAL", "WARNING", "NORMAL"])
    with f2:
        sort_by = st.selectbox("Sort by", ["Predicted RUL ↑", "Predicted RUL ↓", "Engine ID", "Error"])

    filtered = df[df["Status"].isin(status_filter)].copy()
    sort_map = {
        "Predicted RUL ↑": ("Predicted RUL", True),
        "Predicted RUL ↓": ("Predicted RUL", False),
        "Engine ID":        ("Engine ID", True),
        "Error":            ("Error", False),
    }
    col_s, asc_s = sort_map[sort_by]
    filtered = filtered.sort_values(col_s, ascending=asc_s)

    st.dataframe(
        filtered,
        column_config={
            "Engine ID":     st.column_config.NumberColumn("Engine ID", format="%d"),
            "Predicted RUL": st.column_config.ProgressColumn("Predicted RUL", min_value=0, max_value=125, format="%.1f"),
            "True RUL":      st.column_config.NumberColumn("True RUL", format="%.1f cycles"),
            "Error":         st.column_config.NumberColumn("Error", format="%.1f"),
            "Status":        st.column_config.TextColumn("Status"),
        },
        hide_index=True,
        use_container_width=True,
        height=400,
    )

# ─────────────────────────────────────────────
#  PAGE 2 — ENGINE INSPECTOR
# ─────────────────────────────────────────────
elif page == "Engine Inspector":
    engine_id = st.sidebar.selectbox("Select Engine", df["Engine ID"].tolist(),
                                      format_func=lambda x: f"Engine #{x}")
    row = df[df["Engine ID"] == engine_id].iloc[0]
    status = row["Status"]
    status_color = STATUS_COLORS[status]

    st.markdown(f"<div class='page-title'>Engine Inspector — <span style='color:{status_color};font-family:JetBrains Mono,monospace;'>#{engine_id}</span></div>", unsafe_allow_html=True)
    st.markdown(f"<div class='page-subtitle'>Detailed diagnostics and sensor telemetry for the selected engine</div>", unsafe_allow_html=True)

    # KPI row
    k1, k2, k3, k4 = st.columns(4)
    k1.metric("Engine", f"#{engine_id}")
    k2.metric("Predicted RUL", f"{row['Predicted RUL']:.1f} cyc")
    k3.metric("True RUL", f"{row['True RUL']:.1f} cyc")
    k4.metric("Prediction Error", f"{row['Error']:+.1f} cyc")

    # Status banner
    banner_bg = {"CRITICAL": "#160B0B", "WARNING": "#14100A", "NORMAL": "#0D160D"}[status]
    banner_border = {"CRITICAL": "#6E2B2B", "WARNING": "#5A3E10", "NORMAL": "#255225"}[status]
    status_icon = {"CRITICAL": "🔴", "WARNING": "🟡", "NORMAL": "🟢"}[status]
    status_msg = {
        "CRITICAL": "Immediate maintenance required. Engine approaching failure threshold.",
        "WARNING":  "Schedule maintenance in the next available maintenance window.",
        "NORMAL":   "Engine operating within safe parameters. Continue standard monitoring.",
    }[status]
    st.markdown(f"""
    <div style="background:{banner_bg};border:1px solid {banner_border};border-left:4px solid {status_color};
                border-radius:8px;padding:12px 18px;margin:16px 0;display:flex;align-items:center;gap:12px;">
        <div style="font-size:1.3rem;">{status_icon}</div>
        <div>
            <div style="font-weight:600;color:{status_color};font-size:0.88rem;">{status}</div>
            <div style="color:#8B949E;font-size:0.82rem;margin-top:2px;">{status_msg}</div>
        </div>
    </div>
    """, unsafe_allow_html=True)

    st.markdown("<hr class='divider'>", unsafe_allow_html=True)

    # Gauge + sensors
    g_col, s_col = st.columns([1, 2])

    with g_col:
        st.markdown("<div style='font-size:0.88rem;font-weight:600;color:#E6EDF3;margin-bottom:8px;'>Health Gauge</div>", unsafe_allow_html=True)
        fig_gauge = go.Figure(go.Indicator(
            mode="gauge+number+delta",
            value=row["Predicted RUL"],
            delta={"reference": row["True RUL"], "valueformat": ".1f",
                   "increasing": {"color": "#3FB950"}, "decreasing": {"color": "#F85149"}},
            number={"suffix": " cyc", "font": {"family": "JetBrains Mono", "size": 28, "color": "#E6EDF3"}},
            gauge={
                "axis": {"range": [0, 125], "tickwidth": 1, "tickcolor": "#30363D",
                         "tickfont": {"color": "#8B949E", "size": 10}},
                "bar":  {"color": status_color, "thickness": 0.25},
                "bgcolor": "rgba(0,0,0,0)",
                "borderwidth": 0,
                "steps": [
                    {"range": [0,  30], "color": "#1A0808"},
                    {"range": [30, 60], "color": "#14100A"},
                    {"range": [60,125], "color": "#0A140A"},
                ],
                "threshold": {"line": {"color": status_color, "width": 3},
                              "thickness": 0.8, "value": row["Predicted RUL"]},
            },
            domain={"x": [0, 1], "y": [0, 1]},
        ))
        fig_gauge.update_layout(
            height=280, margin=dict(l=20, r=20, t=40, b=10),
            paper_bgcolor=PLOTLY_PAPER, font=dict(color="#8B949E"),
        )
        st.plotly_chart(fig_gauge, use_container_width=True)

        # Quick stats box
        st.markdown(f"""
        <div style="background:#0D1117;border:1px solid #21262D;border-radius:8px;padding:14px 16px;">
            <div style="font-size:0.72rem;color:#8B949E;text-transform:uppercase;letter-spacing:0.08em;margin-bottom:10px;">Diagnostics</div>
            <div style="display:flex;justify-content:space-between;margin-bottom:8px;">
                <span style="font-size:0.8rem;color:#8B949E;">Predicted RUL</span>
                <span style="font-family:'JetBrains Mono',monospace;font-size:0.8rem;color:#E6EDF3;">{row['Predicted RUL']:.1f}</span>
            </div>
            <div style="display:flex;justify-content:space-between;margin-bottom:8px;">
                <span style="font-size:0.8rem;color:#8B949E;">True RUL</span>
                <span style="font-family:'JetBrains Mono',monospace;font-size:0.8rem;color:#E6EDF3;">{row['True RUL']:.1f}</span>
            </div>
            <div style="display:flex;justify-content:space-between;">
                <span style="font-size:0.8rem;color:#8B949E;">Abs. Error</span>
                <span style="font-family:'JetBrains Mono',monospace;font-size:0.8rem;color:{'#F85149' if abs(row['Error'])>15 else '#3FB950'};">{abs(row['Error']):.1f} cyc</span>
            </div>
        </div>
        """, unsafe_allow_html=True)

    with s_col:
        st.markdown("<div style='font-size:0.88rem;font-weight:600;color:#E6EDF3;margin-bottom:8px;'>Sensor Telemetry — Last 30 Cycles</div>", unsafe_allow_html=True)

        sc1, sc2 = st.columns([3, 1])
        with sc1:
            selected_sensors = st.multiselect(
                "Sensors", SENSOR_NAMES,
                default=[s for s in DEFAULT_SENSORS if s in SENSOR_NAMES],
            )
        with sc2:
            rolling = st.checkbox("Rolling mean", value=False)

        engine_sensors = X_test[engine_id - 1]  # shape (30, 17)
        sensor_df = pd.DataFrame(engine_sensors, columns=SENSOR_NAMES)
        sensor_df["Cycle"] = range(1, 31)

        fig_s = go.Figure()
        for s in selected_sensors:
            fig_s.add_trace(go.Scatter(
                x=sensor_df["Cycle"], y=sensor_df[s],
                name=s, mode="lines",
                line=dict(width=1.5),
            ))
            if rolling:
                fig_s.add_trace(go.Scatter(
                    x=sensor_df["Cycle"],
                    y=sensor_df[s].rolling(5, min_periods=1).mean(),
                    name=f"{s} avg", mode="lines",
                    line=dict(dash="dash", width=1),
                    opacity=0.6,
                ))
        fig_s.update_layout(
            xaxis_title="Cycle (T-30 to T-0)",
            yaxis_title="Normalised value",
            legend=dict(orientation="h", y=-0.2),
        )
        chart_defaults(fig_s, height=320)
        st.plotly_chart(fig_s, use_container_width=True)

    # Snapshot table
    st.markdown("<div style='font-size:0.88rem;font-weight:600;color:#E6EDF3;margin:16px 0 8px;'>Snapshot — Sensor Values at Final Cycle (T-0)</div>", unsafe_allow_html=True)
    last_vals = sensor_df.iloc[-1].drop("Cycle").to_frame().T.round(4)
    st.dataframe(last_vals, hide_index=True, use_container_width=True)

# ─────────────────────────────────────────────
#  PAGE 3 — ALERTS & LOG
# ─────────────────────────────────────────────
elif page == "Alerts & Log":
    st.markdown("<div class='page-title'>Alerts & Maintenance Log</div>", unsafe_allow_html=True)
    st.markdown("<div class='page-subtitle'>Active alerts sorted by urgency — notes are saved to local database</div>", unsafe_allow_html=True)

    critical_df = df[df["Status"] == "CRITICAL"].sort_values("Predicted RUL")
    warning_df  = df[df["Status"] == "WARNING"].sort_values("Predicted RUL")
    all_logs    = get_all_logs()

    def render_alert_section(engines_df, level):
        color  = STATUS_COLORS[level]
        bg_cls = f"alert-card-{level.lower()}"
        icon   = "🔴" if level == "CRITICAL" else "🟡"

        for _, row in engines_df.iterrows():
            eid  = int(row["Engine ID"])
            log  = all_logs.get(eid, {"reviewed": False, "notes": ""})
            rul  = row["Predicted RUL"]
            urgency_pct = max(0, min(100, int((30 - rul) / 30 * 100))) if level == "CRITICAL" else max(0, min(100, int((60 - rul) / 60 * 100)))

            with st.expander(f"{icon}  Engine #{eid}  ·  RUL {rul:.1f} cycles  {'  ✓ Reviewed' if log['reviewed'] else ''}"):
                a1, a2 = st.columns([1, 2])
                with a1:
                    st.markdown(f"""
                    <div style="margin-bottom:12px;">
                        <div style="font-size:0.72rem;color:#8B949E;text-transform:uppercase;margin-bottom:4px;">Remaining Life</div>
                        <div style="font-family:'JetBrains Mono',monospace;font-size:1.6rem;font-weight:600;color:{color};">{rul:.1f}</div>
                        <div style="font-size:0.72rem;color:#8B949E;">cycles</div>
                    </div>
                    """, unsafe_allow_html=True)
                    # Urgency bar
                    st.markdown(f"""
                    <div style="font-size:0.72rem;color:#8B949E;margin-bottom:4px;">Urgency</div>
                    <div style="background:#21262D;border-radius:4px;height:6px;overflow:hidden;">
                        <div style="background:{color};width:{urgency_pct}%;height:100%;border-radius:4px;"></div>
                    </div>
                    """, unsafe_allow_html=True)
                    reviewed = st.checkbox("Mark as reviewed", value=log["reviewed"], key=f"rev_{eid}")

                with a2:
                    notes = st.text_area("Maintenance notes", value=log["notes"],
                                          key=f"notes_{eid}", height=120,
                                          placeholder="Enter maintenance actions, findings, or schedule...")
                    if st.button("Save", key=f"save_{eid}", type="primary"):
                        save_log(eid, reviewed, notes)
                        st.success("Saved to database ✓")
                        st.rerun()

    st.markdown(f"<div style='font-size:0.88rem;font-weight:600;color:#F85149;margin-bottom:12px;'>Critical — {len(critical_df)} engines</div>", unsafe_allow_html=True)
    if len(critical_df) == 0:
        st.markdown("<div style='color:#8B949E;font-size:0.85rem;padding:12px 0;'>No critical engines at this time.</div>", unsafe_allow_html=True)
    else:
        render_alert_section(critical_df, "CRITICAL")

    st.markdown("<hr class='divider'>", unsafe_allow_html=True)
    st.markdown(f"<div style='font-size:0.88rem;font-weight:600;color:#E3B341;margin-bottom:12px;'>Warning — {len(warning_df)} engines</div>", unsafe_allow_html=True)
    if len(warning_df) == 0:
        st.markdown("<div style='color:#8B949E;font-size:0.85rem;padding:12px 0;'>No warning engines at this time.</div>", unsafe_allow_html=True)
    else:
        render_alert_section(warning_df, "WARNING")

    st.markdown("<hr class='divider'>", unsafe_allow_html=True)

    # Summary
    all_alert_ids  = set(df[df["Status"] != "NORMAL"]["Engine ID"])
    reviewed_count = sum(1 for eid, log in all_logs.items() if log["reviewed"] and eid in all_alert_ids)
    pending_count  = len(all_alert_ids) - reviewed_count

    m1, m2, m3 = st.columns(3)
    m1.metric("Total Active Alerts", len(all_alert_ids))
    m2.metric("Reviewed", reviewed_count)
    m3.metric("Pending Review", pending_count)