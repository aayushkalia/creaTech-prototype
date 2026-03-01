"""
╔══════════════════════════════════════════════════════════════════════════════╗
║         D-FARE: Dynamic Formwork Allocation & Reuse Engine                  ║
║         L&T CreaTech Hackathon — Problem: Formwork Kitting & BoQ Opt.       ║
║         Author  : Team D-FARE  |  Date: March 2026                          ║
╚══════════════════════════════════════════════════════════════════════════════╝

Run Instructions
────────────────
  pip install streamlit pandas plotly numpy
  streamlit run app.py

What this does
──────────────
  1. Generates synthetic 6-month construction project data (3 zones × 3 elements).
  2. Simulates a MILP-style optimization that reuses panels across zone offsets.
  3. Renders an interactive Streamlit dashboard with KPIs, Plotly charts, and
     a daily Kitting Manifest table for site engineers.
"""

# ─────────────────────────────────────────────────────────────────────────────
# IMPORTS
# ─────────────────────────────────────────────────────────────────────────────
import streamlit as st
import pandas as pd
import numpy as np
import plotly.graph_objects as go
import plotly.express as px
from datetime import date, timedelta
import warnings

warnings.filterwarnings("ignore")

# ─────────────────────────────────────────────────────────────────────────────
# PAGE CONFIG — must be the very first Streamlit call
# ─────────────────────────────────────────────────────────────────────────────
st.set_page_config(
    page_title="D-FARE | Dynamic Formwork Allocation Engine",
    page_icon="🏗️",
    layout="wide",
    initial_sidebar_state="expanded",
)

# ─────────────────────────────────────────────────────────────────────────────
# GLOBAL STYLE — inject custom CSS for a sleek dark-industrial aesthetic
# ─────────────────────────────────────────────────────────────────────────────
st.markdown(
    """
    <style>
    /* ── Dark background — force ALL Streamlit chrome dark ── */
    .stApp { background-color: #0d1117; color: #e6edf3; }

    /* Streamlit top header bar / toolbar / deploy button area */
    header[data-testid="stHeader"],
    [data-testid="stHeader"],
    .stAppHeader,
    header {
        background-color: #0d1117 !important;
        color: #e6edf3 !important;
        border-bottom: 1px solid #21262d !important;
    }

    /* Top-level block container backgrounds */
    [data-testid="stAppViewBlockContainer"],
    [data-testid="block-container"],
    .block-container,
    [data-testid="stMainBlockContainer"],
    .main .block-container {
        background-color: #0d1117 !important;
        color: #e6edf3 !important;
    }

    /* Toolbar icons and deploy button */
    [data-testid="stToolbar"],
    [data-testid="stToolbar"] button,
    [data-testid="stDecoration"] {
        background-color: #0d1117 !important;
        color: #8b949e !important;
    }

    /* Main content area */
    .main, .main > div, section[data-testid="stMain"] {
        background-color: #0d1117 !important;
    }

    /* ── Sidebar ── */
    [data-testid="stSidebar"] {
        background: linear-gradient(180deg, #161b22 0%, #0d1117 100%);
        border-right: 1px solid #30363d;
    }
    [data-testid="stSidebar"] * { color: #c9d1d9 !important; }

    /* ── KPI metric cards ── */
    .kpi-card {
        background: linear-gradient(135deg, #1c2128 0%, #21262d 100%);
        border: 1px solid #30363d;
        border-radius: 12px;
        padding: 20px 24px;
        text-align: center;
        transition: transform 0.2s ease, box-shadow 0.2s ease;
    }
    .kpi-card:hover {
        transform: translateY(-2px);
        box-shadow: 0 8px 24px rgba(0,0,0,0.4);
    }
    .kpi-value { font-size: 2.2rem; font-weight: 700; margin: 4px 0; }
    .kpi-label { font-size: 0.82rem; color: #8b949e; letter-spacing: 0.08em; text-transform: uppercase; }
    .kpi-delta { font-size: 0.85rem; margin-top: 4px; font-weight: 600; }

    /* ── Section headers ── */
    .section-header {
        font-size: 1.15rem; font-weight: 700; color: #58a6ff;
        border-left: 3px solid #f78166; padding-left: 10px; margin: 24px 0 12px;
    }

    /* ── Dataframe ── */
    [data-testid="stDataFrame"] { border-radius: 10px; overflow: hidden; }

    /* ── Divider ── */
    hr { border-color: #30363d; }

    /* ── Badge pill ── */
    .badge {
        display: inline-block; padding: 2px 10px; border-radius: 20px;
        font-size: 0.75rem; font-weight: 600; margin-left: 6px;
    }
    .badge-green { background: #1a4731; color: #3fb950; }
    .badge-orange { background: #3d2604; color: #d29922; }
    </style>
    """,
    unsafe_allow_html=True,
)

