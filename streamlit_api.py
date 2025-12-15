#!/usr/bin/env python3
from __future__ import annotations

import os
import time
from typing import Tuple, Optional, Dict, Any, List

import numpy as np
import pandas as pd
import streamlit as st
import altair as alt
import requests
from streamlit_autorefresh import st_autorefresh

from enso_streaming.utils import load_enso_indices, clean_enso


# -------------------
# Page
# -------------------
st.set_page_config(page_title="Live ENSO Forecast Dashboard", layout="wide")
st.title("🌊 Live ENSO Forecast Dashboard")


# -------------------
# Session-state config (set once, persists across autorefresh)
# -------------------
DEFAULTS = {
    "configured": False,
    "api_base": os.getenv("API_URL", "http://localhost:8000"),
    "prefer_endpoint": os.getenv("API_ENDPOINT", "/tail"),  # /tail (real CSV) or /stream (simulated)
    "refresh_ms": int(os.getenv("REFRESH_MS", "10000")),
    "horizon_months": int(os.getenv("HORIZON_MONTHS", "1")),
    "enso_path": os.getenv("ENSO_PATH_UI", "data/nino34.long.anom.data.txt"),
    "max_points_keep": int(os.getenv("MAX_POINTS_KEEP", "500")),
    "diag_csv": os.getenv("DIAG_CSV", "out/diagnostic.csv"),
}
for k, v in DEFAULTS.items():
    if k not in st.session_state:
        st.session_state[k] = v

# History store: index=month-start timestamp, column=pred
if "pred_history" not in st.session_state:
    st.session_state["pred_history"] = pd.DataFrame(columns=["pred"], index=pd.DatetimeIndex([]))


# -------------------
# Sidebar: minimal config, locked after Save
# -------------------
with st.sidebar:
    st.header("⚙️ Settings")

    if not st.session_state["configured"]:
        st.session_state["api_base"] = st.text_input("API base URL", st.session_state["api_base"])
        st.session_state["prefer_endpoint"] = st.selectbox(
            "Prefer endpoint",
            options=["/tail", "/stream"],
            index=0 if st.session_state["prefer_endpoint"] == "/tail" else 1,
            help="/tail = real live CSV via API, /stream = simulated streaming",
        )
        st.session_state["refresh_ms"] = st.slider("Refresh (ms)", 2000, 30000, st.session_state["refresh_ms"], 1000)
        st.session_state["horizon_months"] = st.number_input(
            "Forecast horizon for plot (months)", 0, 24, st.session_state["horizon_months"], 1
        )
        st.session_state["enso_path"] = st.text_input("ENSO txt path (actuals)", st.session_state["enso_path"])
        st.session_state["diag_csv"] = st.text_input("Diagnostics CSV output", st.session_state["diag_csv"])

        if st.button("✅ Save settings"):
            st.session_state["configured"] = True
            st.rerun()
    else:
        st.write("**API**:", st.session_state["api_base"])
        st.write("**Endpoint**:", st.session_state["prefer_endpoint"])
        st.write("**Refresh (ms)**:", st.session_state["refresh_ms"])
        st.write("**Horizon (months)**:", st.session_state["horizon_months"])
        st.write("**ENSO file**:", st.session_state["enso_path"])

        c1, c2 = st.columns(2)
        with c1:
            if st.button("🔄 Reset settings"):
                for k in list(DEFAULTS.keys()):
                    st.session_state[k] = DEFAULTS[k]
                st.session_state["configured"] = False
                st.rerun()
        with c2:
            if st.button("🧹 Clear history"):
                st.session_state["pred_history"] = pd.DataFrame(columns=["pred"], index=pd.DatetimeIndex([]))
                st.rerun()

    st.caption("This app pulls **one prediction per refresh** and appends it to the plot.")


# -------------------
# Autorefresh (keeps session_state)
# -------------------
st_autorefresh(interval=st.session_state["refresh_ms"], key="enso_refresh")


# -------------------
# Helpers
# -------------------
def mae_rmse(y_true, y_pred) -> Tuple[float, float]:
    y_true = np.asarray(y_true, float)
    y_pred = np.asarray(y_pred, float)
    if y_true.size == 0:
        return float("nan"), float("nan")
    err = y_pred - y_true
    return float(np.mean(np.abs(err))), float(np.sqrt(np.mean(err**2)))


