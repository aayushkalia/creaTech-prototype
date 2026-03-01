# 🏗️ D-FARE: Dynamic Formwork Allocation & Reuse Engine

> **L&T CreaTech 2026 Hackathon** — _Automation of Formwork Kitting & BoQ Optimization Using Data Science_

[![Streamlit App](https://static.streamlit.io/badges/streamlit_badge_black_white.svg)](https://createch-prototype-aayush-ishaan-aditi.streamlit.app)

## 🔗 Live Demo

**👉 [createch-prototype-aayush-ishaan-aditi.streamlit.app](https://createch-prototype-aayush-ishaan-aditi.streamlit.app)**

## 💡 Problem Statement

In large-scale construction projects, formwork panels are **over-procured** because Bill of Quantities (BoQ) is calculated statically — without considering that panels can be **stripped and reused** across zones with staggered schedules. This leads to:

- 💰 **Excess rental costs** — 30–40% more panels than needed
- 🗑️ **Material waste** — unused panels deteriorate on site
- 📋 **Manual kitting** — site engineers manually track panel dispatch

## 🚀 Solution: D-FARE

D-FARE simulates a **Mixed-Integer Linear Programming (MILP)** optimization engine that:

1. **Analyses zone schedule offsets** — detects reuse windows between zones
2. **Computes optimised BoQ** — reduces inventory by 30–40% vs. static procurement
3. **Generates automated kitting manifests** — daily panel dispatch lists for engineers

## 📊 Dashboard Features

| Feature                  | Description                                                   |
| ------------------------ | ------------------------------------------------------------- |
| **KPI Cards**            | Baseline Cost, Optimised Cost, Total Savings, Waste Reduction |
| **Interactive Sliders**  | Repetition Aggressiveness & Delay Risk — live chart updates   |
| **Gantt Chart**          | Zone activity schedule with offset visualisation              |
| **Inventory Comparison** | Baseline vs Optimised weekly panel demand (grouped bar chart) |
| **Status Breakdown**     | Donut chart — In Use / Curing / Reused / Staged               |
| **Zone Savings**         | Per-zone savings % with annotations                           |
| **Kitting Manifest**     | Filterable daily dispatch table with CSV download             |

## 🛠️ Tech Stack

- **Python 3.10+**
- **Streamlit** — Interactive dashboard UI
- **Pandas** — Data processing & BoQ computation
- **Plotly** — Interactive visualisations
- **NumPy** — Synthetic data generation

## ⚡ Run Locally

```bash
# Clone
git clone https://github.com/aayushkalia/creaTech-prototype.git
cd creaTech-prototype

# Install
pip install -r requirements.txt

# Run
streamlit run app.py
```

Opens at **http://localhost:8501**

## 👥 Team

- Aayush Kalia
- Ishaan Jain
- Aditi

## 📄 License

MIT — Built for L&T CreaTech 2026 Hackathon