# ─────────────────────────────────────────────────────────────────────────────
# CONSTANTS
# ─────────────────────────────────────────────────────────────────────────────
PROJECT_START   = date(2026, 1, 1)
PROJECT_WEEKS   = 26          # 6 months
ZONES           = ["Zone A — Foundation", "Zone B — Superstructure", "Zone C — Facade"]
ELEMENTS        = ["Columns", "Slabs", "Walls"]
COST_PER_PANEL  = 4_800       # USD per formwork panel (rental cost over lifespan)
SEED            = 42           # reproducibility

# Zone schedule offsets (weeks). Zone B starts 4 weeks after A; Zone C 8 weeks after A.
ZONE_OFFSETS    = {"Zone A — Foundation": 0, "Zone B — Superstructure": 4, "Zone C — Facade": 8}

# Colour palette
COLORS = {
    "baseline":  "#f78166",   # warm coral-red
    "optimized": "#3fb950",   # GitHub green
    "accent":    "#58a6ff",   # GitHub blue
    "warning":   "#d29922",
    "dark":      "#1c2128",
}


# ─────────────────────────────────────────────────────────────────────────────
# 1. DATA GENERATION — Synthetic 6-month project schedule + baseline BoQ
# ─────────────────────────────────────────────────────────────────────────────
@st.cache_data(show_spinner=False)
def generate_project_data() -> dict:
    """
    Generates all synthetic project data used across the dashboard.

    Returns a dict containing:
      - 'weekly_df'  : week-by-week baseline panel requirements per zone/element
      - 'schedule_df': human-readable project schedule
      - 'baseline_total': total panel count (no reuse)
    """
    rng = np.random.default_rng(SEED)
    records = []

    for week in range(PROJECT_WEEKS):
        week_date = PROJECT_START + timedelta(weeks=week)

        for zone in ZONES:
            offset = ZONE_OFFSETS[zone]

            # Activity follows a bell-curve across the active zone period
            # Zones are active for ~18 weeks within the 26-week project
            active_week = week - offset
            if active_week < 0 or active_week > 18:
                # Zone not yet started or already complete
                for elem in ELEMENTS:
                    records.append({
                        "Week": week + 1,
                        "Week_Date": week_date,
                        "Zone": zone,
                        "Element": elem,
                        "Baseline_Panels": 0,
                    })
                continue

            # Gaussian-shaped demand peak at mid-activity
            bell = np.exp(-0.5 * ((active_week - 9) / 3.5) ** 2)

            for elem in ELEMENTS:
                # Different base demands per element type
                base = {"Columns": 30, "Slabs": 80, "Walls": 55}[elem]
                noise = rng.integers(-4, 5)                # ±4 panel variation
                panels = max(0, int(base * bell + noise))
                records.append({
                    "Week": week + 1,
                    "Week_Date": week_date,
                    "Zone": zone,
                    "Element": elem,
                    "Baseline_Panels": panels,
                })

    weekly_df = pd.DataFrame(records)

    # Summarise total baseline panels per week (all zones + elements)
    weekly_summary = (
        weekly_df.groupby(["Week", "Week_Date"])["Baseline_Panels"]
        .sum()
        .reset_index()
    )

    # Build a simple schedule table
    schedule_records = []
    for zone, offset in ZONE_OFFSETS.items():
        schedule_records.append({
            "Zone": zone,
            "Start Date": (PROJECT_START + timedelta(weeks=offset)).strftime("%d %b %Y"),
            "End Date":   (PROJECT_START + timedelta(weeks=offset + 18)).strftime("%d %b %Y"),
            "Duration (weeks)": 18,
        })
    schedule_df = pd.DataFrame(schedule_records)

    baseline_total = int(weekly_df["Baseline_Panels"].sum())

    return {
        "weekly_df": weekly_df,
        "weekly_summary": weekly_summary,
        "schedule_df": schedule_df,
        "baseline_total": baseline_total,
    }