def build_diagnostics_from_live(
    timestamps: pd.DatetimeIndex,
    actual_series: pd.Series,
    pred_series: pd.Series,
) -> pd.DataFrame:
    aligned = pd.concat([actual_series.rename("actual"), pred_series.rename("pred")], axis=1)

    diag_rows = []
    for t in aligned.index:
        sub = aligned.loc[:t].dropna()
        if not sub.empty:
            mae, rmse = mae_rmse(sub["actual"].values, sub["pred"].values)
            n_rows = len(sub)
        else:
            mae, rmse, n_rows = float("nan"), float("nan"), 0

        diag_rows.append(
            {"t": t, "actual": aligned.loc[t, "actual"], "pred": aligned.loc[t, "pred"],
             "mae_cum": mae, "rmse_cum": rmse, "n_rows": n_rows}
        )
    return pd.DataFrame(diag_rows)


@st.cache_data(show_spinner=False)
def load_enso(path: str) -> pd.Series:
    raw = load_enso_indices(path)
    return clean_enso(raw)


def _get_json(url: str, params: Optional[dict] = None) -> Dict[str, Any]:
    r = requests.get(url, params=params, timeout=15)
    r.raise_for_status()
    return r.json()


def fetch_one_prediction(api_base: str, prefer_endpoint: str) -> Tuple[pd.Timestamp, float, str]:
    """
    Returns: (ts_month_start, pred_value, source_endpoint_used)
    Tries:
      - prefer_endpoint with n=1 (expects {"preds":[...]})
      - fallback to the other endpoint with n=1
      - fallback to /predict (expects {"timestamp":..,"pred":..})
    """
    api_base = api_base.rstrip("/")

    def try_list_endpoint(ep: str) -> Optional[Tuple[pd.Timestamp, float, str]]:
        payload = _get_json(f"{api_base}{ep}", params={"n": 1, "_": time.time()})
        preds = payload.get("preds", [])
        if isinstance(preds, list) and len(preds) >= 1:
            item = preds[-1]
            ts = pd.to_datetime(item["timestamp"], errors="raise").to_period("M").to_timestamp(how="S")
            return ts, float(item["pred"]), ep
        return None

    first = try_list_endpoint(prefer_endpoint)
    if first is not None:
        return first

    other = "/stream" if prefer_endpoint == "/tail" else "/tail"
    second = try_list_endpoint(other)
    if second is not None:
        return second

    # fallback single endpoint
    payload = _get_json(f"{api_base}/predict", params={"_": time.time()})
    ts = pd.to_datetime(payload["timestamp"], errors="raise").to_period("M").to_timestamp(how="S")
    return ts, float(payload["pred"]), "/predict"


# -------------------
# Load actual ENSO
# -------------------
try:
    enso_raw = load_enso(st.session_state["enso_path"])
except Exception as e:
    st.error(f"Failed to load ENSO file: {e}")
    st.stop()


# -------------------
# Fetch ONE pred from API and append to session history
# -------------------
try:
    ts, pred_val, used_ep = fetch_one_prediction(st.session_state["api_base"], st.session_state["prefer_endpoint"])
except Exception as e:
    st.error(f"Could not fetch prediction from API: {e}")
    st.stop()

hist: pd.DataFrame = st.session_state["pred_history"]

# upsert
hist.loc[ts, "pred"] = pred_val
hist = hist.sort_index()

# keep last N
max_keep = int(st.session_state["max_points_keep"])
if len(hist) > max_keep:
    hist = hist.tail(max_keep)

st.session_state["pred_history"] = hist

st.caption(f"Latest fetched point: **{ts.strftime('%Y-%m-%d')}** → **{pred_val:.6f}** (from `{used_ep}`)")


# -------------------
# Build series (same semantics as your original)
# -------------------
dfp = hist.copy()
pred_series = dfp["pred"].astype(float)
actual_series = enso_raw.reindex(dfp.index)

h = int(st.session_state["horizon_months"])
forecast_series = pd.Series(pred_series.values, index=dfp.index + pd.DateOffset(months=h))

diag_df = build_diagnostics_from_live(dfp.index, actual_series, pred_series)
last_diag = diag_df.iloc[-1]

t_last = last_diag["t"]
actual_last = last_diag["actual"]
pred_last = last_diag["pred"]
mae = last_diag["mae_cum"]
rmse = last_diag["rmse_cum"]
n_rows = int(last_diag["n_rows"])


# -------------------
# Save diagnostics CSV
# -------------------
try:
    diag_csv = st.session_state["diag_csv"]
    os.makedirs(os.path.dirname(diag_csv) or ".", exist_ok=True)
    diag_df_out = diag_df[["t", "mae_cum", "rmse_cum", "n_rows"]].copy()
    diag_df_out.rename(columns={"t": "timestamp"}, inplace=True)
    diag_df_out.to_csv(diag_csv, index=False)
except Exception as e:
    st.warning(f"Could not write diagnostics CSV: {e}", icon="⚠️")


