#!/usr/bin/env python3
from __future__ import annotations

import time
from datetime import date
from typing import Optional

import pandas as pd
import streamlit as st

from enso_streaming.config import AppConfig
from enso_streaming.data_pipeline import DataPipeline
from enso_streaming.model import PredictionModel
from enso_streaming.utils import CsvLogger


def build_config_from_ui() -> AppConfig:
    """Create AppConfig from Streamlit sidebar controls (no argparse)."""
    st.sidebar.header("Configuration")

    # Dates
    start_date = st.sidebar.date_input("Start date", value=date(2007, 1, 1))
    end_date = st.sidebar.date_input("End date", value=date(2017, 12, 31))

    lead = st.sidebar.number_input("Lead (months)", min_value=1, value=3, step=1)
    max_lag = st.sidebar.number_input("Max lag (months)", min_value=1, value=15, step=1)

    # Paths (local files)
    sst_path = st.sidebar.text_input(
        "SST NetCDF path",
        value="sst.mon.mean.trefadj.anom.1880to2018.nc",
    )
    enso_path = st.sidebar.text_input(
        "ENSO txt path",
        value="nino34.long.anom.data.txt",
    )
    model_path = st.sidebar.text_input(
        "Model path (.joblib)",
        value="linear_lag.joblib",
    )

    interval = st.sidebar.number_input(
        "Seconds between predictions",
        min_value=0.1,
        value=10.0,
        step=0.5,
    )

    show_features = st.sidebar.checkbox("Show feature preview in log", value=False)

    out_csv_input = st.sidebar.text_input(
        "Output CSV for live logging (optional)",
        value="live_predictions.csv",
        help="Leave empty to disable CSV logging.",
    )
    out_csv: Optional[str] = out_csv_input or None

    cfg = AppConfig(
        start=str(start_date),
        end=str(end_date),
        lead=int(lead),
        max_lag=int(max_lag),
        sst_path=sst_path,
        enso_path=enso_path,
        model_path=model_path,
        interval=float(interval),
        out_csv=out_csv,
        show_features=show_features,
    )
    return cfg


def main():
    st.set_page_config(
        page_title="ENSO Streaming Predictions",
        layout="wide",
    )

    st.title("🌊 ENSO Streaming Predictions (Single App)")

    st.markdown(
        """
        This Streamlit app wraps your **ENSO streaming inference**:

        - Builds features from SST anomalies and ENSO indices via your `DataPipeline`
        - Loads your trained model with `PredictionModel`
        - Streams one prediction every *N* seconds
        - Optionally logs predictions to a CSV via `CsvLogger`
        """
    )

    cfg = build_config_from_ui()

    # Placeholders for dynamic content
    status_placeholder = st.empty()
    last_pred_placeholder = st.empty()
    table_placeholder = st.empty()
    chart_placeholder = st.empty()

    # Start button
    start_clicked = st.button("🚀 Start streaming predictions")

    if not start_clicked:
        st.info(
            "Configure the parameters in the sidebar and click "
            "**Start streaming predictions**."
        )
        return

    # Validate config & initialize objects (mirrors main.py but without argparse)
    try:
        cfg.validate()
    except Exception as e:
        st.error(f"Configuration error: {e}")
        return

    try:
        pipeline = DataPipeline(cfg)
        model = PredictionModel(cfg)
    except Exception as e:
        st.error(f"Failed to initialize pipeline/model: {e}")
        return

    logger: Optional[CsvLogger] = None
    if cfg.out_csv is not None:
        try:
            logger = CsvLogger(cfg.out_csv)
            logger.init()
            status_placeholder.info(f"Live CSV logging to: `{cfg.out_csv}`")
        except Exception as e:
            st.warning(f"Could not initialize CSV logging ({e}). Continuing without logging.")
            logger = None

    # Build features once (like StreamEngine.run does internally)
    try:
        feats_df, feature_names = pipeline.build_features()
    except Exception as e:
        st.error(f"Error while building features: {e}")
        return

    if feats_df.empty:
        st.warning(
            "No rows to score after feature alignment. "
            "Check date window, lead/max_lag, and that input files cover the window."
        )
        return

    status_placeholder.success(
        f"Streaming predictions from {feats_df.index.min().date()} to "
        f"{feats_df.index.max().date()} "
        f"(rows: {len(feats_df)}, interval: {cfg.interval:.2f}s)"
    )

    # Store predictions to show a growing table & chart
    pred_records = []

    # Main streaming loop (synchronous, like StreamEngine.run)
    try:
        for ts, row in feats_df.iterrows():
            # Predict using your model wrapper
            y_out = model.predict_row(row)
            pred_records.append(
                {
                    "timestamp": ts,
                    "pred": float(y_out),
                }
            )

            # Show last prediction
            with last_pred_placeholder.container():
                st.subheader("Last prediction")
                st.write(f"**Timestamp:** {ts.strftime('%Y-%m-%d')}")
                st.write(f"**Prediction:** `{y_out:.6f}`")

                if cfg.show_features:
                    preview_keys = list(row.index)[:6]  # mean, std, first few lags
                    feat_str = ",  ".join(f"{k} = {row[k]:.4f}" for k in preview_keys)
                    st.caption(f"Feature preview: {feat_str} ...")

            # Live table
            df_preds = pd.DataFrame(pred_records).set_index("timestamp")
            table_placeholder.subheader("Live predictions table")
            table_placeholder.dataframe(df_preds)

            # Live chart
            chart_placeholder.subheader("Prediction history")
            chart_placeholder.line_chart(df_preds["pred"])

            # CSV logging
            if logger is not None:
                try:
                    logger.append(ts, y_out)
                except Exception as e:
                    st.warning(f"Failed to write to CSV: {e}")

            # Sleep between predictions (like your StreamEngine)
            time.sleep(cfg.interval)

        status_placeholder.info("✅ Finished streaming all available rows.")

    except KeyboardInterrupt:
        status_placeholder.warning("Streaming interrupted by user (KeyboardInterrupt).")


if __name__ == "__main__":
    main()