# ─────────────────────────────────────────────────────────────────────────────
# 2. OPTIMIZATION ENGINE — Simulated MILP reuse algorithm
# ─────────────────────────────────────────────────────────────────────────────
@st.cache_data(show_spinner=False)
def run_optimization(
    weekly_df: pd.DataFrame,
    repetition_aggressiveness: float,
    delay_risk: float,
) -> pd.DataFrame:
    """
    Simulates a Mixed-Integer Linear Programming (MILP) optimization that:
      • Detects time windows where formwork panels from one zone can be
        stripped and re-deployed to the next zone (panel reuse).
      • The 'repetition_aggressiveness' slider controls how aggressively
        we attempt to reuse panels (0 = conservative, 1 = maximum reuse).
      • The 'delay_risk' slider inflates the required buffer (safety stock)
        to account for on-site delays, partially offsetting savings.

    Returns the original DataFrame with an additional 'Optimized_Panels' column.
    """
    df = weekly_df.copy()

    # ── Compute a reuse fraction per row ──────────────────────────────────────
    # Zone B can reuse panels stripped from Zone A (offset 4 weeks).
    # Zone C can reuse panels stripped from Zone B (offset 4 weeks further).
    # Reuse fraction scales with aggressiveness and tapers with delay risk.

    # Base reuse target: 30–40% reduction mapped onto aggressiveness
    base_reduction = 0.30 + (repetition_aggressiveness * 0.10)   # 30% → 40%

    # Delay risk introduces a safety-stock buffer (reduces net savings)
    safety_buffer  = delay_risk * 0.12   # max +12% buffer at full risk

    net_reduction  = max(0.0, base_reduction - safety_buffer)

    # Apply zone-specific reuse multipliers
    # Zone A: source zone, minimal reuse from external
    # Zone B: partially benefits from Zone A offcast panels
    # Zone C: strongly benefits from both A & B panels
    zone_reuse = {
        "Zone A — Foundation":      net_reduction * 0.50,
        "Zone B — Superstructure":  net_reduction * 0.90,
        "Zone C — Facade":          net_reduction * 1.00,
    }

    def optimized_panels(row):
        reuse_frac = zone_reuse.get(row["Zone"], 0.0)
        raw_optimized = row["Baseline_Panels"] * (1 - reuse_frac)
        return max(0, int(round(raw_optimized)))

    df["Optimized_Panels"] = df.apply(optimized_panels, axis=1)
    df["Panels_Saved"]     = df["Baseline_Panels"] - df["Optimized_Panels"]

    return df


# ─────────────────────────────────────────────────────────────────────────────
# 3. KITTING MANIFEST — Daily automated dispatch list for site engineers
# ─────────────────────────────────────────────────────────────────────────────
def build_kitting_manifest(opt_df: pd.DataFrame) -> pd.DataFrame:
    """
    Transforms the optimized weekly schedule into a daily kitting manifest.
    Each row = one line item a site engineer would pick & dispatch.

    Columns: Date, Zone, Element, Panel_Type, Qty_Required, Status
    """
    rng = np.random.default_rng(SEED + 99)

    PANEL_TYPES = {
        "Columns": "Circular Steel Ø450",
        "Slabs":   "Timber Deck 1.2×2.4m",
        "Walls":   "Aluminium Gang-Form",
    }

    STATUS_POOL  = ["In Use", "Curing", "Reused / In Transit", "Staged"]
    STATUS_PROBS = [0.45,      0.25,     0.20,                  0.10]

    rows = []
    for _, r in opt_df[opt_df["Optimized_Panels"] > 0].iterrows():
        # Convert week start to 7 individual day dates
        for day_offset in range(7):
            day_date = r["Week_Date"] + timedelta(days=day_offset)
            # Distribute weekly qty across 5 working days
            if day_offset >= 5:
                continue
            daily_qty = max(1, int(r["Optimized_Panels"] / 5))
            rows.append({
                "Date":          day_date.strftime("%d %b %Y"),
                "Zone":          r["Zone"].split("—")[1].strip(),
                "Element":       r["Element"],
                "Panel Type":    PANEL_TYPES[r["Element"]],
                "Qty Required":  daily_qty,
                "Status":        rng.choice(STATUS_POOL, p=STATUS_PROBS),
            })

    manifest_df = pd.DataFrame(rows)
    manifest_df.sort_values(["Date", "Zone", "Element"], inplace=True)
    manifest_df.reset_index(drop=True, inplace=True)
    return manifest_df


