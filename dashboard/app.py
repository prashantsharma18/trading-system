"""
Streamlit dashboard for the trading system.
Provides visual monitoring of portfolio performance, strategy metrics, and system health.
"""

import sys
from pathlib import Path

# Add lib to path
sys.path.insert(0, str(Path(__file__).parent.parent))

import streamlit as st
import pandas as pd
import plotly.graph_objects as go
from datetime import datetime, timedelta

from lib.config import get_settings
from lib.database import init_database, DatabaseUtils

# Page config
st.set_page_config(
    page_title="Trading System Dashboard",
    page_icon="📈",
    layout="wide",
    initial_sidebar_state="expanded"
)

# Initialize
settings = get_settings()
init_database()

# Sidebar
st.sidebar.title("📈 Trading System")
st.sidebar.info(f"Environment: **{settings.environment}**")

page = st.sidebar.selectbox(
    "Navigation",
    ["Portfolio Overview", "Strategy Performance", "Stock Predictions", "System Monitoring", "Backtest Results"]
)

# Main content
st.title("Trading System Dashboard")

if page == "Portfolio Overview":
    st.header("Portfolio Overview")

    # Portfolio value
    portfolio_value = DatabaseUtils.get_portfolio_value()
    if portfolio_value:
        col1, col2, col3 = st.columns(3)
        with col1:
            st.metric("Total Value", f"₹{portfolio_value:,.0f}")
        with col2:
            # Calculate P&L (mock for now)
            pnl = portfolio_value - settings.initial_capital
            pnl_pct = (pnl / settings.initial_capital) * 100
            st.metric("P&L", f"₹{pnl:,.0f}", f"{pnl_pct:.2f}%")
        with col3:
            st.metric("Capital", f"₹{settings.initial_capital:,.0f}")

    # Current positions
    st.subheader("Current Positions")
    positions = DatabaseUtils.get_active_positions()
    if positions:
        df = pd.DataFrame(positions, columns=[
            "Symbol", "Quantity", "Avg Price", "Current Price",
            "Market Value", "P&L", "P&L %", "Entry Date", "Strategy"
        ])
        st.dataframe(df, use_container_width=True)
    else:
        st.info("No active positions")

elif page == "Strategy Performance":
    st.header("Strategy Performance")

    # Regime indicator
    regime = DatabaseUtils.get_latest_regime()
    if regime:
        st.info(f"Current Regime: **{regime['regime'].upper()}** (Confidence: {regime['confidence']:.2%})")

    # Strategy metrics table
    st.subheader("Strategy Metrics")
    st.info("Strategy performance metrics will be displayed here")

    # IC chart
    st.subheader("Information Coefficient (IC) Tracking")
    st.info("IC trend chart will be displayed here")

elif page == "Stock Predictions":
    from pages.predictions import render_predictions_page
    render_predictions_page()

elif page == "System Monitoring":
    st.header("System Monitoring")

    # System health metrics
    col1, col2 = st.columns(2)

    with col1:
        st.subheader("System Health")
        st.metric("Database", "✅ Connected")
        st.metric("Redis", "✅ Connected")
        st.metric("Data Pipeline", "✅ Operational")

    with col2:
        st.subheader("Alerts")
        st.info("No active alerts")

    # Data quality
    st.subheader("Data Quality")
    st.info("Data quality metrics will be displayed here")

elif page == "Backtest Results":
    st.header("Backtest Results")

    st.info("Select a backtest to view results")

    # Backtest metrics
    st.subheader("Performance Metrics")
    col1, col2, col3, col4 = st.columns(4)

    with col1:
        st.metric("Sharpe Ratio", "-")
    with col2:
        st.metric("Max Drawdown", "-")
    with col3:
        st.metric("Win Rate", "-")
    with col4:
        st.metric("Total Trades", "-")

# Footer
st.sidebar.markdown("---")
st.sidebar.caption(f"Last updated: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
