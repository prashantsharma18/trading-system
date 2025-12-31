"""
Stock Predictions Page for Streamlit Dashboard.
"""
import streamlit as st
import pandas as pd
import plotly.express as px
from datetime import datetime
from pathlib import Path

from utils.prediction_utils import (
    get_available_models,
    get_model_versions,
    generate_predictions,
    get_feature_importance
)


def render_predictions_page():
    """Render the stock predictions page."""
    st.header("🎯 Stock Predictions")

    # Configuration Section
    render_config_form()

    # Results Section (if predictions exist)
    if st.session_state.get('predictions'):
        render_results()
        render_feature_importance()


def render_config_form():
    """Render the prediction configuration form."""
    st.subheader("Configuration")

    col1, col2 = st.columns(2)

    with col1:
        # Model selection
        try:
            models = get_available_models()
            if not models:
                st.warning("No models found in MLflow Registry. Please train a model first.")
                models = ["gbdt_nifty500", "gbdt_nifty100"]  # Fallback
        except Exception as e:
            st.error(f"Failed to fetch models from MLflow: {str(e)}")
            models = ["gbdt_nifty500", "gbdt_nifty100"]  # Fallback

        selected_model = st.selectbox(
            "Model",
            models,
            help="Select the trained model from MLflow Registry"
        )

        # Top N stocks
        top_n = st.slider(
            "Top N Stocks",
            min_value=5,
            max_value=50,
            value=20,
            step=5,
            help="Number of top predicted stocks to display"
        )

    with col2:
        # Stage/version selection
        stage_type = st.radio(
            "Selection Type",
            ["Latest Version", "Specific Version", "Stage"],
            horizontal=True,
            help="Choose how to select the model version"
        )

        if stage_type == "Latest Version":
            stage = "latest"
        elif stage_type == "Specific Version":
            # Get versions for selected model
            try:
                versions_info = get_model_versions(selected_model)
                if versions_info:
                    version_numbers = [v["version"] for v in versions_info]
                    stage = st.selectbox(
                        "Version",
                        version_numbers,
                        help="Select specific model version"
                    )
                else:
                    st.warning("No versions found")
                    stage = "1"
            except Exception as e:
                st.error(f"Error fetching versions: {e}")
                stage = "1"
        else:  # Stage
            stage = st.selectbox(
                "Stage",
                ["Production", "Staging"],
                help="Model stage (Production = deployed, Staging = latest retrain)"
            )

        # Date selection
        date_option = st.selectbox(
            "Date",
            ["Latest", "Custom"],
            help="Use latest available data or select specific date"
        )

        prediction_date = None
        if date_option == "Custom":
            prediction_date = st.date_input("Select Date", datetime.now())

    # Generate button
    if st.button("🎯 Generate Predictions", type="primary", use_container_width=True):
        with st.spinner("Loading model and generating predictions..."):
            try:
                results = generate_predictions(
                    model_name=selected_model,
                    stage=stage,
                    top_n=top_n,
                    prediction_date=prediction_date
                )

                st.session_state['predictions'] = results
                st.session_state['selected_model'] = selected_model
                st.session_state['selected_stage'] = stage

                st.success(f"✅ Generated {len(results['signals'])} predictions!")
                st.rerun()

            except Exception as e:
                st.error(f"❌ Prediction failed: {str(e)}")
                st.exception(e)


def render_results():
    """Render prediction results table."""
    st.subheader("Results")

    results = st.session_state['predictions']

    # Metrics row
    col1, col2, col3, col4 = st.columns(4)

    with col1:
        st.metric(
            "Model Version",
            f"v{results['model_version']}"
        )

    with col2:
        st.metric(
            "Validation RMSE",
            f"{results['val_rmse']:.4f}"
        )

    with col3:
        st.metric(
            "Correlation",
            f"{results['correlation']:.2f}"
        )

    with col4:
        st.metric(
            "Features Used",
            results['num_features']
        )

    # Predictions table
    st.subheader("Top Stock Predictions")

    # Convert signals to DataFrame
    predictions_df = pd.DataFrame([
        {
            "Rank": i + 1,
            "Symbol": signal.symbol,
            "Predicted Return": f"{signal.metadata.get('predicted_return', 0):.2%}",
            "Confidence": f"{signal.confidence:.2f}",
            "Price": f"₹{signal.metadata.get('price', 0):,.2f}",
            "Volume": f"{signal.metadata.get('volume', 0):,}"
        }
        for i, signal in enumerate(results['signals'])
    ])

    # Interactive table with styling
    st.dataframe(
        predictions_df,
        use_container_width=True,
        hide_index=True,
        column_config={
            "Rank": st.column_config.NumberColumn(format="%d"),
            "Predicted Return": st.column_config.TextColumn(help="Expected 5-day return"),
            "Confidence": st.column_config.ProgressColumn(
                min_value=0,
                max_value=1,
                format="%.2f"
            )
        }
    )

    # Download button
    csv = predictions_df.to_csv(index=False)
    st.download_button(
        label="📥 Download Predictions CSV",
        data=csv,
        file_name=f"predictions_{results['model_name']}_{datetime.now():%Y%m%d}.csv",
        mime="text/csv"
    )


def render_feature_importance():
    """Render feature importance chart."""
    st.subheader("Feature Importance (Top 15 Features)")

    results = st.session_state['predictions']
    feature_importance = results.get('feature_importance', {})

    if not feature_importance:
        st.info("Feature importance not available for this model")
        return

    # Get top 15 features
    top_features = sorted(
        feature_importance.items(),
        key=lambda x: x[1],
        reverse=True
    )[:15]

    # Create DataFrame
    importance_df = pd.DataFrame(
        top_features,
        columns=["Feature", "Importance"]
    )

    # Bar chart
    fig = px.bar(
        importance_df,
        x="Importance",
        y="Feature",
        orientation='h',
        title="Top 15 Most Important Features",
        color="Importance",
        color_continuous_scale="Viridis"
    )

    fig.update_layout(
        height=500,
        showlegend=False,
        yaxis={'categoryorder': 'total ascending'}
    )

    st.plotly_chart(fig, use_container_width=True)