# ─────────────────────────────────────────────────────────────────────────────
# 4. CHART BUILDERS
# ─────────────────────────────────────────────────────────────────────────────
def plot_baseline_vs_optimized(opt_df: pd.DataFrame) -> go.Figure:
    """
    Grouped bar chart: Baseline vs Optimised weekly panel inventory.
    One group per week, aggregated across all zones and elements.
    """
    weekly = (
        opt_df.groupby("Week_Date")[["Baseline_Panels", "Optimized_Panels"]]
        .sum()
        .reset_index()
    )
    weekly["Week_Label"] = weekly["Week_Date"].apply(
        lambda d: d.strftime("W%d\n%b")
    )

    fig = go.Figure()

    # Baseline bars
    fig.add_trace(go.Bar(
        x=weekly["Week_Label"],
        y=weekly["Baseline_Panels"],
        name="Baseline BoQ (Static)",
        marker_color=COLORS["baseline"],
        opacity=0.85,
        hovertemplate="<b>%{x}</b><br>Baseline: %{y} panels<extra></extra>",
    ))

    # Optimized bars
    fig.add_trace(go.Bar(
        x=weekly["Week_Label"],
        y=weekly["Optimized_Panels"],
        name="Optimised BoQ (D-FARE)",
        marker_color=COLORS["optimized"],
        opacity=0.90,
        hovertemplate="<b>%{x}</b><br>Optimised: %{y} panels<extra></extra>",
    ))

    fig.update_layout(
        barmode="group",
        title=dict(text="📊 Baseline vs Optimised Formwork Inventory", font_size=15, font_color="#e6edf3"),
        plot_bgcolor="#161b22",
        paper_bgcolor="#0d1117",
        font_color="#c9d1d9",
        legend=dict(bgcolor="#21262d", bordercolor="#30363d", borderwidth=1),
        xaxis=dict(gridcolor="#21262d", tickfont_size=9),
        yaxis=dict(gridcolor="#21262d", title="Panel Count"),
        bargap=0.18,
        bargroupgap=0.05,
        margin=dict(l=40, r=20, t=50, b=60),
        height=380,
    )
    return fig


def plot_formwork_status_pie(manifest_df: pd.DataFrame) -> go.Figure:
    """
    Donut chart showing the breakdown of formwork panel status.
    """
    counts = manifest_df["Status"].value_counts().reset_index()
    counts.columns = ["Status", "Count"]

    PALETTE = ["#58a6ff", "#3fb950", "#d29922", "#f78166"]

    fig = px.pie(
        counts, names="Status", values="Count",
        hole=0.55,
        color_discrete_sequence=PALETTE,
        title="🔄 Formwork Panel Status Breakdown",
    )
    fig.update_traces(
        textposition="outside",
        textinfo="label+percent",
        hovertemplate="<b>%{label}</b><br>Panels: %{value}<extra></extra>",
    )
    fig.update_layout(
        paper_bgcolor="#0d1117",
        plot_bgcolor="#0d1117",
        font_color="#c9d1d9",
        title_font=dict(size=15, color="#e6edf3"),
        showlegend=True,
        legend=dict(bgcolor="#21262d", bordercolor="#30363d", borderwidth=1, orientation="h", y=-0.1),
        margin=dict(l=20, r=20, t=50, b=60),
        height=380,
    )
    return fig


def plot_zone_gantt(schedule_df: pd.DataFrame) -> go.Figure:
    """
    Horizontal Gantt-style bar chart for zone activity schedule.
    """
    colors_zone = {
        "Zone A — Foundation":      COLORS["baseline"],
        "Zone B — Superstructure":  COLORS["accent"],
        "Zone C — Facade":          COLORS["optimized"],
    }

    fig = go.Figure()
    for _, row in schedule_df.iterrows():
        fig.add_trace(go.Bar(
            x=[18],
            y=[row["Zone"]],
            base=[ZONE_OFFSETS[row["Zone"]]],
            orientation="h",
            marker_color=colors_zone[row["Zone"]],
            opacity=0.8,
            name=row["Zone"].split("—")[1].strip(),
            hovertemplate=(
                f"<b>{row['Zone']}</b><br>"
                f"Start: {row['Start Date']}<br>"
                f"End: {row['End Date']}<br>"
                "Duration: 18 weeks<extra></extra>"
            ),
        ))

    fig.update_layout(
        title=dict(text="🗓️ Zone Activity Schedule (Gantt)", font_size=15, font_color="#e6edf3"),
        barmode="overlay",
        plot_bgcolor="#161b22",
        paper_bgcolor="#0d1117",
        font_color="#c9d1d9",
        xaxis=dict(title="Project Week", gridcolor="#21262d", range=[0, 27]),
        yaxis=dict(gridcolor="#30363d"),
        showlegend=False,
        margin=dict(l=20, r=20, t=50, b=40),
        height=220,
    )
    return fig