# -------------------
# KPI row (same style)
# -------------------
kpi_cols = st.columns(4)
with kpi_cols[0]:
    st.metric("Last month (t)", pd.to_datetime(t_last).strftime("%Y-%m-%d"))
with kpi_cols[1]:
    st.metric("Actual ENSO @ t", f"{actual_last:.3f}" if np.isfinite(actual_last) else "NaN")
with kpi_cols[2]:
    st.metric(f"Forecast @ t+{h}", f"{pred_last:.3f}")
with kpi_cols[3]:
    st.metric("MAE (cumulative)", f"{mae:.3f}" if np.isfinite(mae) else "NaN")

kpi_cols2 = st.columns(2)
with kpi_cols2[0]:
    st.metric("RMSE (cumulative)", f"{rmse:.3f}" if np.isfinite(rmse) else "NaN")
with kpi_cols2[1]:
    st.metric("n points used", f"{n_rows}")

st.markdown("---")


# -------------------
# Plots (very similar)
# -------------------
col_main, col_diag = st.columns([2.2, 1.8], gap="large")

with col_main:
    st.subheader("Forecast vs Actual")

    df_actual = pd.DataFrame(
        {"timestamp": actual_series.index, "value": actual_series.values, "series": "Actual @ t"}
    ).dropna(subset=["value"])

    df_fore = pd.DataFrame(
        {"timestamp": forecast_series.index, "value": forecast_series.values, "series": f"Forecast @ t+{h}"}
    ).dropna(subset=["value"])

    if df_actual.empty and df_fore.empty:
        st.info("Nothing to plot yet (both series empty).")
    else:
        df_long = pd.concat([df_actual, df_fore], axis=0)

        base = alt.Chart(df_long).encode(
            x=alt.X("timestamp:T", title="Month"),
            y=alt.Y("value:Q", title="ENSO anomaly"),
            color=alt.Color("series:N", title=None),
            tooltip=["timestamp:T", "series:N", "value:Q"],
        )
        st.altair_chart((base.mark_line() + base.mark_point(size=40)).properties(height=420),
                        use_container_width=True)


with col_diag:
    st.subheader("Diagnostics over time")

    d_plot = diag_df.copy()
    d_plot["mae_cum"] = pd.to_numeric(d_plot["mae_cum"], errors="coerce")
    d_plot["rmse_cum"] = pd.to_numeric(d_plot["rmse_cum"], errors="coerce")
    d_plot = d_plot.dropna(subset=["mae_cum", "rmse_cum"])

    if d_plot.empty:
        st.caption("No diagnostics available.")
    else:
        m = d_plot.melt(
            id_vars=["t"],
            value_vars=["mae_cum", "rmse_cum"],
            var_name="metric",
            value_name="value",
        )
        m["metric"] = m["metric"].map({"mae_cum": "MAE (cum)", "rmse_cum": "RMSE (cum)"})

        diag_chart = (
            alt.Chart(m)
            .mark_line(point=True)
            .encode(
                x=alt.X("t:T", title="timestamp"),
                y=alt.Y("value:Q", title="Metric value"),
                color=alt.Color("metric:N", title=None),
                tooltip=["t:T", "metric:N", "value:Q"],
            )
            .properties(height=220, title="Cumulative diagnostics (API-fed)")
        )
        st.altair_chart(diag_chart, use_container_width=True)

        st.caption("Last 6 diagnostic steps (internal view):")
        st.dataframe(
            d_plot.tail(6)[["t", "actual", "pred", "mae_cum", "rmse_cum", "n_rows"]],
            use_container_width=True,
        )


st.markdown("---")


# -------------------
# Downloads (kept similar)
# -------------------
st.subheader("Downloads")

dcol1, dcol2 = st.columns(2)

df_pred_out = pd.DataFrame({"timestamp": dfp.index, "pred": pred_series.values})
with dcol1:
    st.download_button(
        label="⬇️ Download predictions (timestamp + pred)",
        data=df_pred_out.to_csv(index=False),
        file_name="predictions_snapshot.csv",
        mime="text/csv",
        key="download_predictions_viewer",
    )

diag_csv = st.session_state["diag_csv"]
if os.path.exists(diag_csv) and os.path.getsize(diag_csv) > 0:
    try:
        diag_df_dl = pd.read_csv(diag_csv)
    except Exception:
        diag_df_dl = None
else:
    diag_df_dl = None

with dcol2:
    if diag_df_dl is not None and not diag_df_dl.empty:
        st.download_button(
            label="⬇️ Download diagnostics (timestamp + metrics)",
            data=diag_df_dl.to_csv(index=False),
            file_name="diagnostic_viewer.csv",
            mime="text/csv",
            key="download_diagnostics_viewer",
        )
    else:
        st.caption("No diagnostics available to download yet.")