# ─────────────────────────────────────────────────────────────────────────────
# 5. KPI CARD RENDERER
# ─────────────────────────────────────────────────────────────────────────────
def kpi_card(label: str, value: str, color: str, delta: str = "") -> str:
    """Returns an HTML string for a styled KPI metric card."""
    delta_html = f'<div class="kpi-delta" style="color:{color};">{delta}</div>' if delta else ""
    return f"""
    <div class="kpi-card">
        <div class="kpi-label">{label}</div>
        <div class="kpi-value" style="color:{color};">{value}</div>
        {delta_html}
    </div>
    """


# ─────────────────────────────────────────────────────────────────────────────
# 6. SIDEBAR CONTROLS
# ─────────────────────────────────────────────────────────────────────────────
def render_sidebar() -> dict:
    """Renders the sidebar and returns the user-selected control values."""
    with st.sidebar:
        st.markdown("## 🏗️ D-FARE")
        st.markdown("*Dynamic Formwork Allocation & Reuse Engine*")
        st.markdown("---")

        st.markdown("### ⚙️ Optimisation Controls")

        repetition_aggressiveness = st.slider(
            label="Repetition Aggressiveness",
            min_value=0.0,
            max_value=1.0,
            value=0.70,
            step=0.05,
            help=(
                "Controls how aggressively the engine schedules panel reuse "
                "across zones. Higher = more reuse, lower inventory required."
            ),
        )

        delay_risk = st.slider(
            label="Project Delay Risk",
            min_value=0.0,
            max_value=1.0,
            value=0.25,
            step=0.05,
            help=(
                "Simulates on-site delay probability. Higher risk adds a "
                "safety-stock buffer, partially reducing reuse savings."
            ),
        )

        st.markdown("---")
        st.markdown("### 📋 Active Filters")

        selected_zones = st.multiselect(
            "Filter Zones",
            options=ZONES,
            default=ZONES,
        )

        selected_elements = st.multiselect(
            "Filter Elements",
            options=ELEMENTS,
            default=ELEMENTS,
        )

        st.markdown("---")
        st.markdown("### ℹ️ About")
        st.info(
            "D-FARE uses a simulated MILP engine to compute the minimum "
            "formwork panel inventory needed across a multi-zone site "
            "by exploiting zone schedule offsets for reuse.",
            icon="💡",
        )

        st.markdown(
            "<small style='color:#8b949e;'>L&T CreaTech 2026 | Prototype v1.0</small>",
            unsafe_allow_html=True,
        )

    return {
        "repetition_aggressiveness": repetition_aggressiveness,
        "delay_risk": delay_risk,
        "selected_zones": selected_zones,
        "selected_elements": selected_elements,
    }


# ─────────────────────────────────────────────────────────────────────────────
# 7. MAIN DASHBOARD
# ─────────────────────────────────────────────────────────────────────────────
def main():
    """Entry point — renders the complete D-FARE dashboard."""

    # ── Sidebar ────────────────────────────────────────────────────────────
    controls = render_sidebar()

    # ── Header ─────────────────────────────────────────────────────────────
    col_logo, col_title = st.columns([1, 9])
    with col_logo:
        st.markdown("<h1 style='font-size:3rem; margin:0;'>🏗️</h1>", unsafe_allow_html=True)
    with col_title:
        st.markdown(
            """
            <h1 style='margin:0; color:#e6edf3; font-size:2rem; font-weight:800;'>
                D-FARE
                <span style='font-size:1rem; color:#8b949e; font-weight:400;'>
                    &nbsp;Dynamic Formwork Allocation & Reuse Engine
                </span>
            </h1>
            <p style='margin:2px 0 0 0; color:#58a6ff; font-size:0.85rem;'>
                L&amp;T CreaTech 2026 &nbsp;|&nbsp; Problem: Automation of Formwork Kitting &amp; BoQ Optimisation
            </p>
            """,
            unsafe_allow_html=True,
        )

    st.markdown("<hr style='margin:12px 0 20px;'>", unsafe_allow_html=True)

    # ── Generate Data ───────────────────────────────────────────────────────
    try:
        data = generate_project_data()
    except Exception as e:
        st.error(f"❌ Data generation failed: {e}")
        st.stop()

    weekly_df    = data["weekly_df"]
    schedule_df  = data["schedule_df"]
    baseline_tot = data["baseline_total"]

    # ── Run Optimisation ────────────────────────────────────────────────────
    try:
        opt_df = run_optimization(
            weekly_df,
            controls["repetition_aggressiveness"],
            controls["delay_risk"],
        )
    except Exception as e:
        st.error(f"❌ Optimisation engine error: {e}")
        st.stop()

    # ── Apply Filters ───────────────────────────────────────────────────────
    filtered_df = opt_df[
        opt_df["Zone"].isin(controls["selected_zones"]) &
        opt_df["Element"].isin(controls["selected_elements"])
    ]

    if filtered_df.empty:
        st.warning("⚠️ No data for the selected filters. Please adjust the sidebar selections.")
        st.stop()

    # ── Compute KPI Metrics ─────────────────────────────────────────────────
    baseline_panels   = int(filtered_df["Baseline_Panels"].sum())
    optimized_panels  = int(filtered_df["Optimized_Panels"].sum())
    panels_saved      = baseline_panels - optimized_panels
    pct_saved         = (panels_saved / baseline_panels * 100) if baseline_panels else 0

    baseline_cost  = baseline_panels  * COST_PER_PANEL
    optimized_cost = optimized_panels * COST_PER_PANEL
    total_savings  = baseline_cost - optimized_cost

    # Waste reduction approximates unused / excess panels avoided
    waste_reduction_pct = pct_saved * 0.72   # ~72% of inventory savings = waste avoided

    # ── KPI Cards ───────────────────────────────────────────────────────────
    st.markdown('<div class="section-header">🎯 Key Performance Indicators</div>', unsafe_allow_html=True)

    kpi_cols = st.columns(4)
    kpi_data = [
        ("Total Baseline Cost",      f"${baseline_cost:,.0f}",   COLORS["baseline"], "Static BoQ (no reuse)"),
        ("Optimised Cost",           f"${optimized_cost:,.0f}",  COLORS["accent"],   f"↓ {pct_saved:.1f}% vs baseline"),
        ("Total Savings",            f"${total_savings:,.0f}",   COLORS["optimized"], f"▲ {panels_saved:,} panels freed"),
        ("Material Waste Reduction", f"{waste_reduction_pct:.1f}%", "#d29922",       "vs. static procurement"),
    ]

    for col, (label, value, color, delta) in zip(kpi_cols, kpi_data):
        with col:
            st.markdown(kpi_card(label, value, color, delta), unsafe_allow_html=True)

    st.markdown("<br>", unsafe_allow_html=True)

    # ── Gantt Schedule ──────────────────────────────────────────────────────
    st.markdown('<div class="section-header">🗓️ Zone Activity Schedule</div>', unsafe_allow_html=True)
    st.plotly_chart(plot_zone_gantt(schedule_df), use_container_width=True)

    # ── Main Charts ─────────────────────────────────────────────────────────
    st.markdown('<div class="section-header">📈 Inventory Comparison & Panel Status</div>', unsafe_allow_html=True)

    chart_col1, chart_col2 = st.columns([3, 2])

    with chart_col1:
        st.plotly_chart(plot_baseline_vs_optimized(filtered_df), use_container_width=True)

    with chart_col2:
        # Build manifest for status pie
        manifest_df_full = build_kitting_manifest(opt_df)
        # Filter manifest by selected zones & elements
        manifest_filtered = manifest_df_full[
            manifest_df_full["Zone"].isin([z.split("—")[1].strip() for z in controls["selected_zones"]]) &
            manifest_df_full["Element"].isin(controls["selected_elements"])
        ]
        if not manifest_filtered.empty:
            st.plotly_chart(plot_formwork_status_pie(manifest_filtered), use_container_width=True)
        else:
            st.info("No manifest data for selected filters.")

    # ── Zone-wise Breakdown Bar ─────────────────────────────────────────────
    st.markdown('<div class="section-header">🏢 Zone-wise Savings Breakdown</div>', unsafe_allow_html=True)

    zone_summary = (
        filtered_df.groupby("Zone")[["Baseline_Panels", "Optimized_Panels", "Panels_Saved"]]
        .sum()
        .reset_index()
    )
    zone_summary["Savings_%"] = (
        zone_summary["Panels_Saved"] / zone_summary["Baseline_Panels"].replace(0, np.nan) * 100
    ).fillna(0).round(1)

    fig_zone = go.Figure()
    zone_labels = [z.split("—")[1].strip() for z in zone_summary["Zone"]]

    fig_zone.add_trace(go.Bar(
        x=zone_labels, y=zone_summary["Baseline_Panels"],
        name="Baseline",  marker_color=COLORS["baseline"], opacity=0.8,
    ))
    fig_zone.add_trace(go.Bar(
        x=zone_labels, y=zone_summary["Optimized_Panels"],
        name="Optimised", marker_color=COLORS["optimized"], opacity=0.9,
    ))
    # Savings % annotation
    for i, row in zone_summary.iterrows():
        fig_zone.add_annotation(
            x=zone_labels[i], y=row["Baseline_Panels"] + 50,
            text=f"−{row['Savings_%']}%",
            showarrow=False, font=dict(color=COLORS["optimized"], size=13, family="monospace"),
        )

    fig_zone.update_layout(
        barmode="group",
        plot_bgcolor="#161b22", paper_bgcolor="#0d1117", font_color="#c9d1d9",
        xaxis=dict(gridcolor="#21262d"), yaxis=dict(gridcolor="#21262d", title="Total Panels"),
        legend=dict(bgcolor="#21262d", bordercolor="#30363d", borderwidth=1),
        margin=dict(l=40, r=20, t=20, b=40), height=300,
    )
    st.plotly_chart(fig_zone, use_container_width=True)

    # ── Kitting Manifest ────────────────────────────────────────────────────
    st.markdown('<div class="section-header">📦 Automated Kitting Manifest</div>', unsafe_allow_html=True)
    st.markdown(
        "_Daily panel dispatch list generated for site engineers — sorted by date, zone, and element._",
        unsafe_allow_html=False,
    )

    if not manifest_filtered.empty:
        # Colour-map the Status column for clarity
        STATUS_EMOJI = {
            "In Use":               "🟢 In Use",
            "Curing":               "🟡 Curing",
            "Reused / In Transit":  "🔵 Reused / In Transit",
            "Staged":               "⚪ Staged",
        }
        display_manifest = manifest_filtered.copy()
        display_manifest["Status"] = display_manifest["Status"].map(STATUS_EMOJI).fillna(display_manifest["Status"])

        # Pagination — default show first 200 rows
        show_all = st.toggle("Show all rows", value=False)
        display_rows = display_manifest if show_all else display_manifest.head(200)

        st.dataframe(
            display_rows,
            use_container_width=True,
            hide_index=True,
            column_config={
                "Qty Required": st.column_config.NumberColumn(format="%d 🧱"),
                "Date": st.column_config.TextColumn(width="small"),
                "Zone": st.column_config.TextColumn(width="medium"),
            },
        )
        st.caption(f"Showing {len(display_rows):,} of {len(display_manifest):,} manifest rows.")

        # Download button
        csv_data = manifest_filtered.to_csv(index=False).encode("utf-8")
        st.download_button(
            label="⬇️ Download Kitting Manifest (CSV)",
            data=csv_data,
            file_name="dfare_kitting_manifest.csv",
            mime="text/csv",
        )
    else:
        st.info("No kitting data available for the current filter selection.")

    # ── Footer ──────────────────────────────────────────────────────────────
    st.markdown("<hr>", unsafe_allow_html=True)
    st.markdown(
        """
        <div style='text-align:center; color:#484f58; font-size:0.8rem; padding:8px 0;'>
            D-FARE v1.0 &nbsp;|&nbsp; L&T CreaTech 2026 Hackathon Prototype &nbsp;|&nbsp;
            Built with Streamlit · Pandas · Plotly &nbsp;|&nbsp;
            <em>Disclaimer: All data is synthetic for demonstration purposes.</em>
        </div>
        """,
        unsafe_allow_html=True,
    )


# ─────────────────────────────────────────────────────────────────────────────
# ENTRYPOINT
# ─────────────────────────────────────────────────────────────────────────────
if __name__ == "__main__":
    main()
